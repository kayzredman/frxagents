from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class SymbolInfo:
    name: str
    volume_min: float
    volume_step: float
    volume_max: float
    spread: int
    digits: int
    trade_contract_size: float
    point: float
    trade_stops_level: int

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> SymbolInfo:
        return cls(
            name=data["name"],
            volume_min=float(data["volume_min"]),
            volume_step=float(data["volume_step"]),
            volume_max=float(data["volume_max"]),
            spread=int(data.get("spread", 0)),
            digits=int(data.get("digits", 5)),
            trade_contract_size=float(data.get("trade_contract_size", 100000)),
            point=float(data.get("point", 0.00001)),
            trade_stops_level=int(data.get("trade_stops_level", 0)),
        )
