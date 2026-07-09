from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    s = ctx.settings
    equity = float(ctx.account.get("equity", 0))
    if ctx.day_start_equity > 0:
        daily_loss_pct = (ctx.day_start_equity - equity) / ctx.day_start_equity * 100
        if daily_loss_pct >= s.max_daily_loss_pct:
            return RiskVerdict(status="VETO", reason=f"daily_loss_{daily_loss_pct:.2f}pct")
    if ctx.peak_equity > 0:
        dd_pct = (ctx.peak_equity - equity) / ctx.peak_equity * 100
        if dd_pct >= s.max_account_drawdown_pct:
            return RiskVerdict(status="VETO", reason=f"account_drawdown_{dd_pct:.2f}pct")
    return RiskVerdict(status="APPROVE", reason="drawdown_ok")
