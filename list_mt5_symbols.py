import MetaTrader5 as mt5

if not mt5.initialize():
    raise SystemExit(
        f"MT5 initialize failed: {mt5.last_error()}"
    )

try:
    symbols = mt5.symbols_get()

    if not symbols:
        raise SystemExit(
            f"No MT5 symbols returned: {mt5.last_error()}"
        )

    print("=" * 60)
    print("EUR / USD RELATED MT5 SYMBOLS")
    print("=" * 60)

    matches = []

    for info in symbols:
        name = str(
            getattr(info, "name", "")
        )

        upper = name.upper()

        if (
            "EUR" in upper
            or "USD" in upper
        ):
            if (
                "EUR" in upper
                and "USD" in upper
            ):
                matches.append(name)

    for name in sorted(matches):
        print(name)

    print()
    print("Total matches:", len(matches))

finally:
    mt5.shutdown()