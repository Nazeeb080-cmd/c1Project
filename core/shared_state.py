
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config


class SharedState:
    def __init__(self, initial_balance: float = None):
        self.reference_candle: Optional[Dict] = None
        self.ref_high: Optional[float] = None
        self.ref_low: Optional[float] = None
        self.ref_date: Optional[str] = None
        
        self.initial_balance = initial_balance or config.DEFAULT_BALANCE
        self.current_balance = self.initial_balance
        
        self.all_trades = []
        
        self.pending_orders = []

        self.total_days = 0
    
    def set_reference(self, candle: Dict, local_time: datetime):
        """Set the 9:30 reference candle"""
        self.reference_candle = candle
        self.ref_high = candle['high']
        self.ref_low = candle['low']
        
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS, 
                                           minutes=config.UTC_OFFSET_MINUTES)
        self.ref_date = utc2_time.strftime('%Y-%m-%d')
        self.total_days += 1
        
        ref_size = (self.ref_high - self.ref_low) * 10
        print(f"\n{'='*80}")
        print(f"📌 REFERENCE SET: {self.ref_date} 09:30 UTC+2")
        print(f"   HIGH: {self.ref_high:.2f} | LOW: {self.ref_low:.2f} | Size: {ref_size:.0f}p")
        print(f"{'='*80}")
    
    def reset_for_new_day(self):
        self.pending_orders = []
    
    def add_trade(self, trade: Dict):
        self.all_trades.append(trade)
        if trade.get('profit'):
            self.current_balance += trade['profit']
    
    def add_pending_order(self, ticket: int, case_type: str, placed_time: datetime, 
                          signal_candle: Dict, sl: float, tp: float, lot_size: float):
        self.pending_orders.append({
            'ticket': ticket,
            'case_type': case_type,
            'placed_time': placed_time,
            'signal_candle': signal_candle,
            'sl': sl,
            'tp': tp,
            'lot_size': lot_size
        })
    
    def remove_pending_order(self, ticket: int):
        self.pending_orders = [o for o in self.pending_orders if o['ticket'] != ticket]
    
    def get_pending_order(self, ticket: int) -> Optional[Dict]:
        for order in self.pending_orders:
            if order['ticket'] == ticket:
                return order
        return None
    
    def has_reference(self) -> bool:
        return self.reference_candle is not None
    
    def get_trades_by_case(self, case_type: str) -> list:
        return [t for t in self.all_trades if t.get('case_type') == case_type]
    
    def get_today_trades(self) -> list:
        if not self.ref_date:
            return []
        return [t for t in self.all_trades if t.get('entry_date') == self.ref_date]
    
    def get_statistics(self) -> Dict:
        closed_trades = [t for t in self.all_trades if t.get('exit_reason')]
        wins = [t for t in closed_trades if t.get('profit', 0) > 0]
        losses = [t for t in closed_trades if t.get('profit', 0) < 0]
        
        total_profit = sum(t.get('profit', 0) for t in closed_trades)
        win_rate = (len(wins) / len(closed_trades) * 100) if closed_trades else 0
        
        return {
            'total_days': self.total_days,
            'total_trades': len(self.all_trades),
            'closed_trades': len(closed_trades),
            'wins': len(wins),
            'losses': len(losses),
            'win_rate': win_rate,
            'total_profit': total_profit,
            'initial_balance': self.initial_balance,
            'final_balance': self.current_balance,
            'return_pct': ((self.current_balance - self.initial_balance) / self.initial_balance * 100)
        }
