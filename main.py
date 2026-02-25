import argparse
from datetime import datetime, timedelta
import config
from runners import BacktestRunner, LiveRunner
from utils import telegram_notifier


def prompt_broker_timezone():
    while True:
        tz = input("\n🌍 Enter your broker's MT5 server UTC offset (e.g. +2, +3, -5, +5:30): ").strip()
        if not tz:
            continue
        try:
            config.set_broker_timezone(tz)
            print(f"   ✅ Broker timezone set to UTC{config.BROKER_UTC_OFFSET}")
            print(f"   📌 Reference candle (9:30 UTC+2) = {config.REFERENCE_HOUR_LOCAL:02d}:{config.REFERENCE_MINUTE:02d} broker local time")
            return
        except (ValueError, IndexError):
            print("   ❌ Invalid format. Use formats like: +2, +3, -5, +5:30")


def setup_broker_timezone(args):
    if args.broker_tz:
        try:
            config.set_broker_timezone(args.broker_tz)
            print(f"\n🌍 Broker timezone: UTC{config.BROKER_UTC_OFFSET}")
            print(f"   📌 Reference candle (9:30 UTC+2) = {config.REFERENCE_HOUR_LOCAL:02d}:{config.REFERENCE_MINUTE:02d} broker local time")
        except (ValueError, IndexError):
            print(f"\n❌ Invalid --broker-tz value: '{args.broker_tz}'")
            prompt_broker_timezone()
    else:
        prompt_broker_timezone()


def run_backtest(args):
    setup_broker_timezone(args)

    if args.date:
        start_date = datetime.strptime(args.date, "%Y-%m-%d")
        end_date = start_date + timedelta(days=1) - timedelta(seconds=1)
    elif args.start and args.end:
        start_date = datetime.strptime(args.start, "%Y-%m-%d")
        end_date = datetime.strptime(args.end, "%Y-%m-%d") + timedelta(days=1) - timedelta(seconds=1)
    elif args.days:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=args.days)
    else:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)

    runner = BacktestRunner(initial_balance=args.balance, risk_percent=args.risk)
    runner.run(start_date, end_date)


def run_live(args):
    setup_broker_timezone(args)

    if args.telegram:
        telegram_notifier.setup()

    mode = args.mode.lower()
    if mode not in ['paper', 'demo', 'live']:
        print(f"❌ Invalid mode: {mode}")
        return

    mode_map = {
        'paper': config.TradingMode.PAPER,
        'demo': config.TradingMode.DEMO,
        'live': config.TradingMode.LIVE
    }

    if mode == 'live':
        print("\n" + "!" * 80)
        print("⚠️  WARNING: LIVE TRADING MODE - REAL MONEY!")
        print("!" * 80)
        confirm = input("\nType 'YES' to confirm: ")
        if confirm != 'YES':
            print("❌ Live trading cancelled")
            return

    runner = LiveRunner(mode=mode_map[mode], risk_percent=args.risk)
    runner.run()


def main():
    parser = argparse.ArgumentParser(description="XAUUSD Trading Bot")
    subparsers = parser.add_subparsers(dest='command', help='Command')

    bt = subparsers.add_parser('backtest', help='Run backtesting')
    bt.add_argument('--days', type=int, help='Days to backtest')
    bt.add_argument('--start', type=str, help='Start date (YYYY-MM-DD)')
    bt.add_argument('--end', type=str, help='End date (YYYY-MM-DD)')
    bt.add_argument('--date', type=str, help='Single date')
    bt.add_argument('--balance', type=float, default=10000)
    bt.add_argument('--risk', type=float, default=0.05)
    bt.add_argument('--broker-tz', type=str, default=None, help='Broker UTC offset (e.g. +2, +3, +5:30)')

    lv = subparsers.add_parser('live', help='Run live trading')
    lv.add_argument('--mode', type=str, default='paper', choices=['paper', 'demo', 'live'])
    lv.add_argument('--risk', type=float, default=0.05)
    lv.add_argument('--broker-tz', type=str, default=None, help='Broker UTC offset (e.g. +2, +3, +5:30)')
    lv.add_argument('--telegram', action='store_true', help='Enable Telegram notifications')

    args = parser.parse_args()

    if args.command == 'backtest':
        run_backtest(args)
    elif args.command == 'live':
        run_live(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
