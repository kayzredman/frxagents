#!/usr/bin/env python3
"""Walk-forward parameter search on historical bars (offline, demo-safe)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from itertools import product
from pathlib import Path

from bridge.mt5.client import Mt5HttpClient
from core.models import Bar
from analytics.engine import run_simulation

SR_GRID = {
    "tolerance_atr_mult": [0.3, 0.5, 0.7],
    "min_bounce_candles": [1, 2, 3],
}


def walk_forward(
    symbol: str,
    timeframe: str,
    count: int,
    base_url: str,
    token: str,
    folds: int = 4,
) -> dict:
    client = Mt5HttpClient(base_url, token)
    config_dir = Path("config/strategies")
    try:
        raw = client.get_rates(symbol, timeframe, count)
        bars = [Bar.from_api(b) for b in raw]
        if len(bars) < 300:
            raise RuntimeError(f"insufficient bars: {len(bars)}")

        fold_size = len(bars) // folds
        results: list[dict] = []

        for fold in range(folds):
            start_idx = fold * fold_size
            end_idx = start_idx + fold_size if fold < folds - 1 else len(bars)
            fold_bars = bars[start_idx:end_idx]
            if len(fold_bars) < 120:
                continue

            split = int(len(fold_bars) * 0.7)
            train = fold_bars[:split]
            test = fold_bars[split:]
            if len(test) < 30:
                continue

            best = None
            best_score = float("-inf")
            for tol, bounce in product(SR_GRID["tolerance_atr_mult"], SR_GRID["min_bounce_candles"]):
                overrides = {"tolerance_atr_mult": tol, "min_bounce_candles": bounce}
                train_res = run_simulation(symbol, train, config_dir=config_dir, param_overrides=overrides)
                score = train_res.get("profit_factor") or 0
                if train_res["signals"] < 3:
                    continue
                if score > best_score:
                    best_score = score
                    best = overrides

            if not best:
                continue

            test_res = run_simulation(symbol, test, config_dir=config_dir, param_overrides=best)
            results.append(
                {
                    "fold": fold + 1,
                    "params": best,
                    "train_pf": best_score,
                    "test": test_res,
                }
            )

        if not results:
            return {"symbol": symbol, "folds": 0, "message": "no valid folds"}

        avg_test_pf = sum((r["test"].get("profit_factor") or 0) for r in results) / len(results)
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "bars": len(bars),
            "folds": len(results),
            "avg_test_profit_factor": round(avg_test_pf, 2),
            "fold_results": results,
            "recommendation": _recommend(results),
        }
    finally:
        client.close()


def _recommend(results: list[dict]) -> dict:
    """Pick params that performed best on average across test folds."""
    scores: dict[tuple, list[float]] = {}
    for r in results:
        key = (r["params"]["tolerance_atr_mult"], r["params"]["min_bounce_candles"])
        scores.setdefault(key, []).append(r["test"].get("profit_factor") or 0)
    best_key = max(scores, key=lambda k: sum(scores[k]) / len(scores[k]))
    return {
        "tolerance_atr_mult": best_key[0],
        "min_bounce_candles": best_key[1],
        "avg_test_pf": round(sum(scores[best_key]) / len(scores[best_key]), 2),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="frxagents walk-forward optimizer")
    p.add_argument("--symbol", default=os.environ.get("SYMBOL", "XAUUSDm"))
    p.add_argument("--timeframe", default=os.environ.get("PRIMARY_TIMEFRAME", "M5"))
    p.add_argument("--count", type=int, default=3000)
    p.add_argument("--folds", type=int, default=4)
    p.add_argument("--url", default=os.environ.get("MT5_API_URL", "http://127.0.0.1:8888/exness/demo"))
    p.add_argument("--token", default=os.environ.get("MT5_API_TOKEN", ""))
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    try:
        result = walk_forward(args.symbol, args.timeframe, args.count, args.url, args.token, args.folds)
    except Exception as exc:
        print(f"WALK-FORWARD FAILED: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print("Walk-forward result:")
        for k, v in result.items():
            if k != "fold_results":
                print(f"  {k}: {v}")
        if result.get("recommendation"):
            print("\nSuggested SR params for config/strategies/xauusd_sr.yaml:")
            print(f"  tolerance_atr_mult: {result['recommendation']['tolerance_atr_mult']}")
            print(f"  min_bounce_candles: {result['recommendation']['min_bounce_candles']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
