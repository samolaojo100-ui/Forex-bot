from broker_adapter import create_mt5_adapter


def main():
    adapter = create_mt5_adapter()

    try:
        if not adapter.connect():
            raise SystemExit(
                "MT5 connection failed."
            )

        account = adapter.get_account()

        print("MT5 ACCOUNT")
        print("=" * 50)
        print("Login:", account.login)
        print("Balance:", account.balance)
        print("Equity:", account.equity)
        print("Free margin:", account.margin_free)
        print("Leverage:", account.leverage)
        print("Currency:", account.currency)
        print("Server:", account.server)
        print("Company:", account.company)
        print("Trade allowed:", account.trade_allowed)

        symbol = "EURUSD"

        info = adapter.get_symbol_info(
            symbol
        )

        print()
        print("SYMBOL")
        print("=" * 50)
        print(info)

        tick = adapter.get_tick(
            symbol
        )

        print()
        print("TICK")
        print("=" * 50)
        print(tick)

    finally:
        adapter.disconnect()


if __name__ == "__main__":
    main()