"""
TrendGuard AI — MT5 Margin-Aware Risk Test

READ-ONLY TEST

This test verifies:

    MT5 demo account
        +
    actual broker symbol metadata
        +
    TrendGuard risk engine
        +
    actual MT5 margin calculation

NO ORDER IS PLACED.
"""

from broker_adapter import create_mt5_adapter
from risk_engine import validate_trade


def main():
    adapter = create_mt5_adapter()

    try:
        # ====================================================
        # CONNECT
        # ====================================================

        if not adapter.connect():
            raise SystemExit(
                "MT5 connection failed."
            )

        # ====================================================
        # ACCOUNT
        # ====================================================

        account = adapter.get_account()

        print("=" * 60)
        print("MT5 MARGIN-AWARE RISK TEST")
        print("=" * 60)

        print("Account:", account.login)
        print("Type:", account.account_type)
        print("Server:", account.server)
        print("Balance:", account.balance)
        print("Equity:", account.equity)
        print("Free margin:", account.margin_free)
        print("Currency:", account.currency)
        print("Leverage:", account.leverage)

        # ----------------------------------------------------
        # Safety check
        # ----------------------------------------------------

        if account.account_type != "DEMO":
            raise SystemExit(
                "STOP: This test requires a DEMO account."
            )

        print()

        # ====================================================
        # BROKER SYMBOL
        # ====================================================

        logical_symbol = "EUR/USD"

        broker = adapter.get_symbol_info(
            logical_symbol
        )

        tick = adapter.get_tick(
            logical_symbol
        )

        print("=" * 60)
        print("BROKER SYMBOL")
        print("=" * 60)

        print(
            "Logical symbol:",
            logical_symbol,
        )

        print(
            "Resolved symbol:",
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
            "Maximum volume:",
            broker.max_quantity,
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

        print(
            "Asset model:",
            broker.asset_model,
        )

        print()

        # ====================================================
        # REPRESENTATIVE SIGNAL
        # ====================================================

        entry = tick.ask

        # ----------------------------------------------------
        # IMPORTANT
        #
        # 0.0010 price distance on EUR/USD is approximately
        # 100 ticks when tick_size = 0.00001.
        #
        # Broker minimum volume is currently 0.1.
        #
        # Approximate stop risk:
        #
        # 100 ticks × $1 × 0.1 = $10
        #
        # Current account risk budget:
        #
        # $1,208.89 × 1% = $12.0889
        #
        # Therefore this test is intended to pass the
        # minimum-volume risk gate.
        # ----------------------------------------------------

        stop_loss = (
            entry - 0.0010
        )

        signal = {
            "pair": logical_symbol,
            "direction": "BUY",
            "entry": entry,
            "sl": stop_loss,
        }

        print("=" * 60)
        print("REPRESENTATIVE SIGNAL")
        print("=" * 60)

        print(
            "Direction:",
            signal["direction"],
        )

        print(
            "Entry:",
            signal["entry"],
        )

        print(
            "Stop loss:",
            signal["sl"],
        )

        print(
            "Stop distance:",
            abs(
                signal["entry"]
                - signal["sl"]
            ),
        )

        print()

        # ====================================================
        # MT5 MARGIN CALLBACK
        # ====================================================

        def margin_calculator(
            symbol,
            direction,
            quantity,
            price,
        ):
            """
            Ask MetaTrader 5 for actual required margin.
            """

            return adapter.estimate_margin(
                symbol=symbol,
                side=direction,
                quantity=quantity,
                price=price,
            )

        # ====================================================
        # RISK VALIDATION
        # ====================================================

        decision = validate_trade(
            signal=signal,
            balance=account.balance,
            risk_percent=1.0,
            account_currency=account.currency,
            broker=broker,
            margin_calculator=margin_calculator,
        )

        # ====================================================
        # RESULT
        # ====================================================

        print("=" * 60)
        print("RISK DECISION")
        print("=" * 60)

        print(
            "Allowed:",
            decision.allowed,
        )

        print(
            "Reason:",
            decision.reason or "None",
        )

        print(
            "Balance:",
            decision.balance,
        )

        print(
            "Risk percent:",
            decision.risk_percent,
        )

        print(
            "Risk amount:",
            decision.risk_amount,
        )

        print(
            "Entry:",
            decision.entry,
        )

        print(
            "Stop loss:",
            decision.stop_loss,
        )

        print(
            "Stop distance:",
            decision.stop_distance,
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
            "Max approximate quantity:",
            decision.max_allowed_quantity,
        )

        print(
            "Warnings:",
            decision.warnings,
        )

        print(
            "Metadata:",
            decision.metadata,
        )

        print()

        # ====================================================
        # EXPECTED RESULT
        # ====================================================

        if decision.allowed:

            print("=" * 60)
            print(
                "✅ MT5 MARGIN VALIDATION PASSED"
            )
            print("=" * 60)

            print(
                "The demo account can support "
                "this representative setup "
                "within the configured 1% risk budget."
            )

        else:

            print("=" * 60)
            print(
                "❌ TRADE REJECTED BY RISK ENGINE"
            )
            print("=" * 60)

            print(
                "The setup cannot be executed safely "
                "under the current broker/account constraints."
            )

    finally:

        adapter.disconnect()


if __name__ == "__main__":
    main()