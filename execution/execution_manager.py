"""
TrendCraft AI - Execution Manager

Safe execution validation layer + gated live execution.

Pipeline:

    Signal
      |
      v
    Hard no-trade safety gate
      |
      v
    Profile validation
      |
      v
    Account validation
      |
      v
    Daily trade limit
      |
      v
    Confidence gate
      |
      v
    Broker metadata
      |
      v
    Price structure validation
      |
      v
    Broker-aware risk sizing
      |
      v
    Risk-manager protection
      |
      v
    Broker volume normalization
      |
      v
    MT5 order_check()
      |
      v
    DRY-RUN APPROVED
      |
      v
    execute_trade()  <-- separate, opt-in, gated live step
      |
      v
    MT5 order_send() (LIVE)

IMPORTANT:
    can_execute() NEVER places a live trade.

    mt5.order_send() is intentionally NOT called by can_execute().

    The final MT5 validation stage inside can_execute() uses:
        mt5.order_check()

    This makes can_execute() suitable for:
        - signal validation
        - broker validation
        - risk validation
        - demo testing
        - execution-readiness checks

    execute_trade() is the ONLY method in this class that can place a
    live trade, and it refuses to run unless:

        1. can_execute() already ran for this trade and approved it
           (checked via trade.mt5_validation.approved), AND
        2. self.order_send_enabled is True.

    order_send_enabled defaults to False and is NOT flipped by any
    code path in this file. It must be set explicitly by whatever
    wires this class up, e.g.:

        manager.order_send_enabled = (
            os.environ.get("LIVE_TRADING_ENABLED", "false").lower() == "true"
        )

    This keeps "the bot can analyze/validate signals" and "the bot is
    allowed to spend real money" as two deliberately separate switches.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Optional, Tuple

from execution.risk_manager import RiskManager
from execution.mt5_validator import MT5BrokerValidator, MT5OrderResult


logger = logging.getLogger(__name__)


class ExecutionManager:
    """
    Coordinates signal, account, risk, broker and MT5 validation,
    plus (opt-in, gated) live execution.

    can_execute() is DRY-RUN ONLY.
    execute_trade() is the gated LIVE path.
    """

    MIN_EXECUTION_CONFIDENCE = 70.0

    def __init__(
        self,
        profile: Any,
        account: Any,
    ) -> None:

        self.profile = profile
        self.account = account

        self.trades_today = int(
            getattr(
                account,
                "daily_trades",
                0,
            )
            or 0
        )

        self.validator = MT5BrokerValidator()

        self.risk_manager = RiskManager(
            account=account,
            risk_percent=float(
                getattr(
                    profile,
                    "risk_percent",
                    1.0,
                )
                or 1.0
            ),
            max_drawdown_percent=float(
                getattr(
                    profile,
                    "max_drawdown_percent",
                    10.0,
                )
                or 10.0
            ),
            max_trades_per_day=getattr(
                profile,
                "max_trades_per_day",
                10,
            ),
        )

        # Explicit safety flags.
        #
        # dry_run_only documents that can_execute() itself never
        # submits an order.
        #
        # order_send_enabled is the live-trading master switch. It is
        # False by default and this class never sets it to True on its
        # own. Whatever constructs ExecutionManager must explicitly
        # opt in (e.g. from an environment variable that defaults to
        # "false").
        self.dry_run_only = True
        self.order_send_enabled = False

    # ============================================================
    # BASIC SIGNAL HELPERS
    # ============================================================

    @staticmethod
    def _normalize_symbol(
        trade: Any,
    ) -> str:
        """
        Get the TrendCraft symbol from a signal/trade object.
        """

        symbol = (
            getattr(
                trade,
                "symbol",
                None,
            )
            or getattr(
                trade,
                "pair",
                None,
            )
            or ""
        )

        return str(symbol).strip()

    @staticmethod
    def _get_direction(
        trade: Any,
    ) -> Optional[str]:
        """
        Get BUY/SELL direction.
        """

        direction = getattr(
            trade,
            "direction",
            None,
        )

        if direction is None:
            return None

        direction = str(
            direction
        ).strip().upper()

        if direction not in {
            "BUY",
            "SELL",
        }:
            return None

        return direction

    @staticmethod
    def _get_entry(
        trade: Any,
    ) -> Optional[float]:
        """
        Get signal entry price.
        """

        value = getattr(
            trade,
            "entry",
            None,
        )

        if value is None:
            return None

        try:
            value = float(value)

        except (
            TypeError,
            ValueError,
        ):
            return None

        if not math.isfinite(value):
            return None

        return value

    @staticmethod
    def _get_stop_loss(
        trade: Any,
    ) -> Optional[float]:
        """
        Get stop loss.

        Signal objects use:
            sl

        Generic trade objects may use:
            stop_loss
        """

        value = getattr(
            trade,
            "sl",
            None,
        )

        if value is None:
            value = getattr(
                trade,
                "stop_loss",
                None,
            )

        if value is None:
            return None

        try:
            value = float(value)

        except (
            TypeError,
            ValueError,
        ):
            return None

        if not math.isfinite(value):
            return None

        return value

    @staticmethod
    def _get_take_profit(
        trade: Any,
    ) -> Optional[float]:
        """
        Get take profit.

        Signal objects use:
            tp1

        Generic trade objects may use:
            take_profit
        """

        value = getattr(
            trade,
            "tp1",
            None,
        )

        if value is None:
            value = getattr(
                trade,
                "take_profit",
                None,
            )

        if value is None:
            return None

        try:
            value = float(value)

        except (
            TypeError,
            ValueError,
        ):
            return None

        if not math.isfinite(value):
            return None

        return value

    # ============================================================
    # BROKER METADATA
    # ============================================================

    def _get_broker_metadata(
        self,
        symbol: str,
    ) -> Tuple[
        bool,
        str,
        Optional[Any],
        Optional[str],
    ]:
        """
        Retrieve broker metadata.

        MT5BrokerValidator.get_symbol_info() returns:

            (
                broker_symbol,
                symbol_info,
                error,
            )
        """

        result = self.validator.get_symbol_info(
            symbol
        )

        if isinstance(
            result,
            tuple,
        ):

            broker_symbol = (
                result[0]
                if len(result) >= 1
                else None
            )

            metadata = (
                result[1]
                if len(result) >= 2
                else None
            )

            error = (
                result[2]
                if len(result) >= 3
                else None
            )

            if error:
                return (
                    False,
                    str(error),
                    None,
                    broker_symbol,
                )

            if metadata is None:
                return (
                    False,
                    "Broker symbol metadata is unavailable.",
                    None,
                    broker_symbol,
                )

            return (
                True,
                (
                    "Broker metadata retrieved for "
                    f"{broker_symbol}."
                ),
                metadata,
                broker_symbol,
            )

        if result is None:
            return (
                False,
                "Broker symbol metadata is unavailable.",
                None,
                None,
            )

        return (
            True,
            "Broker metadata retrieved.",
            result,
            symbol,
        )

    @staticmethod
    def _get_tick_size(
        info: Any,
    ) -> Optional[float]:
        """
        Extract broker tick size.
        """

        candidates = (
            "trade_tick_size",
            "tick_size",
            "point",
        )

        for name in candidates:

            value = getattr(
                info,
                name,
                None,
            )

            try:
                value = float(value)

            except (
                TypeError,
                ValueError,
            ):
                continue

            if (
                math.isfinite(value)
                and value > 0
            ):
                return value

        return None

    @staticmethod
    def _get_tick_value(
        info: Any,
    ) -> Optional[float]:
        """
        Extract broker tick value.

        Prefer the loss tick value when available because
        position sizing is based on potential stop-loss cost.
        """

        candidates = (
            "trade_tick_value_loss",
            "trade_tick_value",
            "trade_tick_value_profit",
            "tick_value_loss",
            "tick_value",
            "tick_value_profit",
        )

        for name in candidates:

            value = getattr(
                info,
                name,
                None,
            )

            try:
                value = float(value)

            except (
                TypeError,
                ValueError,
            ):
                continue

            if (
                math.isfinite(value)
                and value > 0
            ):
                return value

        return None

    @staticmethod
    def _get_volume_constraints(
        info: Any,
    ) -> Tuple[
        Optional[float],
        Optional[float],
        Optional[float],
    ]:
        """
        Return:

            minimum volume
            maximum volume
            volume step
        """

        def get_float(
            name: str,
        ) -> Optional[float]:

            value = getattr(
                info,
                name,
                None,
            )

            try:
                value = float(value)

            except (
                TypeError,
                ValueError,
            ):
                return None

            if not math.isfinite(value):
                return None

            return value

        volume_min = get_float(
            "volume_min"
        )

        volume_max = get_float(
            "volume_max"
        )

        volume_step = get_float(
            "volume_step"
        )

        return (
            volume_min,
            volume_max,
            volume_step,
        )

    # ============================================================
    # BROKER-AWARE LOT CALCULATION
    # ============================================================

    def _calculate_broker_lot_size(
        self,
        trade: Any,
        info: Any,
    ) -> Tuple[
        bool,
        float,
        float,
        float,
        str,
    ]:
        """
        Calculate safe volume using actual broker tick data.

        Formula:

            price_distance
                = abs(entry - stop_loss)

            tick_distance
                = price_distance / tick_size

            loss_per_lot
                = tick_distance * tick_value

            raw_volume
                = risk_amount / loss_per_lot

        IMPORTANT:

        If raw volume is below broker minimum,
        the trade is rejected.

        We NEVER force the broker minimum because
        doing so can exceed the configured risk budget.
        """

        entry = self._get_entry(
            trade
        )

        stop_loss = self._get_stop_loss(
            trade
        )

        if entry is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Entry price is unavailable.",
            )

        if stop_loss is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Stop-loss price is unavailable.",
            )

        price_distance = abs(
            entry - stop_loss
        )

        if (
            price_distance <= 0
            or not math.isfinite(
                price_distance
            )
        ):
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Invalid stop-loss distance.",
            )

        tick_size = self._get_tick_size(
            info
        )

        if tick_size is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Broker tick size is unavailable.",
            )

        tick_value = self._get_tick_value(
            info
        )

        if tick_value is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Broker tick value is unavailable.",
            )

        (
            volume_min,
            volume_max,
            volume_step,
        ) = self._get_volume_constraints(
            info
        )

        if volume_min is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Broker minimum volume is unavailable.",
            )

        if volume_max is None:
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Broker maximum volume is unavailable.",
            )

        if (
            volume_step is None
            or volume_step <= 0
        ):
            return (
                False,
                0.0,
                0.0,
                0.0,
                "Broker volume step is unavailable.",
            )

        tick_distance = (
            price_distance / tick_size
        )

        loss_per_lot = (
            tick_distance * tick_value
        )

        if (
            loss_per_lot <= 0
            or not math.isfinite(
                loss_per_lot
            )
        ):
            return (
                False,
                0.0,
                0.0,
                loss_per_lot,
                "Unable to calculate broker loss per lot.",
            )

        risk_amount = (
            self.risk_manager.calculate_risk_amount()
        )

        if (
            risk_amount <= 0
            or not math.isfinite(
                risk_amount
            )
        ):
            return (
                False,
                0.0,
                0.0,
                loss_per_lot,
                "Risk amount is zero.",
            )

        raw_volume = (
            risk_amount / loss_per_lot
        )

        if (
            raw_volume <= 0
            or not math.isfinite(
                raw_volume
            )
        ):
            return (
                False,
                raw_volume,
                0.0,
                loss_per_lot,
                "Calculated volume is invalid.",
            )

        # NEVER force broker minimum volume
        # when it would exceed the risk budget.
        if raw_volume < volume_min:

            return (
                False,
                raw_volume,
                raw_volume,
                loss_per_lot,
                (
                    f"Safe calculated volume "
                    f"{raw_volume:.8f} "
                    f"is below broker minimum "
                    f"{volume_min}. "
                    "Trade blocked to prevent excessive risk."
                ),
            )

        safe_volume = min(
            raw_volume,
            volume_max,
        )

        # Round DOWN to broker step.
        steps = math.floor(
            (
                safe_volume
                + 1e-12
            )
            / volume_step
        )

        normalized_volume = (
            steps * volume_step
        )

        if (
            normalized_volume < volume_min
        ):
            return (
                False,
                raw_volume,
                normalized_volume,
                loss_per_lot,
                (
                    f"Normalized volume "
                    f"{normalized_volume:.8f} "
                    f"is below broker minimum "
                    f"{volume_min}."
                ),
            )

        normalized_volume = min(
            normalized_volume,
            volume_max,
        )

        return (
            True,
            raw_volume,
            normalized_volume,
            loss_per_lot,
            (
                "Broker-aware volume approved: "
                f"{normalized_volume:.8f}"
            ),
        )

    # ============================================================
    # FALLBACK STOP-PIP CALCULATION
    # ============================================================

    @staticmethod
    def _calculate_generic_stop_pips(
        trade: Any,
    ) -> float:
        """
        Generic fallback stop distance in pips.

        This is retained for compatibility.

        Broker-aware sizing is preferred whenever
        broker metadata is available.
        """

        entry = ExecutionManager._get_entry(
            trade
        )

        stop_loss = ExecutionManager._get_stop_loss(
            trade
        )

        symbol = ExecutionManager._normalize_symbol(
            trade
        )

        if (
            entry is None
            or stop_loss is None
        ):
            return 0.0

        distance = abs(
            entry - stop_loss
        )

        if distance <= 0:
            return 0.0

        normalized = str(
            symbol or ""
        ).upper()

        if "JPY" in normalized:
            return distance / 0.01

        return distance / 0.0001

    # ============================================================
    # MAIN EXECUTION GATE  (DRY-RUN ONLY)
    # ============================================================

    def can_execute(
        self,
        trade: Any,
    ) -> Tuple[
        bool,
        str,
    ]:
        """
        Validate a signal for safe execution.

        IMPORTANT:
            This function NEVER places a live order.

        The final MT5 stage is:

            mt5.order_check()

        NOT:

            mt5.order_send()
        """

        # --------------------------------------------------------
        # BASIC OBJECT VALIDATION
        # --------------------------------------------------------

        if trade is None:
            return (
                False,
                "Trade/signal object is None.",
            )

        symbol = self._normalize_symbol(
            trade
        )

        if not symbol:
            return (
                False,
                "Trade has no symbol.",
            )

        direction = self._get_direction(
            trade
        )

        if direction is None:
            return (
                False,
                "Trade direction must be BUY or SELL.",
            )

        # --------------------------------------------------------
        # HARD NO-TRADE SAFETY GATE
        # --------------------------------------------------------
        #
        # This gate is intentionally BEFORE:
        #
        #   - profile validation
        #   - account validation
        #   - confidence validation
        #   - broker metadata
        #   - risk sizing
        #   - MT5 order_check()
        #
        # A signal explicitly marked no_trade must never
        # proceed toward execution validation, regardless
        # of its confidence score.
        # --------------------------------------------------------

        if bool(
            getattr(
                trade,
                "no_trade",
                False,
            )
        ):

            no_trade_reasons = getattr(
                trade,
                "no_trade_reasons",
                None,
            )

            if no_trade_reasons:

                try:
                    reason_text = "; ".join(
                        str(reason)
                        for reason in no_trade_reasons
                        if str(reason).strip()
                    )

                except Exception:
                    reason_text = str(
                        no_trade_reasons
                    )

                if reason_text:

                    return (
                        False,
                        (
                            "Signal marked no_trade: "
                            f"{reason_text}"
                        ),
                    )

            return (
                False,
                "Signal marked no_trade.",
            )

        # --------------------------------------------------------
        # PROFILE VALIDATION
        # --------------------------------------------------------

        try:

            profile_allowed, profile_message = (
                self.profile.can_trade()
            )

        except Exception as exc:

            return (
                False,
                f"Profile validation failed: {exc}",
            )

        if not profile_allowed:

            return (
                False,
                (
                    "Profile blocked execution: "
                    f"{profile_message}"
                ),
            )

        # --------------------------------------------------------
        # ACCOUNT VALIDATION
        # --------------------------------------------------------

        try:

            account_allowed, account_message = (
                self.account.can_trade()
            )

        except Exception as exc:

            return (
                False,
                f"Account validation failed: {exc}",
            )

        if not account_allowed:

            return (
                False,
                (
                    "Account blocked execution: "
                    f"{account_message}"
                ),
            )

        # --------------------------------------------------------
        # DAILY TRADE LIMIT
        # --------------------------------------------------------

        max_trades = getattr(
            self.risk_manager,
            "max_trades_per_day",
            None,
        )

        if (
            max_trades is not None
            and self.trades_today >= int(
                max_trades
            )
        ):

            return (
                False,
                (
                    "Daily trade limit reached: "
                    f"{self.trades_today}/"
                    f"{max_trades}."
                ),
            )

        # --------------------------------------------------------
        # CONFIDENCE
        # --------------------------------------------------------

        confidence = getattr(
            trade,
            "confidence",
            None,
        )

        try:

            confidence = float(
                confidence
            )

        except (
            TypeError,
            ValueError,
        ):

            return (
                False,
                "Signal confidence is invalid.",
            )

        if not math.isfinite(
            confidence
        ):

            return (
                False,
                "Signal confidence is not finite.",
            )

        if (
            confidence
            < self.MIN_EXECUTION_CONFIDENCE
        ):

            return (
                False,
                (
                    f"Confidence "
                    f"{confidence:.1f}% "
                    "is below execution "
                    f"threshold "
                    f"{self.MIN_EXECUTION_CONFIDENCE:.1f}%."
                ),
            )

        # --------------------------------------------------------
        # PRICE DATA
        # --------------------------------------------------------

        entry = self._get_entry(
            trade
        )

        stop_loss = self._get_stop_loss(
            trade
        )

        take_profit = self._get_take_profit(
            trade
        )

        if entry is None:
            return (
                False,
                "Entry price is unavailable.",
            )

        if stop_loss is None:
            return (
                False,
                "Stop-loss price is unavailable.",
            )

        if take_profit is None:
            return (
                False,
                "Take-profit price is unavailable.",
            )

        # --------------------------------------------------------
        # MT5 INITIALIZATION
        # --------------------------------------------------------

        initialized, init_message = (
            self.validator.initialize()
        )

        if not initialized:

            return (
                False,
                (
                    "MT5 initialization failed: "
                    f"{init_message}"
                ),
            )

        # --------------------------------------------------------
        # BROKER METADATA
        # --------------------------------------------------------

        (
            metadata_ok,
            metadata_message,
            symbol_info,
            broker_symbol,
        ) = self._get_broker_metadata(
            symbol
        )

        if not metadata_ok:

            return (
                False,
                metadata_message,
            )

        if symbol_info is None:

            return (
                False,
                "Broker symbol metadata is unavailable.",
            )

        if not broker_symbol:

            return (
                False,
                "Broker symbol is unavailable.",
            )

        # --------------------------------------------------------
        # PRICE STRUCTURE
        # --------------------------------------------------------

        structure_ok, structure_message = (
            self.validator.validate_price_structure(
                direction,
                entry,
                stop_loss,
                take_profit,
            )
        )

        if not structure_ok:

            return (
                False,
                (
                    "Price structure rejected: "
                    f"{structure_message}"
                ),
            )

        # --------------------------------------------------------
        # BROKER-AWARE RISK SIZING
        # --------------------------------------------------------

        (
            risk_ok,
            raw_volume,
            safe_volume,
            loss_per_lot,
            risk_message,
        ) = self._calculate_broker_lot_size(
            trade,
            symbol_info,
        )

        # --------------------------------------------------------
        # ATTACH DIAGNOSTIC DATA
        # --------------------------------------------------------

        try:

            trade.broker_symbol = (
                broker_symbol
            )

            trade.raw_lot_size = (
                raw_volume
            )

            trade.safe_lot_size = (
                safe_volume
            )

            trade.risk_percent = float(
                getattr(
                    self.risk_manager,
                    "risk_percent",
                    1.0,
                )
            )

            trade.risk_usd = (
                self.risk_manager.calculate_risk_amount()
            )

            trade.tick_size = (
                self._get_tick_size(
                    symbol_info
                )
            )

            trade.tick_value = (
                self._get_tick_value(
                    symbol_info
                )
            )

            (
                trade.volume_min,
                trade.volume_max,
                trade.volume_step,
            ) = self._get_volume_constraints(
                symbol_info
            )

            trade.loss_per_lot = (
                loss_per_lot
            )

        except Exception as exc:

            logger.warning(
                "Could not attach execution diagnostics: %s",
                exc,
            )

        if not risk_ok:

            return (
                False,
                risk_message,
            )

        # --------------------------------------------------------
        # RISK MANAGER PROTECTION
        # --------------------------------------------------------

        risk_summary = (
            self.risk_manager.get_risk_summary(
                stop_loss_pips=(
                    self._calculate_generic_stop_pips(
                        trade
                    )
                )
            )
        )

        if not risk_summary.get(
            "trading_allowed",
            False,
        ):

            return (
                False,
                (
                    "Risk manager blocked execution: "
                    f"{risk_summary.get('reason', 'Unknown reason')}"
                ),
            )

        # --------------------------------------------------------
        # BROKER VOLUME NORMALIZATION
        # --------------------------------------------------------

        (
            volume_ok,
            normalized_volume,
            volume_message,
        ) = self.validator.normalize_volume(
            safe_volume,
            symbol_info,
        )

        if not volume_ok:

            return (
                False,
                (
                    "Broker volume validation failed: "
                    f"{volume_message}"
                ),
            )

        if normalized_volume <= 0:

            return (
                False,
                "Broker normalized volume is zero.",
            )

        # Attach final normalized volume.
        try:

            trade.safe_lot_size = (
                normalized_volume
            )

            trade.lot_size = (
                normalized_volume
            )

        except Exception:
            pass

        # --------------------------------------------------------
        # FINAL MT5 DRY-RUN
        # --------------------------------------------------------

        try:

            validation = (
                self.validator.dry_run_order_check(
                    trendguard_symbol=symbol,
                    direction=direction,
                    volume=normalized_volume,
                    entry=entry,
                    stop_loss=stop_loss,
                    take_profit=take_profit,
                )
            )

        except Exception as exc:

            logger.exception(
                "MT5 dry-run validation failed."
            )

            return (
                False,
                (
                    "MT5 dry-run validation "
                    f"failed: {exc}"
                ),
            )

        # Attach validation result.
        try:

            trade.mt5_validation = (
                validation
            )

        except Exception:
            pass

        if not validation.approved:

            return (
                False,
                (
                    "MT5 order_check rejected "
                    "the trade: "
                    f"{validation.reason}"
                ),
            )

        # --------------------------------------------------------
        # FINAL SAFETY ASSERTION
        # --------------------------------------------------------

        if self.order_send_enabled:

            logger.info(
                "order_send_enabled is currently True. "
                "can_execute() still will not call "
                "order_send() itself -- only execute_trade() "
                "does that, and only after this dry-run "
                "approval."
            )

        # --------------------------------------------------------
        # SUCCESS
        # --------------------------------------------------------

        return (
            True,
            (
                "Execution validation approved "
                "for MT5 dry-run. "
                "No live order was submitted by can_execute(). "
                "Call execute_trade() separately to go live."
            ),
        )

    # ============================================================
    # LIVE EXECUTION  (GATED, OPT-IN)
    # ============================================================

    def execute_trade(
        self,
        trade: Any,
    ) -> Tuple[
        bool,
        str,
        Optional[MT5OrderResult],
    ]:
        """
        Submit a LIVE order for a trade that has already passed
        can_execute().

        Returns (success, message, order_result).

        HARD GATES:

            1. self.order_send_enabled must be True. This is never
               set True inside this class -- it must be flipped
               deliberately by whatever constructs ExecutionManager
               (e.g. from an environment variable that defaults to
               "false").

            2. trade.mt5_validation must exist and have
               approved=True. This is set by can_execute() when it
               calls dry_run_order_check(). If can_execute() was
               never run, or it rejected the trade, this refuses.

            3. Daily trade limit is re-checked here too, in case
               execute_trade() is called some time after
               can_execute() and other trades have landed in
               between.

        On success, this calls record_trade() to increment the daily
        counter -- can_execute() itself never does this, since
        checking whether a trade *could* execute must not have side
        effects.
        """

        if not self.order_send_enabled:

            return (
                False,
                (
                    "Live trading is disabled "
                    "(order_send_enabled=False). "
                    "This must be explicitly enabled before any "
                    "live order can be sent."
                ),
                None,
            )

        if trade is None:

            return (
                False,
                "Trade/signal object is None.",
                None,
            )

        validation = getattr(
            trade,
            "mt5_validation",
            None,
        )

        if validation is None:

            return (
                False,
                (
                    "No MT5 validation found on this trade. "
                    "Run can_execute(trade) first and confirm "
                    "it returned True before calling "
                    "execute_trade()."
                ),
                None,
            )

        if not getattr(
            validation,
            "approved",
            False,
        ):

            return (
                False,
                (
                    "Refusing to execute: the attached MT5 "
                    "validation was not approved "
                    f"({getattr(validation, 'reason', 'unknown reason')})."
                ),
                None,
            )

        max_trades = getattr(
            self.risk_manager,
            "max_trades_per_day",
            None,
        )

        if (
            max_trades is not None
            and self.trades_today >= int(
                max_trades
            )
        ):

            return (
                False,
                (
                    "Daily trade limit reached: "
                    f"{self.trades_today}/"
                    f"{max_trades}."
                ),
                None,
            )

        try:

            order_result = (
                self.validator.submit_order(
                    validation,
                    confirm_live=True,
                )
            )

        except Exception as exc:

            logger.exception(
                "submit_order() raised an exception."
            )

            return (
                False,
                f"Live order submission failed: {exc}",
                None,
            )

        if not order_result.success:

            return (
                False,
                order_result.reason,
                order_result,
            )

        # Only count it once it actually went through.
        self.record_trade(trade)

        try:

            trade.order_result = (
                order_result
            )

        except Exception:
            pass

        return (
            True,
            order_result.reason,
            order_result,
        )

    # ============================================================
    # RECORD TRADE
    # ============================================================

    def record_trade(
        self,
        trade: Any,
    ) -> None:
        """
        Record a trade only after the surrounding application
        confirms that it should count.

        Called automatically by execute_trade() on a successful
        live fill. This method itself does NOT place an order.
        """

        self.trades_today += 1

        try:

            self.account.daily_trades = (
                self.trades_today
            )

        except Exception:
            pass

        logger.info(
            "ExecutionManager recorded trade. "
            "Trades today: %s",
            self.trades_today,
        )

    # ============================================================
    # STATUS
    # ============================================================

    def get_status(
        self,
    ) -> dict:
        """
        Return execution-manager safety status.
        """

        return {
            "trades_today": self.trades_today,
            "max_trades_per_day": getattr(
                self.risk_manager,
                "max_trades_per_day",
                None,
            ),
            "risk_percent": getattr(
                self.risk_manager,
                "risk_percent",
                None,
            ),
            "max_drawdown_percent": getattr(
                self.risk_manager,
                "max_drawdown_percent",
                None,
            ),
            "min_confidence": (
                self.MIN_EXECUTION_CONFIDENCE
            ),
            "dry_run_only": self.dry_run_only,
            "order_send_enabled": (
                self.order_send_enabled
            ),
        }