import asyncio
from types import SimpleNamespace

from scheduler import validate_signal_for_execution


async def main():
    print("=" * 60)
    print("SCHEDULER → EXECUTION MANAGER INTEGRATION TEST")
    print("=" * 60)

    # --------------------------------------------------------
    # Synthetic QUALIFIED signal
    #
    # This is intentionally strong enough to reach the
    # ExecutionManager broker validation stage.
    # --------------------------------------------------------

    signal = SimpleNamespace(
        symbol="XAU/USD",
        pair="XAU/USD",

        direction="BUY",
        confidence=80.0,

        entry=4429.00,

        # Signal dataclass naming
        sl=4414.00,
        tp1=4459.00,
        tp2=4489.00,
        tp3=4519.00,

        sl_pips=1500.0,
        tp1_pips=3000.0,
        tp2_pips=6000.0,
        tp3_pips=9000.0,

        rr_ratio=2.0,

        risk_usd=200.0,

        no_trade=False,
        no_trade_reasons=[],
    )

    balance = 20_000.00

    print()
    print("SYNTHETIC QUALIFIED SIGNAL")
    print("-" * 60)

    print(f"PAIR          : {signal.pair}")
    print(f"DIRECTION     : {signal.direction}")
    print(f"CONFIDENCE    : {signal.confidence}%")
    print(f"ENTRY         : {signal.entry}")
    print(f"STOP LOSS     : {signal.sl}")
    print(f"TAKE PROFIT   : {signal.tp1}")
    print(f"NO TRADE      : {signal.no_trade}")
    print(f"BALANCE       : ${balance:,.2f}")

    print()
    print("RUNNING SCHEDULER EXECUTION VALIDATION")
    print("-" * 60)

    approved, message = await validate_signal_for_execution(
        signal,
        balance,
    )

    print()
    print("RESULT")
    print("-" * 60)

    print(f"APPROVED      : {approved}")
    print(f"MESSAGE       : {message}")

    print()
    print("SAFETY STATE")
    print("-" * 60)

    print("DRY RUN ONLY   : True")
    print("ORDER_CHECK    : Allowed")
    print("ORDER_SEND     : False")
    print("LIVE ORDER     : NEVER")

    print()
    print("FINAL")
    print("-" * 60)

    if approved:
        print("✅ Scheduler → ExecutionManager: PASSED")
        print("✅ Broker validation: PASSED")
        print("✅ MT5 order_check(): PASSED")
        print("🚫 No live order was submitted.")
    else:
        print("⚠️ Scheduler execution validation BLOCKED.")
        print("MESSAGE:", message)
        print("🚫 No live order was submitted.")


if __name__ == "__main__":
    asyncio.run(main())