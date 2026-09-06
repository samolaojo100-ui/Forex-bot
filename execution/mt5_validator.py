"""
TrendGuard AI — MT5 Broker Validator

SAFE VALIDATION ONLY.

This module:
    - connects to the locally installed MetaTrader 5 terminal
    - resolves TrendGuard symbols to broker symbols
    - reads broker symbol metadata
    - validates price / SL / TP structure
    - validates broker volume constraints
    - calculates theoretical margin
    - performs MT5 order_check()

IMPORTANT:
    This module NEVER calls mt5.order_send().
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import MetaTrader5 as mt5


# ---------------------------------------------------------------------------
# TrendGuard symbol -> possible broker symbols
# ---------------------------------------------------------------------------

SYMBOL_ALIASES = {
    "EUR/USD": [
        "EURUSD.",
        "EURUSD",
    ],
    "GBP/USD": [
        "GBPUSD.",
        "GBPUSD",
    ],
    "USD/JPY": [
        "USDJPY.",
        "USDJPY",
    ],
    "XAU/USD": [
        "XAUUSD.",
        "XAUUSD",
    ],
    "BTC/USD": [
        "BTCUSD.",
        "BTCUSD.",
    ],
}


# ---------------------------------------------------------------------------
# Validation result
# ---------------------------------------------------------------------------

@dataclass
class MT5ValidationResult:
    """
    Result returned by the MT5 validation pipeline.

    approved=True means:
        The proposed request passed our local checks AND
        MT5 order_check() accepted the request.

    It does NOT mean an order was placed.
    """

    approved: bool
    reason: str

    symbol: str = ""
    direction: str = ""

    volume: float = 0.0

    entry: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0

    margin: float = 0.0
    margin_free: float = 0.0

    retcode: Optional[int] = None
    order_check_comment: str = ""

    symbol_info: Optional[Any] = None
    raw_check: Optional[Any] = None

    def as_dict(self) -> dict:
        """
        Convert the result into a JSON-friendly dictionary.
        """

        return {
            "approved": self.approved,
            "reason": self.reason,
            "symbol": self.symbol,
            "direction": self.direction,
            "volume": self.volume,
            "entry": self.entry,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "margin": self.margin,
            "margin_free": self.margin_free,
            "retcode": self.retcode,
            "order_check_comment": self.order_check_comment,
        }


# ---------------------------------------------------------------------------
# MT5 Broker Validator
# ---------------------------------------------------------------------------

class MT5BrokerValidator:
    """
    Broker-aware MetaTrader 5 validation layer.

    This class is deliberately validation-only.

    It may call:

        mt5.initialize()
        mt5.terminal_info()
        mt5.account_info()
        mt5.symbols_get()
        mt5.symbol_info()
        mt5.symbol_info_tick()
        mt5.symbol_select()
        mt5.order_calc_margin()
        mt5.order_check()

    It NEVER calls:

        mt5.order_send()
    """

    def __init__(
        self,
        magic: int = 2026001,
        deviation: int = 20,
    ) -> None:

        self.magic = int(magic)
        self.deviation = int(deviation)

    # =======================================================================
    # CONNECTION
    # =======================================================================

    def initialize(self) -> tuple[bool, str]:
        """
        Initialize the MetaTrader 5 Python connection.

        If the terminal is already connected, it is reused.
        """

        try:
            terminal = mt5.terminal_info()

            if terminal is not None:
                return True, "MT5 terminal already connected."

        except Exception as exc:
            return False, f"Unable to inspect MT5 terminal: {exc}"

        try:
            initialized = mt5.initialize()

        except Exception as exc:
            return False, f"MT5 initialize exception: {exc}"

        if not initialized:
            return False, (
                f"MT5 initialize failed: {mt5.last_error()}"
            )

        terminal = mt5.terminal_info()

        if terminal is None:
            return False, (
                "MT5 initialized but terminal_info() returned None."
            )

        return True, "MT5 initialized successfully."

    def shutdown(self) -> None:
        """
        Shut down the Python MT5 connection.

        This does not close the MT5 desktop terminal.
        """

        try:
            mt5.shutdown()
        except Exception:
            pass

    # =======================================================================
    # ACCOUNT
    # =======================================================================

    def get_account_info(
        self,
    ) -> tuple[Optional[Any], Optional[str]]:
        """
        Return the currently connected MT5 account information.
        """

        initialized, reason = self.initialize()

        if not initialized:
            return None, reason

        account = mt5.account_info()

        if account is None:
            return None, (
                f"account_info() failed: {mt5.last_error()}"
            )

        return account, None

    # =======================================================================
    # SYMBOL RESOLUTION
    # =======================================================================

    def resolve_symbol(
        self,
        trendguard_symbol: str,
    ) -> Optional[str]:
        """
        Convert a TrendGuard symbol into the broker's actual MT5 symbol.

        Examples:

            EUR/USD -> EURUSD.
            GBP/USD -> GBPUSD.
            USD/JPY -> USDJPY.
            XAU/USD -> XAUUSD.

        The terminal is automatically initialized first.
        """

        initialized, _reason = self.initialize()

        if not initialized:
            return None

        if not trendguard_symbol:
            return None

        requested = trendguard_symbol.strip().upper()

        candidates = SYMBOL_ALIASES.get(
            requested,
            [requested],
        )

        # ------------------------------------------------------------------
        # 1. Exact known aliases.
        # ------------------------------------------------------------------

        for candidate in candidates:

            try:
                info = mt5.symbol_info(candidate)

            except Exception:
                continue

            if info is not None:

                if not info.visible:
                    try:
                        mt5.symbol_select(
                            candidate,
                            True,
                        )
                    except Exception:
                        pass

                return candidate

        # ------------------------------------------------------------------
        # 2. Search broker's entire symbol list.
        # ------------------------------------------------------------------

        try:
            symbols = mt5.symbols_get()

        except Exception:
            symbols = None

        if symbols is None:
            return None

        compact = requested.replace("/", "")

        # ------------------------------------------------------------------
        # 3. Exact compact match.
        # ------------------------------------------------------------------

        for info in symbols:

            try:
                name = info.name.upper()
            except Exception:
                continue

            if name == compact:

                if not info.visible:
                    try:
                        mt5.symbol_select(
                            info.name,
                            True,
                        )
                    except Exception:
                        pass

                return info.name

        # ------------------------------------------------------------------
        # 4. Broker suffix match.
        #
        # Examples:
        #
        # EURUSD.
        # EURUSDm
        # EURUSD.a
        # ------------------------------------------------------------------

        for info in symbols:

            try:
                name = info.name.upper()
            except Exception:
                continue

            if name.startswith(compact):

                if not info.visible:
                    try:
                        mt5.symbol_select(
                            info.name,
                            True,
                        )
                    except Exception:
                        pass

                return info.name

        return None

    # =======================================================================
    # SYMBOL INFORMATION
    # =======================================================================

    def get_symbol_info(
        self,
        trendguard_symbol: str,
    ) -> tuple[
        Optional[str],
        Optional[Any],
        Optional[str],
    ]:
        """
        Resolve a TrendGuard symbol and return broker metadata.
        """

        broker_symbol = self.resolve_symbol(
            trendguard_symbol
        )

        if broker_symbol is None:
            return (
                None,
                None,
                (
                    f"Broker symbol not found for "
                    f"{trendguard_symbol}."
                ),
            )

        info = mt5.symbol_info(
            broker_symbol
        )

        if info is None:
            return (
                None,
                None,
                (
                    f"symbol_info() failed for "
                    f"{broker_symbol}: "
                    f"{mt5.last_error()}"
                ),
            )

        return broker_symbol, info, None

    # =======================================================================
    # VOLUME
    # =======================================================================

    @staticmethod
    def _volume_precision(
        step: float,
    ) -> int:
        """
        Determine the decimal precision needed for a broker's
        volume step.

        Examples:

            1.0  -> 0
            0.1  -> 1
            0.01 -> 2
            0.001 -> 3
        """

        if step >= 1:
            return 0

        precision = 0
        value = float(step)

        while (
            precision < 8
            and abs(round(value) - value) > 1e-10
        ):
            value *= 10
            precision += 1

        return precision

    def normalize_volume(
        self,
        volume: float,
        info: Any,
    ) -> tuple[
        bool,
        float,
        str,
    ]:
        """
        Validate volume against broker constraints.

        IMPORTANT:

        If the calculated risk-based volume is below the broker
        minimum, we BLOCK the trade.

        We do NOT increase the volume to the broker minimum because
        doing so could increase the user's intended risk.
        """

        try:
            volume = float(volume)

        except (TypeError, ValueError):
            return (
                False,
                0.0,
                "Invalid volume.",
            )

        if volume <= 0:
            return (
                False,
                0.0,
                "Volume must be greater than zero.",
            )

        try:
            volume_min = float(
                info.volume_min
            )

            volume_max = float(
                info.volume_max
            )

            volume_step = float(
                info.volume_step
            )

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):
            return (
                False,
                0.0,
                "Broker volume metadata is invalid.",
            )

        if volume_min <= 0:
            return (
                False,
                0.0,
                "Broker minimum volume is invalid.",
            )

        if volume_max < volume_min:
            return (
                False,
                0.0,
                "Broker maximum volume is invalid.",
            )

        if volume_step <= 0:
            return (
                False,
                0.0,
                "Broker volume step is invalid.",
            )

        # Never automatically increase risk.
        if volume < volume_min:

            return (
                False,
                0.0,
                (
                    f"Calculated volume {volume:g} "
                    f"is below broker minimum "
                    f"{volume_min:g}. "
                    f"Trade blocked."
                ),
            )

        # Cap excessive volume.
        if volume > volume_max:
            volume = volume_max

        # Round DOWN to broker step.
        steps = int(
            volume / volume_step
        )

        normalized = (
            steps * volume_step
        )

        precision = self._volume_precision(
            volume_step
        )

        normalized = round(
            normalized,
            precision,
        )

        if normalized < volume_min:

            return (
                False,
                0.0,
                (
                    f"Normalized volume "
                    f"{normalized:g} is below "
                    f"broker minimum "
                    f"{volume_min:g}. "
                    f"Trade blocked."
                ),
            )

        if normalized > volume_max:

            normalized = round(
                volume_max,
                precision,
            )

        return (
            True,
            normalized,
            "Volume accepted.",
        )

    # =======================================================================
    # PRICE
    # =======================================================================

    @staticmethod
    def normalize_price(
        price: float,
        info: Any,
    ) -> float:
        """
        Normalize a price to the broker's supported digits.
        """

        return round(
            float(price),
            int(info.digits),
        )

    # =======================================================================
    # CURRENT TICK
    # =======================================================================

    def get_tick(
        self,
        broker_symbol: str,
    ) -> tuple[
        Optional[Any],
        Optional[str],
    ]:
        """
        Get the current broker tick.
        """

        tick = mt5.symbol_info_tick(
            broker_symbol
        )

        if tick is None:

            return (
                None,
                (
                    f"Unable to obtain current tick "
                    f"for {broker_symbol}: "
                    f"{mt5.last_error()}"
                ),
            )

        try:
            bid = float(tick.bid)
            ask = float(tick.ask)

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):
            return (
                None,
                f"Invalid tick returned for {broker_symbol}.",
            )

        if bid <= 0 or ask <= 0:

            return (
                None,
                (
                    f"Invalid market prices for "
                    f"{broker_symbol}: "
                    f"bid={bid}, ask={ask}"
                ),
            )

        if ask < bid:

            return (
                None,
                (
                    f"Invalid market spread for "
                    f"{broker_symbol}: "
                    f"bid={bid}, ask={ask}"
                ),
            )

        return tick, None

    # =======================================================================
    # PRICE STRUCTURE
    # =======================================================================

    def validate_price_structure(
        self,
        direction: str,
        entry: float,
        stop_loss: float,
        take_profit: float,
    ) -> tuple[
        bool,
        str,
    ]:
        """
        Validate basic BUY/SELL price relationships.
        """

        direction = str(
            direction
        ).strip().upper()

        if direction not in {
            "BUY",
            "SELL",
        }:
            return (
                False,
                f"Unsupported direction: {direction}",
            )

        try:
            entry = float(entry)
            stop_loss = float(stop_loss)
            take_profit = float(take_profit)

        except (
            TypeError,
            ValueError,
        ):
            return (
                False,
                "Price values must be numeric.",
            )

        if entry <= 0:

            return (
                False,
                "Entry price must be greater than zero.",
            )

        if stop_loss <= 0:

            return (
                False,
                "Stop-loss must be greater than zero.",
            )

        if take_profit <= 0:

            return (
                False,
                "Take-profit must be greater than zero.",
            )

        if direction == "BUY":

            if not stop_loss < entry:

                return (
                    False,
                    "BUY requires stop-loss below entry.",
                )

            if not take_profit > entry:

                return (
                    False,
                    "BUY requires take-profit above entry.",
                )

        else:

            if not stop_loss > entry:

                return (
                    False,
                    "SELL requires stop-loss above entry.",
                )

            if not take_profit < entry:

                return (
                    False,
                    "SELL requires take-profit below entry.",
                )

        return (
            True,
            "Price structure accepted.",
        )

    # =======================================================================
    # STOP DISTANCE
    # =======================================================================

    def validate_stop_distance(
        self,
        direction: str,
        entry: float,
        stop_loss: float,
        info: Any,
    ) -> tuple[
        bool,
        str,
    ]:
        """
        Validate the stop-loss distance against the broker's
        stop-level requirement when available.
        """

        direction = direction.upper()

        point = float(
            getattr(info, "point", 0.0)
            or 0.0
        )

        stops_level = float(
            getattr(info, "trade_stops_level", 0.0)
            or 0.0
        )

        if point <= 0:
            return (
                True,
                "Broker point size unavailable; stop-level distance not enforced.",
            )

        if stops_level <= 0:
            return (
                True,
                "Broker stop-level requirement is zero.",
            )

        minimum_distance = (
            stops_level * point
        )

        distance = abs(
            float(entry) - float(stop_loss)
        )

        if distance + 1e-12 < minimum_distance:

            return (
                False,
                (
                    f"Stop-loss distance "
                    f"{distance:g} is below broker "
                    f"minimum distance "
                    f"{minimum_distance:g}."
                ),
            )

        return (
            True,
            "Stop-loss distance accepted.",
        )

    # =======================================================================
    # MARGIN
    # =======================================================================

    def calculate_margin(
        self,
        broker_symbol: str,
        direction: str,
        volume: float,
        price: float,
    ) -> tuple[
        Optional[float],
        Optional[str],
    ]:
        """
        Calculate theoretical required margin.
        """

        direction = direction.upper()

        if direction == "BUY":

            order_type = (
                mt5.ORDER_TYPE_BUY
            )

        elif direction == "SELL":

            order_type = (
                mt5.ORDER_TYPE_SELL
            )

        else:

            return (
                None,
                f"Unsupported direction: {direction}",
            )

        margin = mt5.order_calc_margin(
            order_type,
            broker_symbol,
            float(volume),
            float(price),
        )

        if margin is None:

            return (
                None,
                (
                    f"order_calc_margin() failed: "
                    f"{mt5.last_error()}"
                ),
            )

        return float(margin), None

    # =======================================================================
    # FILLING MODE
    # =======================================================================

    @staticmethod
    def get_filling_mode(
        info: Any,
    ) -> int:
        """
        Select a supported filling mode.

        MT5's symbol filling_mode is a bitmask, so prefer FOK,
        then IOC, then RETURN where supported.
        """

        filling_mode = int(
            getattr(info, "filling_mode", 0)
            or 0
        )

        # FOK
        if filling_mode & (
            1 << mt5.ORDER_FILLING_FOK
        ):
            return mt5.ORDER_FILLING_FOK

        # IOC
        if filling_mode & (
            1 << mt5.ORDER_FILLING_IOC
        ):
            return mt5.ORDER_FILLING_IOC

        # RETURN is commonly accepted by many market/exchange setups,
        # but we only use it as a fallback.
        return mt5.ORDER_FILLING_RETURN

    # =======================================================================
    # DRY-RUN ORDER CHECK
    # =======================================================================

    def dry_run_order_check(
        self,
        trendguard_symbol: str,
        direction: str,
        volume: float,
        entry: float,
        stop_loss: float,
        take_profit: float,
    ) -> MT5ValidationResult:
        """
        Validate a proposed trade through MT5 order_check().

        SAFETY:

            mt5.order_check()  -> YES
            mt5.order_send()   -> NEVER

        The method does not place an order.
        """

        direction = str(
            direction
        ).strip().upper()

        # ------------------------------------------------------------------
        # Connection
        # ------------------------------------------------------------------

        initialized, connection_reason = (
            self.initialize()
        )

        if not initialized:

            return MT5ValidationResult(
                approved=False,
                reason=connection_reason,
                direction=direction,
            )

        # ------------------------------------------------------------------
        # Symbol
        # ------------------------------------------------------------------

        (
            broker_symbol,
            info,
            symbol_error,
        ) = self.get_symbol_info(
            trendguard_symbol
        )

        if symbol_error:

            return MT5ValidationResult(
                approved=False,
                reason=symbol_error,
                direction=direction,
            )

        # ------------------------------------------------------------------
        # Trading mode
        # ------------------------------------------------------------------

        trade_mode = int(
            getattr(
                info,
                "trade_mode",
                mt5.SYMBOL_TRADE_MODE_DISABLED,
            )
        )

        if trade_mode == (
            mt5.SYMBOL_TRADE_MODE_DISABLED
        ):

            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"Trading disabled for "
                    f"{broker_symbol}."
                ),
                symbol=broker_symbol,
                direction=direction,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Direction
        # ------------------------------------------------------------------

        if direction not in {
            "BUY",
            "SELL",
        }:

            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"Unsupported direction: "
                    f"{direction}"
                ),
                symbol=broker_symbol,
                direction=direction,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Volume
        # ------------------------------------------------------------------

        (
            volume_ok,
            normalized_volume,
            volume_reason,
        ) = self.normalize_volume(
            volume,
            info,
        )

        if not volume_ok:

            return MT5ValidationResult(
                approved=False,
                reason=volume_reason,
                symbol=broker_symbol,
                direction=direction,
                volume=float(volume),
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Normalize prices
        # ------------------------------------------------------------------

        try:

            normalized_entry = (
                self.normalize_price(
                    entry,
                    info,
                )
            )

            normalized_sl = (
                self.normalize_price(
                    stop_loss,
                    info,
                )
            )

            normalized_tp = (
                self.normalize_price(
                    take_profit,
                    info,
                )
            )

        except (
            TypeError,
            ValueError,
            AttributeError,
        ):

            return MT5ValidationResult(
                approved=False,
                reason="Invalid price values.",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Price structure
        # ------------------------------------------------------------------

        (
            structure_ok,
            structure_reason,
        ) = self.validate_price_structure(
            direction,
            normalized_entry,
            normalized_sl,
            normalized_tp,
        )

        if not structure_ok:

            return MT5ValidationResult(
                approved=False,
                reason=structure_reason,
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Stop distance
        # ------------------------------------------------------------------

        (
            stop_ok,
            stop_reason,
        ) = self.validate_stop_distance(
            direction,
            normalized_entry,
            normalized_sl,
            info,
        )

        if not stop_ok:

            return MT5ValidationResult(
                approved=False,
                reason=stop_reason,
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Current tick
        # ------------------------------------------------------------------

        tick, tick_error = self.get_tick(
            broker_symbol
        )

        if tick_error:

            return MT5ValidationResult(
                approved=False,
                reason=tick_error,
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Executable market price
        # ------------------------------------------------------------------

        if direction == "BUY":

            order_type = (
                mt5.ORDER_TYPE_BUY
            )

            request_price = float(
                tick.ask
            )

        else:

            order_type = (
                mt5.ORDER_TYPE_SELL
            )

            request_price = float(
                tick.bid
            )

        request_price = self.normalize_price(
            request_price,
            info,
        )

        # ------------------------------------------------------------------
        # Margin
        # ------------------------------------------------------------------

        (
            margin,
            margin_error,
        ) = self.calculate_margin(
            broker_symbol,
            direction,
            normalized_volume,
            request_price,
        )

        if margin_error:

            return MT5ValidationResult(
                approved=False,
                reason=margin_error,
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Account
        # ------------------------------------------------------------------

        account = mt5.account_info()

        if account is None:

            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"account_info() failed: "
                    f"{mt5.last_error()}"
                ),
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                margin=float(margin),
                symbol_info=info,
            )

        balance = float(
            getattr(
                account,
                "balance",
                0.0,
            )
            or 0.0
        )

        equity = float(
            getattr(
                account,
                "equity",
                0.0,
            )
            or 0.0
        )

        margin_free = float(
            getattr(
                account,
                "margin_free",
                0.0,
            )
            or 0.0
        )

        # ------------------------------------------------------------------
        # Margin safety
        # ------------------------------------------------------------------

        if margin > margin_free:

            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"Required margin "
                    f"{margin:.2f} exceeds free "
                    f"margin {margin_free:.2f}."
                ),
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                margin=float(margin),
                margin_free=margin_free,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Build order-check request.
        #
        # This is ONLY passed to mt5.order_check().
        # ------------------------------------------------------------------

        filling_mode = (
            self.get_filling_mode(info)
        )

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": broker_symbol,
            "volume": normalized_volume,
            "type": order_type,
            "price": request_price,
            "sl": normalized_sl,
            "tp": normalized_tp,
            "deviation": self.deviation,
            "magic": self.magic,
            "comment": "TrendGuard DRY RUN",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }

        # ------------------------------------------------------------------
        # SAFETY BOUNDARY
        #
        # We intentionally call order_check().
        #
        # There is deliberately NO order_send() anywhere in this module.
        # ------------------------------------------------------------------

        check = mt5.order_check(
            request
        )

        if check is None:

            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"order_check() returned None: "
                    f"{mt5.last_error()}"
                ),
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                margin=float(margin),
                margin_free=margin_free,
                symbol_info=info,
            )

        # ------------------------------------------------------------------
        # Interpret MT5 result.
        # ------------------------------------------------------------------

        retcode = int(
            getattr(
                check,
                "retcode",
                -1,
            )
        )

        comment = str(
            getattr(
                check,
                "comment",
                "",
            )
            or ""
        )

        # For order_check(), retcode=0 with "Done" is what your
        # previously tested Headway demo returned.
        #
        # We therefore treat zero as the clean dry-run acceptance
        # condition rather than pretending that order_check() itself
        # returns the same retcodes as order_send().
        approved = (
            retcode == 0
        )

        if approved:

            reason = (
                "MT5 order_check() accepted "
                "the dry-run request."
            )

        else:

            reason = (
                "MT5 order_check() rejected "
                f"the request: {comment}"
            )

        checked_margin = float(
            getattr(
                check,
                "margin",
                margin,
            )
            or margin
        )

        checked_margin_free = float(
            getattr(
                check,
                "margin_free",
                margin_free,
            )
            or margin_free
        )

        return MT5ValidationResult(
            approved=approved,
            reason=reason,
            symbol=broker_symbol,
            direction=direction,
            volume=normalized_volume,
            entry=normalized_entry,
            stop_loss=normalized_sl,
            take_profit=normalized_tp,
            margin=checked_margin,
            margin_free=checked_margin_free,
            retcode=retcode,
            order_check_comment=comment,
            symbol_info=info,
            raw_check=check,
        )


# ---------------------------------------------------------------------------
# Convenience function
# ---------------------------------------------------------------------------

def validate_mt5_dry_run(
    symbol: str,
    direction: str,
    volume: float,
    entry: float,
    stop_loss: float,
    take_profit: float,
) -> MT5ValidationResult:
    """
    Convenience wrapper around MT5BrokerValidator.
    """

    validator = MT5BrokerValidator()

    return validator.dry_run_order_check(
        trendguard_symbol=symbol,
        direction=direction,
        volume=volume,
        entry=entry,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )