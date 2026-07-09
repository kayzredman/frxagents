from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

import yaml

from core.models import Bar, Regime, Signal


class Strategy(Protocol):
    name: str
    version: str

    def evaluate(self, symbol: str, bars: list[Bar], regime: Regime, features: dict[str, Any]) -> Signal: ...


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open() as f:
        return yaml.safe_load(f) or {}
