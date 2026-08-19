"""
Execution Manager for TrendGuard AI.

Controls whether a trade is permitted to proceed through
the execution pipeline.

Pipeline:

    TradingProfile
        ↓
    AccountManager
        ↓
    Daily trade limit
        ↓
    Confidence
        ↓
    RiskManager
        ↓
    Safe lot size
        ↓
    Validator
        ↓
    Future MT5 adapter

IMPORTANT:

This class does NOT call MT5 order_send().
"""

from execution.risk_manager import RiskManager


class ExecutionManager:

    def __init__(
        self,
        profile,
        account,
    ):

        self.profile = profile

        self.account = account

        # ----------------------------------------------------
        # Use account trade count when available.
        # ----------------------------------------------------

        self.trades_today = int(
            getattr(
                account,
                "daily_trades",
                0,
            )
            or 0
        )

        # ----------------------------------------------------
        # Create risk manager.
        # ----------------------------------------------------

        self.risk_manager = (
            RiskManager(
                account=account,

                risk_percent=(
                    profile.risk_percent
                ),

                max_drawdown_percent=(
                    profile.max_drawdown_percent
                ),

                max_trades_per_day=(
                    profile.max_trades_per_day
                ),
            )
        )

    # ========================================================
    # CURRENT TRADE COUNT
    # ========================================================

    def _get_trades_today(self):

        account_count = getattr(
            self.account,
            "daily_trades",
            None,
        )

        if account_count is not None:
            return int(
                account_count
            )

        return int(
            self.trades_today
        )

    # ========================================================
    # CAN EXECUTE
    # ========================================================

    def can_execute(
        self,
        trade,
    ):

        # ====================================================
        # STEP 1 — USER PROFILE
        # ====================================================

        approved, message = (
            self.profile.can_trade()
        )

        if not approved:

            return False, message

        # ====================================================
        # STEP 2 — ACCOUNT STATUS
        # ====================================================

        approved, message = (
            self.account.can_trade()
        )

        if not approved:

            return False, message

        # ====================================================
        # STEP 3 — DAILY TRADE LIMIT
        # ====================================================

        trades_today = (
            self._get_trades_today()
        )

        max_trades = int(
            self.profile.max_trades_per_day
        )

        if trades_today >= max_trades:

            return (
                False,
                (
                    "Daily trade limit reached: "
                    f"{trades_today}/{max_trades}."
                ),
            )

        # ====================================================
        # STEP 4 — SIGNAL CONFIDENCE
        # ====================================================

        confidence = float(
            getattr(
                trade,
                "confidence",
                0,
            )
        )

        if confidence < 70:

            return (
                False,
                "Confidence below minimum.",
            )

        # ====================================================
        # STEP 5 — RISK PROTECTION
        # ====================================================

        stop_loss_pips = float(
            getattr(
                trade,
                "sl_pips",
                0,
            )
            or 0
        )

        if stop_loss_pips <= 0:

            # Support Trade objects that only carry actual
            # price levels.
            entry = float(
                getattr(
                    trade,
                    "entry",
                    0,
                )
                or 0
            )

            stop_loss = float(
                getattr(
                    trade,
                    "stop_loss",
                    0,
                )
                or 0
            )

            if entry > 0 and stop_loss > 0:

                distance = abs(
                    entry
                    - stop_loss
                )

                symbol = str(
                    getattr(
                        trade,
                        "symbol",
                        "",
                    )
                ).upper()

                if "JPY" in symbol:
                    stop_loss_pips = (
                        distance / 0.01
                    )
                else:
                    stop_loss_pips = (
                        distance / 0.0001
                    )

        risk_summary = (
            self.risk_manager.get_risk_summary(
                stop_loss_pips
            )
        )

        if not risk_summary.get(
            "trading_allowed",
            False,
        ):

            return (
                False,
                risk_summary.get(
                    "reason",
                    "Risk protection blocked trade.",
                ),
            )

        # ====================================================
        # STEP 6 — SAFE LOT SIZE
        # ====================================================

        lot_size = float(
            risk_summary.get(
                "lot_size",
                0,
            )
        )

        if lot_size <= 0:

            return (
                False,
                "Risk manager returned invalid lot size.",
            )

        # ----------------------------------------------------
        # Attach calculated risk information to the trade.
        # ----------------------------------------------------

        try:

            trade.lot_size = lot_size

        except Exception:
            pass

        try:

            trade.risk_percent = float(
                self.profile.risk_percent
            )

        except Exception:
            pass

        try:

            trade.risk_usd = float(
                risk_summary.get(
                    "risk_amount",
                    0,
                )
            )

        except Exception:
            pass

        # ====================================================
        # APPROVED
        # ====================================================

        return True, "Approved"

    # ========================================================
    # RECORD TRADE
    # ========================================================

    def record_trade(self):

        self.trades_today += 1

        # Keep account-level daily count synchronized if
        # AccountManager supports it.
        if hasattr(
            self.account,
            "daily_trades",
        ):

            self.account.daily_trades = (
                self.trades_today
            )