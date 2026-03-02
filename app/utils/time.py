from __future__ import annotations

import pendulum


def now_in_tz(tz: str = "Europe/Moscow") -> pendulum.DateTime:
    return pendulum.now(tz)


def yesterday_range(tz: str = "Europe/Moscow") -> tuple[int, int]:
    """Return (start_ts, end_ts) for yesterday in the given timezone."""
    now = pendulum.now(tz)
    start = now.subtract(days=1).start_of("day")
    end = start.end_of("day")
    return int(start.timestamp()), int(end.timestamp())


def ts_to_dt(ts: int, tz: str = "Europe/Moscow") -> pendulum.DateTime:
    return pendulum.from_timestamp(ts, tz=tz)


def format_date(ts: int, tz: str = "Europe/Moscow") -> str:
    return ts_to_dt(ts, tz).format("DD.MM.YYYY")


def format_datetime(ts: int, tz: str = "Europe/Moscow") -> str:
    return ts_to_dt(ts, tz).format("DD.MM.YYYY HH:mm")


def is_weekend(ts: int, tz: str = "Europe/Moscow") -> bool:
    return ts_to_dt(ts, tz).day_of_week >= 5


def hour_of(ts: int, tz: str = "Europe/Moscow") -> int:
    return ts_to_dt(ts, tz).hour
