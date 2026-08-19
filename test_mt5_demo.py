from broker_adapter import (
    create_mt5_adapter,
)


def main():

    adapter = create_mt5_adapter()

    try:

        connected = adapter.connect()

        if not connected:

            raise SystemExit(
                "MT5 demo connection failed."
            )

        account = (
            adapter.get_account()
        )

        print()
        print("=" * 60)
        print("MT5 ACCOUNT")
        print("=" * 60)

        print(
            "Login:",
            account.login,
        )

        print(
            "Account type:",
            account.account_type,
        )

        print(
            "Trade mode:",
            account.trade_mode,
        )

        print(
            "Balance:",
            account.balance,
        )

        print(
            "Equity:",
            account.equity,
        )

        print(
            "Free margin:",
            account.margin_free,
        )

        print(
            "Leverage:",
            account.leverage,
        )

        print(
            "Currency:",
            account.currency,
        )

        print(
            "Server:",
            account.server,
        )

        print(
            "Company:",
            account.company,
        )

        print(
            "Trade allowed:",
            account.trade_allowed,
        )

        # ----------------------------------------------------
        # HARD DEMO SAFETY CHECK
        # ----------------------------------------------------

        if account.account_type != "DEMO":

            raise SystemExit(
                "\nSTOP: Connected account is not DEMO."
            )

        # ----------------------------------------------------
        # SYMBOL
        # ----------------------------------------------------

        requested_symbol = "EUR/USD"

        symbol_info = (
            adapter.get_symbol_info(
                requested_symbol
            )
        )

        print()
        print("=" * 60)
        print("EUR/USD BROKER DATA")
        print("=" * 60)

        print(
            "Resolved symbol:",
            symbol_info.symbol,
        )

        print(
            "Minimum volume:",
            symbol_info.min_quantity,
        )

        print(
            "Volume step:",
            symbol_info.quantity_step,
        )

        print(
            "Maximum volume:",
            symbol_info.max_quantity,
        )

        print(
            "Tick size:",
            symbol_info.tick_size,
        )

        print(
            "Tick value:",
            symbol_info.tick_value,
        )

        print(
            "Contract size:",
            symbol_info.contract_size,
        )

        print(
            "Asset model:",
            symbol_info.asset_model,
        )

        # ----------------------------------------------------
        # CURRENT PRICE
        # ----------------------------------------------------

        tick = adapter.get_tick(
            requested_symbol
        )

        print()
        print("=" * 60)
        print("CURRENT TICK")
        print("=" * 60)

        print(
            "Symbol:",
            tick.symbol,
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
            "Last:",
            tick.last,
        )

        # ----------------------------------------------------
        # MARGIN CHECK
        # ----------------------------------------------------

        minimum_volume = (
            symbol_info.min_quantity
        )

        if minimum_volume > 0:

            margin = (
                adapter.estimate_margin(
                    symbol=requested_symbol,
                    side="BUY",
                    quantity=minimum_volume,
                    price=tick.ask,
                )
            )

            print()
            print("=" * 60)
            print("MINIMUM BUY MARGIN")
            print("=" * 60)

            print(
                "Volume:",
                minimum_volume,
            )

            print(
                "Estimated margin:",
                margin,
            )

        print()
        print("=" * 60)
        print("✅ DEMO ACCOUNT VALIDATION PASSED")
        print("=" * 60)

    finally:

        adapter.disconnect()


if __name__ == "__main__":
    main()