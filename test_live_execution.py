"""
TrendGuard AI — Demo Account Fire Test

Standalone script. Run this manually, once, before ever enabling
automation on a real account.

It connects to a DEMO MT5 account, builds one small BUY trade off
the current market tick, runs it through the exact same
dry_run_order_check() -> submit_order() chain that the bot uses, and
prints the result -- including a real ticket number if MT5 fills it.

============================================================
SAFETY GATES (all required, in order):
============================================================

    1. MT5_DEMO_LOGIN / MT5_DEMO_PASSWORD / MT5_DEMO_SERVER must be
       set as environment variables. Never hardcode these.

    2. CONFIRM_LIVE_TEST=yes must be set. Without it, the script
       stops after showing what it WOULD do.

    3. The connected account's server name must contain "demo"
       (case-insensitive), unless FORCE_NON_DEMO=yes is also set.
       This is a last-resort guard against accidentally running
       this against a real account -- it is not a substitute for
       you double-checking your own credentials.

============================================================
USAGE:

    set MT5_DEMO_LOGIN, MT5_DEMO_PASSWORD, MT5_DEMO_SERVER in your
    environment (.env file, Railway variables, or shell export),
    then:

        CONFIRM_LIVE_TEST=yes python test_live_execution.py

============================================================
"""

from __future__ import annotations

import os
import sys

try:
    import MetaTrader5 as mt5
except ImportError:
    print("MetaTrader5 package is not installed in this environment.")
    sys.exit(1)

from execution.mt5_validator import MT5BrokerValidator


# ============================================================
# CONFIG FROM ENVIRONMENT
# ============================================================

LOGIN = os.environ.get("MT5_DEMO_LOGIN")
PASSWORD = os.environ.get("MT5_DEMO_PASSWORD")
SERVER = os.environ.get("MT5_DEMO_SERVER")

CONFIRM_LIVE_TEST = os.environ.get("CONFIRM_LIVE_TEST", "").strip().lower() == "yes"
FORCE_NON_DEMO = os.environ.get("FORCE_NON_DEMO", "").strip().lower() == "yes"

TEST_SYMBOL = os.environ.get("TEST_SYMBOL", "EUR/USD")


def fail(message: str) -> None:
    print(f"\n❌ {message}\n")
    sys.exit(1)


def main() -> None:

    # --------------------------------------------------------
    # GATE 1: credentials present
    # --------------------------------------------------------

    if not LOGIN or not PASSWORD or not SERVER:
        fail(
            "Set MT5_DEMO_LOGIN, MT5_DEMO_PASSWORD, and "
            "MT5_DEMO_SERVER as environment variables before "
            "running this script."
        )

    try:
        login_int = int(LOGIN)
    except ValueError:
        fail("MT5_DEMO_LOGIN must be numeric.")

    # --------------------------------------------------------
    # CONNECT
    # --------------------------------------------------------

    if not mt5.initialize():
        fail(f"mt5.initialize() failed: {mt5.last_error()}")

    if not mt5.login(login_int, password=PASSWORD, server=SERVER):
        mt5.shutdown()
        fail(f"mt5.login() failed: {mt5.last_error()}")

    account = mt5.account_info()

    if account is None:
        mt5.shutdown()
        fail("account_info() returned None after login.")

    print("============================================================")
    print("CONNECTED")
    print("============================================================")
    print(f"Login:    {account.login}")
    print(f"Server:   {account.server}")
    print(f"Balance:  {account.balance}")
    print(f"Equity:   {account.equity}")
    print(f"Currency: {account.currency}")

    # --------------------------------------------------------
    # GATE 3: demo-server check
    # --------------------------------------------------------

    server_name = str(account.server or "")

    if "demo" not in server_name.lower() and not FORCE_NON_DEMO:
        mt5.shutdown()
        fail(
            f"Connected server '{server_name}' does not contain "
            "'demo'. Refusing to proceed -- this might be a real "
            "account. If you are certain this is a demo/practice "
            "account under a different naming scheme, re-run with "
            "FORCE_NON_DEMO=yes."
        )

    # --------------------------------------------------------
    # GATE 2: explicit confirmation to actually submit an order
    # --------------------------------------------------------

    validator = MT5BrokerValidator()

    broker_symbol, info, error = validator.get_symbol_info(TEST_SYMBOL)

    if error:
        mt5.shutdown()
        fail(f"Could not resolve test symbol {TEST_SYMBOL}: {error}")

    tick, tick_error = validator.get_tick(broker_symbol)

    if tick_error or tick is None:
        mt5.shutdown()
        fail(f"Could not get current tick for {broker_symbol}: {tick_error}")

    entry_price = float(tick.ask)

    point = float(getattr(info, "point", 0.0) or 0.0)
    stops_level = float(getattr(info, "trade_stops_level", 0.0) or 0.0)

    # Use a stop distance comfortably larger than the broker's
    # minimum, so the test isn't rejected purely for being too tight.
    min_distance = max(stops_level * point, point * 50)
    stop_distance = min_distance * 3

    stop_loss = round(entry_price - stop_distance, int(info.digits))
    take_profit = round(entry_price + stop_distance, int(info.digits))

    volume = float(getattr(info, "volume_min", 0.01) or 0.01)

    print("\n============================================================")
    print("PROPOSED TEST TRADE (smallest allowed size)")
    print("============================================================")
    print(f"Symbol:      {broker_symbol}")
    print(f"Direction:   BUY")
    print(f"Volume:      {volume}")
    print(f"Entry (ask): {entry_price}")
    print(f"Stop-loss:   {stop_loss}")
    print(f"Take-profit: {take_profit}")

    print("\nRunning dry-run validation (order_check)...")

    validation = validator.dry_run_order_check(
        trendguard_symbol=TEST_SYMBOL,
        direction="BUY",
        volume=volume,
        entry=entry_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )

    print(f"\nDry-run approved: {validation.approved}")
    print(f"Reason: {validation.reason}")

    if not validation.approved:
        mt5.shutdown()
        fail("Dry-run validation was not approved -- stopping before any live order.")

    if not CONFIRM_LIVE_TEST:
        print(
            "\n✅ Dry-run passed. Not submitting a live order because "
            "CONFIRM_LIVE_TEST=yes was not set.\n"
            "Re-run with CONFIRM_LIVE_TEST=yes to actually place this "
            "trade on the DEMO account."
        )
        mt5.shutdown()
        return

    print("\nSubmitting LIVE order to the DEMO account...")

    order_result = validator.submit_order(
        validation,
        confirm_live=True,
    )

    print("\n============================================================")
    print("ORDER RESULT")
    print("============================================================")
    print(f"Success:  {order_result.success}")
    print(f"Reason:   {order_result.reason}")
    print(f"Ticket:   {order_result.ticket}")
    print(f"Retcode:  {order_result.retcode}")
    print(f"Filled @: {order_result.filled_price}")

    mt5.shutdown()

    if order_result.success:
        print(
            "\n✅ Fire test PASSED. A real ticket was created on the "
            "demo account. You can close this position manually in "
            "your MT5 terminal or app."
        )
    else:
        print(
            "\n❌ Fire test FAILED at the order_send() stage. Do not "
            "enable automation on a real account until this is "
            "resolved."
        )


if __name__ == "__main__":
    main()