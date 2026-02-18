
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


class Case1Strategy(BaseStrategy):
    
    def __init__(self, shared_state, trade_executor):
        super().__init__(shared_state, trade_executor)
        self.name = "Case 1 (X)"
        self.case_type = "Case 1"
    
    def reset_state(self):
        self.current_candle_x = None
    
    def get_max_trades_per_day(self) -> Optional[int]:
        return config.CaseConfig.CASE1_MAX_TRADES_PER_DAY
    
    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        if not config.CaseConfig.CASE1_ENABLED:
            return False
        
        ref_high = self.shared_state.ref_high
        o, c = candle['open'], candle['close']
        if o < ref_high and c > ref_high:
            self.current_candle_x = candle
            candle_size = (candle['high'] - candle['low']) * 10
            
            utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                               minutes=config.UTC_OFFSET_MINUTES)
            
            print(f"   🔥 CANDLE X: {utc2_time.strftime('%H:%M')} UTC+2")
            print(f"      Open: {o:.2f} (< HIGH {ref_high:.2f}) ✓")
            print(f"      Close: {c:.2f} (> HIGH {ref_high:.2f}) ✓")
            print(f"      Size: {candle_size:.0f}p | HIGH: {candle['high']:.2f}")
            return True
        
        return False
    
    def get_signal_candle(self) -> Optional[Dict]:
        return self.current_candle_x
    
    def process_candle_backtest(self, candle: Dict, local_time: datetime,
                                rates_1m_fetcher=None, future_rates=None) -> Optional[Dict]:
        if not config.CaseConfig.CASE1_ENABLED:
            return None
        
        if not self.shared_state.has_reference():
            return None

        if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
            local_time.minute == config.REFERENCE_MINUTE):
            return None

        if not self.check_signal(candle, local_time):
            return None

        one_min_start = local_time + timedelta(minutes=30)
        one_min_end = one_min_start + timedelta(minutes=config.BREAKOUT_WINDOW_MINUTES)
        
        rates_1m = None
        if rates_1m_fetcher:
            rates_1m = rates_1m_fetcher(one_min_start, one_min_end)
        
        if rates_1m is None or len(rates_1m) == 0:
            print(f"      ❌ No 1-min data available")
            self.current_candle_x = None
            return None
       
        breakout_level = self.current_candle_x['high']
        
        for m1 in rates_1m:
            if m1['close'] > breakout_level:
                m1_time = datetime.fromtimestamp(m1['time'])
                m1_utc2 = m1_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                              minutes=config.UTC_OFFSET_MINUTES)
                
                entry_price = m1['close']
                
                trade = self.executor.execute_trade_backtest(
                    case_type=self.case_type,
                    entry_price=entry_price,
                    signal_candle=self.current_candle_x,
                    balance=self.shared_state.current_balance,
                    entry_time_utc2=m1_utc2
                )
                
                if trade:
                    if future_rates is not None:
                        trade = self.executor.simulate_trade_outcome(
                            trade, future_rates, m1_time
                        )
                    
                    self.on_trade_executed(trade)
                    self.shared_state.add_trade(trade)
                    self.current_candle_x = None
                    return trade
                
                break
        
        print(f"      ❌ No 1-min breakout for Case 1")
        self.current_candle_x = None
        return None
    
    def process_candle_live(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
        if not config.CaseConfig.CASE1_ENABLED:
            return None
        
        if not self.shared_state.has_reference():
            return None
        
        if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
            local_time.minute == config.REFERENCE_MINUTE):
            return None
        
        if not self.check_signal(candle, local_time):
            return None
        
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        order_info = self.executor.place_limit_order_live(
            case_type=self.case_type,
            signal_candle=self.current_candle_x,
            balance=self.shared_state.current_balance,
            signal_time_utc2=utc2_time
        )
        
        if order_info and order_info.get('ticket'):
            self.on_limit_order_placed()
            
            self.shared_state.add_pending_order(
                ticket=order_info['ticket'],
                case_type=self.case_type,
                placed_time=datetime.now(),
                signal_candle=self.current_candle_x,
                sl=order_info['stop_loss'],
                tp=order_info['take_profit'],
                lot_size=order_info['lot_size']
            )
            
            self.current_candle_x = None
            return order_info
        
        self.current_candle_x = None
        return None
