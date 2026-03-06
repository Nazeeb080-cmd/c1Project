
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    mt5 = None


class MT5Connector:
    
    def __init__(self):
        self.connected = False
        self.symbol = config.SYMBOL
    
    def connect(self) -> bool:
        if not MT5_AVAILABLE:
            print("❌ MetaTrader5 package not installed")
            print("   Install with: pip install MetaTrader5")
            return False
        
        if not mt5.initialize():
            print(f"❌ MT5 initialization failed: {mt5.last_error()}")
            return False
        
        symbol_info = mt5.symbol_info(self.symbol)
        if symbol_info is None:
            print(f"❌ Symbol {self.symbol} not found")
            mt5.shutdown()
            return False
        
        if not symbol_info.visible:
            if not mt5.symbol_select(self.symbol, True):
                print(f"❌ Failed to select {self.symbol}")
                mt5.shutdown()
                return False
        
        self.connected = True
        print(f"✅ MT5 connected | Symbol: {self.symbol}")
        return True
    
    def disconnect(self):
        if MT5_AVAILABLE and self.connected:
            mt5.shutdown()
            self.connected = False
            print("🔌 MT5 disconnected")
    
    def get_rates_range(self, timeframe: str, start_date: datetime, end_date: datetime) -> Optional[List]:
        if not self.connected:
            return None
        
        tf = self._get_timeframe(timeframe)
        rates = mt5.copy_rates_range(self.symbol, tf, start_date, end_date)
        
        if rates is None or len(rates) == 0:
            return None
        
        return rates
    
    def get_latest_candles(self, timeframe: str, count: int = 1) -> Optional[List]:
        if not self.connected:
            return None
        
        tf = self._get_timeframe(timeframe)
        rates = mt5.copy_rates_from_pos(self.symbol, tf, 1, count)
        
        if rates is None or len(rates) == 0:
            return None
        
        return rates
    
    def get_current_candle(self, timeframe: str) -> Optional[Dict]:
        if not self.connected:
            return None
        
        tf = self._get_timeframe(timeframe)
        rates = mt5.copy_rates_from_pos(self.symbol, tf, 0, 1)
        
        if rates is None or len(rates) == 0:
            return None
        
        return rates[0]
    
    def get_current_price(self) -> tuple:
        if not self.connected:
            return None, None
        
        tick = mt5.symbol_info_tick(self.symbol)
        if tick:
            return tick.bid, tick.ask
        return None, None
    
    def get_account_info(self) -> Optional[Dict]:

        if not self.connected:
            return None
        
        info = mt5.account_info()
        if info:
            return {
                'balance': info.balance,
                'equity': info.equity,
                'margin': info.margin,
                'free_margin': info.margin_free,
                'leverage': info.leverage,
                'server': info.server,
                'currency': info.currency
            }
        return None
    
    
    def place_market_order(self, order_type: str, volume: float, price: float, 
                           sl: float, tp: float, comment: str = "") -> Optional[Dict]:
        if not self.connected:
            return None
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_BUY if order_type == "BUY" else mt5.ORDER_TYPE_SELL,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": config.MT5_DEVIATION,
            "magic": config.MT5_MAGIC_NUMBER,
            "comment": f"{config.MT5_COMMENT_PREFIX}_{comment}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        
        if result is None:
            print(f"❌ Market order failed: {mt5.last_error()}")
            return None
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"❌ Market order failed: {result.retcode} - {result.comment}")
            return None
        
        return {
            'ticket': result.order,
            'volume': result.volume,
            'price': result.price,
            'comment': result.comment
        }
    
    def place_limit_order(self, order_type: str, volume: float, limit_price: float,
                          sl: float, tp: float, comment: str = "") -> Optional[Dict]:
        if not self.connected:
            return None
        
        bid, ask = self.get_current_price()
        
        if order_type == "BUY":
            if limit_price > ask:
                order_type_mt5 = mt5.ORDER_TYPE_BUY_STOP
                order_type_name = "BUY_STOP"
            else:
                order_type_mt5 = mt5.ORDER_TYPE_BUY_LIMIT
                order_type_name = "BUY_LIMIT"
        else:
            if limit_price < bid:
                order_type_mt5 = mt5.ORDER_TYPE_SELL_STOP
                order_type_name = "SELL_STOP"
            else:
                order_type_mt5 = mt5.ORDER_TYPE_SELL_LIMIT
                order_type_name = "SELL_LIMIT"
        
        request = {
            "action": mt5.TRADE_ACTION_PENDING,
            "symbol": self.symbol,
            "volume": volume,
            "type": order_type_mt5,
            "price": limit_price,
            "sl": sl,
            "tp": tp,
            "deviation": config.MT5_DEVIATION,
            "magic": config.MT5_MAGIC_NUMBER,
            "comment": f"{config.MT5_COMMENT_PREFIX}_{comment}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_RETURN,
        }
        
        result = mt5.order_send(request)
        
        if result is None:
            print(f"❌ Limit order failed: {mt5.last_error()}")
            return None
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            # If invalid price (10015), price may have moved — retry with fresh price
            if result.retcode == 10015:
                print(f"⚠️ Price moved, retrying with updated order type...")
                bid, ask = self.get_current_price()
                if order_type == "BUY":
                    if limit_price > ask:
                        request["type"] = mt5.ORDER_TYPE_BUY_STOP
                        order_type_name = "BUY_STOP"
                    else:
                        request["type"] = mt5.ORDER_TYPE_BUY_LIMIT
                        order_type_name = "BUY_LIMIT"
                
                result = mt5.order_send(request)
                if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                    return {
                        'ticket': result.order,
                        'volume': volume,
                        'price': limit_price,
                        'sl': sl,
                        'tp': tp,
                        'comment': comment,
                        'order_type': order_type_name
                    }
            
            print(f"❌ Limit order failed: {result.retcode} - {result.comment}")
            return None
        
        return {
            'ticket': result.order,
            'volume': volume,
            'price': limit_price,
            'sl': sl,
            'tp': tp,
            'comment': comment,
            'order_type': order_type_name
        }
    
    def cancel_order(self, ticket: int) -> bool:
        if not self.connected:
            return False
        
        request = {
            "action": mt5.TRADE_ACTION_REMOVE,
            "order": ticket,
        }
        
        result = mt5.order_send(request)
        
        if result is None:
            print(f"❌ Cancel order failed: {mt5.last_error()}")
            return False
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"❌ Cancel order failed: {result.retcode} - {result.comment}")
            return False
        
        return True
    
    def get_pending_orders(self) -> List[Dict]:
        if not self.connected:
            return []
        
        orders = mt5.orders_get(symbol=self.symbol)
        if orders is None:
            return []
        
        return [{
            'ticket': o.ticket,
            'type': o.type,
            'volume': o.volume_current,
            'price': o.price_open,
            'sl': o.sl,
            'tp': o.tp,
            'magic': o.magic,
            'comment': o.comment,
            'time_setup': datetime.fromtimestamp(o.time_setup)
        } for o in orders if o.magic == config.MT5_MAGIC_NUMBER]
    
    def is_order_pending(self, ticket: int) -> bool:
        if not self.connected:
            return False
        
        orders = mt5.orders_get(ticket=ticket)
        return orders is not None and len(orders) > 0
    
    def is_order_filled(self, ticket: int) -> bool:
        if not self.connected:
            return False
        
        if self.is_order_pending(ticket):
            return False
        
        positions = mt5.positions_get(symbol=self.symbol)
        if positions is not None:
            for pos in positions:
                if pos.magic == config.MT5_MAGIC_NUMBER:
                    return True
        
        return False
    
    def get_open_positions(self) -> List[Dict]:
        if not self.connected:
            return []
        
        positions = mt5.positions_get(symbol=self.symbol)
        if positions is None:
            return []
        
        return [{
            'ticket': p.ticket,
            'type': 'BUY' if p.type == mt5.ORDER_TYPE_BUY else 'SELL',
            'volume': p.volume,
            'price_open': p.price_open,
            'sl': p.sl,
            'tp': p.tp,
            'profit': p.profit,
            'magic': p.magic,
            'comment': p.comment
        } for p in positions if p.magic == config.MT5_MAGIC_NUMBER]
    
    def modify_position_sl(self, ticket: int, new_sl: float) -> bool:
        """Modify the stop loss of an open position."""
        if not self.connected:
            return False
        
        # Get the position to find its current TP
        positions = mt5.positions_get(ticket=ticket)
        if positions is None or len(positions) == 0:
            print(f"   ❌ Position {ticket} not found")
            return False
        
        position = positions[0]
        
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": self.symbol,
            "position": ticket,
            "sl": new_sl,
            "tp": position.tp,
            "magic": config.MT5_MAGIC_NUMBER,
        }
        
        result = mt5.order_send(request)
        
        if result is None:
            print(f"   ❌ Modify SL failed: {mt5.last_error()}")
            return False
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"   ❌ Modify SL failed: {result.retcode} - {result.comment}")
            return False
        
        return True
    
    def _get_timeframe(self, tf_str: str):
        tf_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'M30': mt5.TIMEFRAME_M30,
            'H1': mt5.TIMEFRAME_H1,
            'H4': mt5.TIMEFRAME_H4,
            'D1': mt5.TIMEFRAME_D1,
        }
        return tf_map.get(tf_str, mt5.TIMEFRAME_M30)
