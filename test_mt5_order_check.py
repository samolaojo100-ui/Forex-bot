"""
TrendGuard AI — Demo MT5 Order Check Test

READ ONLY.

This calls:

    mt5.order_check()

It never calls:

    mt5.order_send()
"""

from broker_adapter import (
    create_mt5_adapter,
)


def main():

    adapter = create_mt5_adapter()

    try:

        # ====================================================
        # CONNECT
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
                "STOP: DEMO account required."
            )

        # ====================================================
        # SYMBOL
        # ====================================================

        logical_symbol = "EUR/USD"

        broker = (
            adapter.get_symbol_info(
                logical_symbol
            )
        )

        tick = (
            adapter.get_tick(
                logical_symbol
            )
        )

        # ====================================================
        # MINIMUM VOLUME
        # ====================================================

        quantity = (
            broker.min_quantity
        )

        if quantity <= 0:

            raise SystemExit(
                "Invalid broker minimum volume."
            )

        # ====================================================
        # PRICES
        # ====================================================

        entry = float(
            tick.ask
        )

        stop_loss = (
            entry - 0.0010
        )

        take_profit = (
            entry + 0.0020
        )

        # ====================================================
        # HEADER
        # ====================================================

        print(
            "=" * 60
        )

        print(
            "MT5 DEMO ORDER CHECK"
        )

        print(
            "=" * 60
        )

        print(
            "Account:",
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

        print()

        # ====================================================
        # SYMBOL DATA
        # ====================================================

        print(
            "Logical symbol:",
            logical_symbol,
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

        print()

        # ====================================================
        # TEST REQUEST
        # ====================================================

        print(
            "TEST ORDER"
        )

        print(
            "Side: BUY"
        )

        print(
            "Volume:",
            quantity,
        )

        print(
            "Entry:",
            entry,
        )

        print(
            "SL:",
            stop_loss,
        )

        print(
            "TP:",
            take_profit,
        )

        print()

        # ====================================================
        # ORDER CHECK
        # ====================================================

        result = (
            adapter.check_market_order(
                symbol=logical_symbol,
                side="BUY",
                quantity=quantity,
                stop_loss=stop_loss,
                take_profit=take_profit,
                deviation=20,
                magic=734200,
                comment=(
                    "TrendGuard demo order check"
                ),
            )
        )

        # ====================================================
        # RESULT
        # ====================================================

        print(
            "=" * 60
        )

        print(
            "ORDER CHECK RESULT"
        )

        print(
            "=" * 60
        )

        for key, value in result.items():

            print(
                f"{key}: {value}"
            )

        print()

        # ====================================================
        # INTERPRETATION
        # ====================================================

        print(
            "=" * 60
        )

        print(
            "INTERPRETATION"
        )

        print(
            "=" * 60
        )

        print(
            "retcode:",
            result.get(
                "retcode"
            ),
        )

        print(
            "comment:",
            result.get(
                "comment"
            ),
        )

        print(
            "checked filling mode:",
            result.get(
                "checked_filling_mode"
            ),
        )

        print(
            "symbol filling mask:",
            result.get(
                "symbol_filling_mask"
            ),
        )

        print(
            "symbol execution mode:",
            result.get(
                "symbol_execution_mode"
            ),
        )

        print()

        print(
            "✅ ORDER CHECK COMPLETED"
        )

        print(
            "⚠️ NO ORDER WAS SENT."
        )

        print(
            "order_send() was NOT called."
        )

        print(
            "=" * 60
        )

    finally:

        adapter.disconnect()


if __name__ == "__main__":
    main()