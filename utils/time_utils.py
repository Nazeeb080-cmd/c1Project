from datetime import datetime, timedelta
import config


def to_utc2(local_time: datetime) -> datetime:
    return local_time - timedelta(hours=config.UTC_OFFSET_HOURS,
                                  minutes=config.UTC_OFFSET_MINUTES)


def utc_offset() -> timedelta:
    return timedelta(hours=config.UTC_OFFSET_HOURS,
                     minutes=config.UTC_OFFSET_MINUTES)


def is_reference_candle(local_time: datetime) -> bool:
    return (local_time.hour == config.REFERENCE_HOUR_LOCAL and
            local_time.minute == config.REFERENCE_MINUTE)


def candle_time(candle) -> datetime:
    return datetime.fromtimestamp(int(candle['time']))


def fmt_utc2(local_time: datetime) -> str:
    return to_utc2(local_time).strftime('%H:%M')
