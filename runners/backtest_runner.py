

from datetime import datetime, timedelta
from typing import Optional

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config
from core.mt5_connector import MT5Connector
from core.shared_state import SharedState
from core.trade_executor import TradeExecutor
from strategies import Case0Strategy, Case1Strategy, Case2Strategy, Case3Strategy
from utils.excel_export import ExcelExporter


class BacktestRunner:

    
    def __init__(self, initial_balance: float = None, risk_percent: float = None):
        self.mt5 = MT5Connector()
        self.shared_state = SharedState(initial_balance)
        
        self.executor = TradeExecutor(
            mode=config.TradingMode.BACKTEST,
            mt5_connector=self.mt5,
            risk_percent=risk_percent
        )
        
        self.case0 = Case0Strategy(self.shared_state, self.executor)
        self.case1 = Case1Strategy(self.shared_state, self.executor)
        self.case2 = Case2Strategy(self.shared_state, self.executor)
        self.case3 = Case3Strategy(self.shared_state, self.executor)
        
        self.strategies = [self.case0, self.case1, self.case2, self.case3]
    
    def run(self, start_date: datetime, end_date: datetime):
        print("="*100)
        print("XAUUSD BACKTEST - ALL 4 CASES")
        print("Entry: 1-min breakout confirmation")
        print("="*100)
        print(f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        print(f"Initial Balance: ${self.shared_state.initial_balance:,.2f}")
        print(f"Risk per Trade: {self.executor.risk_percent*100:.0f}%")
        print("="*100)
        
        if not self.mt5.connect():
            return
        
        rates = self.mt5.get_rates_range(config.TIMEFRAME_30M, start_date, end_date)
        
        if rates is None or len(rates) == 0:
            print("❌ No data available")
            self.mt5.disconnect()
            return
        
        print(f"📊 Loaded {len(rates)} candles")
        
        for i, rate in enumerate(rates):
            local_time = datetime.fromtimestamp(rate['time'])
            
            def fetch_1m(start, end):
                return self.mt5.get_rates_range(config.TIMEFRAME_1M, start, end)
            
            future_rates = rates[i:]
            
            if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
                local_time.minute == config.REFERENCE_MINUTE):
                
                for strategy in self.strategies:
                    strategy.on_new_day()
                
                self.shared_state.set_reference(rate, local_time)
            
                self.case0.process_at_reference_backtest(rate, local_time, fetch_1m, future_rates)
                continue
            
            if not self.shared_state.has_reference():
                continue
            
            self.case1.process_candle_backtest(rate, local_time, fetch_1m, future_rates)
            self.case2.process_candle_backtest(rate, local_time, fetch_1m, future_rates)
            self.case3.process_candle_backtest(rate, local_time, fetch_1m, future_rates)
        
        self.mt5.disconnect()
        self._print_summary(start_date, end_date)
        
        if config.EXPORT_TO_EXCEL:
            ExcelExporter().export(self.shared_state, self.strategies, start_date, end_date)
    
    def _print_summary(self, start_date, end_date):
        stats = self.shared_state.get_statistics()
        
        print("\n" + "="*100)
        print("📊 BACKTEST SUMMARY")
        print("="*100)
        print(f"\n📈 PERFORMANCE")
        print(f"   Initial: ${stats['initial_balance']:,.2f} → Final: ${stats['final_balance']:,.2f}")
        print(f"   Profit: ${stats['total_profit']:,.2f} ({stats['return_pct']:.2f}%)")
        print(f"\n📊 STATISTICS")
        print(f"   Days: {stats['total_days']} | Trades: {stats['total_trades']} | Win Rate: {stats['win_rate']:.1f}%")
        
        print(f"\n🎯 PER-CASE BREAKDOWN")
        for strategy in self.strategies:
            trades = self.shared_state.get_trades_by_case(strategy.case_type)
            closed = [t for t in trades if t.get('exit_reason')]
            wins = [t for t in closed if t.get('profit', 0) > 0]
            wr = (len(wins) / len(closed) * 100) if closed else 0
            print(f"   {strategy.name}: {len(trades)} trades, {wr:.1f}% win rate")
        print("="*100)
