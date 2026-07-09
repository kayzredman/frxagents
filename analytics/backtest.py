#!/usr/bin/env python3
"""Offline backtest — replays SR bounce / EMA on historical MT5 bars."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from bridge.mt5.client import Mt5HttpClient
from core.models import Bar
from analytics.engine import run_simulation


def run_backtest(symbol: str, timeframe: str, count: int, base_url: str, token: str) -> dict:
    client = Mt5HttpClient(base_url, token)
    try:
        raw = client.get_rates(symbol, timeframe, count)
        bars = [Bar.from_api(b) for b in raw]
        if len(bars) < 100:
            raise RuntimeError(f"insufficient bars: {len(bars)}")

        result = run_simulation(symbol, bars, config_dir=Path("config/strategies"))
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "bars": len(bars),
            **result,
        }
    finally:
        client.close()


def main() -> int:
    p = argparse.ArgumentParser(description="frxagents offline backtest")
    p.add_argument("--symbol", default=os.environ.get("SYMBOL", "XAUUSDm"))
    p.add_argument("--timeframe", default=os.environ.get("PRIMARY_TIMEFRAME", "M5"))
    p.add_argument("--count", type=int, default=2000)
    p.add_argument("--url", default=os.environ.get("MT5_API_URL", "http://127.0.0.1:8888/exness/demo"))
    p.add_argument("--token", default=os.environ.get("MT5_API_TOKEN", ""))
    args = p.parse_args()

    try:
        result = run_backtest(args.symbol, args.timeframe, args.count, args.url, args.token)
    except Exception as exc:
        print(f"BACKTEST FAILED: {exc}", file=sys.stderr)
        return 1

    print("Backtest result:")
    for k, v in result.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
