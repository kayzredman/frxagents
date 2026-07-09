from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    import redis as redis_sync

    from core.cooldown_sync import is_symbol_paused_sync

    rds = redis_sync.from_url(ctx.settings.redis_url, decode_responses=True)
    if is_symbol_paused_sync(rds, intent.symbol):
        return RiskVerdict(status="VETO", reason="symbol_cooldown")
    return RiskVerdict(status="APPROVE", reason="cooldown_ok")
