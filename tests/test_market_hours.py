from datetime import datetime, timezone

from core.market_hours import (
    bridge_quiet_period,
    is_trading_session,
    is_weekend_quiet,
    strict_tick_monitoring,
)


def test_trading_session_hours():
    assert is_trading_session(datetime(2026, 7, 9, 12, 0, tzinfo=timezone.utc))
    assert not is_trading_session(datetime(2026, 7, 9, 6, 59, tzinfo=timezone.utc))
    assert not is_trading_session(datetime(2026, 7, 9, 20, 0, tzinfo=timezone.utc))


def test_weekend_quiet():
    fri_night = datetime(2026, 7, 10, 22, 0, tzinfo=timezone.utc)  # Friday
    assert is_weekend_quiet(fri_night)
    sat = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)
    assert is_weekend_quiet(sat)
    mon_morning = datetime(2026, 7, 13, 6, 0, tzinfo=timezone.utc)
    assert is_weekend_quiet(mon_morning)


def test_strict_tick_only_in_session():
    in_session = datetime(2026, 7, 9, 10, 0, tzinfo=timezone.utc)  # Thursday
    assert strict_tick_monitoring(in_session)
    assert not bridge_quiet_period(in_session)

    off_session = datetime(2026, 7, 9, 22, 0, tzinfo=timezone.utc)
    assert not strict_tick_monitoring(off_session)
    assert bridge_quiet_period(off_session)
