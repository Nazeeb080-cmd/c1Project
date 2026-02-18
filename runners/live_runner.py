
from datetime import datetime, timedelta
import time
from typing import Optional, List, Dict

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


class LiveRunner:
    
    
    def __init__(self, mode: str = None, risk_percent: float = None):
        if mode is None:
            mode = config.TradingMode.PAPER
        self.mode = mode
        
        self.mt5 = MT5Connector()
        self.initial_balance = config.DEFAULT_BALANCE
        self.shared_state = SharedState(self.initial_balance)
        
        self.executor = TradeExecutor(
            mode=mode,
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
    
    def run(self):
        print("="*100)
        print(f"XAUUSD LIVE TRADING BOT - {self.mode.upper()} MODE")
        print("="*100)
        print("📋 LIMIT ORDER SYSTEM:")
        print(f"   - Orders placed at signal candle HIGH")
        print(f"   - Valid for {config.BREAKOUT_WINDOW_MINUTES} minutes")
        print(f"   - Auto-cancelled if not filled")
        print("="*100)
        
        if not self.mt5.connect():
            return
        
        account = self.mt5.get_account_info()
        if account:
            self.initial_balance = account['balance']
            self.shared_state.initial_balance = self.initial_balance
            self.shared_state.current_balance = self.initial_balance
            print(f"💰 Balance: ${account['balance']:,.2f}")
        
        print("="*100)
        print("⏳ Waiting for signals... (Ctrl+C to stop)")
        print("="*100)
        
        self.running = True
        
        try:
            while self.running:
                self._check_for_new_candle()
                self._check_pending_orders()
                time.sleep(5)
                
        except KeyboardInterrupt:
            print("\n\n⛔ Bot stopped")
        finally:
            self._cancel_all_pending_orders()
            self._print_session_summary()
            self.mt5.disconnect()
    
    def _check_for_new_candle(self):
        candles = self.mt5.get_latest_candles(config.TIMEFRAME_30M, 1)
        
        if candles is None or len(candles) == 0:
            return
        
        candle = candles[0]
        candle_time = datetime.fromtimestamp(candle['time'])
        
        if self.last_candle_time == candle_time:
            return
        
        self.last_candle_time = candle_time
        self._process_candle(candle, candle_time)
    
    def _process_candle(self, candle, local_time: datetime):
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']
        
        print(f"\n📊 New candle: {utc2_time.strftime('%Y-%m-%d %H:%M')} UTC+2")
        print(f"   O:{o:.2f} H:{h:.2f} L:{l:.2f} C:{c:.2f}")
        
        if (local_time.hour == config.REFERENCE_HOUR_LOCAL and 
            local_time.minute == config.REFERENCE_MINUTE):
            
            for strategy in self.strategies:
                strategy.on_new_day()
            
            self.shared_state.reset_for_new_day()
            self.shared_state.set_reference(candle, local_time)
   
            self.case0.process_at_reference_live(candle, local_time)
            return
        
        if not self.shared_state.has_reference():
            print("   ⚪ No reference set - waiting for 9:30")
            return
    
        self.case1.process_candle_live(candle, local_time)
        self.case2.process_candle_live(candle, local_time)
        self.case3.process_candle_live(candle, local_time)
    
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
        
        print("\n" + "="*100)
        print("📊 SESSION SUMMARY")
        print("="*100)
        print(f"   Trades: {stats['total_trades']} | Win Rate: {stats['win_rate']:.1f}%")
        print(f"   P/L: ${stats['total_profit']:,.2f}")
        print("="*100)
    
    def stop(self):
        self.running = False
