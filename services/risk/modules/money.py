from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent
from bridge.mt5.volume import lots_to_mt5_volume


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    equity = float(ctx.account.get("equity", 0))
    if equity <= 0 or intent.sl_distance <= 0:
        return RiskVerdict(status="VETO", reason="invalid_sizing_inputs")

    risk_amount = equity * (ctx.settings.max_daily_loss_pct / 100) * 0.33
    risk_per_lot = intent.sl_distance * ctx.symbol_info.trade_contract_size
    if risk_per_lot <= 0:
        return RiskVerdict(status="VETO", reason="invalid_risk_per_lot")

    lots = max(ctx.symbol_info.volume_min, min(risk_amount / risk_per_lot, 0.1))
    volume = lots_to_mt5_volume(lots, ctx.symbol_info)
    if volume < ctx.symbol_info.volume_min:
        return RiskVerdict(status="VETO", reason="size_too_small")

    if intent.tp_distance / intent.sl_distance < 1.5:
        return RiskVerdict(status="VETO", reason="rr_below_1_5")

    return RiskVerdict(status="APPROVE", reason="money_ok", lots=lots)
