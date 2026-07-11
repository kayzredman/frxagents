from datetime import datetime, timezone

from services.reconciliation.outcomes import api_pnl_from_deals, utc_day_start_ts

MAGIC = 20260709


def test_utc_day_start_ts_is_midnight_utc():
    ts = utc_day_start_ts(datetime(2026, 7, 11, 12, 30, tzinfo=timezone.utc))
    assert datetime.fromtimestamp(ts, tz=timezone.utc) == datetime(
        2026, 7, 11, 0, 0, tzinfo=timezone.utc
    )


def test_api_pnl_from_deals_filters_to_utc_day():
    day_start = utc_day_start_ts(datetime(2026, 7, 11, 0, 30, tzinfo=timezone.utc))
    deals = [
        {"magic": MAGIC, "entry": 1, "profit": 60.82, "time": day_start - 3600},
        {"magic": MAGIC, "entry": 1, "profit": 10.0, "time": day_start + 60},
    ]
    assert api_pnl_from_deals(deals, MAGIC, since_ts=day_start) == 10.0


def test_api_pnl_from_deals_sums_exit_deals_only():
    deals = [
        {"magic": MAGIC, "entry": 0, "profit": 999.0, "time": 1},
        {"magic": MAGIC, "entry": 1, "profit": 25.0, "time": 2},
        {"magic": MAGIC, "entry": 1, "profit": -5.0, "time": 3},
        {"magic": 0, "entry": 1, "profit": 100.0, "time": 4},
    ]
    assert api_pnl_from_deals(deals, MAGIC) == 20.0
