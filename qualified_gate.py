"""
TrendGuard AI — QUALIFIED Signal Safety Gate

Pipeline:

    QUALIFIED signal
        ↓
    account validation
        ↓
    broker metadata
        ↓
    risk-engine quantity
        ↓
    actual MT5 margin
        ↓
    MT5 order_check()
        ↓
    READY

This module does NOT place orders.

IMPORTANT:
    order_send() must never be called from this module.
"""

from __future__ import annotations

import logging

from dataclasses import dataclass, field
from typing import Any, Optional

from broker_adapter import MetaTrader5Adapter
from risk_engine import (
    validate_trade,
)


logger = logging.getLogger(
    "qualified_gate"
)


# ============================================================
# CONFIGURATION
# ============================================================

MIN_QUALIFIED_CONFIDENCE = 75.0

DEFAULT_RISK_PERCENT = 1.0

MIN_SUPPORTED_BALANCE = 10.0


# ============================================================
# RESULT
# ============================================================

@dataclass
class QualifiedGateResult:

    passed: bool

    reason: str

    confidence: float = 0.0

    pair: str = ""

    direction: str = ""

    balance: float = 0.0

    risk_percent: float = 0.0

    risk_amount: float = 0.0

    quantity: float = 0.0

    notional: float = 0.0

    estimated_margin: float = 0.0

    mt5_order_check_passed: bool = False

    mt5_retcode: Optional[int] = None

    mt5_comment: str = ""

    warnings: list[str] = field(
        default_factory=list
    )

    metadata: dict[str, Any] = field(
        default_factory=dict
    )


# ============================================================
# SAFE SIGNAL VALUE
# ============================================================

def _float_attr(
    signal: Any,
    name: str,
) -> float:

    try:

        return float(
            getattr(
                signal,
                name,
                0.0,
            )
            or 0.0
        )

    except Exception:

        return 0.0


def _str_attr(
    signal: Any,
    name: str,
) -> str:

    try:

        return str(
            getattr(
                signal,
                name,
                "",
            )
            or ""
        ).strip()

    except Exception:

        return ""


def _bool_attr(
    signal: Any,
    name: str,
) -> bool:

    try:

        return bool(
            getattr(
                signal,
                name,
                False,
            )
        )

    except Exception:

        return False


def _int_attr(
    signal: Any,
    name: str,
) -> int:

    try:

        return int(
            getattr(
                signal,
                name,
                0,
            )
            or 0
        )

    except Exception:

        return 0


# ============================================================
# QUALIFIED GATE
# ============================================================

def validate_qualified_signal(
    signal: Any,
    adapter: MetaTrader5Adapter,
    balance: float,
    account_currency: str = "USD",
    risk_percent: float = DEFAULT_RISK_PERCENT,
) -> QualifiedGateResult:
    """
    Validate a strategy-qualified signal against the live
    MT5 account and broker.

    IMPORTANT:

        `balance` and `account_currency` remain accepted for
        compatibility with the existing caller.

        However, once the MT5 account is successfully read,
        the live MT5 account values become authoritative.

    This function performs validation only.

    It must never call order_send().
    """

    # ========================================================
    # 0. SIGNAL SAFETY
    # ========================================================

    if signal is None:

        return QualifiedGateResult(
            passed=False,
            reason="Qualified gate received a None signal.",
        )

    pair = _str_attr(
        signal,
        "pair",
    ).upper()

    direction = _str_attr(
        signal,
        "direction",
    ).upper()

    confidence = _float_attr(
        signal,
        "confidence",
    )

    confluence = _int_attr(
        signal,
        "confluence",
    )

    no_trade = _bool_attr(
        signal,
        "no_trade",
    )

    result = QualifiedGateResult(
        passed=False,
        reason="",
        confidence=confidence,
        pair=pair,
        direction=direction,
        balance=float(
            balance or 0.0
        ),
        risk_percent=float(
            risk_percent
        ),
    )

    result.metadata[
        "strategy_confluence"
    ] = confluence

    # ========================================================
    # 1. BASIC QUALIFICATION
    # ========================================================

    if confidence < MIN_QUALIFIED_CONFIDENCE:

        result.reason = (
            f"Confidence {confidence:.0f}% "
            f"is below the "
            f"{MIN_QUALIFIED_CONFIDENCE:.0f}% "
            "qualified threshold."
        )

        return result

    if no_trade:

        result.reason = (
            "Signal still has an active "
            "no-trade condition."
        )

        return result

    if not pair:

        result.reason = (
            "Signal pair is missing."
        )

        return result

    if direction not in (
        "BUY",
        "SELL",
    ):

        result.reason = (
            "Signal direction must be BUY or SELL."
        )

        return result

    # ========================================================
    # 2. LIVE MT5 ACCOUNT
    # ========================================================

    try:

        account = (
            adapter.get_account()
        )

    except Exception as exc:

        result.reason = (
            f"Could not read MT5 account: {exc}"
        )

        return result

    # --------------------------------------------------------
    # The live MT5 account is authoritative.
    # --------------------------------------------------------

    try:

        live_balance = float(
            account.balance
        )

    except Exception:

        live_balance = 0.0

    result.balance = (
        live_balance
    )

    result.metadata[
        "mt5_account_currency"
    ] = str(
        getattr(
            account,
            "currency",
            "",
        )
        or ""
    )

    result.metadata[
        "mt5_account_type"
    ] = getattr(
        account,
        "account_type",
        None,
    )

    result.metadata[
        "mt5_login"
    ] = getattr(
        account,
        "login",
        None,
    )

    result.metadata[
        "mt5_server"
    ] = getattr(
        account,
        "server",
        None,
    )

    # --------------------------------------------------------
    # Actual account currency wins over caller-provided value.
    # --------------------------------------------------------

    live_account_currency = str(
        getattr(
            account,
            "currency",
            "",
        )
        or ""
    ).strip().upper()

    if live_account_currency:

        effective_account_currency = (
            live_account_currency
        )

    else:

        effective_account_currency = str(
            account_currency
            or ""
        ).strip().upper()

    result.metadata[
        "risk_engine_account_currency"
    ] = effective_account_currency

    # --------------------------------------------------------
    # Actual free margin
    # --------------------------------------------------------

    try:

        free_margin = float(
            account.margin_free
        )

    except Exception:

        free_margin = 0.0

    result.metadata[
        "mt5_free_margin"
    ] = free_margin

    if live_balance < MIN_SUPPORTED_BALANCE:

        result.reason = (
            "Account balance is below "
            f"the minimum supported balance of "
            f"{MIN_SUPPORTED_BALANCE:.2f}."
        )

        return result

    if free_margin <= 0:

        result.reason = (
            "MT5 account has no available free margin."
        )

        return result

    # ========================================================
    # 3. BROKER SYMBOL
    # ========================================================

    try:

        broker = (
            adapter.get_symbol_info(
                pair
            )
        )

        tick = (
            adapter.get_tick(
                pair
            )
        )

    except Exception as exc:

        result.reason = (
            f"Could not read broker data: {exc}"
        )

        return result

    broker_symbol = str(
        getattr(
            broker,
            "symbol",
            "",
        )
        or ""
    ).strip()

    if not broker_symbol:

        result.reason = (
            "MT5 broker returned an empty symbol."
        )

        return result

    result.metadata[
        "broker_symbol"
    ] = broker_symbol

    result.metadata[
        "bid"
    ] = getattr(
        tick,
        "bid",
        None,
    )

    result.metadata[
        "ask"
    ] = getattr(
        tick,
        "ask",
        None,
    )

    result.metadata[
        "broker_min_quantity"
    ] = getattr(
        broker,
        "min_quantity",
        None,
    )

    result.metadata[
        "broker_quantity_step"
    ] = getattr(
        broker,
        "quantity_step",
        None,
    )

    result.metadata[
        "asset_model"
    ] = getattr(
        broker,
        "asset_model",
        None,
    )

    # ========================================================
    # 4. RISK ENGINE
    # ========================================================

    try:

        decision = validate_trade(
            signal=signal,
            balance=live_balance,
            risk_percent=risk_percent,
            account_currency=effective_account_currency,
            broker=broker,
        )

    except Exception as exc:

        result.reason = (
            f"Risk engine failed: {exc}"
        )

        return result

    result.risk_percent = float(
        getattr(
            decision,
            "risk_percent",
            risk_percent,
        )
        or risk_percent
    )

    result.risk_amount = float(
        getattr(
            decision,
            "risk_amount",
            0.0,
        )
        or 0.0
    )

    result.quantity = float(
        getattr(
            decision,
            "quantity",
            0.0,
        )
        or 0.0
    )

    result.notional = float(
        getattr(
            decision,
            "notional",
            0.0,
        )
        or 0.0
    )

    result.warnings = list(
        getattr(
            decision,
            "warnings",
            [],
        )
        or []
    )

    result.metadata[
        "risk_engine_allowed"
    ] = bool(
        getattr(
            decision,
            "allowed",
            False,
        )
    )

    result.metadata[
        "risk_engine_reason"
    ] = getattr(
        decision,
        "reason",
        "",
    )

    if not getattr(
        decision,
        "allowed",
        False,
    ):

        result.reason = (
            getattr(
                decision,
                "reason",
                None,
            )
            or
            "Risk engine rejected the signal."
        )

        return result

    # ========================================================
    # 5. EXECUTABLE QUANTITY
    # ========================================================

    if result.quantity <= 0:

        result.reason = (
            "Risk engine returned zero executable quantity."
        )

        return result

    result.metadata[
        "risk_engine_quantity"
    ] = result.quantity

    # --------------------------------------------------------
    # Broker minimum / step sanity.
    #
    # The risk engine remains the quantity authority for now,
    # while broker metadata is used to prevent obviously
    # invalid quantities from reaching order_check().
    # --------------------------------------------------------

    try:

        minimum_quantity = float(
            getattr(
                broker,
                "min_quantity",
                0.0,
            )
            or 0.0
        )

    except Exception:

        minimum_quantity = 0.0

    if (
        minimum_quantity > 0
        and result.quantity < minimum_quantity
    ):

        result.reason = (
            "Risk-engine quantity is below "
            "the broker minimum quantity."
        )

        result.metadata[
            "required_min_quantity"
        ] = minimum_quantity

        return result

    # ========================================================
    # 6. ACTUAL MT5 MARGIN
    # ========================================================

    try:

        tick_price = (
            float(
                getattr(
                    tick,
                    "ask",
                    0.0,
                )
                or 0.0
            )
            if direction == "BUY"
            else
            float(
                getattr(
                    tick,
                    "bid",
                    0.0,
                )
                or 0.0
            )
        )

    except Exception:

        tick_price = 0.0

    if tick_price <= 0:

        result.reason = (
            "MT5 returned an invalid executable market price."
        )

        return result

    result.metadata[
        "mt5_margin_price"
    ] = tick_price

    try:

        actual_margin = (
            adapter.estimate_margin(
                symbol=broker_symbol,
                side=direction,
                quantity=result.quantity,
                price=tick_price,
            )
        )

    except Exception as exc:

        result.reason = (
            f"Could not calculate actual MT5 margin: {exc}"
        )

        return result

    try:

        result.estimated_margin = float(
            actual_margin
        )

    except Exception:

        result.estimated_margin = 0.0

    result.metadata[
        "margin_source"
    ] = "mt5"

    result.metadata[
        "actual_mt5_margin"
    ] = result.estimated_margin

    if result.estimated_margin < 0:

        result.reason = (
            "MT5 returned an invalid negative margin requirement."
        )

        return result

    # --------------------------------------------------------
    # Margin must fit free margin.
    # --------------------------------------------------------

    if (
        result.estimated_margin
        > free_margin
    ):

        result.reason = (
            "Actual MT5 margin requirement "
            "exceeds available free margin."
        )

        return result

    # ========================================================
    # 7. SIGNAL PRICES
    # ========================================================

    entry = _float_attr(
        signal,
        "entry",
    )

    sl = _float_attr(
        signal,
        "sl",
    )

    tp1 = _float_attr(
        signal,
        "tp1",
    )

    if entry <= 0:

        result.reason = (
            "Signal entry price is invalid."
        )

        return result

    if sl <= 0:

        result.reason = (
            "Signal stop loss is invalid."
        )

        return result

    if tp1 <= 0:

        result.reason = (
            "Signal TP1 is invalid."
        )

        return result

    result.metadata[
        "signal_entry"
    ] = entry

    result.metadata[
        "signal_stop_loss"
    ] = sl

    result.metadata[
        "signal_take_profit"
    ] = tp1

    # ========================================================
    # 8. MT5 ORDER CHECK
    # ========================================================

    try:

        check = (
            adapter.check_market_order(
                symbol=broker_symbol,
                side=direction,
                quantity=result.quantity,
                stop_loss=sl,
                take_profit=tp1,
                deviation=20,
                magic=734200,
                comment=(
                    "TrendGuard qualified check"
                ),
            )
        )

    except Exception as exc:

        result.reason = (
            f"MT5 order_check failed: {exc}"
        )

        return result

    if not isinstance(
        check,
        dict,
    ):

        result.reason = (
            "MT5 order_check returned an invalid response."
        )

        return result

    retcode = check.get(
        "retcode"
    )

    try:

        result.mt5_retcode = (
            int(retcode)
            if retcode is not None
            else None
        )

    except (TypeError, ValueError):

        result.mt5_retcode = None

    result.mt5_comment = str(
        check.get(
            "comment",
            "",
        )
        or ""
    )

    result.metadata[
        "mt5_checked_symbol"
    ] = check.get(
        "checked_symbol"
    )

    result.metadata[
        "mt5_checked_volume"
    ] = check.get(
        "checked_volume"
    )

    result.metadata[
        "mt5_checked_price"
    ] = check.get(
        "checked_price"
    )

    result.metadata[
        "mt5_filling_mode"
    ] = check.get(
        "checked_filling_mode"
    )

    result.metadata[
        "mt5_order_check_response"
    ] = check

    # --------------------------------------------------------
    # MT5 order_check success.
    #
    # The adapter should normalize the MT5 response so that
    # successful order_check() is represented by retcode 0.
    # --------------------------------------------------------

    if result.mt5_retcode != 0:

        result.reason = (
            "MT5 order_check rejected "
            f"the qualified signal: "
            f"{result.mt5_comment}"
        )

        return result

    # ========================================================
    # 9. PASSED
    # ========================================================

    result.passed = True

    result.mt5_order_check_passed = True

    result.reason = (
        "Qualified signal passed "
        "risk, margin, and MT5 order_check."
    )

    logger.info(
        "QUALIFIED GATE PASSED — "
        "%s %s %.0f%% qty=%.6f margin=%.2f",
        pair,
        direction,
        confidence,
        result.quantity,
        result.estimated_margin,
    )

    return result