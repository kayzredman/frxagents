from services.portfolio.engine import has_usd_correlated_position
from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    if has_usd_correlated_position(ctx.positions, ctx.settings.magic_number, intent.symbol):
        return RiskVerdict(status="VETO", reason="usd_correlation_cap")
    return RiskVerdict(status="APPROVE", reason="correlation_ok")
