#!/usr/bin/env python3
"""Sync MT5 symbol catalog into Postgres (one-shot)."""
from __future__ import annotations

from bridge.mt5 import Mt5HttpClient
from core.config import get_settings
from core.db import connect
from core.symbol_registry import load_symbol_profile, sync_registry_from_mt5


def main() -> None:
    settings = get_settings()
    client = Mt5HttpClient(settings.mt5_api_url, settings.mt5_api_token, timeout=120)
    try:
        with connect(settings) as conn:
            counts = sync_registry_from_mt5(conn, client, profile=load_symbol_profile())
        print(f"Symbol registry synced: {counts}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
