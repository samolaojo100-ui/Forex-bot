"""
Account Manager for TrendGuard AI.

Tracks account balance, equity, trading status,
daily trade count, and account-level risk state.

This class does NOT execute trades.
"""

from __future__ import annotations

from typing import Optional


class AccountManager:

    MIN_SUPPORTED_BALANCE = 10.0
    RECOMMENDED_STARTING_BALANCE = 30.0

    def __init__(
        self,
        user_id: str = "default",
        starting_balance: float = 100.0,
        balance: Optional[float] = None,
        equity: Optional[float] = None,
    ) -> None:

        self.user_id = str(user_id)

        self.starting_balance = float(
            starting_balance
        )

        self.balance = (
            float(balance)
            if balance is not None
            else self.starting_balance
        )

        self.equity = (
            float(equity)
            if equity is not None
            else self.balance
        )

        self.peak_balance = max(
            self.starting_balance,
            self.balance,
        )

        self.peak_equity = max(
            self.starting_balance,
            self.equity,
        )

        self.daily_trades = 0

        self.status = "ACTIVE"

        self._validate_initial_state()

    # ========================================================
    # VALIDATION
    # ========================================================

    def _validate_initial_state(self) -> None:

        if self.starting_balance < 0:
            raise ValueError(
                "starting_balance cannot be negative."
            )

        if self.balance < 0:
            raise ValueError(
                "balance cannot be negative."
            )

        if self.equity < 0:
            raise ValueError(
                "equity cannot be negative."
            )

    # ========================================================
    # BALANCE
    # ========================================================

    def update_balance(
        self,
        new_balance: float,
    ) -> None:

        new_balance = float(
            new_balance
        )

        if new_balance < 0:
            raise ValueError(
                "balance cannot be negative."
            )

        self.balance = new_balance

        if self.balance > self.peak_balance:
            self.peak_balance = self.balance

    # ========================================================
    # EQUITY
    # ========================================================

    def update_equity(
        self,
        new_equity: float,
    ) -> None:

        new_equity = float(
            new_equity
        )

        if new_equity < 0:
            raise ValueError(
                "equity cannot be negative."
            )

        self.equity = new_equity

        if self.equity > self.peak_equity:
            self.peak_equity = self.equity

    # ========================================================
    # ACCOUNT SIZE
    # ========================================================

    def is_minimum_balance_supported(self) -> bool:

        return (
            self.balance
            >= self.MIN_SUPPORTED_BALANCE
        )

    def is_recommended_balance(self) -> bool:

        return (
            self.balance
            >= self.RECOMMENDED_STARTING_BALANCE
        )

    def get_balance_status(self) -> str:

        if self.balance < self.MIN_SUPPORTED_BALANCE:

            return (
                "Account balance is below the "
                f"${self.MIN_SUPPORTED_BALANCE:.0f} "
                "minimum supported balance."
            )

        if not self.is_recommended_balance():

            return (
                "Account is supported, but "
                f"${self.RECOMMENDED_STARTING_BALANCE:.0f}+ "
                "is recommended."
            )

        return (
            "Account balance is within the "
            "recommended starting range."
        )

    # ========================================================
    # PROFIT / LOSS
    # ========================================================

    def get_profit_loss(self) -> float:

        return (
            self.balance
            - self.starting_balance
        )

    def get_profit_loss_percent(self) -> float:

        if self.starting_balance <= 0:
            return 0.0

        return (
            (
                self.balance
                - self.starting_balance
            )
            / self.starting_balance
        ) * 100.0

    # ========================================================
    # DAILY TRADES
    # ========================================================

    def record_trade(self) -> int:

        self.daily_trades += 1

        return self.daily_trades

    def reset_daily_trades(self) -> None:

        self.daily_trades = 0

    # ========================================================
    # TRADING STATUS
    # ========================================================

    def stop_trading(self) -> None:

        self.status = "STOPPED"

    def resume_trading(self) -> None:

        self.status = "ACTIVE"

    def can_trade(self) -> tuple[bool, str]:

        if self.status != "ACTIVE":

            return (
                False,
                "Account trading stopped.",
            )

        if self.balance <= 0:

            return (
                False,
                "Account balance exhausted.",
            )

        if self.equity <= 0:

            return (
                False,
                "Account equity exhausted.",
            )

        return (
            True,
            "Account active.",
        )

    # ========================================================
    # ACCOUNT SUMMARY
    # ========================================================

    def get_summary(self) -> dict:

        return {
            "user_id": self.user_id,
            "balance": round(
                self.balance,
                2,
            ),
            "equity": round(
                self.equity,
                2,
            ),
            "starting_balance": round(
                self.starting_balance,
                2,
            ),
            "peak_balance": round(
                self.peak_balance,
                2,
            ),
            "peak_equity": round(
                self.peak_equity,
                2,
            ),
            "daily_trades": self.daily_trades,
            "status": self.status,
            "minimum_supported_balance": (
                self.MIN_SUPPORTED_BALANCE
            ),
            "recommended_starting_balance": (
                self.RECOMMENDED_STARTING_BALANCE
            ),
            "balance_status": (
                self.get_balance_status()
            ),
        }