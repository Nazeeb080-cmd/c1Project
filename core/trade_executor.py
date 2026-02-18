
from datetime import datetime, timedelta
from typing import Dict, Optional, List


import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config
from core.mt5_connector import MT5Connector


class TradeExecutor:

    
    def __init__(self, mode: str, mt5_connector: MT5Connector = None, 
                 risk_percent: float = None):
        self.mode = mode
        self.mt5 = mt5_connector
        self.risk_percent = risk_percent or config.DEFAULT_RISK_PERCENT
        self.pip_value = config.PIP_VALUE
    
    def calculate_sl_tp(self, entry_price: float, signal_candle: Dict, 
                        tp_cap: float = None) -> Dict:
       
        signal_high = signal_candle['high']
        signal_low = signal_candle['low']
        signal_size_pips = (signal_high - signal_low) * 10
        
        if signal_size_pips <= config.MAX_CANDLE_SIZE_FOR_FULL_SL:
            stop_loss = signal_low
            sl_pips = (entry_price - stop_loss) * 10
            sl_type = "LOW"
        else:
            sl_distance = (signal_high - signal_low) * config.SL_PERCENT_FOR_LARGE_CANDLE
            stop_loss = entry_price - sl_distance
            sl_pips = sl_distance * 10
            sl_type = "70%"
        
        tp_distance = (entry_price - stop_loss) * config.RRR
        take_profit = entry_price + tp_distance
        tp_pips = tp_distance * 10
        tp_type = f"1:{config.RRR} RRR"
        
        if tp_cap is not None:
            distance_to_cap = tp_cap - entry_price
            if distance_to_cap > 0 and distance_to_cap < tp_distance:
                take_profit = tp_cap
                tp_pips = distance_to_cap * 10
                tp_type = "Capped at REF LOW"
        
        return {
            'stop_loss': round(stop_loss, 2),
            'take_profit': round(take_profit, 2),
            'sl_pips': round(sl_pips, 1),
            'tp_pips': round(tp_pips, 1),
            'sl_type': sl_type,
            'tp_type': tp_type,
            'signal_pips': round(signal_size_pips, 1)
        }
    
    def calculate_lot_size(self, balance: float, sl_pips: float) -> float:
        """Calculate lot size based on risk"""
        risk_amount = balance * self.risk_percent
        lot_size = risk_amount / (sl_pips * self.pip_value) if sl_pips > 0 else 0.01
        lot_size = max(0.01, round(lot_size, 2))
        return lot_size
    
    def place_limit_order_live(self, case_type: str, signal_candle: Dict, 
                               balance: float, signal_time_utc2: datetime,
                               tp_cap: float = None) -> Optional[Dict]:

        entry_price = signal_candle['high']

        sl_tp = self.calculate_sl_tp(entry_price, signal_candle, tp_cap)
        lot_size = self.calculate_lot_size(balance, sl_tp['sl_pips'])

        print(f"\n   📋 {case_type} LIMIT ORDER")
        print(f"      Limit Price: {entry_price:.2f} (Signal HIGH)")
        print(f"      SL: {sl_tp['stop_loss']:.2f} ({sl_tp['sl_pips']:.0f}p) [{sl_tp['sl_type']}]")
        print(f"      TP: {sl_tp['take_profit']:.2f} ({sl_tp['tp_pips']:.0f}p) [{sl_tp['tp_type']}]")
        print(f"      Lot: {lot_size}")
        print(f"      Valid for: {config.BREAKOUT_WINDOW_MINUTES} minutes")
        
        order_info = {
            'case_type': case_type,
            'limit_price': entry_price,
            'stop_loss': sl_tp['stop_loss'],
            'take_profit': sl_tp['take_profit'],
            'sl_pips': sl_tp['sl_pips'],
            'tp_pips': sl_tp['tp_pips'],
            'sl_type': sl_tp['sl_type'],
            'tp_type': sl_tp['tp_type'],
            'signal_pips': sl_tp['signal_pips'],
            'lot_size': lot_size,
            'signal_time': signal_time_utc2,
            'ticket': None
        }
        
        if self.mode == config.TradingMode.PAPER:
            print(f"      📝 PAPER MODE - Limit order simulated")
            order_info['ticket'] = -1  # Fake ticket for paper trading
            return order_info
        
        elif self.mode in [config.TradingMode.LIVE, config.TradingMode.DEMO]:
            print(f"      💰 {self.mode.upper()} MODE - Placing limit order...")
            
            if self.mt5:
                result = self.mt5.place_limit_order(
                    order_type="BUY",
                    volume=lot_size,
                    limit_price=entry_price,
                    sl=sl_tp['stop_loss'],
                    tp=sl_tp['take_profit'],
                    comment=case_type
                )
                
                if result:
                    order_info['ticket'] = result['ticket']
                    print(f"      ✅ LIMIT ORDER PLACED - Ticket: {result['ticket']}")
                    print(f"         Type: {result['order_type']}")
                    return order_info
                else:
                    print(f"      ❌ LIMIT ORDER FAILED")
                    return None
        
        return None
    
    def execute_trade_backtest(self, case_type: str, entry_price: float, 
                               signal_candle: Dict, balance: float,
                               entry_time_utc2: datetime, tp_cap: float = None) -> Optional[Dict]:
        sl_tp = self.calculate_sl_tp(entry_price, signal_candle, tp_cap)
        lot_size = self.calculate_lot_size(balance, sl_tp['sl_pips'])
        
        trade = {
            'case_type': case_type,
            'entry_date': entry_time_utc2.strftime('%Y-%m-%d'),
            'entry_time': entry_time_utc2.strftime('%H:%M'),
            'entry_price': round(entry_price, 2),
            'stop_loss': sl_tp['stop_loss'],
            'take_profit': sl_tp['take_profit'],
            'sl_pips': sl_tp['sl_pips'],
            'tp_pips': sl_tp['tp_pips'],
            'sl_type': sl_tp['sl_type'],
            'tp_type': sl_tp['tp_type'],
            'signal_pips': sl_tp['signal_pips'],
            'lot_size': lot_size,
            'exit_price': None,
            'exit_reason': None,
            'exit_date': None,
            'exit_time': None,
            'profit': None,
            'profit_pips': None,
            'ticket': None
        }
        
        print(f"\n   🚀 {case_type} TRADE (Backtest)")
        print(f"      Entry: {entry_price:.2f} @ {entry_time_utc2.strftime('%H:%M')} UTC+2")
        print(f"      SL: {sl_tp['stop_loss']:.2f} ({sl_tp['sl_pips']:.0f}p) [{sl_tp['sl_type']}]")
        print(f"      TP: {sl_tp['take_profit']:.2f} ({sl_tp['tp_pips']:.0f}p) [{sl_tp['tp_type']}]")
        print(f"      Lot: {lot_size}")
        
        return trade
    
    def simulate_trade_outcome(self, trade: Dict, future_rates: List, 
                               entry_time: datetime) -> Dict:
        stop_loss = trade['stop_loss']
        take_profit = trade['take_profit']
        sl_pips = trade['sl_pips']
        tp_pips = trade['tp_pips']
        lot_size = trade['lot_size']
        
        for rate in future_rates:
            rate_time = datetime.fromtimestamp(rate['time'])
            
            if rate_time <= entry_time:
                continue
            
            rate_utc2 = rate_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                              minutes=config.UTC_OFFSET_MINUTES)
            if rate['low'] <= stop_loss:
                trade['exit_price'] = stop_loss
                trade['exit_reason'] = 'SL'
                trade['profit_pips'] = -sl_pips
                trade['profit'] = -sl_pips * self.pip_value * lot_size
                trade['exit_date'] = rate_utc2.strftime('%Y-%m-%d')
                trade['exit_time'] = rate_utc2.strftime('%H:%M')
                print(f"      ❌ SL HIT @ {rate_utc2.strftime('%H:%M')} | P/L: ${trade['profit']:.2f}")
                break

            if rate['high'] >= take_profit:
                trade['exit_price'] = take_profit
                trade['exit_reason'] = 'TP'
                trade['profit_pips'] = tp_pips
                trade['profit'] = tp_pips * self.pip_value * lot_size
                trade['exit_date'] = rate_utc2.strftime('%Y-%m-%d')
                trade['exit_time'] = rate_utc2.strftime('%H:%M')
                print(f"      ✅ TP HIT @ {rate_utc2.strftime('%H:%M')} | P/L: ${trade['profit']:.2f}")
                break
        
        return trade
