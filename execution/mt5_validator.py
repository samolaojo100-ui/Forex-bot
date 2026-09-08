"""
TrendGuard AI — MT5 Broker Validator

VALIDATION + LIVE EXECUTION.

This module:
    - optionally connects to a locally installed MetaTrader 5 terminal
    - resolves TrendGuard symbols to broker symbols
    - reads broker symbol metadata
    - validates price / SL / TP structure
    - validates broker volume constraints
    - calculates theoretical margin
    - performs MT5 order_check()  (dry-run validation)
    - performs MT5 order_send()   (LIVE execution — opt-in only)

IMPORTANT:
    dry_run_order_check() NEVER places a live order.

    submit_order() DOES place a live order, but only when:
        - it is given an already-approved MT5ValidationResult
          (i.e. dry_run_order_check() already ran and approved it), AND
        - confirm_live=True is passed explicitly.

    There is no path from "signal generated" to "order sent"
    that skips both of those gates.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Optional MetaTrader 5 import
# ---------------------------------------------------------------------------

try:
    import MetaTrader5 as mt5

    MT5_AVAILABLE = True
    MT5_IMPORT_ERROR: Optional[str] = None

except (ImportError, ModuleNotFoundError) as exc:
    mt5 = None
    MT5_AVAILABLE = False
    MT5_IMPORT_ERROR = str(exc)


def mt5_status() -> dict[str, Any]:
    """
    Return a safe status description of the MT5 Python dependency.
    """

    if not MT5_AVAILABLE or mt5 is None:
        return {
            "available": False,
            "connected": False,
            "reason": (
                "MetaTrader5 Python package is unavailable. "
                f"Import error: {MT5_IMPORT_ERROR or 'unknown error'}"
            ),
        }

    try:
        terminal = mt5.terminal_info()

        if terminal is None:
            return {
                "available": True,
                "connected": False,
                "reason": "MetaTrader5 package is installed, but no terminal is connected.",
            }

        return {
            "available": True,
            "connected": True,
            "reason": "MetaTrader5 package and terminal are available.",
        }

    except Exception as exc:
        return {
            "available": True,
            "connected": False,
            "reason": f"Unable to inspect MT5 terminal: {exc}",
        }


def _require_mt5() -> tuple[bool, Optional[str]]:
    """
    Verify that the MetaTrader5 Python package is available.
    This does NOT initialize MT5.
    """

    if not MT5_AVAILABLE or mt5 is None:
        return (
            False,
            (
                "MetaTrader5 is unavailable on this platform. "
                f"Import error: {MT5_IMPORT_ERROR or 'unknown error'}"
            ),
        )

    return True, None


# ---------------------------------------------------------------------------
# TrendGuard symbol -> possible broker symbols
# ---------------------------------------------------------------------------

SYMBOL_ALIASES = {
    "EUR/USD": ["EURUSD.", "EURUSD"],
    "GBP/USD": ["GBPUSD.", "GBPUSD"],
    "USD/JPY": ["USDJPY.", "USDJPY"],
    "XAU/USD": ["XAUUSD.", "XAUUSD"],
    "BTC/USD": ["BTCUSD.", "BTCUSD"],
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

    It does NOT mean a trade was placed.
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

    def as_dict(self) -> dict[str, Any]:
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
# Live order execution result
# ---------------------------------------------------------------------------

@dataclass
class MT5OrderResult:
    """
    Result returned by submit_order().

    success=True means MT5 accepted and filled the live order.

    This dataclass intentionally mirrors MT5ValidationResult's shape
    so calling code (Telegram formatting, DB persistence) can handle
    both consistently, but it is a SEPARATE type so "validation
    approved" and "order placed" can never be confused in code.
    """

    success: bool
    reason: str

    symbol: str = ""
    direction: str = ""

    volume: float = 0.0

    requested_price: float = 0.0
    filled_price: float = 0.0

    stop_loss: float = 0.0
    take_profit: float = 0.0

    ticket: Optional[int] = None
    retcode: Optional[int] = None
    order_comment: str = ""

    raw_result: Optional[Any] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "reason": self.reason,
            "symbol": self.symbol,
            "direction": self.direction,
            "volume": self.volume,
            "requested_price": self.requested_price,
            "filled_price": self.filled_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "ticket": self.ticket,
            "retcode": self.retcode,
            "order_comment": self.order_comment,
        }


# MT5 retcodes that mean "the order actually went through".
# 10009 = TRADE_RETCODE_DONE
# 10010 = TRADE_RETCODE_DONE_PARTIAL
_SUCCESS_RETCODES = {10009, 10010}


# ---------------------------------------------------------------------------
# MT5 Broker Validator
# ---------------------------------------------------------------------------

class MT5BrokerValidator:
    """
    Broker-aware MetaTrader 5 validation + execution layer.

    dry_run_order_check() -> validation only, never places an order.
    submit_order()        -> LIVE execution, opt-in, gated, logged.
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
        available, reason = _require_mt5()

        if not available:
            return False, reason or "MetaTrader5 unavailable."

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

        try:
            terminal = mt5.terminal_info()
        except Exception as exc:
            return False, f"Unable to inspect initialized MT5 terminal: {exc}"

        if terminal is None:
            return False, (
                "MT5 initialized but terminal_info() returned None."
            )

        return True, "MT5 initialized successfully."

    def shutdown(self) -> None:
        if not MT5_AVAILABLE or mt5 is None:
            return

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
        initialized, reason = self.initialize()

        if not initialized:
            return None, reason

        try:
            account = mt5.account_info()
        except Exception as exc:
            return None, f"account_info() exception: {exc}"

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

        for candidate in candidates:
            try:
                info = mt5.symbol_info(candidate)
            except Exception:
                continue

            if info is not None:
                if not getattr(info, "visible", True):
                    try:
                        mt5.symbol_select(candidate, True)
                    except Exception:
                        pass
                return candidate

        try:
            symbols = mt5.symbols_get()
        except Exception:
            symbols = None

        if symbols is None:
            return None

        compact = requested.replace("/", "")

        for info in symbols:
            try:
                name = info.name.upper()
            except Exception:
                continue

            if name == compact:
                if not getattr(info, "visible", True):
                    try:
                        mt5.symbol_select(info.name, True)
                    except Exception:
                        pass
                return info.name

        for info in symbols:
            try:
                name = info.name.upper()
            except Exception:
                continue

            if name.startswith(compact):
                if not getattr(info, "visible", True):
                    try:
                        mt5.symbol_select(info.name, True)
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
    ) -> tuple[Optional[str], Optional[Any], Optional[str]]:
        broker_symbol = self.resolve_symbol(trendguard_symbol)

        if broker_symbol is None:
            status = mt5_status()
            return (
                None,
                None,
                (
                    f"Broker symbol not found for "
                    f"{trendguard_symbol}. "
                    f"MT5 status: {status['reason']}"
                ),
            )

        try:
            info = mt5.symbol_info(broker_symbol)
        except Exception as exc:
            return (
                None,
                None,
                f"symbol_info() exception for {broker_symbol}: {exc}",
            )

        if info is None:
            return (
                None,
                None,
                f"symbol_info() failed for {broker_symbol}: {mt5.last_error()}",
            )

        return broker_symbol, info, None

    # =======================================================================
    # VOLUME
    # =======================================================================

    @staticmethod
    def _volume_precision(step: float) -> int:
        if step >= 1:
            return 0

        precision = 0
        value = float(step)

        while precision < 8 and abs(round(value) - value) > 1e-10:
            value *= 10
            precision += 1

        return precision

    def normalize_volume(
        self,
        volume: float,
        info: Any,
    ) -> tuple[bool, float, str]:
        try:
            volume = float(volume)
        except (TypeError, ValueError):
            return False, 0.0, "Invalid volume."

        if volume <= 0:
            return False, 0.0, "Volume must be greater than zero."

        try:
            volume_min = float(info.volume_min)
            volume_max = float(info.volume_max)
            volume_step = float(info.volume_step)
        except (AttributeError, TypeError, ValueError):
            return False, 0.0, "Broker volume metadata is invalid."

        if volume_min <= 0:
            return False, 0.0, "Broker minimum volume is invalid."

        if volume_max < volume_min:
            return False, 0.0, "Broker maximum volume is invalid."

        if volume_step <= 0:
            return False, 0.0, "Broker volume step is invalid."

        if volume < volume_min:
            return (
                False,
                0.0,
                (
                    f"Calculated volume {volume:g} is below broker "
                    f"minimum {volume_min:g}. Trade blocked."
                ),
            )

        if volume > volume_max:
            volume = volume_max

        steps = int(volume / volume_step)
        normalized = steps * volume_step

        precision = self._volume_precision(volume_step)
        normalized = round(normalized, precision)

        if normalized < volume_min:
            return (
                False,
                0.0,
                (
                    f"Normalized volume {normalized:g} is below broker "
                    f"minimum {volume_min:g}. Trade blocked."
                ),
            )

        if normalized > volume_max:
            normalized = round(volume_max, precision)

        return True, normalized, "Volume accepted."

    # =======================================================================
    # PRICE
    # =======================================================================

    @staticmethod
    def normalize_price(price: float, info: Any) -> float:
        return round(float(price), int(info.digits))

    # =======================================================================
    # CURRENT TICK
    # =======================================================================

    def get_tick(
        self,
        broker_symbol: str,
    ) -> tuple[Optional[Any], Optional[str]]:
        available, reason = _require_mt5()

        if not available:
            return None, reason

        try:
            tick = mt5.symbol_info_tick(broker_symbol)
        except Exception as exc:
            return None, f"symbol_info_tick() exception: {exc}"

        if tick is None:
            return (
                None,
                f"Unable to obtain current tick for {broker_symbol}: {mt5.last_error()}",
            )

        try:
            bid = float(tick.bid)
            ask = float(tick.ask)
        except (AttributeError, TypeError, ValueError):
            return None, f"Invalid tick returned for {broker_symbol}."

        if bid <= 0 or ask <= 0:
            return (
                None,
                f"Invalid market prices for {broker_symbol}: bid={bid}, ask={ask}",
            )

        if ask < bid:
            return (
                None,
                f"Invalid market spread for {broker_symbol}: bid={bid}, ask={ask}",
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
    ) -> tuple[bool, str]:
        direction = str(direction).strip().upper()

        if direction not in {"BUY", "SELL"}:
            return False, f"Unsupported direction: {direction}"

        try:
            entry = float(entry)
            stop_loss = float(stop_loss)
            take_profit = float(take_profit)
        except (TypeError, ValueError):
            return False, "Price values must be numeric."

        if entry <= 0:
            return False, "Entry price must be greater than zero."

        if stop_loss <= 0:
            return False, "Stop-loss must be greater than zero."

        if take_profit <= 0:
            return False, "Take-profit must be greater than zero."

        if direction == "BUY":
            if not stop_loss < entry:
                return False, "BUY requires stop-loss below entry."
            if not take_profit > entry:
                return False, "BUY requires take-profit above entry."
        else:
            if not stop_loss > entry:
                return False, "SELL requires stop-loss above entry."
            if not take_profit < entry:
                return False, "SELL requires take-profit below entry."

        return True, "Price structure accepted."

    # =======================================================================
    # STOP DISTANCE
    # =======================================================================

    def validate_stop_distance(
        self,
        direction: str,
        entry: float,
        stop_loss: float,
        info: Any,
    ) -> tuple[bool, str]:
        direction = str(direction).strip().upper()

        point = float(getattr(info, "point", 0.0) or 0.0)
        stops_level = float(getattr(info, "trade_stops_level", 0.0) or 0.0)

        if point <= 0:
            return True, "Broker point size unavailable; stop-level distance not enforced."

        if stops_level <= 0:
            return True, "Broker stop-level requirement is zero."

        minimum_distance = stops_level * point
        distance = abs(float(entry) - float(stop_loss))

        if distance + 1e-12 < minimum_distance:
            return (
                False,
                (
                    f"Stop-loss distance {distance:g} is below broker "
                    f"minimum distance {minimum_distance:g}."
                ),
            )

        return True, "Stop-loss distance accepted."

    # =======================================================================
    # MARGIN
    # =======================================================================

    def calculate_margin(
        self,
        broker_symbol: str,
        direction: str,
        volume: float,
        price: float,
    ) -> tuple[Optional[float], Optional[str]]:
        available, reason = _require_mt5()

        if not available:
            return None, reason

        direction = str(direction).strip().upper()

        if direction == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
        elif direction == "SELL":
            order_type = mt5.ORDER_TYPE_SELL
        else:
            return None, f"Unsupported direction: {direction}"

        try:
            margin = mt5.order_calc_margin(
                order_type,
                broker_symbol,
                float(volume),
                float(price),
            )
        except Exception as exc:
            return None, f"order_calc_margin() exception: {exc}"

        if margin is None:
            return None, f"order_calc_margin() failed: {mt5.last_error()}"

        return float(margin), None

    # =======================================================================
    # FILLING MODE
    # =======================================================================

    @staticmethod
    def get_filling_mode(info: Any) -> int:
        if not MT5_AVAILABLE or mt5 is None:
            return 0

        filling_mode = int(getattr(info, "filling_mode", 0) or 0)

        if filling_mode & (1 << mt5.ORDER_FILLING_FOK):
            return mt5.ORDER_FILLING_FOK

        if filling_mode & (1 << mt5.ORDER_FILLING_IOC):
            return mt5.ORDER_FILLING_IOC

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
        Validate a proposed request through MT5 order_check().
        This is a validation/dry-run operation only.
        """

        direction = str(direction).strip().upper()

        available, unavailable_reason = _require_mt5()
        if not available:
            return MT5ValidationResult(
                approved=False,
                reason=unavailable_reason or "MetaTrader5 unavailable.",
                direction=direction,
            )

        initialized, connection_reason = self.initialize()
        if not initialized:
            return MT5ValidationResult(
                approved=False,
                reason=connection_reason,
                direction=direction,
            )

        broker_symbol, info, symbol_error = self.get_symbol_info(trendguard_symbol)

        if symbol_error:
            return MT5ValidationResult(
                approved=False,
                reason=symbol_error,
                direction=direction,
            )

        if broker_symbol is None or info is None:
            return MT5ValidationResult(
                approved=False,
                reason="Broker symbol metadata unavailable.",
                direction=direction,
            )

        trade_mode = int(
            getattr(info, "trade_mode", mt5.SYMBOL_TRADE_MODE_DISABLED)
        )

        if trade_mode == mt5.SYMBOL_TRADE_MODE_DISABLED:
            return MT5ValidationResult(
                approved=False,
                reason=f"Trading disabled for {broker_symbol}.",
                symbol=broker_symbol,
                direction=direction,
                symbol_info=info,
            )

        if direction not in {"BUY", "SELL"}:
            return MT5ValidationResult(
                approved=False,
                reason=f"Unsupported direction: {direction}",
                symbol=broker_symbol,
                direction=direction,
                symbol_info=info,
            )

        volume_ok, normalized_volume, volume_reason = self.normalize_volume(volume, info)

        if not volume_ok:
            return MT5ValidationResult(
                approved=False,
                reason=volume_reason,
                symbol=broker_symbol,
                direction=direction,
                volume=float(volume),
                symbol_info=info,
            )

        try:
            normalized_entry = self.normalize_price(entry, info)
            normalized_sl = self.normalize_price(stop_loss, info)
            normalized_tp = self.normalize_price(take_profit, info)
        except (TypeError, ValueError, AttributeError):
            return MT5ValidationResult(
                approved=False,
                reason="Invalid price values.",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                symbol_info=info,
            )

        structure_ok, structure_reason = self.validate_price_structure(
            direction, normalized_entry, normalized_sl, normalized_tp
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

        stop_ok, stop_reason = self.validate_stop_distance(
            direction, normalized_entry, normalized_sl, info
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

        tick, tick_error = self.get_tick(broker_symbol)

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

        if tick is None:
            return MT5ValidationResult(
                approved=False,
                reason="Current MT5 tick unavailable.",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        if direction == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            request_price = float(tick.ask)
        else:
            order_type = mt5.ORDER_TYPE_SELL
            request_price = float(tick.bid)

        request_price = self.normalize_price(request_price, info)

        margin, margin_error = self.calculate_margin(
            broker_symbol, direction, normalized_volume, request_price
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

        if margin is None:
            return MT5ValidationResult(
                approved=False,
                reason="Unable to calculate required margin.",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                symbol_info=info,
            )

        try:
            account = mt5.account_info()
        except Exception as exc:
            return MT5ValidationResult(
                approved=False,
                reason=f"account_info() exception: {exc}",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                margin=float(margin),
                symbol_info=info,
            )

        if account is None:
            return MT5ValidationResult(
                approved=False,
                reason=f"account_info() failed: {mt5.last_error()}",
                symbol=broker_symbol,
                direction=direction,
                volume=normalized_volume,
                entry=normalized_entry,
                stop_loss=normalized_sl,
                take_profit=normalized_tp,
                margin=float(margin),
                symbol_info=info,
            )

        margin_free = float(getattr(account, "margin_free", 0.0) or 0.0)

        if float(margin) > margin_free:
            return MT5ValidationResult(
                approved=False,
                reason=(
                    f"Required margin {float(margin):.2f} exceeds free "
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

        filling_mode = self.get_filling_mode(info)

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

        try:
            check = mt5.order_check(request)
        except Exception as exc:
            return MT5ValidationResult(
                approved=False,
                reason=f"order_check() exception: {exc}",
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

        if check is None:
            return MT5ValidationResult(
                approved=False,
                reason=f"order_check() returned None: {mt5.last_error()}",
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

        retcode = int(getattr(check, "retcode", -1))
        comment = str(getattr(check, "comment", "") or "")
        approved = retcode == 0

        if approved:
            reason = "MT5 order_check() accepted the dry-run request."
        else:
            reason = f"MT5 order_check() rejected the request: {comment}"

        checked_margin = float(getattr(check, "margin", margin) or margin)
        checked_margin_free = float(
            getattr(check, "margin_free", margin_free) or margin_free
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

    # =======================================================================
    # LIVE ORDER SUBMISSION  —  NEW
    # =======================================================================

    def submit_order(
        self,
        validation: MT5ValidationResult,
        confirm_live: bool = False,
    ) -> MT5OrderResult:
        """
        Submit a LIVE order to MT5 via order_send().

        HARD GATES (all must pass, in order):

            1. confirm_live must be True.
               This is not a config default — the caller must pass it
               explicitly on every single call. There is no "always on"
               setting for this parameter.

            2. `validation` must be an MT5ValidationResult with
               approved=True. That means dry_run_order_check() already
               ran order_check() against this exact symbol/volume/SL/TP
               and MT5 itself accepted it as valid.

            3. `validation.symbol_info` must be present, so the filling
               mode and price precision used here match what order_check()
               used — not a freshly re-derived (and potentially different)
               value.

        This method reuses the symbol, volume, stop-loss, and take-profit
        from the validation result rather than recomputing them, so the
        live request cannot silently diverge from what was validated.
        Only the entry price is refreshed, since this is a market
        (TRADE_ACTION_DEAL) order and the validated tick may be stale
        by the time this runs.

        Every call is logged (request + raw MT5 response) regardless of
        outcome, since this is the one function in the codebase that can
        move real money.
        """

        if not confirm_live:
            return MT5OrderResult(
                success=False,
                reason=(
                    "Refused: confirm_live=True was not passed. "
                    "Live order submission requires explicit confirmation "
                    "on every call."
                ),
            )

        if validation is None or not validation.approved:
            return MT5OrderResult(
                success=False,
                reason=(
                    "Refused: no approved MT5ValidationResult was provided. "
                    "Run dry_run_order_check() first and confirm it approved "
                    "the trade before calling submit_order()."
                ),
            )

        info = validation.symbol_info

        if info is None:
            return MT5OrderResult(
                success=False,
                reason=(
                    "Refused: validation result has no symbol_info attached. "
                    "Cannot safely determine filling mode/price precision."
                ),
                symbol=validation.symbol,
                direction=validation.direction,
            )

        available, unavailable_reason = _require_mt5()
        if not available:
            return MT5OrderResult(
                success=False,
                reason=unavailable_reason or "MetaTrader5 unavailable.",
                symbol=validation.symbol,
                direction=validation.direction,
            )

        initialized, connection_reason = self.initialize()
        if not initialized:
            return MT5OrderResult(
                success=False,
                reason=connection_reason,
                symbol=validation.symbol,
                direction=validation.direction,
            )

        direction = validation.direction

        # Refresh the tick — do not reuse a possibly-stale validated price
        # for a market order.
        tick, tick_error = self.get_tick(validation.symbol)

        if tick_error or tick is None:
            return MT5OrderResult(
                success=False,
                reason=tick_error or "Current MT5 tick unavailable.",
                symbol=validation.symbol,
                direction=direction,
                volume=validation.volume,
                stop_loss=validation.stop_loss,
                take_profit=validation.take_profit,
            )

        if direction == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            live_price = float(tick.ask)
        elif direction == "SELL":
            order_type = mt5.ORDER_TYPE_SELL
            live_price = float(tick.bid)
        else:
            return MT5OrderResult(
                success=False,
                reason=f"Unsupported direction: {direction}",
                symbol=validation.symbol,
                direction=direction,
            )

        live_price = self.normalize_price(live_price, info)
        filling_mode = self.get_filling_mode(info)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": validation.symbol,
            "volume": validation.volume,
            "type": order_type,
            "price": live_price,
            "sl": validation.stop_loss,
            "tp": validation.take_profit,
            "deviation": self.deviation,
            "magic": self.magic,
            "comment": "TrendGuard LIVE",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }

        logger.warning(
            "SUBMITTING LIVE ORDER: %s",
            {k: v for k, v in request.items()},
        )

        try:
            result = mt5.order_send(request)
        except Exception as exc:
            logger.exception("order_send() raised an exception.")
            return MT5OrderResult(
                success=False,
                reason=f"order_send() exception: {exc}",
                symbol=validation.symbol,
                direction=direction,
                volume=validation.volume,
                requested_price=live_price,
                stop_loss=validation.stop_loss,
                take_profit=validation.take_profit,
            )

        if result is None:
            logger.error(
                "order_send() returned None. last_error=%s",
                mt5.last_error(),
            )
            return MT5OrderResult(
                success=False,
                reason=f"order_send() returned None: {mt5.last_error()}",
                symbol=validation.symbol,
                direction=direction,
                volume=validation.volume,
                requested_price=live_price,
                stop_loss=validation.stop_loss,
                take_profit=validation.take_profit,
            )

        retcode = int(getattr(result, "retcode", -1))
        comment = str(getattr(result, "comment", "") or "")
        ticket = getattr(result, "order", None)
        filled_price = float(getattr(result, "price", live_price) or live_price)

        success = retcode in _SUCCESS_RETCODES

        logger.warning(
            "LIVE ORDER RESULT: success=%s retcode=%s ticket=%s comment=%s",
            success,
            retcode,
            ticket,
            comment,
        )

        if success:
            reason = f"Order executed. Ticket #{ticket}."
        else:
            reason = f"Order rejected by MT5: {comment} (retcode {retcode})"

        return MT5OrderResult(
            success=success,
            reason=reason,
            symbol=validation.symbol,
            direction=direction,
            volume=validation.volume,
            requested_price=live_price,
            filled_price=filled_price,
            stop_loss=validation.stop_loss,
            take_profit=validation.take_profit,
            ticket=int(ticket) if ticket else None,
            retcode=retcode,
            order_comment=comment,
            raw_result=result,
        )


# ---------------------------------------------------------------------------
# Convenience functions
# ---------------------------------------------------------------------------

def validate_mt5_dry_run(
    symbol: str,
    direction: str,
    volume: float,
    entry: float,
    stop_loss: float,
    take_profit: float,
) -> MT5ValidationResult:
    validator = MT5BrokerValidator()

    return validator.dry_run_order_check(
        trendguard_symbol=symbol,
        direction=direction,
        volume=volume,
        entry=entry,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )