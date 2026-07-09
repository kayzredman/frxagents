from datetime import datetime, timezone

from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    hour = datetime.now(timezone.utc).hour
    if hour < 7 or hour >= 20:
        return RiskVerdict(status="VETO", reason="outside_session")
    return RiskVerdict(status="APPROVE", reason="session_ok")
