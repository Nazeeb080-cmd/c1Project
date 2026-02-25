from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import config
from core.shared_state import SharedState
from core.trade_executor import TradeExecutor
from core.candle_patterns import CandlePatterns
from utils.time_utils import to_utc2, is_reference_candle, candle_time, fmt_utc2


class BaseStrategy(ABC):

    def __init__(self, shared_state: SharedState, trade_executor: TradeExecutor):
        self.shared_state = shared_state
        self.executor = trade_executor
        self.patterns = CandlePatterns()
        self.name = "Base Strategy"
        self.case_type = "Base"
        self.reset_state()
        self.trades_today = 0
        self.total_signals = 0

    @abstractmethod
    def reset_state(self):
        pass

    @abstractmethod
    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        pass

    @abstractmethod
    def get_signal_candle(self) -> Optional[Dict]:
        pass

    def can_trade(self) -> bool:
        max_trades = self.get_max_trades_per_day()
        if max_trades is None:
            return True
        return self.trades_today < max_trades

    @abstractmethod
    def get_max_trades_per_day(self) -> Optional[int]:
        pass

    def get_tp_cap(self) -> Optional[float]:
        return None

    def on_new_day(self):
        self.reset_state()
        self.trades_today = 0

    def on_trade_executed(self, trade: Dict):
        self.trades_today += 1
        self.total_signals += 1

    def on_limit_order_placed(self):
        self.trades_today += 1
        self.total_signals += 1

    def on_signal_reset(self):
        pass

    def _execute_breakout_backtest(self, signal_candle, local_time,
                                    rates_1m_fetcher, future_rates, tp_cap=None):
        one_min_start = local_time + timedelta(minutes=30)
        one_min_end = one_min_start + timedelta(minutes=config.BREAKOUT_WINDOW_MINUTES)

        rates_1m = rates_1m_fetcher(one_min_start, one_min_end) if rates_1m_fetcher else None

        if rates_1m is None or len(rates_1m) == 0:
            print(f"      ❌ No 1-min breakout for {self.case_type}")
            self.on_signal_reset()
            return None

        breakout_level = signal_candle['high']

        for m1 in rates_1m:
            if m1['close'] > breakout_level:
                m1_time = candle_time(m1)
                m1_utc2 = to_utc2(m1_time)

                trade = self.executor.execute_trade_backtest(
                    case_type=self.case_type,
                    entry_price=m1['close'],
                    signal_candle=signal_candle,
                    balance=self.shared_state.current_balance,
                    entry_time_utc2=m1_utc2,
                    tp_cap=tp_cap
                )

                if trade:
                    if future_rates is not None:
                        trade = self.executor.simulate_trade_outcome(
                            trade, future_rates, m1_time)

                    self.on_trade_executed(trade)
                    self.shared_state.add_trade(trade)
                    self.on_signal_reset()
                    return trade

                break

        print(f"      ❌ No 1-min breakout for {self.case_type}")
        self.on_signal_reset()
        return None

    def _place_order_live(self, signal_candle, local_time, tp_cap=None):
        utc2_time = to_utc2(local_time)

        order_info = self.executor.place_limit_order_live(
            case_type=self.case_type,
            signal_candle=signal_candle,
            balance=self.shared_state.current_balance,
            signal_time_utc2=utc2_time,
            tp_cap=tp_cap
        )

        if order_info and order_info.get('ticket'):
            self.on_limit_order_placed()
            self.shared_state.add_pending_order(
                ticket=order_info['ticket'],
                case_type=self.case_type,
                placed_time=datetime.now(),
                signal_candle=signal_candle,
                sl=order_info['stop_loss'],
                tp=order_info['take_profit'],
                lot_size=order_info['lot_size']
            )
            self.on_signal_reset()
            return order_info

        self.on_signal_reset()
        return None

    def process_candle_backtest(self, candle: Dict, local_time: datetime,
                                rates_1m_fetcher=None, future_rates=None) -> Optional[Dict]:
        if not self.shared_state.has_reference():
            return None
        if not self.can_trade():
            return None
        if is_reference_candle(local_time):
            return None
        if not self.check_signal(candle, local_time):
            return None

        signal_candle = self.get_signal_candle()
        if signal_candle is None:
            return None

        return self._execute_breakout_backtest(
            signal_candle, local_time, rates_1m_fetcher, future_rates, self.get_tp_cap())

    def process_candle_live(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
        if not self.shared_state.has_reference():
            return None
        if not self.can_trade():
            return None
        if is_reference_candle(local_time):
            return None
        if not self.check_signal(candle, local_time):
            return None

        signal_candle = self.get_signal_candle()
        if signal_candle is None:
            return None

        return self._place_order_live(signal_candle, local_time, self.get_tp_cap())

    def log(self, message: str):
        print(f"   [{self.name}] {message}")
