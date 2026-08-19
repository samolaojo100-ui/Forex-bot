"""
TrendGuard AI — QUALIFIED Gate Test

This finds the current QUALIFIED setups and sends them
through:

    risk_engine
        ↓
    actual MT5 margin
        ↓
    MT5 order_check()

It does NOT place an order.
"""

from __future__ import annotations

import asyncio
import logging

from broker_adapter import (
    create_mt5_adapter,
)

from setup_watcher import (
    get_qualified_setups,
)

from qualified_gate import (
    validate_qualified_signal,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s - "
        "%(name)s - "
        "%(levelname)s - "
        "%(message)s"
    ),
)


async def main():

    adapter = create_mt5_adapter()

    try:

        if not adapter.connect():

            raise SystemExit(
                "Could not connect to MT5."
            )

        account = (
            adapter.get_account()
        )

        print()
        print("=" * 70)
        print("QUALIFIED SIGNAL SAFETY TEST")
        print("=" * 70)

        print(
            "Account:",
            account.login,
        )

        print(
            "Type:",
            account.account_type,
        )

        print(
            "Server:",
            account.server,
        )

        print(
            "Balance:",
            account.balance,
        )

        print(
            "Free margin:",
            account.margin_free,
        )

        print()

        qualified = (
            get_qualified_setups()
        )

        print(
            "QUALIFIED SETUPS:",
            len(qualified),
        )

        if not qualified:

            print(
                "No QUALIFIED setups currently exist."
            )

            print()
            print(
                "This is expected until a setup "
                "reaches 75% AND clears all "
                "strategy gates."
            )

            return

        for item in qualified:

            print()
            print("=" * 70)
            print(
                "TESTING QUALIFIED SETUP"
            )
            print("=" * 70)

            print(
                "Pair:",
                item.pair,
            )

            print(
                "Direction:",
                item.direction,
            )

            print(
                "Confidence:",
                item.confidence,
            )

            print(
                "Confluence:",
                item.confluence,
            )

            # The watcher stores a compact record.
            #
            # Build a compatible signal object using the
            # stored fields needed by the risk engine.
            #
            # If your risk engine needs additional fields,
            # we will extend this model when we integrate
            # the scheduler.

            class StoredSignal:
                pass

            signal = StoredSignal()

            signal.pair = item.pair
            signal.direction = item.direction
            signal.confidence = item.confidence
            signal.confluence = item.confluence
            signal.mtf_aligned = item.mtf_aligned
            signal.no_trade = False
            signal.entry = item.entry
            signal.sl = item.sl
            signal.tp1 = item.tp1
            signal.tp2 = item.tp1
            signal.tp3 = item.tp1

            result = (
                validate_qualified_signal(
                    signal=signal,
                    adapter=adapter,
                    balance=account.balance,
                    account_currency=(
                        account.currency
                    ),
                    risk_percent=1.0,
                )
            )

            print()
            print(
                "PASSED:",
                result.passed,
            )

            print(
                "Reason:",
                result.reason,
            )

            print(
                "Risk amount:",
                result.risk_amount,
            )

            print(
                "Quantity:",
                result.quantity,
            )

            print(
                "Notional:",
                result.notional,
            )

            print(
                "Actual MT5 margin:",
                result.estimated_margin,
            )

            print(
                "MT5 order_check:",
                result.mt5_order_check_passed,
            )

            print(
                "MT5 retcode:",
                result.mt5_retcode,
            )

            print(
                "MT5 comment:",
                result.mt5_comment,
            )

            print(
                "Warnings:",
                result.warnings,
            )

            print(
                "Metadata:",
                result.metadata,
            )

        print()
        print("=" * 70)
        print(
            "QUALIFIED SAFETY TEST COMPLETE"
        )
        print("=" * 70)

        print(
            "⚠️ order_send() was NOT called."
        )

    finally:

        adapter.disconnect()


if __name__ == "__main__":

    asyncio.run(
        main()
    )