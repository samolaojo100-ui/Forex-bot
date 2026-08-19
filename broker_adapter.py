"""
TrendGuard AI — MetaTrader 5 Broker Adapter

Current phase:
    READ-ONLY DEMO ACCOUNT + ORDER CHECK

This module:
    - connects to MT5
    - validates DEMO/REAL mode
    - reads account information
    - resolves broker symbols
    - reads broker symbol specifications
    - reads current prices
    - calculates actual MT5 margin
    - validates an order through order_check()

IMPORTANT:
    This module DOES NOT call order_send().
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

import MetaTrader5 as mt5
from dotenv import load_dotenv

from risk_engine import BrokerSymbolInfo


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()

logger = logging.getLogger(__name__)


MT5_MODE = os.getenv(
    "MT5_MODE",
    "demo",
).strip().lower()

MT5_LOGIN_RAW = os.getenv(
    "MT5_LOGIN",
    "",
).strip()

MT5_PASSWORD = os.getenv(
    "MT5_PASSWORD",
    "",
).strip()

MT5_SERVER = os.getenv(
    "MT5_SERVER",
    "",
).strip()

MT5_TERMINAL_PATH = os.getenv(
    "MT5_TERMINAL_PATH",
    "",
).strip()


# ============================================================
# MT5 SYMBOL FILLING BITMASK VALUES
# ============================================================

# MT5 SYMBOL_FILLING_FOK = 1
# MT5 SYMBOL_FILLING_IOC = 2
#
# Some MetaTrader5 Python package versions do not expose
# these SYMBOL_* constants directly, so we define the
# documented bit values locally.
SYMBOL_FILLING_FOK_BIT = 1
SYMBOL_FILLING_IOC_BIT = 2


# ============================================================
# ACCOUNT MODEL
# ============================================================

@dataclass
class MT5Account:
    login: int
    balance: float
    equity: float
    margin: float
    margin_free: float
    leverage: int
    currency: str
    server: str
    company: str
    trade_allowed: bool
    trade_mode: int
    account_type: str


# ============================================================
# TICK MODEL
# ============================================================

@dataclass
class MT5Tick:
    symbol: str
    bid: float
    ask: float
    last: float


# ============================================================
# ADAPTER
# ============================================================

class MetaTrader5Adapter:
    """
    Read-only MetaTrader 5 broker adapter.
    """

    def __init__(
        self,
        login: Optional[int] = None,
        password: Optional[str] = None,
        server: Optional[str] = None,
        terminal_path: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> None:

        self.login = login

        self.password = (
            password
            if password is not None
            else MT5_PASSWORD
        )

        self.server = (
            server
            if server is not None
            else MT5_SERVER
        )

        self.terminal_path = (
            terminal_path
            if terminal_path is not None
            else MT5_TERMINAL_PATH
        )

        self.mode = (
            mode
            if mode is not None
            else MT5_MODE
        ).strip().lower()

        self.connected = False

    # ========================================================
    # CONNECT
    # ========================================================

    def connect(self) -> bool:

        try:

            # ------------------------------------------------
            # Initialize
            # ------------------------------------------------

            if self.terminal_path:

                initialized = mt5.initialize(
                    path=self.terminal_path
                )

            else:

                initialized = mt5.initialize()

            if not initialized:

                logger.error(
                    "MT5 initialize failed: %s",
                    mt5.last_error(),
                )

                self.connected = False

                return False

            # ------------------------------------------------
            # Optional explicit login
            # ------------------------------------------------

            if self.login is not None:

                if not self.password:

                    logger.error(
                        "MT5_LOGIN is configured but "
                        "MT5_PASSWORD is empty."
                    )

                    self.disconnect()

                    return False

                if not self.server:

                    logger.error(
                        "MT5_LOGIN is configured but "
                        "MT5_SERVER is empty."
                    )

                    self.disconnect()

                    return False

                authorized = mt5.login(
                    self.login,
                    password=self.password,
                    server=self.server,
                )

                if not authorized:

                    logger.error(
                        "MT5 login failed: %s",
                        mt5.last_error(),
                    )

                    self.disconnect()

                    return False

            self.connected = True

            account = self.get_account()

            logger.info(
                "✅ MT5 connected — "
                "login=%s type=%s balance=%.2f "
                "server=%s",
                account.login,
                account.account_type,
                account.balance,
                account.server,
            )

            # ------------------------------------------------
            # Account-mode safety
            # ------------------------------------------------

            if self.mode == "demo":

                if account.account_type != "DEMO":

                    logger.error(
                        "DEMO-ONLY mode refused "
                        "account type: %s",
                        account.account_type,
                    )

                    self.disconnect()

                    return False

                logger.info(
                    "✅ DEMO ACCOUNT CONFIRMED"
                )

            elif self.mode == "real":

                if account.account_type != "REAL":

                    logger.error(
                        "REAL mode requested but "
                        "connected account is %s",
                        account.account_type,
                    )

                    self.disconnect()

                    return False

            elif self.mode != "any":

                logger.error(
                    "Invalid MT5_MODE=%r. "
                    "Use demo, real, or any.",
                    self.mode,
                )

                self.disconnect()

                return False

            return True

        except Exception as exc:

            logger.error(
                "MT5 connection error: %s",
                exc,
                exc_info=True,
            )

            self.connected = False

            try:
                mt5.shutdown()
            except Exception:
                pass

            return False

    # ========================================================
    # DISCONNECT
    # ========================================================

    def disconnect(self) -> None:

        try:
            mt5.shutdown()
        except Exception:
            pass

        self.connected = False

        logger.info(
            "✅ MetaTrader 5 disconnected"
        )

    # ========================================================
    # CONNECTION GUARD
    # ========================================================

    def _require_connection(self) -> None:

        if not self.connected:

            raise RuntimeError(
                "MetaTrader5Adapter is not connected. "
                "Call connect() first."
            )

    # ========================================================
    # ACCOUNT TYPE
    # ========================================================

    @staticmethod
    def _account_type(
        trade_mode: int,
    ) -> str:

        if trade_mode == 0:
            return "DEMO"

        if trade_mode == 1:
            return "CONTEST"

        if trade_mode == 2:
            return "REAL"

        return "UNKNOWN"

    # ========================================================
    # ACCOUNT INFO
    # ========================================================

    def get_account(self) -> MT5Account:

        self._require_connection()

        info = mt5.account_info()

        if info is None:

            raise RuntimeError(
                "MT5 account_info() failed: "
                f"{mt5.last_error()}"
            )

        trade_mode = int(
            getattr(
                info,
                "trade_mode",
                -1,
            )
        )

        return MT5Account(
            login=int(
                getattr(
                    info,
                    "login",
                    0,
                )
            ),
            balance=float(
                getattr(
                    info,
                    "balance",
                    0.0,
                )
            ),
            equity=float(
                getattr(
                    info,
                    "equity",
                    0.0,
                )
            ),
            margin=float(
                getattr(
                    info,
                    "margin",
                    0.0,
                )
            ),
            margin_free=float(
                getattr(
                    info,
                    "margin_free",
                    0.0,
                )
            ),
            leverage=int(
                getattr(
                    info,
                    "leverage",
                    0,
                )
            ),
            currency=str(
                getattr(
                    info,
                    "currency",
                    "",
                )
            ),
            server=str(
                getattr(
                    info,
                    "server",
                    "",
                )
            ),
            company=str(
                getattr(
                    info,
                    "company",
                    "",
                )
            ),
            trade_allowed=bool(
                getattr(
                    info,
                    "trade_allowed",
                    False,
                )
            ),
            trade_mode=trade_mode,
            account_type=self._account_type(
                trade_mode
            ),
        )

    # ========================================================
    # SYMBOL CANDIDATES
    # ========================================================

    @staticmethod
    def _symbol_candidates(
        symbol: str,
    ) -> list[str]:

        raw = str(
            symbol
        ).strip()

        compact = (
            raw.upper()
            .replace("/", "")
            .replace("-", "")
            .replace("_", "")
            .replace(" ", "")
        )

        candidates = [
            raw,
            raw.upper(),
            compact,
        ]

        return list(
            dict.fromkeys(
                value
                for value in candidates
                if value
            )
        )

    # ========================================================
    # SYMBOL NORMALIZATION
    # ========================================================

    @staticmethod
    def _normalize_symbol_for_match(
        symbol: str,
    ) -> str:

        return (
            str(symbol)
            .upper()
            .replace("/", "")
            .replace("-", "")
            .replace("_", "")
            .replace(".", "")
            .replace(" ", "")
        )

    # ========================================================
    # RESOLVE BROKER SYMBOL
    # ========================================================

    def resolve_symbol(
        self,
        symbol: str,
    ) -> str:

        self._require_connection()

        requested_raw = str(
            symbol
        ).strip()

        candidates = (
            self._symbol_candidates(
                requested_raw
            )
        )

        # ----------------------------------------------------
        # Exact candidates
        # ----------------------------------------------------

        for candidate in candidates:

            info = mt5.symbol_info(
                candidate
            )

            if info is not None:

                try:

                    mt5.symbol_select(
                        candidate,
                        True,
                    )

                except Exception:
                    pass

                logger.info(
                    "Resolved %s -> %s",
                    symbol,
                    candidate,
                )

                return candidate

        # ----------------------------------------------------
        # Normalized comparison
        # ----------------------------------------------------

        requested = (
            self._normalize_symbol_for_match(
                requested_raw
            )
        )

        all_symbols = mt5.symbols_get()

        if not all_symbols:

            raise RuntimeError(
                "MT5 returned no symbols: "
                f"{mt5.last_error()}"
            )

        exact_matches = []
        prefix_matches = []

        for info in all_symbols:

            name = str(
                getattr(
                    info,
                    "name",
                    "",
                )
            ).strip()

            if not name:
                continue

            normalized_name = (
                self._normalize_symbol_for_match(
                    name
                )
            )

            if normalized_name == requested:

                exact_matches.append(
                    name
                )

            elif normalized_name.startswith(
                requested
            ):

                prefix_matches.append(
                    name
                )

        # ----------------------------------------------------
        # Exact normalized match
        # ----------------------------------------------------

        if exact_matches:

            selected = sorted(
                exact_matches,
                key=len,
            )[0]

            try:

                mt5.symbol_select(
                    selected,
                    True,
                )

            except Exception:
                pass

            logger.info(
                "Resolved %s -> %s",
                symbol,
                selected,
            )

            return selected

        # ----------------------------------------------------
        # Prefix/suffix match
        # ----------------------------------------------------

        if prefix_matches:

            selected = sorted(
                prefix_matches,
                key=len,
            )[0]

            try:

                mt5.symbol_select(
                    selected,
                    True,
                )

            except Exception:
                pass

            logger.info(
                "Resolved %s -> %s",
                symbol,
                selected,
            )

            return selected

        raise RuntimeError(
            f"Could not resolve broker symbol "
            f"for {symbol!r}."
        )

    # ========================================================
    # ENSURE SYMBOL
    # ========================================================

    def ensure_symbol(
        self,
        symbol: str,
    ) -> str:

        resolved = self.resolve_symbol(
            symbol
        )

        info = mt5.symbol_info(
            resolved
        )

        if info is None:

            raise RuntimeError(
                f"MT5 symbol_info failed "
                f"for {resolved!r}: "
                f"{mt5.last_error()}"
            )

        if not bool(
            getattr(
                info,
                "visible",
                False,
            )
        ):

            selected = mt5.symbol_select(
                resolved,
                True,
            )

            if not selected:

                raise RuntimeError(
                    f"Could not select "
                    f"{resolved!r}: "
                    f"{mt5.last_error()}"
                )

        return resolved

    # ========================================================
    # SYMBOL INFO
    # ========================================================

    def get_symbol_info(
        self,
        symbol: str,
    ) -> BrokerSymbolInfo:

        self._require_connection()

        resolved = self.ensure_symbol(
            symbol
        )

        info = mt5.symbol_info(
            resolved
        )

        if info is None:

            raise RuntimeError(
                f"MT5 symbol_info failed "
                f"for {resolved}: "
                f"{mt5.last_error()}"
            )

        volume_min = float(
            getattr(
                info,
                "volume_min",
                0.0,
            )
        )

        volume_max = float(
            getattr(
                info,
                "volume_max",
                0.0,
            )
        )

        volume_step = float(
            getattr(
                info,
                "volume_step",
                0.0,
            )
        )

        tick_size = float(
            getattr(
                info,
                "trade_tick_size",
                0.0,
            )
        )

        tick_value = float(
            getattr(
                info,
                "trade_tick_value",
                0.0,
            )
        )

        contract_size = float(
            getattr(
                info,
                "trade_contract_size",
                1.0,
            )
        )

        asset_model = (
            "TICK"
            if (
                tick_size > 0
                and tick_value > 0
            )
            else "LINEAR"
        )

        trade_mode = int(
            getattr(
                info,
                "trade_mode",
                0,
            )
        )

        return BrokerSymbolInfo(
            symbol=resolved,
            min_quantity=volume_min,
            max_quantity=volume_max,
            quantity_step=volume_step,
            tick_size=tick_size,
            tick_value=tick_value,
            contract_size=(
                contract_size
                if contract_size > 0
                else 1.0
            ),
            leverage=0.0,
            margin_rate=0.0,
            min_notional=0.0,
            max_notional=0.0,
            enabled=(
                trade_mode != 0
            ),
            asset_model=asset_model,
            extra={
                "point": float(
                    getattr(
                        info,
                        "point",
                        0.0,
                    )
                ),
                "digits": int(
                    getattr(
                        info,
                        "digits",
                        0,
                    )
                ),
                "trade_mode": trade_mode,
                "trade_exemode": int(
                    getattr(
                        info,
                        "trade_exemode",
                        -1,
                    )
                ),
                "filling_mode": int(
                    getattr(
                        info,
                        "filling_mode",
                        0,
                    )
                ),
                "currency_base": str(
                    getattr(
                        info,
                        "currency_base",
                        "",
                    )
                ),
                "currency_profit": str(
                    getattr(
                        info,
                        "currency_profit",
                        "",
                    )
                ),
                "currency_margin": str(
                    getattr(
                        info,
                        "currency_margin",
                        "",
                    )
                ),
                "trade_calc_mode": int(
                    getattr(
                        info,
                        "trade_calc_mode",
                        0,
                    )
                ),
                "raw_name": resolved,
            },
        )

    # ========================================================
    # CURRENT TICK
    # ========================================================

    def get_tick(
        self,
        symbol: str,
    ) -> MT5Tick:

        self._require_connection()

        resolved = self.ensure_symbol(
            symbol
        )

        tick = mt5.symbol_info_tick(
            resolved
        )

        if tick is None:

            raise RuntimeError(
                f"MT5 symbol_info_tick failed "
                f"for {resolved}: "
                f"{mt5.last_error()}"
            )

        return MT5Tick(
            symbol=resolved,
            bid=float(
                getattr(
                    tick,
                    "bid",
                    0.0,
                )
            ),
            ask=float(
                getattr(
                    tick,
                    "ask",
                    0.0,
                )
            ),
            last=float(
                getattr(
                    tick,
                    "last",
                    0.0,
                )
            ),
        )

    # ========================================================
    # ACTUAL MT5 MARGIN
    # ========================================================

    def estimate_margin(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: Optional[float] = None,
    ) -> float:

        self._require_connection()

        side = str(
            side
        ).upper()

        quantity = float(
            quantity
        )

        if quantity <= 0:
            return 0.0

        resolved = self.ensure_symbol(
            symbol
        )

        if side == "BUY":

            order_type = (
                mt5.ORDER_TYPE_BUY
            )

        elif side == "SELL":

            order_type = (
                mt5.ORDER_TYPE_SELL
            )

        else:

            raise ValueError(
                "side must be BUY or SELL"
            )

        if price is None:

            tick = self.get_tick(
                resolved
            )

            price = (
                tick.ask
                if side == "BUY"
                else tick.bid
            )

        margin = mt5.order_calc_margin(
            order_type,
            resolved,
            quantity,
            float(price),
        )

        if margin is None:

            raise RuntimeError(
                f"MT5 order_calc_margin failed "
                f"for {resolved}: "
                f"{mt5.last_error()}"
            )

        return float(
            margin
        )

    # ========================================================
    # FILLING MODE
    # ========================================================

    def _get_supported_filling_mode(
        self,
        info,
    ) -> int:
        """
        Translate the symbol's filling-policy BITMASK
        into an ORDER_FILLING_* request value.

        MT5 documented symbol filling bits:

            FOK = 1
            IOC = 2

        The Python package may not expose
        SYMBOL_FILLING_FOK / SYMBOL_FILLING_IOC,
        so the documented values are defined above.

        ORDER_FILLING_* values come from the Python
        MetaTrader5 package itself.
        """

        symbol_mask = int(
            getattr(
                info,
                "filling_mode",
                0,
            )
        )

        execution_mode = int(
            getattr(
                info,
                "trade_exemode",
                -1,
            )
        )

        # ----------------------------------------------------
        # MARKET EXECUTION
        #
        # RETURN isn't permitted for market execution.
        # ----------------------------------------------------

        if (
            execution_mode
            == mt5.SYMBOL_TRADE_EXECUTION_MARKET
        ):

            if (
                symbol_mask
                & SYMBOL_FILLING_IOC_BIT
            ):

                return (
                    mt5.ORDER_FILLING_IOC
                )

            if (
                symbol_mask
                & SYMBOL_FILLING_FOK_BIT
            ):

                return (
                    mt5.ORDER_FILLING_FOK
                )

            raise RuntimeError(
                "Market Execution symbol has "
                "neither IOC nor FOK permission."
            )

        # ----------------------------------------------------
        # OTHER EXECUTION MODES
        # ----------------------------------------------------

        if (
            symbol_mask
            & SYMBOL_FILLING_IOC_BIT
        ):

            return (
                mt5.ORDER_FILLING_IOC
            )

        if (
            symbol_mask
            & SYMBOL_FILLING_FOK_BIT
        ):

            return (
                mt5.ORDER_FILLING_FOK
            )

        # RETURN is allowed for non-market execution.
        return (
            mt5.ORDER_FILLING_RETURN
        )

    # ========================================================
    # ORDER CHECK
    # ========================================================

    def check_market_order(
        self,
        symbol: str,
        side: str,
        quantity: float,
        stop_loss: float,
        take_profit: float,
        deviation: int = 20,
        magic: int = 734200,
        comment: str = "TrendGuard demo check",
    ) -> dict:
        """
        Validate a market-order request through MT5.

        Does NOT execute an order.
        """

        self._require_connection()

        # ----------------------------------------------------
        # DEMO ONLY
        # ----------------------------------------------------

        account = self.get_account()

        if account.account_type != "DEMO":

            raise RuntimeError(
                "order_check testing is restricted "
                "to DEMO accounts."
            )

        # ----------------------------------------------------
        # SIDE
        # ----------------------------------------------------

        side = str(
            side
        ).upper()

        if side not in (
            "BUY",
            "SELL",
        ):

            raise ValueError(
                "side must be BUY or SELL"
            )

        # ----------------------------------------------------
        # QUANTITY
        # ----------------------------------------------------

        quantity = float(
            quantity
        )

        if quantity <= 0:

            raise ValueError(
                "quantity must be greater than zero"
            )

        # ----------------------------------------------------
        # SYMBOL
        # ----------------------------------------------------

        resolved = self.ensure_symbol(
            symbol
        )

        info = mt5.symbol_info(
            resolved
        )

        if info is None:

            raise RuntimeError(
                f"MT5 symbol_info failed "
                f"for {resolved}: "
                f"{mt5.last_error()}"
            )

        tick = mt5.symbol_info_tick(
            resolved
        )

        if tick is None:

            raise RuntimeError(
                f"MT5 symbol_info_tick failed "
                f"for {resolved}: "
                f"{mt5.last_error()}"
            )

        # ----------------------------------------------------
        # VOLUME
        # ----------------------------------------------------

        volume_min = float(
            getattr(
                info,
                "volume_min",
                0.0,
            )
        )

        volume_max = float(
            getattr(
                info,
                "volume_max",
                0.0,
            )
        )

        volume_step = float(
            getattr(
                info,
                "volume_step",
                0.0,
            )
        )

        if (
            volume_min > 0
            and quantity < volume_min
        ):

            raise ValueError(
                f"Quantity {quantity} is below "
                f"broker minimum {volume_min}."
            )

        if (
            volume_max > 0
            and quantity > volume_max
        ):

            raise ValueError(
                f"Quantity {quantity} exceeds "
                f"broker maximum {volume_max}."
            )

        if volume_step > 0:

            steps = int(
                quantity
                / volume_step
            )

            quantity = round(
                steps
                * volume_step,
                8,
            )

        if quantity <= 0:

            raise ValueError(
                "Quantity becomes zero after "
                "broker-step normalization."
            )

        # ----------------------------------------------------
        # MARKET PRICE
        # ----------------------------------------------------

        if side == "BUY":

            order_type = (
                mt5.ORDER_TYPE_BUY
            )

            price = float(
                tick.ask
            )

        else:

            order_type = (
                mt5.ORDER_TYPE_SELL
            )

            price = float(
                tick.bid
            )

        # ----------------------------------------------------
        # STOPS
        # ----------------------------------------------------

        stop_loss = float(
            stop_loss
        )

        take_profit = float(
            take_profit
        )

        if stop_loss <= 0:

            raise ValueError(
                "stop_loss must be greater than zero."
            )

        if take_profit <= 0:

            raise ValueError(
                "take_profit must be greater than zero."
            )

        if side == "BUY":

            if not (
                stop_loss < price
                and take_profit > price
            ):

                raise ValueError(
                    "BUY requires "
                    "SL < market price < TP."
                )

        else:

            if not (
                stop_loss > price
                and take_profit < price
            ):

                raise ValueError(
                    "SELL requires "
                    "SL > market price > TP."
                )

        # ----------------------------------------------------
        # CORRECT FILLING MODE
        # ----------------------------------------------------

        type_filling = (
            self._get_supported_filling_mode(
                info
            )
        )

        # ----------------------------------------------------
        # REQUEST
        # ----------------------------------------------------

        request = {
            "action": mt5.TRADE_ACTION_DEAL,

            "symbol": resolved,

            "volume": quantity,

            "type": order_type,

            "price": price,

            "sl": stop_loss,

            "tp": take_profit,

            "deviation": int(
                deviation
            ),

            "magic": int(
                magic
            ),

            "comment": str(
                comment
            ),

            "type_time": (
                mt5.ORDER_TIME_GTC
            ),

            "type_filling": (
                type_filling
            ),
        }

        logger.info(
            "🔎 MT5 order_check: "
            "%s %s volume=%.8f filling=%s",
            side,
            resolved,
            quantity,
            type_filling,
        )

        # ----------------------------------------------------
        # READ-ONLY CHECK
        # ----------------------------------------------------

        result = mt5.order_check(
            request
        )

        if result is None:

            raise RuntimeError(
                "MT5 order_check returned None: "
                f"{mt5.last_error()}"
            )

        # ----------------------------------------------------
        # Convert result
        # ----------------------------------------------------

        try:

            result_dict = (
                result._asdict()
            )

        except AttributeError:

            result_dict = {
                "result": str(
                    result
                )
            }

        nested_request = (
            result_dict.get(
                "request"
            )
        )

        if nested_request is not None:

            try:

                result_dict[
                    "request"
                ] = (
                    nested_request._asdict()
                )

            except AttributeError:
                pass

        # ----------------------------------------------------
        # Diagnostics
        # ----------------------------------------------------

        result_dict[
            "checked_symbol"
        ] = resolved

        result_dict[
            "checked_side"
        ] = side

        result_dict[
            "checked_volume"
        ] = quantity

        result_dict[
            "checked_price"
        ] = price

        result_dict[
            "checked_filling_mode"
        ] = type_filling

        result_dict[
            "symbol_filling_mask"
        ] = symbol_mask = int(
            getattr(
                info,
                "filling_mode",
                0,
            )
        )

        result_dict[
            "symbol_execution_mode"
        ] = int(
            getattr(
                info,
                "trade_exemode",
                -1,
            )
        )

        return result_dict


# ============================================================
# FACTORY
# ============================================================

def create_mt5_adapter() -> MetaTrader5Adapter:
    """
    Create MT5 adapter from environment variables.
    """

    login: Optional[int] = None

    if MT5_LOGIN_RAW:

        try:

            login = int(
                MT5_LOGIN_RAW
            )

        except ValueError:

            raise ValueError(
                "MT5_LOGIN must contain only numbers."
            )

    return MetaTrader5Adapter(
        login=login,
        password=MT5_PASSWORD,
        server=MT5_SERVER,
        terminal_path=MT5_TERMINAL_PATH,
        mode=MT5_MODE,
    )