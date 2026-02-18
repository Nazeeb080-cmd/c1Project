

from datetime import datetime, timedelta
from typing import Optional, Dict

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config
from strategies.base_strategy import BaseStrategy


class Case0Strategy(BaseStrategy):
    
    def __init__(self, shared_state, trade_executor):
        super().__init__(shared_state, trade_executor)
        self.name = "Case 0"
        self.case_type = "Case 0"
    
    def reset_state(self):
        self.signal_detected = False
        self.signal_candle = None
        self.pattern_name = None
    
    def get_max_trades_per_day(self) -> Optional[int]:
        return config.CaseConfig.CASE0_MAX_TRADES_PER_DAY
    
    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        if not (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
                local_time.minute == config.REFERENCE_MINUTE):
            return False
        
        if self.trades_today >= 1:
            return False
        
        o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']

        is_bullish, pattern = self.patterns.get_bullish_pattern(o, h, l, c)
        
        if is_bullish:
            self.signal_detected = True
            self.signal_candle = candle
            self.pattern_name = pattern
            
            print(f"   🟢 CASE 0: 9:30 candle is {pattern}")
            return True
        else:
            print(f"   ⚪ 9:30 is NOT a bullish pattern - No Case 0 signal")
            return False
    
    def get_signal_candle(self) -> Optional[Dict]:
        return self.signal_candle
    
    def process_at_reference_backtest(self, candle: Dict, local_time: datetime,
                                      rates_1m_fetcher=None, future_rates=None) -> Optional[Dict]:
        if not config.CaseConfig.CASE0_ENABLED:
            return None
        
        if not self.check_signal(candle, local_time):
            return None
        
        one_min_start = local_time + timedelta(minutes=30)
        one_min_end = one_min_start + timedelta(minutes=config.BREAKOUT_WINDOW_MINUTES)
        
        rates_1m = None
        if rates_1m_fetcher:
            rates_1m = rates_1m_fetcher(one_min_start, one_min_end)
        
        if rates_1m is None or len(rates_1m) == 0:
            print(f"      ❌ No 1-min data available for Case 0")
            return None

        breakout_level = self.signal_candle['high']
        
        for m1 in rates_1m:
            if m1['close'] > breakout_level:
                m1_time = datetime.fromtimestamp(m1['time'])
                m1_utc2 = m1_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                              minutes=config.UTC_OFFSET_MINUTES)
                
                entry_price = m1['close']

                trade = self.executor.execute_trade_backtest(
                    case_type=self.case_type,
                    entry_price=entry_price,
                    signal_candle=self.signal_candle,
                    balance=self.shared_state.current_balance,
                    entry_time_utc2=m1_utc2
                )
                
                if trade:
                    trade['pattern'] = self.pattern_name

                    if future_rates is not None:
                        trade = self.executor.simulate_trade_outcome(
                            trade, future_rates, m1_time
                        )
                    
                    self.on_trade_executed(trade)
                    self.shared_state.add_trade(trade)
                    return trade
                
                break
        
        print(f"      ❌ No 1-min breakout for Case 0")
        return None
    
    def process_at_reference_live(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
    
        if not config.CaseConfig.CASE0_ENABLED:
            return None
        
        if not self.check_signal(candle, local_time):
            return None
        
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        order_info = self.executor.place_limit_order_live(
            case_type=self.case_type,
            signal_candle=self.signal_candle,
            balance=self.shared_state.current_balance,
            signal_time_utc2=utc2_time
        )
        
        if order_info and order_info.get('ticket'):
            order_info['pattern'] = self.pattern_name
            self.on_limit_order_placed()
            
            self.shared_state.add_pending_order(
                ticket=order_info['ticket'],
                case_type=self.case_type,
                placed_time=datetime.now(),
                signal_candle=self.signal_candle,
                sl=order_info['stop_loss'],
                tp=order_info['take_profit'],
                lot_size=order_info['lot_size']
            )
            
            return order_info
        
        return None
