from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    s = ctx.settings
    magic = s.magic_number
    ours = [p for p in ctx.positions if p.get("magic") == magic]
    if len(ours) >= s.max_positions:
        return RiskVerdict(status="VETO", reason="max_positions")
    if any(p.get("symbol") == intent.symbol for p in ours):
        return RiskVerdict(status="VETO", reason="duplicate_symbol")
    return RiskVerdict(status="APPROVE", reason="exposure_ok")
