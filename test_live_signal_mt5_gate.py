"""
TrendGuard AI — Live Signal → MT5 Safety Gate

READ-ONLY.

Pipeline tested:

    data_fetcher
        ↓
    signal_engine
        ↓
    75% confidence gate
        ↓
    MT5 account
        ↓
    broker metadata
        ↓
    risk engine
        ↓
    MT5 order_check

IMPORTANT:
    This script NEVER calls order_send().
"""

from __future__ import annotations

import asyncio
import logging

from broker_adapter import (
    create_mt5_adapter,
)

from data_fetcher import (
    fetch_multiple_pairs,
)

from risk_engine import (
    validate_trade,
)

from signal_engine import (
    scan_pairs,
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

logger = logging.getLogger(
    "live_signal_mt5_gate"
)


# ============================================================
# CONFIGURATION
# ============================================================

TEST_PAIR = "EUR/USD"

MIN_CONFIDENCE = 75

RISK_PERCENT = 1.0


# ============================================================
# MAIN
# ============================================================

async def main():

    adapter = create_mt5_adapter()

    try:

        # ====================================================
        # MT5 CONNECTION
        # ====================================================

        if not adapter.connect():

            raise SystemExit(
                "MT5 demo connection failed."
            )

        account = (
            adapter.get_account()
        )

        if account.account_type != "DEMO":

            raise SystemExit(
                "STOP: This integration test "
                "requires a DEMO account."
            )

        print()
        print("=" * 70)
        print("LIVE SIGNAL → MT5 SAFETY GATE")
        print("=" * 70)

        print(
            "MT5 account:",
            account.login,
        )

        print(
            "Account type:",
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
            "Equity:",
            account.equity,
        )

        print()

        # ====================================================
        # FETCH LIVE DATA
        # ====================================================

        print("=" * 70)
        print("FETCHING MARKET DATA")
        print("=" * 70)

        data_map = await fetch_multiple_pairs(
            [TEST_PAIR]
        )

        if TEST_PAIR not in data_map:

            print(
                f"No market data returned for "
                f"{TEST_PAIR}."
            )

            return

        pair_data = data_map[
            TEST_PAIR
        ]

        for timeframe, df in pair_data.items():

            print(
                f"{timeframe}: "
                f"{len(df)} candles"
            )

        print()

        # ====================================================
        # SIGNAL ENGINE
        # ====================================================

        print("=" * 70)
        print("RUNNING SIGNAL ENGINE")
        print("=" * 70)

        signals = await scan_pairs(
            data_map,
            account.balance,
        )

        if not signals:

            print(
                "No tradeable signals were "
                "returned by signal_engine."
            )

            return

        # ----------------------------------------------------
        # Confidence gate
        # ----------------------------------------------------

        qualifying = [
            signal
            for signal in signals
            if float(
                getattr(
                    signal,
                    "confidence",
                    0,
                )
            ) >= MIN_CONFIDENCE
        ]

        print(
            "Signals returned:",
            len(signals),
        )

        print(
            f"Signals >= {MIN_CONFIDENCE}%:",
            len(qualifying),
        )

        # ----------------------------------------------------
        # Display all candidates
        # ----------------------------------------------------

        for signal in signals:

            print()
            print(
                f"{signal.pair} "
                f"{signal.direction} "
                f"{signal.confidence}% "
                f"no_trade={signal.no_trade}"
            )

            if getattr(
                signal,
                "no_trade_reasons",
                None,
            ):

                print(
                    "Reasons:",
                    signal.no_trade_reasons,
                )

        print()

        if not qualifying:

            print(
                f"NO {MIN_CONFIDENCE}%+ SIGNAL "
                "AVAILABLE."
            )

            return

        # ====================================================
        # TEST EACH QUALIFYING SIGNAL
        # ====================================================

        for signal in qualifying:

            print()
            print("=" * 70)
            print(
                "QUALIFYING SIGNAL"
            )
            print("=" * 70)

            print(
                "Pair:",
                signal.pair,
            )

            print(
                "Direction:",
                signal.direction,
            )

            print(
                "Confidence:",
                signal.confidence,
            )

            print(
                "Confluence:",
                signal.confluence,
            )

            print(
                "Entry:",
                signal.entry,
            )

            print(
                "SL:",
                signal.sl,
            )

            print(
                "TP1:",
                signal.tp1,
            )

            print(
                "TP2:",
                signal.tp2,
            )

            print(
                "TP3:",
                signal.tp3,
            )

            print()

            # =================================================
            # BROKER SYMBOL
            # =================================================

            broker = (
                adapter.get_symbol_info(
                    signal.pair
                )
            )

            tick = (
                adapter.get_tick(
                    signal.pair
                )
            )

            print(
                "Broker symbol:",
                broker.symbol,
            )

            print(
                "Bid:",
                tick.bid,
            )

            print(
                "Ask:",
                tick.ask,
            )

            print(
                "Minimum volume:",
                broker.min_quantity,
            )

            print(
                "Volume step:",
                broker.quantity_step,
            )

            print(
                "Tick size:",
                broker.tick_size,
            )

            print(
                "Tick value:",
                broker.tick_value,
            )

            print(
                "Contract size:",
                broker.contract_size,
            )

            print()

            # =================================================
            # RISK → MT5 MARGIN
            # =================================================

            def margin_calculator(
                symbol,
                direction,
                quantity,
                price,
            ):

                return adapter.estimate_margin(
                    symbol=symbol,
                    side=direction,
                    quantity=quantity,
                    price=price,
                )

            decision = validate_trade(
                signal=signal,

                balance=account.balance,

                risk_percent=RISK_PERCENT,

                account_currency=(
                    account.currency
                ),

                broker=broker,

                margin_calculator=(
                    margin_calculator
                ),
            )

            print("=" * 70)
            print("RISK DECISION")
            print("=" * 70)

            print(
                "Allowed:",
                decision.allowed,
            )

            print(
                "Reason:",
                decision.reason or "None",
            )

            print(
                "Risk budget:",
                decision.risk_amount,
            )

            print(
                "Quantity:",
                decision.quantity,
            )

            print(
                "Notional:",
                decision.notional,
            )

            print(
                "Actual MT5 margin:",
                decision.estimated_margin,
            )

            print(
                "Warnings:",
                decision.warnings,
            )

            print(
                "Metadata:",
                decision.metadata,
            )

            # =================================================
            # RISK REJECTED
            # =================================================

            if not decision.allowed:

                print()
                print(
                    "❌ SIGNAL REJECTED "
                    "BY ACCOUNT/BROKER RISK GATE"
                )

                continue

            # =================================================
            # ORDER CHECK
            # =================================================

            print()
            print("=" * 70)
            print("RUNNING MT5 ORDER CHECK")
            print("=" * 70)

            # Use the signal's own levels.
            #
            # The risk engine has already approved the
            # quantity.

            check_result = (
                adapter.check_market_order(
                    symbol=signal.pair,

                    side=signal.direction,

                    quantity=decision.quantity,

                    stop_loss=signal.sl,

                    take_profit=signal.tp1,

                    deviation=20,

                    magic=734200,

                    comment=(
                        "TrendGuard "
                        "live signal check"
                    ),
                )
            )

            print(
                "retcode:",
                check_result.get(
                    "retcode"
                ),
            )

            print(
                "comment:",
                check_result.get(
                    "comment"
                ),
            )

            print(
                "checked symbol:",
                check_result.get(
                    "checked_symbol"
                ),
            )

            print(
                "checked side:",
                check_result.get(
                    "checked_side"
                ),
            )

            print(
                "checked volume:",
                check_result.get(
                    "checked_volume"
                ),
            )

            print(
                "checked price:",
                check_result.get(
                    "checked_price"
                ),
            )

            print(
                "checked filling:",
                check_result.get(
                    "checked_filling_mode"
                ),
            )

            print(
                "broker filling mask:",
                check_result.get(
                    "symbol_filling_mask"
                ),
            )

            print(
                "execution mode:",
                check_result.get(
                    "symbol_execution_mode"
                ),
            )

            # =================================================
            # FINAL RESULT
            # =================================================

            retcode = check_result.get(
                "retcode"
            )

            if retcode == 0:

                print()
                print(
                    "✅ COMPLETE SAFETY GATE PASSED"
                )

                print(
                    "Signal quality:",
                    signal.confidence,
                    "%",
                )

                print(
                    "Risk:",
                    decision.risk_amount,
                )

                print(
                    "Quantity:",
                    decision.quantity,
                )

                print(
                    "MT5 margin:",
                    decision.estimated_margin,
                )

                print(
                    "MT5 order_check: PASSED"
                )

            else:

                print()
                print(
                    "❌ MT5 ORDER CHECK REJECTED"
                )

                print(
                    "retcode:",
                    retcode,
                )

                print(
                    "comment:",
                    check_result.get(
                        "comment"
                    ),
                )

        print()
        print("=" * 70)
        print(
            "READ-ONLY PIPELINE TEST COMPLETE"
        )
        print("=" * 70)

        print(
            "order_send() was NOT called."
        )

    finally:

        adapter.disconnect()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    asyncio.run(
        main()
    )