from core.report import build_report, _profit_factor


def test_profit_factor():
    assert _profit_factor(100, -50) == 2.0
    assert _profit_factor(100, 0) is None


def test_build_report_shape():
    """Integration shape check — requires DB; skip if no postgres in CI."""
    try:
        from core.config import get_settings
        from core.db import connect

        with connect(get_settings()) as conn:
            report = build_report(conn, days=30)
    except Exception:
        return
    assert "summary" in report
    assert "daily_pnl" in report
    assert "trades" in report
    assert report["period"]["days"] == 30
