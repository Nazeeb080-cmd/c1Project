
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


class Case3Strategy(BaseStrategy):
    
    def __init__(self, shared_state, trade_executor):
        super().__init__(shared_state, trade_executor)
        self.name = "Case 3 (Z)"
        self.case_type = "Case 3"
    
    def reset_state(self):
        self.above_high = False
        self.bearish_seen = False
        self.current_candle_z = None
    
    def get_max_trades_per_day(self) -> Optional[int]:
        return config.CaseConfig.CASE3_MAX_TRADES_PER_DAY
    
    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        return False
    
    def get_signal_candle(self) -> Optional[Dict]:
        return self.current_candle_z
    
    def _check_and_process(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
        ref_high = self.shared_state.ref_high
        o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']
        
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        if not self.above_high:
            if h > ref_high:
                self.above_high = True
                print(f"   📈 CASE 3: ABOVE HIGH @ {utc2_time.strftime('%H:%M')} UTC+2")
                print(f"      High {h:.2f} > Ref HIGH {ref_high:.2f}")
            return None
        
        if not self.bearish_seen:
            if not self.patterns.is_body_above_level(o, c, ref_high):
                self._invalidate(utc2_time, o, c, ref_high)
                return None
            
            if self.patterns.is_bearish(o, c):
                self.bearish_seen = True
                print(f"   🔴 CASE 3 BEARISH: {utc2_time.strftime('%H:%M')} UTC+2")
                print(f"      O:{o:.2f} C:{c:.2f} (Body above {ref_high:.2f} ✓)")
                if l < ref_high:
                    print(f"      (Wick below HIGH: {l:.2f} - OK)")
            return None
        
        if not self.patterns.is_body_above_level(o, c, ref_high):
            self._invalidate(utc2_time, o, c, ref_high)
            return None
        
        is_bullish, pattern = self.patterns.get_bullish_pattern(o, h, l, c)
        
        if not is_bullish:
            return None
        
        self.current_candle_z = candle
        candle_size = (h - l) * 10
        
        print(f"   🟣 CANDLE Z: {utc2_time.strftime('%H:%M')} UTC+2 | {pattern}")
        print(f"      O:{o:.2f} H:{h:.2f} L:{l:.2f} C:{c:.2f} | Size: {candle_size:.0f}p")
        
        return candle
    
    def _invalidate(self, utc2_time, o, c, ref_high):
        body_bottom = min(o, c)
        print(f"   ❌ CASE 3 INVALID @ {utc2_time.strftime('%H:%M')} UTC+2")
        print(f"      Body bottom {body_bottom:.2f} <= Ref HIGH {ref_high:.2f}")
        print(f"      🔄 Waiting for price to go above HIGH again...")
        self.above_high = False
        self.bearish_seen = False
        self.current_candle_z = None
    
    def process_candle_backtest(self, candle: Dict, local_time: datetime,
                                rates_1m_fetcher=None, future_rates=None) -> Optional[Dict]:
        if not config.CaseConfig.CASE3_ENABLED:
            return None
        
        if not self.shared_state.has_reference():
            return None
        
        if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
            local_time.minute == config.REFERENCE_MINUTE):
            return None
        
        signal = self._check_and_process(candle, local_time)
        if signal is None:
            return None
    
        one_min_start = local_time + timedelta(minutes=30)
        one_min_end = one_min_start + timedelta(minutes=config.BREAKOUT_WINDOW_MINUTES)
        
        rates_1m = None
        if rates_1m_fetcher:
            rates_1m = rates_1m_fetcher(one_min_start, one_min_end)
        
        if rates_1m is None or len(rates_1m) == 0:
            print(f"      ❌ No 1-min data available")
            self._reset_after_attempt()
            return None
        
        breakout_level = self.current_candle_z['high']
        
        for m1 in rates_1m:
            if m1['close'] > breakout_level:
                m1_time = datetime.fromtimestamp(m1['time'])
                m1_utc2 = m1_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                              minutes=config.UTC_OFFSET_MINUTES)
                
                entry_price = m1['close']
                
                trade = self.executor.execute_trade_backtest(
                    case_type=self.case_type,
                    entry_price=entry_price,
                    signal_candle=self.current_candle_z,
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
                    self._reset_after_attempt()
                    return trade
                
                break
        
        print(f"      ❌ No 1-min breakout for Case 3")
        self._reset_after_attempt()
        return None
    
    def process_candle_live(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
        if not config.CaseConfig.CASE3_ENABLED:
            return None
        
        if not self.shared_state.has_reference():
            return None
        
        if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
            local_time.minute == config.REFERENCE_MINUTE):
            return None
        
        signal = self._check_and_process(candle, local_time)
        if signal is None:
            return None
        
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        order_info = self.executor.place_limit_order_live(
            case_type=self.case_type,
            signal_candle=self.current_candle_z,
            balance=self.shared_state.current_balance,
            signal_time_utc2=utc2_time
        )
        
        if order_info and order_info.get('ticket'):
            self.on_limit_order_placed()
            
            self.shared_state.add_pending_order(
                ticket=order_info['ticket'],
                case_type=self.case_type,
                placed_time=datetime.now(),
                signal_candle=self.current_candle_z,
                sl=order_info['stop_loss'],
                tp=order_info['take_profit'],
                lot_size=order_info['lot_size']
            )
            
            self._reset_after_attempt()
            return order_info
        
        self._reset_after_attempt()
        return None
    
    def _reset_after_attempt(self):
        self.above_high = False
        self.bearish_seen = False
        self.current_candle_z = None
        print(f"   🔄 CASE 3 RESET - Looking for new setup...")
