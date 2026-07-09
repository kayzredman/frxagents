from __future__ import annotations

HALT_KEY = "frx:halt"
HALT_MANUAL_KEY = "frx:halt:manual"
HALT_REASON_KEY = "frx:halt:reason"
FAILURES_KEY = "frx:mt5:failures"
OK_STREAK_KEY = "frx:halt:ok_streak"
DRIFT_STREAK_KEY = "frx:reconciliation:drift_streak"


def is_manual_halt(rds) -> bool:
    return rds.get(HALT_MANUAL_KEY) == "true"


def is_halted(rds) -> bool:
    return rds.get(HALT_KEY) == "true"


def engage_manual_halt(rds) -> None:
    rds.set(HALT_MANUAL_KEY, "true")
    rds.set(HALT_KEY, "true")
    rds.set(HALT_REASON_KEY, "manual")


def engage_auto_halt(rds, reason: str) -> bool:
    """Set auto halt unless operator engaged manual halt. Returns True if halt set."""
    if is_manual_halt(rds):
        return False
    rds.set(HALT_KEY, "true")
    rds.set(HALT_REASON_KEY, reason)
    rds.set(OK_STREAK_KEY, "0")
    return True


def clear_halt(rds, *, manual: bool = False) -> bool:
    """Clear halt. Manual clears require manual=True when frx:halt:manual is set."""
    if is_manual_halt(rds) and not manual:
        return False
    rds.set(HALT_KEY, "false")
    rds.set(FAILURES_KEY, "0")
    rds.set(OK_STREAK_KEY, "0")
    if manual:
        rds.delete(HALT_MANUAL_KEY)
    rds.delete(HALT_REASON_KEY)
    return True


def can_auto_recover(rds) -> bool:
    if is_manual_halt(rds) or not is_halted(rds):
        return False
    reason = rds.get(HALT_REASON_KEY) or ""
    return reason not in ("", "manual")


def record_ok_streak(rds) -> int:
    streak = int(rds.get(OK_STREAK_KEY) or 0) + 1
    rds.set(OK_STREAK_KEY, str(streak))
    return streak


def reset_ok_streak(rds) -> None:
    rds.set(OK_STREAK_KEY, "0")


def try_auto_recover(rds, required_ok: int) -> bool:
    if not can_auto_recover(rds):
        return False
    streak = int(rds.get(OK_STREAK_KEY) or 0)
    if streak >= required_ok:
        clear_halt(rds)
        return True
    return False


async def ais_manual_halt(rds) -> bool:
    return await rds.get(HALT_MANUAL_KEY) == "true"


async def aengage_auto_halt(rds, reason: str) -> bool:
    if await ais_manual_halt(rds):
        return False
    await rds.set(HALT_KEY, "true")
    await rds.set(HALT_REASON_KEY, reason)
    await rds.set(OK_STREAK_KEY, "0")
    return True


async def aclear_halt(rds, *, manual: bool = False) -> bool:
    if await ais_manual_halt(rds) and not manual:
        return False
    await rds.set(HALT_KEY, "false")
    await rds.set(FAILURES_KEY, "0")
    await rds.set(OK_STREAK_KEY, "0")
    if manual:
        await rds.delete(HALT_MANUAL_KEY)
    await rds.delete(HALT_REASON_KEY)
    return True


async def acan_auto_recover(rds) -> bool:
    if await ais_manual_halt(rds):
        return False
    if await rds.get(HALT_KEY) != "true":
        return False
    reason = await rds.get(HALT_REASON_KEY) or ""
    return reason not in ("", "manual")


async def arecord_ok_streak(rds) -> int:
    streak = int(await rds.get(OK_STREAK_KEY) or 0) + 1
    await rds.set(OK_STREAK_KEY, str(streak))
    return streak


async def areset_ok_streak(rds) -> None:
    await rds.set(OK_STREAK_KEY, "0")


async def atry_auto_recover(rds, required_ok: int) -> bool:
    if not await acan_auto_recover(rds):
        return False
    streak = int(await rds.get(OK_STREAK_KEY) or 0)
    if streak >= required_ok:
        await aclear_halt(rds)
        return True
    return False
