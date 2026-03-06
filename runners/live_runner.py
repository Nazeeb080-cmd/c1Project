from datetime import datetime, timedelta
import time
from typing import Optional, List, Dict
import config
from core.mt5_connector import MT5Connector
from core.shared_state import SharedState
from core.trade_executor import TradeExecutor
from strategies import Case0Strategy, Case1Strategy, Case2Strategy, Case3Strategy
from utils import telegram_notifier
from utils.time_utils import candle_time, to_utc2, is_reference_candle, fmt_utc2


class LiveRunner:

    def __init__(self, mode: str = None, risk_percent: float = None):
        self.mode = mode or config.TradingMode.PAPER
        self.mt5 = MT5Connector()
        self.shared_state = SharedState()
        self.executor = TradeExecutor(
            mode=self.mode,
            mt5_connector=self.mt5,
            risk_percent=risk_percent
        )
        self.case0 = Case0Strategy(self.shared_state, self.executor)
        self.case1 = Case1Strategy(self.shared_state, self.executor)
        self.case2 = Case2Strategy(self.shared_state, self.executor)
        self.case3 = Case3Strategy(self.shared_state, self.executor)
        self.strategies = [self.case0, self.case1, self.case2, self.case3]
        self.last_candle_time = None
        self.running = False
        self.tracked_positions = []

    def run(self):
        print("=" * 100)
        mode_label = self.mode.upper() if isinstance(self.mode, str) else self.mode
        print(f"XAUUSD LIVE TRADING BOT - {mode_label} MODE")
        print("=" * 100)
        print("📋 LIMIT ORDER SYSTEM:")
        print("   - Orders placed at signal candle HIGH")
        print(f"   - Valid for {config.BREAKOUT_WINDOW_MINUTES} minutes")
        print("   - Auto-cancelled if not filled")
        print("=" * 100)

        if not self.mt5.connect():
            return

        account = self.mt5.get_account_info()
        if account:
            self.shared_state.current_balance = account['balance']
            print(f"💰 Balance: ${account['balance']:,.2f}")

        self._load_last_reference()

        print("\n" + "=" * 100)
        print("⏳ Waiting for signals... (Ctrl+C to stop)")
        print("=" * 100)

        self.running = True
        try:
            while self.running:
                self._check_for_new_candle()
                self._check_pending_orders()
                self._check_tp_notification()
                time.sleep(5)
        except KeyboardInterrupt:
            print("\n\n⛔ Bot stopped")
        finally:
            self._cancel_all_pending_orders()
            self._print_session_summary()
            self.mt5.disconnect()

    def _check_for_new_candle(self):
        candles = self.mt5.get_latest_candles(config.TIMEFRAME_30M, 2)
        if candles is None or len(candles) < 2:
            return

        last_closed = candles[-1]
        ct = candle_time(last_closed)

        if self.last_candle_time and ct <= self.last_candle_time:
            return

        self.last_candle_time = ct
        local_time = ct

        o = last_closed['open']
        h = last_closed['high']
        l = last_closed['low']
        c = last_closed['close']

        utc2 = fmt_utc2(local_time)
        print(f"\n📊 New candle: {to_utc2(local_time).strftime('%Y-%m-%d')} {utc2} UTC+2")
        print(f"   O:{o:.2f} H:{h:.2f} L:{l:.2f} C:{c:.2f}")

        if is_reference_candle(local_time):
            for strategy in self.strategies:
                strategy.on_new_day()
            self.shared_state.reset_for_new_day()
            self.shared_state.set_reference(last_closed, local_time)
            self.case0.process_at_reference_live(last_closed, local_time)
            return

        if not self.shared_state.has_reference():
            return

        self.case1.process_candle_live(last_closed, local_time)
        self.case2.process_candle_live(last_closed, local_time)
        self.case3.process_candle_live(last_closed, local_time)

    def _check_pending_orders(self):
        if not self.shared_state.pending_orders:
            return

        now = datetime.now()
        orders_to_remove = []

        for order in self.shared_state.pending_orders:
            ticket = order['ticket']
            placed_time = order['placed_time']
            age_minutes = (now - placed_time).total_seconds() / 60

            if self.mode in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
                is_pending = self.mt5.is_order_pending(ticket)

                if not is_pending:
                    if self.mt5.is_order_filled(ticket):
                        print(f"   ✅ {order['case_type']} limit order FILLED - Ticket: {ticket}")
                        telegram_notifier.notify_order_filled(order['case_type'], ticket)
                        entry_price = order['signal_candle']['high']
                        tp_distance = order['tp'] - entry_price
                        notify_level = entry_price + (tp_distance * config.NOTIFY_AT_TP_PERCENT)
                        self.tracked_positions.append({
                            'case_type': order['case_type'],
                            'entry_price': entry_price,
                            'tp': order['tp'],
                            'notify_level': notify_level,
                            'notified': False
                        })
                    orders_to_remove.append(ticket)
                    continue

                if age_minutes >= config.BREAKOUT_WINDOW_MINUTES:
                    print(f"   ⏰ {order['case_type']} limit order EXPIRED - Cancelling...")
                    if self.mt5.cancel_order(ticket):
                        print(f"      ❌ Order {ticket} cancelled (not filled in {config.BREAKOUT_WINDOW_MINUTES} mins)")
                    orders_to_remove.append(ticket)

            elif self.mode == config.TradingMode.PAPER:
                if age_minutes >= config.BREAKOUT_WINDOW_MINUTES:
                    print(f"   ⏰ {order['case_type']} limit order EXPIRED (paper)")
                    orders_to_remove.append(ticket)

        for ticket in orders_to_remove:
            self.shared_state.remove_pending_order(ticket)

    def _cancel_all_pending_orders(self):
        if not self.shared_state.pending_orders:
            return

        print("\n🛑 Cancelling all pending orders...")
        for order in self.shared_state.pending_orders:
            ticket = order['ticket']
            if self.mode in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
                if self.mt5.is_order_pending(ticket):
                    if self.mt5.cancel_order(ticket):
                        print(f"   ❌ Cancelled {order['case_type']} order {ticket}")
            else:
                print(f"   ❌ Cancelled {order['case_type']} order {ticket} (paper)")
        self.shared_state.pending_orders = []

    def _print_session_summary(self):
        stats = self.shared_state.get_statistics()
        print("\n" + "=" * 100)
        print("📊 SESSION SUMMARY")
        print("=" * 100)
        print(f"   Trades: {stats['total_trades']} | Win Rate: {stats['win_rate']:.1f}%")
        print(f"   P/L: ${stats['total_profit']:,.2f}")
        print("=" * 100)

    def _load_last_reference(self):
        print("\n🔍 Scanning for today's 9:30 reference candle...")
        candles = self.mt5.get_latest_candles(config.TIMEFRAME_30M, 48)

        if candles is None or len(candles) == 0:
            print("   ⚪ No recent candles available")
            return

        print(f"   📊 Loaded {len(candles)} recent candles")
        print(f"   🎯 Looking for candle at {config.REFERENCE_HOUR_LOCAL:02d}:{config.REFERENCE_MINUTE:02d} local time")

        utc_offset = timedelta(hours=config.UTC_OFFSET_HOURS, minutes=config.UTC_OFFSET_MINUTES)
        now_utc2 = datetime.now() - utc_offset
        today_utc2 = now_utc2.date()

        for candle in candles[::-1]:
            ct = candle_time(candle)
            candle_utc2 = ct - utc_offset

            if (is_reference_candle(ct) and candle_utc2.date() == today_utc2):
                print(f"   ✅ Found today's 9:30 reference candle!")
                for strategy in self.strategies:
                    strategy.on_new_day()
                self.shared_state.reset_for_new_day()
                self.shared_state.set_reference(candle, ct)
                return

        print(f"   ⚪ Today's 9:30 candle not found yet - will wait for it")

    def _check_tp_notification(self):
        if not self.tracked_positions:
            return
        if self.mode not in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
            return

        bid, ask = self.mt5.get_current_price()
        if bid is None:
            return

        for pos in self.tracked_positions:
            if pos['notified']:
                continue
            if bid >= pos['notify_level']:
                pos['notified'] = True
                print(f"   📢 {pos['case_type']} 80% TP reached @ bid {bid:.2f}")
                telegram_notifier.notify_tp_approaching(
                    pos['case_type'], pos['notify_level'], f"bid {bid:.2f}")


    def stop(self):
        self.running = False
