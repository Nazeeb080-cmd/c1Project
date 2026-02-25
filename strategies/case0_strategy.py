from datetime import datetime
from typing import Optional, Dict
import config
from strategies.base_strategy import BaseStrategy
from utils.time_utils import fmt_utc2, is_reference_candle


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
        if not is_reference_candle(local_time):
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

    def process_at_reference_backtest(self, candle, local_time, rates_1m_fetcher=None, future_rates=None):
        if not config.CaseConfig.CASE0_ENABLED:
            return None
        if not self.check_signal(candle, local_time):
            return None

        trade = self._execute_breakout_backtest(
            self.signal_candle, local_time, rates_1m_fetcher, future_rates)

        if trade:
            trade['pattern'] = self.pattern_name
        return trade

    def process_at_reference_live(self, candle, local_time):
        if not config.CaseConfig.CASE0_ENABLED:
            return None
        if not self.check_signal(candle, local_time):
            return None

        order_info = self._place_order_live(self.signal_candle, local_time)

        if order_info:
            order_info['pattern'] = self.pattern_name
        return order_info
