from __future__ import annotations

from core.models import Bar


def ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0 or not values:
        return []
    k = 2 / (period + 1)
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def atr(bars: list[Bar], period: int = 14) -> list[float | None]:
    if len(bars) < 2:
        return [None] * len(bars)
    trs: list[float] = []
    for i, bar in enumerate(bars):
        if i == 0:
            trs.append(bar.high - bar.low)
        else:
            prev = bars[i - 1]
            trs.append(max(bar.high - bar.low, abs(bar.high - prev.close), abs(bar.low - prev.close)))
    return ema(trs, period)


def adx(bars: list[Bar], period: int = 14) -> list[float | None]:
    if len(bars) < period + 1:
        return [None] * len(bars)

    plus_dm: list[float] = [0.0]
    minus_dm: list[float] = [0.0]
    tr_list: list[float] = [bars[0].high - bars[0].low]

    for i in range(1, len(bars)):
        up = bars[i].high - bars[i - 1].high
        down = bars[i - 1].low - bars[i].low
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        tr_list.append(
            max(
                bars[i].high - bars[i].low,
                abs(bars[i].high - bars[i - 1].close),
                abs(bars[i].low - bars[i - 1].close),
            )
        )

    smooth_tr = _wilder_smooth(tr_list, period)
    smooth_plus = _wilder_smooth(plus_dm, period)
    smooth_minus = _wilder_smooth(minus_dm, period)

    dx_vals: list[float | None] = [None] * len(bars)
    for i in range(len(bars)):
        if smooth_tr[i] is None or smooth_tr[i] == 0:
            continue
        plus_di = 100 * (smooth_plus[i] or 0) / smooth_tr[i]
        minus_di = 100 * (smooth_minus[i] or 0) / smooth_tr[i]
        denom = plus_di + minus_di
        if denom == 0:
            continue
        dx_vals[i] = 100 * abs(plus_di - minus_di) / denom

    dx_numbers = [v if v is not None else 0.0 for v in dx_vals]
    return _wilder_smooth(dx_numbers, period)


def _wilder_smooth(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    first = sum(values[:period]) / period
    out[period - 1] = first
    prev = first
    for i in range(period, len(values)):
        prev = (prev * (period - 1) + values[i]) / period
        out[i] = prev
    return out


def last_valid(series: list[float | None]) -> float | None:
    for v in reversed(series):
        if v is not None:
            return v
    return None
