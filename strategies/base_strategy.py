"""
Base Strategy - Abstract base class for all trading strategies

LIVE TRADING: Places limit orders at signal candle HIGH
BACKTESTING: Uses 1-min breakout confirmation
"""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional, Dict, List

# Add parent directory to path for imports
import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config
from core.shared_state import SharedState
from core.trade_executor import TradeExecutor
from core.candle_patterns import CandlePatterns


class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    Each strategy maintains its OWN state and can trade independently.
    """
    
    def __init__(self, shared_state: SharedState, trade_executor: TradeExecutor):
        self.shared_state = shared_state
        self.executor = trade_executor
        self.patterns = CandlePatterns()
        
        # Strategy identification
        self.name = "Base Strategy"
        self.case_type = "Base"
        
        # Strategy-specific state (override in subclass)
        self.reset_state()
        
        # Trade tracking for this strategy
        self.trades_today = 0
        self.total_signals = 0
    
    @abstractmethod
    def reset_state(self):
        """Reset strategy-specific state. Called at start of each day."""
        pass
    
    @abstractmethod
    def check_signal(self, candle: Dict, local_time: datetime) -> bool:
        """
        Check if current candle generates a signal.
        
        Args:
            candle: Current 30-min candle
            local_time: Local time of the candle
        
        Returns:
            True if signal detected
        """
        pass
    
    @abstractmethod
    def get_signal_candle(self) -> Optional[Dict]:
        """Get the signal candle for SL/TP calculation"""
        pass
    
    def can_trade(self) -> bool:
        """Check if strategy can take more trades today"""
        max_trades = self.get_max_trades_per_day()
        if max_trades is None:
            return True
        return self.trades_today < max_trades
    
    @abstractmethod
    def get_max_trades_per_day(self) -> Optional[int]:
        """Return max trades per day (None = unlimited)"""
        pass
    
    def get_tp_cap(self) -> Optional[float]:
        """Return TP cap price if applicable (for Case 2)"""
        return None
    
    def on_new_day(self):
        """Called when new day starts (at 9:30)"""
        self.reset_state()
        self.trades_today = 0
    
    def on_trade_executed(self, trade: Dict):
        """Called when a trade is executed"""
        self.trades_today += 1
        self.total_signals += 1
    
    def on_limit_order_placed(self):
        """Called when a limit order is placed (live trading)"""
        self.trades_today += 1
        self.total_signals += 1
    
    def process_candle_backtest(self, candle: Dict, local_time: datetime, 
                                rates_1m_fetcher=None, future_rates: List = None) -> Optional[Dict]:
        """
        Process a candle for BACKTESTING (uses 1-min breakout confirmation).
        
        Args:
            candle: Current 30-min candle
            local_time: Local time
            rates_1m_fetcher: Function to fetch 1-min data
            future_rates: Future candles for simulating outcome
        
        Returns:
            Trade dict if executed, None otherwise
        """
        # Check if we have reference
        if not self.shared_state.has_reference():
            return None
        
        # Check if we can trade
        if not self.can_trade():
            return None
        
        # Check for signal
        if not self.check_signal(candle, local_time):
            return None
        
        # Signal detected - get signal candle
        signal_candle = self.get_signal_candle()
        if signal_candle is None:
            return None
        
        # Fetch 1-min data for breakout confirmation
        one_min_start = local_time + timedelta(minutes=30)
        one_min_end = one_min_start + timedelta(minutes=config.BREAKOUT_WINDOW_MINUTES)
        
        rates_1m = None
        if rates_1m_fetcher:
            rates_1m = rates_1m_fetcher(one_min_start, one_min_end)
        
        if rates_1m is None or len(rates_1m) == 0:
            print(f"      ❌ No 1-min data available")
            return None
        
        # Check for 1-min breakout above signal HIGH
        breakout_level = signal_candle['high']
        
        for m1 in rates_1m:
            if m1['close'] > breakout_level:
                # Breakout confirmed!
                m1_time = datetime.fromtimestamp(m1['time'])
                m1_utc2 = m1_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                              minutes=config.UTC_OFFSET_MINUTES)
                
                entry_price = m1['close']
                
                # Execute trade
                trade = self.executor.execute_trade_backtest(
                    case_type=self.case_type,
                    entry_price=entry_price,
                    signal_candle=signal_candle,
                    balance=self.shared_state.current_balance,
                    entry_time_utc2=m1_utc2,
                    tp_cap=self.get_tp_cap()
                )
                
                if trade:
                    # Simulate outcome
                    if future_rates is not None:
                        trade = self.executor.simulate_trade_outcome(
                            trade, future_rates, m1_time
                        )
                    
                    self.on_trade_executed(trade)
                    self.shared_state.add_trade(trade)
                    return trade
                
                break
        
        print(f"      ❌ No 1-min breakout in {config.BREAKOUT_WINDOW_MINUTES} mins")
        return None
    
    def process_candle_live(self, candle: Dict, local_time: datetime) -> Optional[Dict]:
        """
        Process a candle for LIVE TRADING (places limit order at signal HIGH).
        
        Args:
            candle: Current 30-min candle
            local_time: Local time
        
        Returns:
            Order info dict if limit order placed, None otherwise
        """
        # Check if we have reference
        if not self.shared_state.has_reference():
            return None
        
        # Check if we can trade
        if not self.can_trade():
            return None
        
        # Check for signal
        if not self.check_signal(candle, local_time):
            return None
        
        # Signal detected - get signal candle
        signal_candle = self.get_signal_candle()
        if signal_candle is None:
            return None
        
        # Convert to UTC+2
        utc2_time = local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                           minutes=config.UTC_OFFSET_MINUTES)
        
        # Place limit order at signal candle HIGH
        order_info = self.executor.place_limit_order_live(
            case_type=self.case_type,
            signal_candle=signal_candle,
            balance=self.shared_state.current_balance,
            signal_time_utc2=utc2_time,
            tp_cap=self.get_tp_cap()
        )
        
        if order_info and order_info.get('ticket'):
            self.on_limit_order_placed()
            
            # Track the pending order
            self.shared_state.add_pending_order(
                ticket=order_info['ticket'],
                case_type=self.case_type,
                placed_time=datetime.now(),
                signal_candle=signal_candle,
                sl=order_info['stop_loss'],
                tp=order_info['take_profit'],
                lot_size=order_info['lot_size']
            )
            
            return order_info
        
        return None
    
    def log(self, message: str):
        """Log a message with strategy prefix"""
        print(f"   [{self.name}] {message}")
