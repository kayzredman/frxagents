from __future__ import annotations

import time

from prometheus_client import Counter, Gauge, Histogram, Info

FRX_INFO = Info("frx_build", "frxagents build metadata")

FRX_HALT = Gauge("frx_halt", "Trading halt engaged (1=yes)")
FRX_MT5_HEALTHY = Gauge("frx_mt5_healthy", "MT5 bridge healthy (1=yes)")
FRX_TICK_AGE_SECONDS = Gauge("frx_mt5_tick_age_seconds", "Age of last MT5 tick in seconds")
FRX_PROMOTION_GATES_PASSED = Gauge("frx_promotion_gates_passed", "Promotion gates passed")
FRX_PROMOTION_GATES_TOTAL = Gauge("frx_promotion_gates_total", "Promotion gates total")
FRX_OPEN_POSITIONS = Gauge("frx_open_positions", "Open bot positions")
FRX_PENDING_APPROVALS = Gauge("frx_pending_approvals", "Pending manual approvals")
FRX_HEARTBEAT_AGE = Gauge(
    "frx_heartbeat_age_seconds",
    "Seconds since last agent heartbeat",
    ["service"],
)
FRX_DECISIONS_TOTAL = Counter(
    "frx_decisions_total",
    "Decisions logged in Postgres",
    ["signal_action", "risk_status"],
)
FRX_PUSH_SENT = Counter("frx_push_notifications_sent_total", "Web push notifications sent")
FRX_PUSH_FAILED = Counter("frx_push_notifications_failed_total", "Web push notification failures")
FRX_ALERTS_PUBLISHED = Counter(
    "frx_alerts_published_total",
    "Alerts published on Redis",
    ["kind"],
)
FRX_COLLECTOR_DURATION = Histogram(
    "frx_metrics_collector_seconds",
    "Metrics collector run duration",
)

_SERVICES = ("watchdog", "supervisor", "trader", "reconciliation")


def heartbeat_age_seconds(raw: str | None) -> float | None:
    if not raw:
        return None
    if raw == "ok":
        return 0.0
    try:
        return max(0.0, time.time() - float(raw))
    except ValueError:
        return None


def set_heartbeat_gauges(heartbeats: dict[str, str | None]) -> None:
    for name in _SERVICES:
        age = heartbeat_age_seconds(heartbeats.get(name))
        if age is None:
            FRX_HEARTBEAT_AGE.labels(service=name).set(-1)
        else:
            FRX_HEARTBEAT_AGE.labels(service=name).set(age)
