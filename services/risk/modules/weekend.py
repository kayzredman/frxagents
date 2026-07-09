from datetime import datetime, timezone

from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    if intent.symbol not in ctx.settings.weekend_close_symbol_set:
        return RiskVerdict(status="APPROVE", reason="weekend_rule_off")
    now = datetime.now(timezone.utc)
    if now.weekday() == 4 and now.hour >= 21:
        return RiskVerdict(status="VETO", reason="weekend_close_window")
    return RiskVerdict(status="APPROVE", reason="weekend_ok")
