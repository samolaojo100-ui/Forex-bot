"""
TrendGuard AI — Account-Aware Risk Engine

Purpose
-------
Validate whether a generated signal is executable for a
specific account while keeping monetary risk within limits.

This module does NOT:
    - generate signals
    - place orders
    - connect to MetaTrader
    - submit order requests

It answers:

    "Given this signal, account, and broker specification,
     what position size can safely be traded?"

Risk models
-----------
1. TICK model
   Uses:
       tick_size
       tick_value

2. LINEAR model
   Uses:
       stop distance
       contract size

Broker-specific margin can be supplied through
margin_calculator.
"""

from __future__ import annotations

import logging

from dataclasses import dataclass, field

from typing import (
    Any,
    Callable,
    Dict,
    Optional,
)


logger = logging.getLogger(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

MIN_ACCOUNT_BALANCE = 10.0

DEFAULT_RISK_PERCENT = 1.0

MAX_RISK_PERCENT = 5.0

DEFAULT_LEVERAGE = 100.0


# ============================================================
# TYPE ALIASES
# ============================================================

MarginCalculator = Callable[
    [str, str, float, float],
    float,
]


# ============================================================
# BROKER SYMBOL INFORMATION
# ============================================================

@dataclass
class BrokerSymbolInfo:
    """
    Broker-specific trading constraints.

    For Forex and many CFDs, tick_size and tick_value are
    preferred for monetary risk calculations.

    For linear instruments such as many crypto products,
    asset_model='LINEAR' can be used.
    """

    symbol: str

    # --------------------------------------------------------
    # Position constraints
    # --------------------------------------------------------

    min_quantity: float = 0.0

    max_quantity: float = 0.0

    quantity_step: float = 0.0

    # --------------------------------------------------------
    # Tick model
    # --------------------------------------------------------

    tick_size: float = 0.0

    tick_value: float = 0.0

    # --------------------------------------------------------
    # Linear model
    # --------------------------------------------------------

    contract_size: float = 1.0

    # --------------------------------------------------------
    # Margin
    # --------------------------------------------------------

    leverage: float = DEFAULT_LEVERAGE

    margin_rate: float = 0.0

    # --------------------------------------------------------
    # Notional limits
    # --------------------------------------------------------

    min_notional: float = 0.0

    max_notional: float = 0.0

    # --------------------------------------------------------
    # Trading status
    # --------------------------------------------------------

    enabled: bool = True

    # TICK or LINEAR
    asset_model: str = "AUTO"

    # Any additional broker metadata.
    extra: Dict[str, Any] = field(
        default_factory=dict
    )


# ============================================================
# RISK DECISION
# ============================================================

@dataclass
class RiskDecision:
    """
    Final result of account-aware risk validation.
    """

    allowed: bool

    reason: str = ""

    warnings: list[str] = field(
        default_factory=list
    )

    balance: float = 0.0

    risk_percent: float = 0.0

    risk_amount: float = 0.0

    entry: float = 0.0

    stop_loss: float = 0.0

    stop_distance: float = 0.0

    quantity: float = 0.0

    notional: float = 0.0

    estimated_margin: float = 0.0

    max_allowed_quantity: float = 0.0

    account_currency: str = "USD"

    symbol: str = ""

    side: str = ""

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )


# ============================================================
# SAFE NUMERIC HELPERS
# ============================================================

def _float(
    value: Any,
    default: float = 0.0,
) -> float:

    try:

        result = float(
            value
        )

        if result == result:
            return result

    except (
        TypeError,
        ValueError,
    ):
        pass

    return default


def _positive(
    value: Any,
    default: float = 0.0,
) -> float:

    result = _float(
        value,
        default,
    )

    if result > 0:
        return result

    return default


# ============================================================
# SIGNAL HELPERS
# ============================================================

def _signal_value(
    signal: Any,
    name: str,
    default: float = 0.0,
) -> float:

    try:

        if isinstance(
            signal,
            dict,
        ):

            value = signal.get(
                name,
                default,
            )

        else:

            value = getattr(
                signal,
                name,
                default,
            )

        return _float(
            value,
            default,
        )

    except Exception:

        return default


def _signal_text(
    signal: Any,
    name: str,
    default: str = "",
) -> str:

    try:

        if isinstance(
            signal,
            dict,
        ):

            return str(
                signal.get(
                    name,
                    default,
                )
            )

        return str(
            getattr(
                signal,
                name,
                default,
            )
        )

    except Exception:

        return default


# ============================================================
# ACCOUNT VALIDATION
# ============================================================

def validate_account_balance(
    balance: float,
    minimum_balance: float = MIN_ACCOUNT_BALANCE,
) -> tuple[bool, str]:

    balance = _float(
        balance,
        0.0,
    )

    if balance <= 0:

        return (
            False,
            "Account balance is missing or invalid.",
        )

    if balance < minimum_balance:

        return (
            False,
            (
                f"Minimum supported account balance "
                f"is ${minimum_balance:.2f}."
            ),
        )

    return True, ""


# ============================================================
# RISK PERCENT
# ============================================================

def normalize_risk_percent(
    risk_percent: Optional[float],
    default: float = DEFAULT_RISK_PERCENT,
) -> float:

    if risk_percent is None:

        value = default

    else:

        value = _float(
            risk_percent,
            default,
        )

    return max(
        0.0,
        min(
            MAX_RISK_PERCENT,
            value,
        ),
    )


# ============================================================
# STOP DISTANCE
# ============================================================

def calculate_stop_distance(
    entry: float,
    stop_loss: float,
) -> float:

    entry = _float(
        entry,
        0.0,
    )

    stop_loss = _float(
        stop_loss,
        0.0,
    )

    if (
        entry <= 0
        or stop_loss <= 0
    ):

        return 0.0

    return abs(
        entry - stop_loss
    )


# ============================================================
# STOP LOCATION
# ============================================================

def validate_stop_direction(
    direction: str,
    entry: float,
    stop_loss: float,
) -> tuple[bool, str]:

    direction = str(
        direction
    ).upper()

    entry = _float(
        entry,
        0.0,
    )

    stop_loss = _float(
        stop_loss,
        0.0,
    )

    if direction == "BUY":

        if stop_loss >= entry:

            return (
                False,
                "BUY stop-loss must be below entry.",
            )

    elif direction == "SELL":

        if stop_loss <= entry:

            return (
                False,
                "SELL stop-loss must be above entry.",
            )

    else:

        return (
            False,
            "Signal direction must be BUY or SELL.",
        )

    return True, ""


# ============================================================
# QUANTITY ROUNDING
# ============================================================

def floor_to_step(
    quantity: float,
    step: float,
) -> float:

    quantity = _positive(
        quantity,
        0.0,
    )

    step = _positive(
        step,
        0.0,
    )

    if quantity <= 0:
        return 0.0

    if step <= 0:
        return quantity

    steps = int(
        quantity / step
    )

    return steps * step


# ============================================================
# TICK-BASED POSITION SIZING
# ============================================================

def quantity_from_tick_value(
    risk_amount: float,
    stop_distance: float,
    tick_size: float,
    tick_value: float,
) -> float:
    """
    Position size from broker monetary tick information.

    stop_ticks =
        stop_distance / tick_size

    loss_per_quantity =
        stop_ticks * tick_value

    quantity =
        risk_amount / loss_per_quantity
    """

    risk_amount = _positive(
        risk_amount,
        0.0,
    )

    stop_distance = _positive(
        stop_distance,
        0.0,
    )

    tick_size = _positive(
        tick_size,
        0.0,
    )

    tick_value = _positive(
        tick_value,
        0.0,
    )

    if (
        risk_amount <= 0
        or stop_distance <= 0
        or tick_size <= 0
        or tick_value <= 0
    ):

        return 0.0

    stop_ticks = (
        stop_distance
        / tick_size
    )

    if stop_ticks <= 0:
        return 0.0

    loss_per_quantity = (
        stop_ticks
        * tick_value
    )

    if loss_per_quantity <= 0:
        return 0.0

    return (
        risk_amount
        / loss_per_quantity
    )


# ============================================================
# LINEAR POSITION SIZING
# ============================================================

def quantity_from_price_distance(
    risk_amount: float,
    stop_distance: float,
    contract_size: float = 1.0,
) -> float:
    """
    Generic linear-instrument sizing.
    """

    risk_amount = _positive(
        risk_amount,
        0.0,
    )

    stop_distance = _positive(
        stop_distance,
        0.0,
    )

    contract_size = _positive(
        contract_size,
        1.0,
    )

    if (
        risk_amount <= 0
        or stop_distance <= 0
    ):

        return 0.0

    loss_per_quantity = (
        stop_distance
        * contract_size
    )

    if loss_per_quantity <= 0:
        return 0.0

    return (
        risk_amount
        / loss_per_quantity
    )


# ============================================================
# STOP-LOSS MONEY ESTIMATE
# ============================================================

def estimate_stop_loss_money(
    quantity: float,
    stop_distance: float,
    broker: BrokerSymbolInfo,
) -> float:
    """
    Estimate maximum loss at stop.

    Uses broker tick information when available.
    """

    quantity = _positive(
        quantity,
        0.0,
    )

    stop_distance = _positive(
        stop_distance,
        0.0,
    )

    if (
        quantity <= 0
        or stop_distance <= 0
    ):

        return 0.0

    model = str(
        broker.asset_model
    ).upper()

    if (
        model != "LINEAR"
        and broker.tick_size > 0
        and broker.tick_value > 0
    ):

        ticks = (
            stop_distance
            / broker.tick_size
        )

        return (
            quantity
            * ticks
            * broker.tick_value
        )

    return (
        quantity
        * stop_distance
        * _positive(
            broker.contract_size,
            1.0,
        )
    )


# ============================================================
# BROKER QUANTITY CONSTRAINTS
# ============================================================

def apply_quantity_constraints(
    quantity: float,
    broker: Optional[BrokerSymbolInfo],
) -> tuple[float, list[str]]:

    warnings: list[str] = []

    quantity = _positive(
        quantity,
        0.0,
    )

    if broker is None:

        return (
            quantity,
            warnings,
        )

    if not broker.enabled:

        return (
            0.0,
            [
                "Broker symbol is disabled."
            ],
        )

    if broker.quantity_step > 0:

        quantity = floor_to_step(
            quantity,
            broker.quantity_step,
        )

    if (
        broker.max_quantity > 0
        and quantity > broker.max_quantity
    ):

        quantity = floor_to_step(
            broker.max_quantity,
            broker.quantity_step,
        )

        warnings.append(
            "Quantity capped at broker maximum."
        )

    return (
        quantity,
        warnings,
    )


# ============================================================
# NOTIONAL
# ============================================================

def calculate_notional(
    entry: float,
    quantity: float,
    contract_size: float = 1.0,
) -> float:

    return (
        _positive(entry)
        * _positive(quantity)
        * _positive(
            contract_size,
            1.0,
        )
    )


# ============================================================
# APPROXIMATE MARGIN
# ============================================================

def calculate_estimated_margin(
    notional: float,
    broker: Optional[BrokerSymbolInfo],
) -> float:

    notional = _positive(
        notional,
        0.0,
    )

    if (
        broker is None
        or notional <= 0
    ):

        return 0.0

    margin_rate = _positive(
        broker.margin_rate,
        0.0,
    )

    if margin_rate > 0:

        return (
            notional
            * margin_rate
        )

    leverage = _positive(
        broker.leverage,
        0.0,
    )

    if leverage > 0:

        return (
            notional
            / leverage
        )

    return 0.0


# ============================================================
# APPROXIMATE MAX MARGIN QUANTITY
# ============================================================

def max_quantity_from_margin(
    balance: float,
    entry: float,
    broker: Optional[BrokerSymbolInfo],
) -> float:

    if broker is None:
        return 0.0

    balance = _positive(
        balance,
        0.0,
    )

    entry = _positive(
        entry,
        0.0,
    )

    if (
        balance <= 0
        or entry <= 0
    ):

        return 0.0

    contract_size = _positive(
        broker.contract_size,
        1.0,
    )

    margin_rate = _positive(
        broker.margin_rate,
        0.0,
    )

    leverage = _positive(
        broker.leverage,
        0.0,
    )

    if margin_rate > 0:

        return (
            balance
            / (
                entry
                * contract_size
                * margin_rate
            )
        )

    if leverage > 0:

        return (
            balance
            * leverage
            / (
                entry
                * contract_size
            )
        )

    return 0.0


# ============================================================
# RISK QUANTITY MODEL
# ============================================================

def calculate_risk_quantity(
    risk_amount: float,
    stop_distance: float,
    broker: Optional[BrokerSymbolInfo],
) -> float:
    """
    Choose the correct position-sizing model.
    """

    if broker is None:

        return quantity_from_price_distance(
            risk_amount,
            stop_distance,
            1.0,
        )

    model = str(
        broker.asset_model
    ).upper()

    if model == "LINEAR":

        return quantity_from_price_distance(
            risk_amount,
            stop_distance,
            broker.contract_size,
        )

    if (
        broker.tick_size > 0
        and broker.tick_value > 0
    ):

        return quantity_from_tick_value(
            risk_amount,
            stop_distance,
            broker.tick_size,
            broker.tick_value,
        )

    return quantity_from_price_distance(
        risk_amount,
        stop_distance,
        broker.contract_size,
    )


# ============================================================
# MAIN VALIDATION
# ============================================================

def validate_trade(
    signal: Any,
    balance: float,
    risk_percent: Optional[float] = None,
    account_currency: str = "USD",
    broker: Optional[BrokerSymbolInfo] = None,
    margin_calculator: Optional[MarginCalculator] = None,
) -> RiskDecision:
    """
    Validate account size, monetary risk, broker minimums,
    position size and actual broker margin.

    margin_calculator receives:

        symbol
        direction
        quantity
        price

    and must return required margin in account currency.
    """

    pair = _signal_text(
        signal,
        "pair",
    )

    direction = _signal_text(
        signal,
        "direction",
    ).upper()

    entry = _signal_value(
        signal,
        "entry",
    )

    stop_loss = _signal_value(
        signal,
        "sl",
    )

    # ========================================================
    # ACCOUNT
    # ========================================================

    account_ok, account_reason = (
        validate_account_balance(
            balance
        )
    )

    if not account_ok:

        return RiskDecision(
            allowed=False,
            reason=account_reason,
            balance=_float(
                balance
            ),
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    balance = float(
        balance
    )

    # ========================================================
    # RISK BUDGET
    # ========================================================

    normalized_risk = (
        normalize_risk_percent(
            risk_percent
        )
    )

    risk_amount = (
        balance
        * normalized_risk
        / 100.0
    )

    # ========================================================
    # ENTRY
    # ========================================================

    if entry <= 0:

        return RiskDecision(
            allowed=False,
            reason=(
                "Signal entry price is invalid."
            ),
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # STOP
    # ========================================================

    stop_ok, stop_reason = (
        validate_stop_direction(
            direction,
            entry,
            stop_loss,
        )
    )

    if not stop_ok:

        return RiskDecision(
            allowed=False,
            reason=stop_reason,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    stop_distance = (
        calculate_stop_distance(
            entry,
            stop_loss,
        )
    )

    if stop_distance <= 0:

        return RiskDecision(
            allowed=False,
            reason=(
                "Stop-loss distance is invalid."
            ),
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # CONTRACT SIZE
    # ========================================================

    contract_size = (
        _positive(
            broker.contract_size,
            1.0,
        )
        if broker is not None
        else 1.0
    )

    # ========================================================
    # RISK-BASED QUANTITY
    # ========================================================

    raw_quantity = (
        calculate_risk_quantity(
            risk_amount=risk_amount,
            stop_distance=stop_distance,
            broker=broker,
        )
    )

    quantity, warnings = (
        apply_quantity_constraints(
            raw_quantity,
            broker,
        )
    )

    # ========================================================
    # APPROXIMATE MARGIN CAP
    # ========================================================

    margin_quantity = (
        max_quantity_from_margin(
            balance=balance,
            entry=entry,
            broker=broker,
        )
        if broker is not None
        else 0.0
    )

    if (
        margin_quantity > 0
        and quantity > margin_quantity
    ):

        quantity = margin_quantity

        if (
            broker is not None
            and broker.quantity_step > 0
        ):

            quantity = floor_to_step(
                quantity,
                broker.quantity_step,
            )

        warnings.append(
            "Quantity reduced to fit approximate margin limit."
        )

    # ========================================================
    # NO EXECUTABLE QUANTITY
    # ========================================================

    if quantity <= 0:

        return RiskDecision(
            allowed=False,
            reason=(
                "Risk budget cannot support "
                "a positive executable quantity."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=0.0,
            max_allowed_quantity=margin_quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # BROKER MINIMUM
    # ========================================================

    if (
        broker is not None
        and broker.min_quantity > 0
        and quantity < broker.min_quantity
    ):

        return RiskDecision(
            allowed=False,
            reason=(
                "The smallest broker-allowed position "
                "would exceed the configured risk budget."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=quantity,
            max_allowed_quantity=margin_quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # ACTUAL STOP-LOSS RISK
    # ========================================================

    if broker is not None:

        estimated_stop_loss = (
            estimate_stop_loss_money(
                quantity,
                stop_distance,
                broker,
            )
        )

    else:

        estimated_stop_loss = (
            quantity
            * stop_distance
        )

    if estimated_stop_loss > (
        risk_amount + 1e-12
    ):

        return RiskDecision(
            allowed=False,
            reason=(
                "Calculated position exceeds "
                "configured monetary risk."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
            metadata={
                "estimated_stop_loss": (
                    estimated_stop_loss
                ),
            },
        )

    # ========================================================
    # NOTIONAL
    # ========================================================

    notional = calculate_notional(
        entry=entry,
        quantity=quantity,
        contract_size=contract_size,
    )

    # ========================================================
    # NOTIONAL LIMITS
    # ========================================================

    if (
        broker is not None
        and broker.min_notional > 0
        and notional < broker.min_notional
    ):

        return RiskDecision(
            allowed=False,
            reason=(
                "Trade notional is below "
                "the broker minimum."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=quantity,
            notional=notional,
            max_allowed_quantity=margin_quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    if (
        broker is not None
        and broker.max_notional > 0
        and notional > broker.max_notional
    ):

        return RiskDecision(
            allowed=False,
            reason=(
                "Trade notional exceeds "
                "the broker maximum."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=quantity,
            notional=notional,
            max_allowed_quantity=margin_quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # MARGIN
    # ========================================================

    estimated_margin = 0.0

    margin_source = "none"

    # --------------------------------------------------------
    # Preferred: actual broker function
    # --------------------------------------------------------

    if margin_calculator is not None:

        try:

            estimated_margin = float(
                margin_calculator(
                    pair,
                    direction,
                    quantity,
                    entry,
                )
            )

            margin_source = "broker"

        except Exception as exc:

            logger.error(
                "Broker margin calculation failed "
                "for %s: %s",
                pair,
                exc,
                exc_info=True,
            )

            return RiskDecision(
                allowed=False,
                reason=(
                    "Broker margin validation failed."
                ),
                warnings=warnings,
                balance=balance,
                risk_percent=normalized_risk,
                risk_amount=risk_amount,
                entry=entry,
                stop_loss=stop_loss,
                stop_distance=stop_distance,
                quantity=quantity,
                notional=notional,
                account_currency=account_currency,
                symbol=pair,
                side=direction,
            )

    # --------------------------------------------------------
    # Fallback: broker metadata
    # --------------------------------------------------------

    elif broker is not None:

        estimated_margin = (
            calculate_estimated_margin(
                notional,
                broker,
            )
        )

        margin_source = "metadata"

    # --------------------------------------------------------
    # Margin validation
    # --------------------------------------------------------

    if estimated_margin > balance:

        return RiskDecision(
            allowed=False,
            reason=(
                "Required margin exceeds "
                "account balance."
            ),
            warnings=warnings,
            balance=balance,
            risk_percent=normalized_risk,
            risk_amount=risk_amount,
            entry=entry,
            stop_loss=stop_loss,
            stop_distance=stop_distance,
            quantity=quantity,
            notional=notional,
            estimated_margin=estimated_margin,
            max_allowed_quantity=margin_quantity,
            account_currency=account_currency,
            symbol=pair,
            side=direction,
        )

    # ========================================================
    # SUCCESS
    # ========================================================

    logger.info(
        "✅ Risk approved: "
        "%s %s balance=%.2f "
        "risk=%.2f qty=%.6f "
        "margin=%.2f",
        pair,
        direction,
        balance,
        risk_amount,
        quantity,
        estimated_margin,
    )

    return RiskDecision(
        allowed=True,
        reason="",
        warnings=warnings,
        balance=balance,
        risk_percent=normalized_risk,
        risk_amount=risk_amount,
        entry=entry,
        stop_loss=stop_loss,
        stop_distance=stop_distance,
        quantity=quantity,
        notional=notional,
        estimated_margin=estimated_margin,
        max_allowed_quantity=margin_quantity,
        account_currency=account_currency,
        symbol=pair,
        side=direction,
        metadata={
            "estimated_stop_loss": (
                estimated_stop_loss
            ),
            "raw_quantity": raw_quantity,
            "asset_model": (
                broker.asset_model
                if broker is not None
                else "LINEAR_TEST"
            ),
            "margin_source": margin_source,
        },
    )


# ============================================================
# BOOLEAN WRAPPER
# ============================================================

def can_trade(
    signal: Any,
    balance: float,
    risk_percent: Optional[float] = None,
    broker: Optional[BrokerSymbolInfo] = None,
    margin_calculator: Optional[MarginCalculator] = None,
) -> bool:

    decision = validate_trade(
        signal=signal,
        balance=balance,
        risk_percent=risk_percent,
        broker=broker,
        margin_calculator=margin_calculator,
    )

    return decision.allowed