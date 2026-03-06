from datetime import datetime, timedelta
from typing import Dict, Optional, List
import config
from core.mt5_connector import MT5Connector
from utils import telegram_notifier
from utils.time_utils import to_utc2, candle_time, fmt_utc2


class TradeExecutor:

    def __init__(self, mode: str = None, mt5_connector: MT5Connector = None,
                 risk_percent: float = None):
        self.mode = mode or config.TradingMode.BACKTEST
        self.mt5 = mt5_connector
        self.risk_percent = risk_percent or config.DEFAULT_RISK_PERCENT
        self.pip_value = config.PIP_VALUE

    def calculate_sl_tp(self, entry_price, signal_candle, tp_cap=None):
        signal_low = signal_candle['low']
        full_sl_distance = entry_price - signal_low
        sl_distance = full_sl_distance * 0.70
        stop_loss = entry_price - sl_distance
        sl_pips = sl_distance * 10

        tp_distance = sl_distance * 1.25
        take_profit = entry_price + tp_distance
        tp_pips = tp_distance * 10

        if tp_cap is not None and take_profit > tp_cap:
            take_profit = tp_cap
            tp_distance = take_profit - entry_price
            tp_pips = tp_distance * 10

        return {
            'stop_loss': stop_loss, 'take_profit': take_profit,
            'sl_pips': sl_pips, 'tp_pips': tp_pips,
            'sl_distance': sl_distance, 'tp_distance': tp_distance
        }

    def calculate_lot_size(self, balance, sl_pips):
        risk_amount = balance * self.risk_percent
        lot_size = risk_amount / (sl_pips * self.pip_value)
        lot_size = round(lot_size, 2)
        return max(0.01, lot_size)

    def execute_trade_backtest(self, case_type, entry_price, signal_candle,
                                balance, entry_time_utc2, tp_cap=None):
        sl_tp = self.calculate_sl_tp(entry_price, signal_candle, tp_cap)
        lot_size = self.calculate_lot_size(balance, sl_tp['sl_pips'])

        tp_label = f"{sl_tp['tp_pips']:.0f}p"
        if tp_cap:
            tp_label += " [Capped at REF LOW]"
        else:
            tp_label += f" [1:1.25 RRR]"

        print(f"\n   🚀 {case_type} TRADE (Backtest)")
        print(f"      Entry: {entry_price:.2f} @ {entry_time_utc2.strftime('%H:%M')} UTC+2")
        print(f"      SL: {sl_tp['stop_loss']:.2f} ({sl_tp['sl_pips']:.0f}p) [70%]")
        print(f"      TP: {sl_tp['take_profit']:.2f} ({tp_label})")
        print(f"      Lot: {lot_size}")

        return {
            'case_type': case_type, 'entry_price': entry_price,
            'stop_loss': sl_tp['stop_loss'], 'take_profit': sl_tp['take_profit'],
            'sl_pips': sl_tp['sl_pips'], 'tp_pips': sl_tp['tp_pips'],
            'lot_size': lot_size,
            'entry_date': entry_time_utc2.strftime('%Y-%m-%d'),
            'entry_time': entry_time_utc2.strftime('%H:%M'),
            'exit_reason': None, 'profit': None
        }

    def place_limit_order_live(self, case_type, signal_candle, balance,
                                signal_time_utc2, tp_cap=None):
        entry_price = signal_candle['high']
        sl_tp = self.calculate_sl_tp(entry_price, signal_candle, tp_cap)

        if self.mt5 and self.mode in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
            account = self.mt5.get_account_info()
            if account:
                balance = account['balance']

        lot_size = self.calculate_lot_size(balance, sl_tp['sl_pips'])

        print(f"\n   🚀 {case_type} LIMIT ORDER")
        print(f"      Entry: {entry_price:.2f} (signal HIGH)")
        print(f"      SL: {sl_tp['stop_loss']:.2f} ({sl_tp['sl_pips']:.0f}p)")
        print(f"      TP: {sl_tp['take_profit']:.2f} ({sl_tp['tp_pips']:.0f}p)")
        print(f"      Lot: {lot_size}")

        order_info = {
            'case_type': case_type, 'entry_price': entry_price,
            'stop_loss': sl_tp['stop_loss'], 'take_profit': sl_tp['take_profit'],
            'sl_pips': sl_tp['sl_pips'], 'tp_pips': sl_tp['tp_pips'],
            'lot_size': lot_size, 'ticket': None
        }

        if self.mode in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
            if self.mt5:
                result = self.mt5.place_limit_order(
                    "BUY", lot_size, entry_price, sl_tp['stop_loss'], sl_tp['take_profit'], case_type
                )
                if result and result.get('ticket'):
                    order_info['ticket'] = result['ticket']
                    print(f"      ✅ LIMIT ORDER PLACED - Ticket: {result['ticket']}")
                    print(f"         Type: {result['order_type']}")
                    telegram_notifier.notify_trade_placed(
                        case_type=case_type, entry=entry_price,
                        sl=sl_tp['stop_loss'], tp=sl_tp['take_profit'],
                        lot=lot_size, sl_pips=sl_tp['sl_pips'],
                        tp_pips=sl_tp['tp_pips'], mode=self.mode.upper()
                    )
                    return order_info
                else:
                    print(f"      ❌ LIMIT ORDER FAILED")
                    return None
        elif self.mode == config.TradingMode.PAPER:
            order_info['ticket'] = int(datetime.now().timestamp())
            print(f"      📝 PAPER ORDER - Ticket: {order_info['ticket']}")
            return order_info

        return None

    def simulate_trade_outcome(self, trade: Dict, future_rates: List,
                               entry_time: datetime) -> Dict:
        stop_loss = trade['stop_loss']
        take_profit = trade['take_profit']
        entry_price = trade['entry_price']
        sl_pips = trade['sl_pips']
        tp_pips = trade['tp_pips']
        lot_size = trade['lot_size']
        tp_distance = take_profit - entry_price
        notify_level = entry_price + (tp_distance * config.NOTIFY_AT_TP_PERCENT)
        breakeven_trigger = entry_price + (tp_distance * 0.90)
        notified_80 = False
        sl_trailed = False

        entry_candle = None
        for rate in future_rates:
            if candle_time(rate) <= entry_time:
                entry_candle = rate
            else:
                break

        if entry_candle is not None and entry_candle['high'] >= breakeven_trigger:
            stop_loss = entry_price
            sl_trailed = True
            ec_utc2 = fmt_utc2(candle_time(entry_candle))
            print(f"      🔄 SL → Breakeven ({entry_price:.2f}) @ {ec_utc2} UTC+2 [90% TP in entry candle]")

        for rate in future_rates:
            rate_time = candle_time(rate)
            if rate_time <= entry_time:
                continue
            rate_utc2 = to_utc2(rate_time)

            if not notified_80 and rate['high'] >= notify_level:
                notified_80 = True
                print(f"      📢 80% TP reached @ {rate_utc2.strftime('%H:%M')} UTC+2")
                telegram_notifier.notify_tp_approaching(
                    trade['case_type'], notify_level, rate_utc2.strftime('%H:%M') + ' UTC+2')

            if rate['low'] <= stop_loss:
                if sl_trailed:
                    trade['exit_price'] = stop_loss
                    trade['exit_reason'] = 'BE'
                    trade['profit_pips'] = 0
                    trade['profit'] = 0
                    trade['exit_date'] = rate_utc2.strftime('%Y-%m-%d')
                    trade['exit_time'] = rate_utc2.strftime('%H:%M')
                    print(f"      🔵 BE HIT @ {rate_utc2.strftime('%H:%M')} | P/L: $0.00")
                    return trade
                return self._close_sl(trade, stop_loss, rate_utc2, sl_pips, lot_size)
            if rate['high'] >= take_profit:
                return self._close_tp(trade, take_profit, rate_utc2, tp_pips, lot_size)

        return trade

    def _close_sl(self, trade, sl_price, exit_utc2, sl_pips, lot_size):
        trade['exit_price'] = sl_price
        trade['exit_reason'] = 'SL'
        trade['profit_pips'] = -sl_pips
        trade['profit'] = -sl_pips * self.pip_value * lot_size
        trade['exit_date'] = exit_utc2.strftime('%Y-%m-%d')
        trade['exit_time'] = exit_utc2.strftime('%H:%M')
        print(f"      ❌ SL HIT @ {exit_utc2.strftime('%H:%M')} | P/L: ${trade['profit']:.2f}")
        telegram_notifier.notify_sl_hit(
            trade['case_type'], sl_price, trade['profit'],
            exit_utc2.strftime('%H:%M') + ' UTC+2')
        return trade

    def _close_tp(self, trade, tp_price, exit_utc2, tp_pips, lot_size):
        trade['exit_price'] = tp_price
        trade['exit_reason'] = 'TP'
        trade['profit_pips'] = tp_pips
        trade['profit'] = tp_pips * self.pip_value * lot_size
        trade['exit_date'] = exit_utc2.strftime('%Y-%m-%d')
        trade['exit_time'] = exit_utc2.strftime('%H:%M')
        print(f"      ✅ TP HIT @ {exit_utc2.strftime('%H:%M')} | P/L: ${trade['profit']:.2f}")
        telegram_notifier.notify_tp_hit(
            trade['case_type'], tp_price, trade['profit'],
            exit_utc2.strftime('%H:%M') + ' UTC+2')
        return trade


