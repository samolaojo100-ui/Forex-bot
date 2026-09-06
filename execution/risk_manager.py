"""
Risk Manager for TrendGuard AI.

Responsibilities
----------------
- Calculate monetary risk.
- Calculate position size.
- Enforce maximum drawdown protection.
- Validate stop-loss distance.
- Enforce daily trade limits.
- Respect broker volume constraints.
- Protect small accounts from accidental over-risking.

IMPORTANT
---------
This module does NOT:

    - send MT5 orders
    - call MT5.order_send()
    - execute trades

Execution remains the responsibility of the execution layer.
"""

from __future__ import annotations

import math
from typing import Any


class RiskManager:

    # ========================================================
    # DEFAULT SAFETY SETTINGS
    # ========================================================

    DEFAULT_MIN_LOT_SIZE = 0.01
    DEFAULT_MAX_LOT_SIZE = 100.0
    DEFAULT_LOT_STEP = 0.01

    FOREX_PIP_VALUE_PER_STANDARD_LOT = 10.0

    MIN_SUPPORTED_BALANCE = 10.0
    RECOMMENDED_STARTING_BALANCE = 30.0

    # ========================================================
    # INITIALIZATION
    # ========================================================

    def __init__(
        self,
        account: Any,
        risk_percent: float = 1.0,
        max_drawdown_percent: float = 10.0,
        max_trades_per_day: int | None = None,

        # Broker volume constraints.
        volume_min: float = DEFAULT_MIN_LOT_SIZE,
        volume_max: float = DEFAULT_MAX_LOT_SIZE,
        volume_step: float = DEFAULT_LOT_STEP,
    ) -> None:

        self.account = account

        self.risk_percent = float(
            risk_percent
        )

        self.max_drawdown_percent = float(
            max_drawdown_percent
        )

        self.max_trades_per_day = (
            int(max_trades_per_day)
            if max_trades_per_day is not None
            else None
        )

        self.volume_min = float(
            volume_min
        )

        self.volume_max = float(
            volume_max
        )

        self.volume_step = float(
            volume_step
        )

        self._validate_configuration()

    # ========================================================
    # CONFIGURATION
    # ========================================================

    def _validate_configuration(self) -> None:

        if self.risk_percent <= 0:
            raise ValueError(
                "risk_percent must be greater than 0."
            )

        if self.risk_percent > 100:
            raise ValueError(
                "risk_percent cannot exceed 100."
            )

        if self.max_drawdown_percent < 0:
            raise ValueError(
                "max_drawdown_percent cannot be negative."
            )

        if self.max_drawdown_percent > 100:
            raise ValueError(
                "max_drawdown_percent cannot exceed 100."
            )

        if (
            self.max_trades_per_day is not None
            and self.max_trades_per_day < 1
        ):
            raise ValueError(
                "max_trades_per_day must be at least 1."
            )

        if self.volume_min <= 0:
            raise ValueError(
                "volume_min must be greater than 0."
            )

        if self.volume_max < self.volume_min:
            raise ValueError(
                "volume_max cannot be below volume_min."
            )

        if self.volume_step <= 0:
            raise ValueError(
                "volume_step must be greater than 0."
            )

    # ========================================================
    # ACCOUNT HELPERS
    # ========================================================

    def _get_balance(self) -> float:

        try:

            balance = float(
                self.account.balance
            )

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):

            return 0.0

        return max(
            0.0,
            balance,
        )

    def _get_equity(self) -> float:

        try:

            equity = float(
                self.account.equity
            )

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):

            return self._get_balance()

        return max(
            0.0,
            equity,
        )

    def _get_starting_balance(self) -> float:

        for attribute in (
            "starting_balance",
            "initial_balance",
            "peak_balance",
        ):

            try:

                value = float(
                    getattr(
                        self.account,
                        attribute,
                    )
                )

                if value > 0:
                    return value

            except (
                AttributeError,
                TypeError,
                ValueError,
            ):

                continue

        return self._get_balance()

    # ========================================================
    # ACCOUNT SIZE
    # ========================================================

    def minimum_balance_allowed(
        self,
    ) -> tuple[bool, str]:

        balance = self._get_balance()

        if balance < self.MIN_SUPPORTED_BALANCE:

            return (
                False,
                (
                    "Account balance below the "
                    f"${self.MIN_SUPPORTED_BALANCE:.0f} "
                    "minimum supported balance."
                ),
            )

        return (
            True,
            (
                f"Account balance supported: "
                f"${balance:.2f}."
            ),
        )

    # ========================================================
    # RISK AMOUNT
    # ========================================================

    def calculate_risk_amount(self) -> float:

        balance = self._get_balance()

        if balance <= 0:
            return 0.0

        risk_amount = (
            balance
            * self.risk_percent
            / 100.0
        )

        return round(
            risk_amount,
            2,
        )

    # ========================================================
    # RAW POSITION SIZE
    # ========================================================

    def calculate_raw_lot_size(
        self,
        stop_loss_pips: float,
        pip_value_per_lot: float = (
            FOREX_PIP_VALUE_PER_STANDARD_LOT
        ),
    ) -> float:
        """
        Calculate theoretical position size before
        broker minimum/maximum/step constraints.

        Formula:

            risk amount
            -------------------------------
            stop loss pips × pip value/lot
        """

        try:

            stop_loss_pips = float(
                stop_loss_pips
            )

            pip_value_per_lot = float(
                pip_value_per_lot
            )

        except (
            TypeError,
            ValueError,
        ):

            return 0.0

        if stop_loss_pips <= 0:
            return 0.0

        if pip_value_per_lot <= 0:
            return 0.0

        risk_amount = (
            self.calculate_risk_amount()
        )

        if risk_amount <= 0:
            return 0.0

        return (
            risk_amount
            / (
                stop_loss_pips
                * pip_value_per_lot
            )
        )

    # ========================================================
    # POSITION SIZE
    # ========================================================

    def calculate_lot_size(
        self,
        stop_loss_pips: float,
        pip_value_per_lot: float = (
            FOREX_PIP_VALUE_PER_STANDARD_LOT
        ),
    ) -> float:
        """
        Return a broker-compatible volume only when the
        calculated safe position can actually satisfy the
        broker's minimum volume.

        IMPORTANT:

        This method NEVER raises an undersized position to
        volume_min because doing so could increase actual risk.
        """

        raw_lot_size = (
            self.calculate_raw_lot_size(
                stop_loss_pips,
                pip_value_per_lot,
            )
        )

        if raw_lot_size <= 0:
            return 0.0

        # Do not increase risk to satisfy broker minimum.
        if raw_lot_size < self.volume_min:
            return 0.0

        # Cap at broker maximum.
        lot_size = min(
            raw_lot_size,
            self.volume_max,
        )

        # Round DOWN to the broker's volume step.
        steps = math.floor(
            lot_size
            / self.volume_step
        )

        lot_size = (
            steps
            * self.volume_step
        )

        lot_size = round(
            lot_size,
            self._volume_precision(),
        )

        if lot_size < self.volume_min:
            return 0.0

        return lot_size

    # ========================================================
    # VOLUME PRECISION
    # ========================================================

    def _volume_precision(self) -> int:

        step = str(
            self.volume_step
        )

        if "." not in step:
            return 0

        return len(
            step.rstrip("0").split(".")[1]
        )

    # ========================================================
    # POSITION SIZE DETAILS
    # ========================================================

    def calculate_position_details(
        self,
        stop_loss_pips: float,
        pip_value_per_lot: float = (
            FOREX_PIP_VALUE_PER_STANDARD_LOT
        ),
    ) -> dict[str, Any]:

        raw_lot_size = (
            self.calculate_raw_lot_size(
                stop_loss_pips,
                pip_value_per_lot,
            )
        )

        executable_lot_size = (
            self.calculate_lot_size(
                stop_loss_pips,
                pip_value_per_lot,
            )
        )

        minimum_volume_issue = (
            raw_lot_size > 0
            and raw_lot_size < self.volume_min
        )

        return {
            "risk_amount": (
                self.calculate_risk_amount()
            ),

            "stop_loss_pips": float(
                stop_loss_pips
            ),

            "pip_value_per_lot": float(
                pip_value_per_lot
            ),

            "raw_lot_size": round(
                raw_lot_size,
                8,
            ),

            "lot_size": executable_lot_size,

            "volume_min": self.volume_min,

            "volume_max": self.volume_max,

            "volume_step": self.volume_step,

            "minimum_volume_exceeded": (
                not minimum_volume_issue
                and raw_lot_size >= self.volume_min
            ),

            "broker_minimum_block": (
                minimum_volume_issue
            ),
        }

    # ========================================================
    # DRAWDOWN
    # ========================================================

    def calculate_drawdown_percent(self) -> float:

        reference_balance = (
            self._get_starting_balance()
        )

        equity = self._get_equity()

        if reference_balance <= 0:
            return 0.0

        drawdown = (
            (
                reference_balance
                - equity
            )
            / reference_balance
        ) * 100.0

        return round(
            max(
                0.0,
                drawdown,
            ),
            2,
        )

    # ========================================================
    # DRAWDOWN PROTECTION
    # ========================================================

    def drawdown_allowed(
        self,
    ) -> tuple[bool, str]:

        drawdown = (
            self.calculate_drawdown_percent()
        )

        if (
            self.max_drawdown_percent > 0
            and drawdown
            >= self.max_drawdown_percent
        ):

            return (
                False,
                (
                    "Maximum drawdown reached: "
                    f"{drawdown:.2f}% >= "
                    f"{self.max_drawdown_percent:.2f}%."
                ),
            )

        return (
            True,
            "Drawdown within allowed limits.",
        )

    # ========================================================
    # DAILY TRADE LIMIT
    # ========================================================

    def _get_trades_today(self) -> int:

        for attribute in (
            "daily_trades",
            "trades_today",
        ):

            try:

                value = int(
                    getattr(
                        self.account,
                        attribute,
                    )
                )

                return max(
                    0,
                    value,
                )

            except (
                AttributeError,
                TypeError,
                ValueError,
            ):

                continue

        return 0

    def trade_limit_allowed(
        self,
    ) -> tuple[bool, str]:

        if self.max_trades_per_day is None:

            return (
                True,
                "No daily trade limit configured.",
            )

        trades_today = (
            self._get_trades_today()
        )

        if (
            trades_today
            >= self.max_trades_per_day
        ):

            return (
                False,
                (
                    "Daily trade limit reached: "
                    f"{trades_today}/"
                    f"{self.max_trades_per_day}."
                ),
            )

        return (
            True,
            (
                "Daily trade limit available: "
                f"{trades_today}/"
                f"{self.max_trades_per_day}."
            ),
        )

    # ========================================================
    # ACCOUNT PROTECTION
    # ========================================================

    def account_allowed(
        self,
    ) -> tuple[bool, str]:

        balance = self._get_balance()
        equity = self._get_equity()

        if balance <= 0:

            return (
                False,
                "Account balance exhausted.",
            )

        if equity <= 0:

            return (
                False,
                "Account equity exhausted.",
            )

        return (
            True,
            "Account is funded.",
        )

    # ========================================================
    # STOP LOSS VALIDATION
    # ========================================================

    def validate_stop_loss(
        self,
        stop_loss_pips: float,
    ) -> tuple[bool, str]:

        try:

            stop_loss_pips = float(
                stop_loss_pips
            )

        except (
            TypeError,
            ValueError,
        ):

            return (
                False,
                "Invalid stop-loss distance.",
            )

        if stop_loss_pips <= 0:

            return (
                False,
                "Stop-loss distance must be greater than 0.",
            )

        return (
            True,
            (
                f"Stop-loss distance valid: "
                f"{stop_loss_pips:.2f} pips."
            ),
        )

    # ========================================================
    # COMPLETE RISK CHECK
    # ========================================================

    def can_continue_trading(
        self,
    ) -> tuple[bool, str]:

        account_ok, account_reason = (
            self.account_allowed()
        )

        if not account_ok:

            return (
                False,
                account_reason,
            )

        minimum_ok, minimum_reason = (
            self.minimum_balance_allowed()
        )

        if not minimum_ok:

            return (
                False,
                minimum_reason,
            )

        drawdown_ok, drawdown_reason = (
            self.drawdown_allowed()
        )

        if not drawdown_ok:

            return (
                False,
                drawdown_reason,
            )

        trade_limit_ok, trade_limit_reason = (
            self.trade_limit_allowed()
        )

        if not trade_limit_ok:

            return (
                False,
                trade_limit_reason,
            )

        return (
            True,
            "Trading allowed.",
        )

    # ========================================================
    # COMPLETE RISK SUMMARY
    # ========================================================

    def get_risk_summary(
        self,
        stop_loss_pips: float | None = None,
        pip_value_per_lot: float = (
            FOREX_PIP_VALUE_PER_STANDARD_LOT
        ),
    ) -> dict[str, Any]:

        balance = self._get_balance()
        equity = self._get_equity()

        allowed, reason = (
            self.can_continue_trading()
        )

        summary: dict[str, Any] = {

            "balance": round(
                balance,
                2,
            ),

            "equity": round(
                equity,
                2,
            ),

            "risk_percent": (
                self.risk_percent
            ),

            "risk_amount": (
                self.calculate_risk_amount()
            ),

            "drawdown_percent": (
                self.calculate_drawdown_percent()
            ),

            "max_drawdown_percent": (
                self.max_drawdown_percent
            ),

            "trades_today": (
                self._get_trades_today()
            ),

            "max_trades_per_day": (
                self.max_trades_per_day
            ),

            "minimum_supported_balance": (
                self.MIN_SUPPORTED_BALANCE
            ),

            "recommended_starting_balance": (
                self.RECOMMENDED_STARTING_BALANCE
            ),

            "recommended_balance": (
                balance
                >= self.RECOMMENDED_STARTING_BALANCE
            ),

            "trading_allowed": allowed,

            "reason": reason,
        }

        if stop_loss_pips is not None:

            summary.update(
                self.calculate_position_details(
                    stop_loss_pips,
                    pip_value_per_lot,
                )
            )

        return summary