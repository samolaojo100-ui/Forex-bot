from broker_adapter import create_mt5_adapter
from risk_engine import validate_trade


def main():
    adapter = create_mt5_adapter()

    try:
        if not adapter.connect():
            raise SystemExit("MT5 connection failed.")

        account = adapter.get_account()

        symbol_info = adapter.get_symbol_info(
            "EUR/USD"
        )

        signal = {
            "pair": "EUR/USD",
            "direction": "BUY",
            "entry": 1.15314,
            "sl": 1.15114,
        }

        decision = validate_trade(
            signal=signal,
            balance=account.balance,
            account_currency=account.currency,
            broker=symbol_info,
        )

        print("=" * 60)
        print("REAL MT5 RISK VALIDATION")
        print("=" * 60)

        print("Balance:", account.balance)
        print("Currency:", account.currency)
        print("Symbol:", symbol_info.symbol)
        print("Minimum volume:", symbol_info.min_quantity)
        print("Volume step:", symbol_info.quantity_step)
        print("Tick size:", symbol_info.tick_size)
        print("Tick value:", symbol_info.tick_value)

        print()
        print("DECISION")
        print("=" * 60)
        print(decision)

    finally:
        adapter.disconnect()


if __name__ == "__main__":
    main()