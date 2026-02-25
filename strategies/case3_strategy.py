from datetime import datetime
from typing import Optional, Dict
import config
from strategies.base_strategy import BaseStrategy
from utils.time_utils import fmt_utc2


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
        if not config.CaseConfig.CASE3_ENABLED:
            return False
        return self._check_and_process(candle, local_time) is not None

    def get_signal_candle(self) -> Optional[Dict]:
        return self.current_candle_z

    def _check_and_process(self, candle: Dict, local_time: datetime):
        ref_high = self.shared_state.ref_high
        o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']
        utc2 = fmt_utc2(local_time)

        if not self.above_high:
            if h > ref_high:
                self.above_high = True
                print(f"   📈 CASE 3: ABOVE HIGH @ {utc2} UTC+2")
                print(f"      High {h:.2f} > Ref HIGH {ref_high:.2f}")
            return None

        if not self.bearish_seen:
            if not self.patterns.is_body_above_level(o, c, ref_high):
                self._invalidate(utc2, o, c, ref_high)
                return None
            if self.patterns.is_bearish(o, c):
                self.bearish_seen = True
                print(f"   🔴 CASE 3 BEARISH: {utc2} UTC+2")
                print(f"      O:{o:.2f} C:{c:.2f} (Body above {ref_high:.2f} ✓)")
                if l < ref_high:
                    print(f"      (Wick below HIGH: {l:.2f} - OK)")
            return None

        if not self.patterns.is_body_above_level(o, c, ref_high):
            self._invalidate(utc2, o, c, ref_high)
            return None

        is_bullish, pattern = self.patterns.get_bullish_pattern(o, h, l, c)
        if not is_bullish:
            return None

        self.current_candle_z = candle
        candle_size = (h - l) * 10
        print(f"   🟣 CANDLE Z: {utc2} UTC+2 | {pattern}")
        print(f"      O:{o:.2f} H:{h:.2f} L:{l:.2f} C:{c:.2f} | Size: {candle_size:.0f}p")
        return candle

    def _invalidate(self, utc2, o, c, ref_high):
        body_bottom = min(o, c)
        print(f"   ❌ CASE 3 INVALID @ {utc2} UTC+2")
        print(f"      Body bottom {body_bottom:.2f} <= Ref HIGH {ref_high:.2f}")
        print(f"      🔄 Waiting for price to go above HIGH again...")
        self.above_high = False
        self.bearish_seen = False
        self.current_candle_z = None

    def on_signal_reset(self):
        self.above_high = False
        self.bearish_seen = False
        self.current_candle_z = None
        print(f"   🔄 CASE 3 RESET - Looking for new setup...")
