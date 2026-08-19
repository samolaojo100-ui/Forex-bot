from broker_adapter import create_mt5_adapter
from risk_engine import validate_trade


def main():
    adapter = create_mt5_adapter()

    try:
        if not adapter.connect():
            raise SystemExit(
                "MT5 connection failed."
            )

        account = adapter.get_account()

        print("=" * 70)
        print("REAL MT5 SYMBOL / ACCOUNT RISK TEST")
        print("=" * 70)

        print("Connected account:", account.login)
        print("Account type:", account.account_type)
        print("Server:", account.server)
        print("Actual balance:", account.balance)
        print()

        symbol = "EUR/USD"

        broker = adapter.get_symbol_info(
            symbol
        )

        tick = adapter.get_tick(
            symbol
        )

        print("Resolved symbol:", broker.symbol)
        print("Bid:", tick.bid)
        print("Ask:", tick.ask)
        print("Minimum volume:", broker.min_quantity)
        print("Volume step:", broker.quantity_step)
        print("Tick size:", broker.tick_size)
        print("Tick value:", broker.tick_value)
        print("Contract size:", broker.contract_size)
        print()

        # ----------------------------------------------------
        # Representative BUY setup
        # ----------------------------------------------------

        entry = tick.ask

        # 20-pip-style example for EURUSD.
        # This is ONLY a risk-sizing simulation.
        stop_loss = entry - 0.0020

        signal = {
            "pair": symbol,
            "direction": "BUY",
            "entry": entry,
            "sl": stop_loss,
        }

        print("=" * 70)
        print("REPRESENTATIVE SIGNAL")
        print("=" * 70)
        print("Entry:", entry)
        print("SL:", stop_loss)
        print()

        # ----------------------------------------------------
        # Account-size simulations
        # ----------------------------------------------------

        for balance in (
            10.0,
            100.0,
            1000.0,
            10000.0,
        ):

            decision = validate_trade(
                signal=signal,
                balance=balance,
                risk_percent=1.0,
                account_currency="USD",
                broker=broker,
            )

            print("=" * 70)
            print(
                f"SIMULATED BALANCE: ${balance:,.2f}"
            )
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
                "Risk amount:",
                decision.risk_amount,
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
                "Estimated margin:",
                decision.estimated_margin,
            )

            if decision.warnings:
                print(
                    "Warnings:",
                    decision.warnings,
                )

            print(
                "Metadata:",
                decision.metadata,
            )

            print()

    finally:
        adapter.disconnect()


if __name__ == "__main__":
    main()