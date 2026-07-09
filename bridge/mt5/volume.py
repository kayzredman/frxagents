from __future__ import annotations

from bridge.mt5.types import SymbolInfo


def lots_to_mt5_volume(lots: float, symbol_info: SymbolInfo) -> float:
    if symbol_info.volume_step <= 0:
        raise ValueError("invalid volume_step")
    steps = round(lots / symbol_info.volume_step)
    volume = steps * symbol_info.volume_step
    volume = max(symbol_info.volume_min, min(volume, symbol_info.volume_max))
    return volume
