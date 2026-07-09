from __future__ import annotations

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import redis
import structlog
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from core.config import get_settings
from core.logging import setup_logging
from services.observability.metrics import FRX_DECISIONS_TOTAL
from services.observability.push import format_signal_notification, send_push_to_all
from services.observability.alerts import ALERTS_CHANNEL, SIGNALS_CHANNEL

log = structlog.get_logger()
METRICS_PORT = 9091


def _should_notify_signal(event: dict) -> bool:
    if event.get("shadow"):
        return False
    action = event.get("action", "HOLD")
    if action == "HOLD":
        return False
    return True


def _handle_signal(rds: redis.Redis, raw: str) -> None:
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        return
    if not _should_notify_signal(event):
        return

    risk = event.get("risk_status") or "none"
    FRX_DECISIONS_TOTAL.labels(signal_action=event.get("action", "?"), risk_status=risk).inc()
    title, body = format_signal_notification(event)
    sent = send_push_to_all(rds, title=title, body=body, data=event)
    log.info("alerter_signal_push", symbol=event.get("symbol"), action=event.get("action"), sent=sent)


def _handle_alert(rds: redis.Redis, raw: str) -> None:
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        return
    kind = event.get("kind", "alert")
    title = event.get("title") or f"frxagents · {kind}"
    body = event.get("body") or json.dumps({k: v for k, v in event.items() if k not in ("kind", "title", "body")})
    sent = send_push_to_all(rds, title=title, body=body, data=event)
    log.info("alerter_alert_push", kind=kind, sent=sent)


class _MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        body = generate_latest()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPE_LATEST)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def _run_metrics_server() -> None:
    server = HTTPServer(("0.0.0.0", METRICS_PORT), _MetricsHandler)
    log.info("alerter_metrics_listen", port=METRICS_PORT)
    server.serve_forever()


async def run() -> None:
    setup_logging("alerter")
    settings = get_settings()
    rds = redis.from_url(settings.redis_url, decode_responses=True)
    pub = rds.pubsub(ignore_subscribe_messages=True)
    pub.subscribe(SIGNALS_CHANNEL, ALERTS_CHANNEL)

    threading.Thread(target=_run_metrics_server, daemon=True).start()
    log.info("alerter_start", channels=[SIGNALS_CHANNEL, ALERTS_CHANNEL])

    while True:
        message = await asyncio.to_thread(pub.get_message, timeout=1.0)
        if not message or message.get("type") != "message":
            await asyncio.sleep(0.05)
            continue
        channel = message.get("channel")
        data = message.get("data")
        if not isinstance(data, str):
            continue
        if channel == SIGNALS_CHANNEL:
            await asyncio.to_thread(_handle_signal, rds, data)
        elif channel == ALERTS_CHANNEL:
            await asyncio.to_thread(_handle_alert, rds, data)


if __name__ == "__main__":
    asyncio.run(run())
