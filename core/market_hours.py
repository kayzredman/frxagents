from __future__ import annotations

from datetime import datetime, timezone

SESSION_START_HOUR = 7
SESSION_END_HOUR = 20


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def is_trading_session(now: datetime | None = None) -> bool:
    """07:00–20:00 UTC — same window as risk session module."""
    now = now or utc_now()
    return SESSION_START_HOUR <= now.hour < SESSION_END_HOUR


def is_weekend_quiet(now: datetime | None = None) -> bool:
    """Fri 21:00 UTC through Mon before session — expect stale ticks."""
    now = now or utc_now()
    weekday = now.weekday()
    if weekday == 4 and now.hour >= 21:
        return True
    if weekday in (5, 6):
        return True
    if weekday == 0 and now.hour < SESSION_START_HOUR:
        return True
    return False


def strict_tick_monitoring(now: datetime | None = None) -> bool:
    """Enforce fresh ticks only when markets are expected to be active."""
    now = now or utc_now()
    return is_trading_session(now) and not is_weekend_quiet(now)


def bridge_quiet_period(now: datetime | None = None) -> bool:
    """Off-hours / weekend — bridge blips and stale ticks are normal."""
    return not strict_tick_monitoring(now)
