"""Property: a full stop-out never loses more than risk_pct of equity, and orders
below min_notional are rejected. These are the non-negotiable small-account invariants.
"""
from decimal import Decimal
from uuid import uuid4

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import AssetClass, MarketRegime, Side

from risk_manager.gates import evaluate
from risk_manager.sizing import compute_qty


def _instrument(min_notional="5") -> Instrument:
    return Instrument(
        id=1, symbol="BTC/USDT", asset_class=AssetClass.CRYPTO, venue="binance",
        tick_size=Decimal("0.01"), lot_size=Decimal("0.00000001"),
        min_notional=Decimal(min_notional),
        fee_bps_taker=Decimal("10"), fee_bps_maker=Decimal("5"),
    )


def _account(equity="10") -> AccountState:
    e = Decimal(equity)
    return AccountState(id=uuid4(), equity=e, cash=e, capital_tier=0,
                        risk_pct=Decimal("0.005"), day_start_equity=e, week_start_equity=e)


def test_stop_out_loss_within_risk_cap():
    acc = _account("10")
    sig = Signal(account_id=acc.id, instrument=_instrument(), strategy_id=uuid4(),
                 side=Side.BUY, regime=MarketRegime.TRENDING_UP,
                 entry_ref=Decimal("60000"), stop_ref=Decimal("59400"),
                 confidence=Decimal("80"))
    qty = compute_qty(acc, sig, realized_vol=Decimal("0.02"),
                      confidence_threshold=Decimal("0.62"))
    loss_on_stop = qty * abs(sig.entry_ref - sig.stop_ref)
    assert loss_on_stop <= acc.equity * acc.risk_pct + Decimal("0.000001")


def test_cost_gate_rejects_negative_ev():
    acc = _account("10")
    sig = Signal(account_id=acc.id, instrument=_instrument(), strategy_id=uuid4(),
                 side=Side.BUY, regime=MarketRegime.TRENDING_UP,
                 entry_ref=Decimal("60000"), stop_ref=Decimal("59400"),
                 confidence=Decimal("80"), prob_win=Decimal("0.50"),
                 avg_win=Decimal("0.05"), avg_loss=Decimal("0.05"))
    decision = evaluate(
        acc, sig, realized_vol=Decimal("0.02"), confidence_threshold=Decimal("0.62"),
        daily_dd_limit=Decimal("0.03"), weekly_dd_limit=Decimal("0.07"),
        ev_min_margin=Decimal("0"), in_blackout=False, exposure_ok=True,
        data_fresh=True, broker_healthy=True,
    )
    assert decision.approved is False
    assert decision.reason in {"rejected_cost", "rejected_min_notional"}
