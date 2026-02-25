from datetime import datetime
from typing import Optional, Dict
import config
from strategies.base_strategy import BaseStrategy
from utils.time_utils import fmt_utc2


class Case2Strategy(BaseStrategy):

    def __init__(self, shared_state, trade_executor):
        super().__init__(shared_state, trade_executor)
        self.name = "Case 2 (Y)"
        self.case_type = "Case 2"

    def reset_state(self):
        self.low_broken = False
        self.current_candle_y = None

    def get_max_trades_per_day(self) -> Optional[int]:
        return config.CaseConfig.CASE2_MAX_TRADES_PER_DAY

    def get_tp_cap(self) -> Optional[float]:
        if config.CaseConfig.CASE2_CAP_TP_AT_REF_LOW:
            return self.shared_state.ref_low
        return None

    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        if not config.CaseConfig.CASE2_ENABLED:
            return False
        return self._check_and_process(candle, local_time) is not None

    def get_signal_candle(self) -> Optional[Dict]:
        return self.current_candle_y

    def _check_and_process(self, candle: Dict, local_time: datetime):
        ref_low = self.shared_state.ref_low
        o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']
        utc2 = fmt_utc2(local_time)

        if not self.low_broken:
            if c < ref_low:
                self.low_broken = True
                print(f"   🔻 CASE 2: LOW BROKEN @ {utc2} UTC+2")
                print(f"      Close {c:.2f} < Ref LOW {ref_low:.2f}")
            return None

        if h >= ref_low:
            self.low_broken = False
            print(f"   ❌ CASE 2 INVALID @ {utc2} UTC+2")
            print(f"      High {h:.2f} >= Ref LOW {ref_low:.2f}")
            print(f"      🔄 Waiting for new breakdown...")
            return None

        is_bullish, pattern = self.patterns.get_bullish_pattern(o, h, l, c)
        if not is_bullish:
            return None

        self.current_candle_y = candle
        candle_size = (h - l) * 10
        print(f"   🟡 CANDLE Y: {utc2} UTC+2 | {pattern}")
        print(f"      O:{o:.2f} H:{h:.2f} L:{l:.2f} C:{c:.2f} | Size: {candle_size:.0f}p")
        return candle

    def on_signal_reset(self):
        self.low_broken = False
        self.current_candle_y = None
        print(f"   🔄 CASE 2 RESET - Looking for new breakdown...")
