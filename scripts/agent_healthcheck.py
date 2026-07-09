#!/usr/bin/env python3
"""Docker healthcheck: verify agent heartbeat key is fresh in Redis."""
from __future__ import annotations

import os
import sys
import time

import redis

SERVICE = os.environ.get("SERVICE_NAME", "")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
MAX_AGE_SEC = int(os.environ.get("HEARTBEAT_MAX_AGE_SEC", "180"))

if not SERVICE:
    print("SERVICE_NAME required", file=sys.stderr)
    sys.exit(1)

key = f"frx:heartbeat:{SERVICE}"
rds = redis.from_url(REDIS_URL, decode_responses=True)
raw = rds.get(key)
if not raw:
    sys.exit(1)

if SERVICE == "watchdog":
    sys.exit(0)

try:
    age = time.time() - float(raw)
except ValueError:
    age = 0

if age > MAX_AGE_SEC:
    sys.exit(1)

sys.exit(0)
