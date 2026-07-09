from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent
from core.symbol_registry import max_spread_for


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    limit = max_spread_for(intent.symbol, ctx.settings)
    if ctx.symbol_info.spread > limit:
        return RiskVerdict(status="VETO", reason=f"spread_{ctx.symbol_info.spread}")
    return RiskVerdict(status="APPROVE", reason="spread_ok")
