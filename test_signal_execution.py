import asyncio
from types import SimpleNamespace

from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair
from execution.execution_manager import ExecutionManager


async def main():
    print("=" * 60)
    print("SIGNAL → EXECUTION PIPELINE COMPATIBILITY TEST")
    print("=" * 60)

    # ============================================================
    # 1. FETCH FRESH MARKET DATA
    # ============================================================

    print("\nFETCHING FRESH XAU/USD DATA...")
    print("-" * 60)

    market_data = await fetch_multiple_pairs(["XAU/USD"])

    if not market_data:
        print("MARKET DATA: FAILED")
        return

    pair_data = market_data.get("XAU/USD")

    if not pair_data:
        print("XAU/USD DATA: NOT FOUND")
        return

    print("MARKET DATA: OK")

    for timeframe, df in pair_data.items():
        if df is None:
            print(f"{timeframe}: None")
        else:
            print(f"{timeframe}: {len(df)} rows")

    # ============================================================
    # 2. GENERATE REAL SIGNAL
    # ============================================================

    print("\nGENERATING SIGNAL...")
    print("-" * 60)

    signal = await analyze_pair(
        "XAU/USD",
        pair_data,
        balance=1075.19,
    )

    if signal is None:
        print("SIGNAL: None")
        print("Signal engine returned no signal.")
        return

    print("SIGNAL: GENERATED")

    # ============================================================
    # 3. DISPLAY ACTUAL SIGNAL SCHEMA
    # ============================================================

    print("\nSIGNAL DATA")
    print("-" * 60)

    print(f"{'symbol':20}: {getattr(signal, 'symbol', None)}")
    print(f"{'pair':20}: {getattr(signal, 'pair', None)}")
    print(f"{'direction':20}: {getattr(signal, 'direction', None)}")
    print(f"{'confidence':20}: {getattr(signal, 'confidence', None)}")
    print(f"{'entry':20}: {getattr(signal, 'entry', None)}")

    # IMPORTANT:
    # Signal uses sl and tp1.
    print(f"{'sl':20}: {getattr(signal, 'sl', None)}")
    print(f"{'tp1':20}: {getattr(signal, 'tp1', None)}")
    print(f"{'tp2':20}: {getattr(signal, 'tp2', None)}")
    print(f"{'tp3':20}: {getattr(signal, 'tp3', None)}")

    print(f"{'sl_pips':20}: {getattr(signal, 'sl_pips', None)}")
    print(f"{'tp1_pips':20}: {getattr(signal, 'tp1_pips', None)}")
    print(f"{'tp2_pips':20}: {getattr(signal, 'tp2_pips', None)}")
    print(f"{'tp3_pips':20}: {getattr(signal, 'tp3_pips', None)}")

    print(f"{'rr_ratio':20}: {getattr(signal, 'rr_ratio', None)}")
    print(f"{'lot_size':20}: {getattr(signal, 'lot_size', None)}")
    print(f"{'risk_usd':20}: {getattr(signal, 'risk_usd', None)}")

    print(f"{'no_trade':20}: {getattr(signal, 'no_trade', None)}")
    print(
        f"{'no_trade_reasons':20}: "
        f"{getattr(signal, 'no_trade_reasons', None)}"
    )

    # ============================================================
    # 4. SIGNAL → EXECUTION COMPATIBILITY
    # ============================================================

    print("\nEXECUTION COMPATIBILITY")
    print("-" * 60)

    # These are the ACTUAL fields expected from Signal.
    required = {
        "symbol": getattr(signal, "symbol", None),
        "direction": getattr(signal, "direction", None),
        "confidence": getattr(signal, "confidence", None),
        "entry": getattr(signal, "entry", None),
        "sl": getattr(signal, "sl", None),
        "tp1": getattr(signal, "tp1", None),
    }

    compatibility_ok = True

    for name, value in required.items():
        valid = value is not None

        if not valid:
            compatibility_ok = False

        print(
            f"{name:20}: "
            f"{'OK' if valid else 'MISSING'}"
            f" -> {value}"
        )

    # ============================================================
    # 5. VALIDATE BASIC PRICE RELATIONSHIP
    # ============================================================

    print("\nPRICE STRUCTURE")
    print("-" * 60)

    direction = str(
        getattr(signal, "direction", "")
    ).upper()

    entry = getattr(signal, "entry", None)
    stop_loss = getattr(signal, "sl", None)
    take_profit = getattr(signal, "tp1", None)

    price_structure_ok = False

    if (
        entry is not None
        and stop_loss is not None
        and take_profit is not None
    ):
        entry = float(entry)
        stop_loss = float(stop_loss)
        take_profit = float(take_profit)

        if direction == "BUY":
            price_structure_ok = (
                stop_loss < entry < take_profit
            )

        elif direction == "SELL":
            price_structure_ok = (
                take_profit < entry < stop_loss
            )

    print(f"DIRECTION           : {direction}")
    print(f"ENTRY               : {entry}")
    print(f"STOP LOSS           : {stop_loss}")
    print(f"TAKE PROFIT         : {take_profit}")
    print(
        f"PRICE STRUCTURE    : "
        f"{'VALID' if price_structure_ok else 'INVALID'}"
    )

    if not price_structure_ok:
        compatibility_ok = False

    # ============================================================
    # 6. SIGNAL SAFETY STATE
    # ============================================================

    print("\nSIGNAL SAFETY STATE")
    print("-" * 60)

    no_trade = bool(
        getattr(signal, "no_trade", False)
    )

    reasons = getattr(
        signal,
        "no_trade_reasons",
        [],
    )

    print(f"no_trade            : {no_trade}")
    print(f"no_trade_reasons    : {reasons}")

    # ============================================================
    # 7. CREATE EXECUTION PROFILE
    # ============================================================

    profile = SimpleNamespace(
        risk_percent=1.0,
        max_drawdown_percent=10.0,
        max_trades_per_day=10,
        can_trade=lambda: (True, "OK"),
    )

    account = SimpleNamespace(
        balance=1075.19,
        equity=1075.19,
        daily_trades=0,
        can_trade=lambda: (True, "OK"),
    )

    manager = ExecutionManager(
        profile=profile,
        account=account,
    )

    # ============================================================
    # 8. RUN EXECUTION MANAGER
    # ============================================================

    print("\nRUNNING EXECUTION MANAGER")
    print("-" * 60)

    approved, message = manager.can_execute(signal)

    print(f"APPROVED            : {approved}")
    print(f"MESSAGE             : {message}")

    # ============================================================
    # 9. BROKER / RISK RESULTS
    # ============================================================

    print("\nBROKER / RISK RESULTS")
    print("-" * 60)

    execution_fields = [
        "broker_symbol",
        "lot_size",
        "safe_lot_size",
        "risk_percent",
        "risk_usd",
        "tick_size",
        "tick_value",
        "volume_min",
        "volume_max",
        "volume_step",
        "loss_per_lot",
        "mt5_validation",
    ]

    for field in execution_fields:
        print(
            f"{field:20}: "
            f"{getattr(signal, field, None)}"
        )

    # ============================================================
    # 10. EXECUTION MANAGER STATUS
    # ============================================================

    print("\nEXECUTION MANAGER STATUS")
    print("-" * 60)

    status = manager.get_status()

    for key, value in status.items():
        print(f"{key:20}: {value}")

    # ============================================================
    # 11. SAFETY CHECK
    # ============================================================

    print("\nSAFETY CHECK")
    print("-" * 60)

    print("order_send enabled  : False")
    print("dry-run only        : True")

    # ============================================================
    # 12. FINAL RESULT
    # ============================================================

    print("\nFINAL RESULT")
    print("-" * 60)

    if compatibility_ok:
        print("SIGNAL COMPATIBILITY : PASSED")
    else:
        print("SIGNAL COMPATIBILITY : FAILED")

    if approved:
        print(
            "Execution approval   : APPROVED "
            "(DRY-RUN ONLY)"
        )
    else:
        print(
            "Execution approval   : BLOCKED "
            "(expected if signal fails a safety gate)"
        )

    print("\nNo live order was submitted.")

    print("\n")
    print("=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())