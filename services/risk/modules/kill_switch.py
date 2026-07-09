from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    if ctx.halted:
        return RiskVerdict(status="VETO", reason="halted")
    return RiskVerdict(status="APPROVE", reason="kill_switch_ok")
