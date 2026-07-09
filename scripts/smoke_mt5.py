#!/usr/bin/env python3
"""Phase 0 smoke test — hits mt5-httpapi REST endpoints (no MetaTrader5 import)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def request(
    method: str,
    url: str,
    token: str | None = None,
    body: dict | None = None,
) -> tuple[int, object]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            payload = json.loads(raw) if raw else {"error": str(e)}
        except json.JSONDecodeError:
            payload = {"error": raw or str(e)}
        return e.code, payload


def main() -> int:
    parser = argparse.ArgumentParser(description="MT5 HTTP API smoke test")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("MT5_API_URL", "http://127.0.0.1:8888/exness/demo"),
    )
    parser.add_argument("--token", default=os.environ.get("MT5_API_TOKEN", ""))
    parser.add_argument("--symbol", default="XAUUSDm")
    parser.add_argument("--dry-run", action="store_true", help="Skip order placement")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    token = args.token or None

    steps: list[tuple[str, bool, str]] = []

    def step(name: str, ok: bool, detail: str = "") -> None:
        steps.append((name, ok, detail))
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))

    code, ping = request("GET", f"{base}/ping", token)
    step("ping", code == 200 and ping.get("status") == "ok", str(ping))

    code, account = request("GET", f"{base}/account", token)
    step(
        "account",
        code == 200 and "balance" in account,
        f"balance={account.get('balance')} {account.get('currency', '')}".strip(),
    )

    code, sym = request("GET", f"{base}/symbols/{args.symbol}", token)
    step(
        "symbol_info",
        code == 200 and sym.get("name"),
        f"volume_min={sym.get('volume_min')} spread={sym.get('spread')}",
    )

    code, tick = request("GET", f"{base}/symbols/{args.symbol}/tick", token)
    step("tick", code == 200 and tick.get("bid"), f"bid={tick.get('bid')} ask={tick.get('ask')}")

    if args.dry_run:
        step("order_skipped", True, "--dry-run")
    else:
        vol = sym.get("volume_min") if isinstance(sym, dict) else None
        if not vol:
            step("order", False, "no volume_min from symbol_info")
        else:
            order_body = {
                "symbol": args.symbol,
                "type": "BUY",
                "volume": vol,
                "deviation": 20,
                "magic": int(os.environ.get("MAGIC_NUMBER", "20260709")),
                "comment": "frxagents:smoke",
                "type_filling": "IOC",
                "type_time": "GTC",
            }
            code, result = request("POST", f"{base}/orders", token, order_body)
            ok_order = code in (200, 201) and result.get("retcode") == 10009
            step("market_buy", ok_order, f"retcode={result.get('retcode')} deal={result.get('deal')}")
            if ok_order and result.get("order"):
                ticket = result["order"]
                code, close = request("DELETE", f"{base}/positions/{ticket}", token, {"deviation": 20})
                step("close_position", code in (200, 201), str(close)[:120])

    failed = [n for n, ok, _ in steps if not ok]
    print()
    if failed:
        print(f"Smoke test FAILED ({len(failed)} step(s)): {', '.join(failed)}")
        return 1
    print("Smoke test PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
