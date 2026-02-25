from datetime import datetime
from typing import Optional, Dict
import config
from strategies.base_strategy import BaseStrategy
from utils.time_utils import fmt_utc2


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
            utc2 = fmt_utc2(local_time)
            print(f"   🔥 CANDLE X: {utc2} UTC+2")
            print(f"      Open: {o:.2f} (< HIGH {ref_high:.2f}) ✓")
            print(f"      Close: {c:.2f} (> HIGH {ref_high:.2f}) ✓")
            print(f"      Size: {candle_size:.0f}p | HIGH: {candle['high']:.2f}")
            return True

        return False

    def get_signal_candle(self) -> Optional[Dict]:
        return self.current_candle_x

    def on_signal_reset(self):
        self.current_candle_x = None
