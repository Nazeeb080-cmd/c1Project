
SYMBOL = "XAUUSD"
TIMEFRAME_30M = "M30"
TIMEFRAME_1M = "M1"


DEFAULT_RISK_PERCENT = 0.05 
DEFAULT_BALANCE = 10000
PIP_VALUE = 10.0  


RRR = 1.25 
MAX_CANDLE_SIZE_FOR_FULL_SL = 100  
SL_PERCENT_FOR_LARGE_CANDLE = 0.70  


BROKER_UTC_OFFSET = "+2"

REFERENCE_HOUR_LOCAL = 9
REFERENCE_MINUTE = 30

UTC_OFFSET_HOURS = 2
UTC_OFFSET_MINUTES = 0

BREAKOUT_WINDOW_MINUTES = 30

NOTIFY_AT_TP_PERCENT = 0.80


def set_broker_timezone(utc_offset_str: str):
    """
    Parse a broker UTC offset string (e.g. '+2', '+3', '-5', '+5:30')
    and update REFERENCE_HOUR_LOCAL, REFERENCE_MINUTE, UTC_OFFSET_HOURS,
    and UTC_OFFSET_MINUTES so that the 9:30 UTC+2 candle is correctly detected.
    
    MT5 stores candle timestamps as broker-server-time treated as pseudo-UTC.
    datetime.fromtimestamp() then adds the LOCAL SYSTEM UTC offset on top.
    So: local_time = broker_server_time + local_system_offset
    
    To detect the 9:30 UTC+2 candle:
      ref_in_broker_time = 9:30 + (broker_offset - 2:00)
      REFERENCE_HOUR_LOCAL = ref_in_broker_time + local_system_offset
    
    To convert local_time back to UTC+2 for display:
      UTC_OFFSET = local_system_offset + broker_offset - 2
    """
    global BROKER_UTC_OFFSET, REFERENCE_HOUR_LOCAL, REFERENCE_MINUTE
    global UTC_OFFSET_HOURS, UTC_OFFSET_MINUTES

    s = utc_offset_str.strip()

    # Determine sign
    if s.startswith('+'):
        sign = 1
        s = s[1:]
    elif s.startswith('-'):
        sign = -1
        s = s[1:]
    else:
        sign = 1

    # Parse hours and optional minutes (e.g. "5:30" or "3")
    if ':' in s:
        parts = s.split(':')
        hours = int(parts[0])
        minutes = int(parts[1])
    else:
        hours = int(s)
        minutes = 0

    broker_offset_total_minutes = sign * (hours * 60 + minutes)
    target_utc2_total_minutes = 2 * 60  # UTC+2 offset in minutes

    # Auto-detect local system UTC offset
    from datetime import datetime, timezone
    local_offset = datetime.now(timezone.utc).astimezone().utcoffset()
    local_offset_total_minutes = int(local_offset.total_seconds() // 60)

    # The 9:30 candle in UTC+2 = 570 minutes from midnight UTC+2
    ref_in_utc2_minutes = 9 * 60 + 30

    # Convert 9:30 UTC+2 → broker server time
    ref_in_broker_minutes = ref_in_utc2_minutes + (broker_offset_total_minutes - target_utc2_total_minutes)

    # MT5 pseudo-UTC: datetime.fromtimestamp() adds local system offset
    # So local_time = broker_server_time + local_system_offset
    ref_in_local_minutes = ref_in_broker_minutes + local_offset_total_minutes

    # Handle day wraparound
    ref_in_local_minutes = ref_in_local_minutes % (24 * 60)

    # UTC_OFFSET is used as: utc2_time = local_time - timedelta(hours=H, minutes=M)
    # utc2 = (local_time - local_offset) - broker_offset + 2
    #       = local_time - (local_offset + broker_offset - 2)
    utc_offset_total_minutes = local_offset_total_minutes + broker_offset_total_minutes - target_utc2_total_minutes

    BROKER_UTC_OFFSET = utc_offset_str.strip()
    REFERENCE_HOUR_LOCAL = ref_in_local_minutes // 60
    REFERENCE_MINUTE = ref_in_local_minutes % 60
    UTC_OFFSET_HOURS = utc_offset_total_minutes // 60
    UTC_OFFSET_MINUTES = utc_offset_total_minutes % 60



class TradingMode:
    LIVE = "live"          
    DEMO = "demo"           
    PAPER = "paper"        
    BACKTEST = "backtest"   


class CaseConfig:
  
    CASE0_ENABLED = True
    CASE0_MAX_TRADES_PER_DAY = 1 
    
  
    CASE1_ENABLED = True
    CASE1_MAX_TRADES_PER_DAY = None  
    
   
    CASE2_ENABLED = True
    CASE2_MAX_TRADES_PER_DAY = None
    CASE2_CAP_TP_AT_REF_LOW = True  
    
   
    CASE3_ENABLED = True
    CASE3_MAX_TRADES_PER_DAY = None  


MT5_MAGIC_NUMBER = 930930  
MT5_DEVIATION = 20  
MT5_COMMENT_PREFIX = "XAUUSD_BOT"


LOG_TO_FILE = True
LOG_FILE_PATH = "logs/trading.log"
LOG_LEVEL = "INFO"  


EXPORT_TO_EXCEL = True
RESULTS_FOLDER = "results"


TELEGRAM_ENABLED = False
TELEGRAM_BOT_TOKEN = "8662917298:AAEY_DFGdPQF3WpnoyJ-NzgvoDwADyAHIHo"
TELEGRAM_CHAT_ID = ""
