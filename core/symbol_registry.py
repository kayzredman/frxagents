from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import psycopg
import yaml

from bridge.mt5 import Mt5HttpClient
from core.config import Settings, get_settings

ASSET_KEYWORDS = (
    ("crypto", ("CRYPTO", "BTC", "ETH", "LTC", "XRP")),
    ("metals", ("METAL", "XAU", "XAG", "GOLD", "SILVER")),
    ("indices", ("INDEX", "US30", "US500", "USTEC", "UK100", "DE30", "JP225")),
    ("commodities", ("ENERGY", "OIL", "GAS", "BRENT", "WTI")),
    ("stocks", ("STOCK", "EQUITY")),
)


def classify_symbol(name: str, path: str = "") -> str:
    blob = f"{name}|{path}".upper()
    for asset_class, keys in ASSET_KEYWORDS:
        if any(k in blob for k in keys):
            return asset_class
    return "forex"


def load_symbol_profile(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or Path(get_settings().symbol_profile_path)
    if not cfg_path.exists():
        return {"defaults": {"max_spread": 80}, "active": [], "candidates": []}
    data = yaml.safe_load(cfg_path.read_text()) or {}
    return {
        "defaults": data.get("defaults") or {"max_spread": 80},
        "active": data.get("active") or [],
        "candidates": data.get("candidates") or [],
    }


def profile_entries(profile: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    profile = profile or load_symbol_profile()
    default_spread = int((profile.get("defaults") or {}).get("max_spread", 80))
    out: dict[str, dict[str, Any]] = {}
    for section in ("active", "candidates"):
        for item in profile.get(section) or []:
            name = item.get("name")
            if not name:
                continue
            out[name] = {
                "asset_class": item.get("asset_class") or "forex",
                "max_spread": int(item.get("max_spread", default_spread)),
                "enabled": bool(item.get("enabled", section == "active")),
                "description": item.get("note") or item.get("description"),
            }
    return out


def max_spread_for(symbol: str, settings: Settings | None = None) -> int:
    settings = settings or get_settings()
    entries = profile_entries()
    if symbol in entries:
        return entries[symbol]["max_spread"]
    if symbol == "XAUUSDm":
        return settings.max_spread_xauusd
    if symbol == "EURUSDm":
        return settings.max_spread_eurusd
    return 80


def _normalize_list_entry(raw: object) -> tuple[str, dict[str, Any]]:
    if isinstance(raw, str):
        return raw, {}
    if isinstance(raw, dict):
        name = str(raw.get("name") or raw.get("symbol") or "")
        return name, raw
    return "", {}


def sync_registry_from_mt5(
    conn: psycopg.Connection,
    client: Mt5HttpClient,
    *,
    profile: dict[str, Any] | None = None,
    settings: Settings | None = None,
) -> dict[str, int]:
    """Fetch MT5 /symbols and upsert registry rows. Returns counts."""
    settings = settings or get_settings()
    profile = profile or load_symbol_profile()
    curated = profile_entries(profile)
    priority = curated.keys() | set(settings.symbols)
    listed = client.list_symbols()
    seen: set[str] = set()
    upserted = 0

    for raw in listed:
        name, raw_meta = _normalize_list_entry(raw)
        if not name:
            continue
        seen.add(name)
        path = raw_meta.get("path") or raw_meta.get("group") or ""
        meta = curated.get(name, {})
        asset_class = meta.get("asset_class") or classify_symbol(name, path)
        max_spread = int(meta.get("max_spread", (profile.get("defaults") or {}).get("max_spread", 80)))
        enabled = bool(meta.get("enabled", False))
        description = meta.get("description")

        if name in priority:
            try:
                info = client.symbol_info(name)
                spread = info.spread
                digits = info.digits
                point = info.point
                volume_min = info.volume_min
                volume_step = info.volume_step
                volume_max = info.volume_max
                trade_contract_size = info.trade_contract_size
                trade_stops_level = info.trade_stops_level
                raw_json = {
                    "name": info.name,
                    "spread": info.spread,
                    "volume_min": info.volume_min,
                    "volume_step": info.volume_step,
                }
            except Exception:
                spread = raw_meta.get("spread")
                digits = raw_meta.get("digits")
                point = raw_meta.get("point")
                volume_min = raw_meta.get("volume_min")
                volume_step = raw_meta.get("volume_step")
                volume_max = raw_meta.get("volume_max")
                trade_contract_size = raw_meta.get("trade_contract_size")
                trade_stops_level = raw_meta.get("trade_stops_level")
                raw_json = raw_meta or {"name": name}
        else:
            spread = raw_meta.get("spread")
            digits = raw_meta.get("digits")
            point = raw_meta.get("point")
            volume_min = raw_meta.get("volume_min")
            volume_step = raw_meta.get("volume_step")
            volume_max = raw_meta.get("volume_max")
            trade_contract_size = raw_meta.get("trade_contract_size")
            trade_stops_level = raw_meta.get("trade_stops_level")
            raw_json = raw_meta or {"name": name}

        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO symbols (
                    name, digits, point, volume_min, volume_step, volume_max,
                    trade_contract_size, spread, trade_stops_level, raw,
                    asset_class, path, enabled, max_spread, description, updated_at
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s, now())
                ON CONFLICT (name) DO UPDATE SET
                    digits=EXCLUDED.digits,
                    point=EXCLUDED.point,
                    volume_min=EXCLUDED.volume_min,
                    volume_step=EXCLUDED.volume_step,
                    volume_max=EXCLUDED.volume_max,
                    trade_contract_size=EXCLUDED.trade_contract_size,
                    spread=EXCLUDED.spread,
                    trade_stops_level=EXCLUDED.trade_stops_level,
                    raw=EXCLUDED.raw,
                    asset_class=EXCLUDED.asset_class,
                    path=EXCLUDED.path,
                    enabled=EXCLUDED.enabled,
                    max_spread=EXCLUDED.max_spread,
                    description=COALESCE(EXCLUDED.description, symbols.description),
                    updated_at=now()
                """,
                (
                    name,
                    digits,
                    point,
                    volume_min,
                    volume_step,
                    volume_max,
                    trade_contract_size,
                    spread,
                    trade_stops_level,
                    json.dumps(raw_json),
                    asset_class,
                    path,
                    enabled,
                    max_spread,
                    description,
                ),
            )
        upserted += 1

    return {"listed": len(seen), "upserted": upserted, "curated": len(curated)}


def list_registry(conn: psycopg.Connection, *, enabled_only: bool = False) -> list[dict[str, Any]]:
    clause = "WHERE enabled = true" if enabled_only else ""
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT name, asset_class, path, enabled, max_spread, spread,
                   description, updated_at
            FROM symbols
            {clause}
            ORDER BY enabled DESC, asset_class, name
            """
        )
        return [dict(row) for row in cur.fetchall()]
