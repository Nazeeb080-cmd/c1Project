
class CandlePatterns:
    @staticmethod
    def is_hammer(o, h, l, c):
        body = abs(c - o)
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        total_range = h - l
        
        if total_range == 0 or body == 0:
            return False
        
        return (
            body <= total_range * 0.30 and
            lower_wick >= body * 2 and
            upper_wick <= total_range * 0.10
        )
    
    @staticmethod
    def is_bullish_candle(o, h, l, c):
        total_range = h - l
        
        if total_range == 0:
            return False
        
        body = c - o
        is_green = c > o
        body_percent = body / total_range
        
        return is_green and body_percent >= 0.55
    
    @staticmethod
    def is_wick_body_candle(o, h, l, c):
        body = abs(c - o)
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        total_range = h - l
        
        if total_range == 0:
            return False
        
        is_green = c > o
        lower_wick_pct = lower_wick / total_range
        body_pct = body / total_range
        upper_wick_pct = upper_wick / total_range
        
        return (
            is_green and
            lower_wick_pct >= 0.60 and
            body_pct <= 0.35 and
            upper_wick_pct <= 0.20
        )
    
    @staticmethod
    def is_bearish(o, c):
        return c < o
    
    @staticmethod
    def is_body_above_level(o, c, level):
        body_bottom = min(o, c)
        return body_bottom > level
    
    @staticmethod
    def is_body_below_level(o, c, level):
        body_top = max(o, c)
        return body_top < level
    
    @classmethod
    def get_bullish_pattern(cls, o, h, l, c):
        patterns = []
        
        if cls.is_hammer(o, h, l, c):
            patterns.append("Hammer")
        if cls.is_bullish_candle(o, h, l, c):
            patterns.append("Bullish")
        if cls.is_wick_body_candle(o, h, l, c):
            patterns.append("Wick-Body")
        
        if patterns:
            return True, " + ".join(patterns)
        return False, None
    
    @staticmethod
    def get_candle_size_pips(h, l):
        return (h - l) * 10
