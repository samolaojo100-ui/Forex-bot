import asyncio

from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair


PAIR = "EUR/USD"
BALANCE = 1208.89


async def main():

    data = await fetch_multiple_pairs(
        [PAIR]
    )

    if PAIR not in data:

        print(
            f"❌ No data returned for {PAIR}"
        )
        return

    signal = await analyze_pair(
        PAIR,
        data[PAIR],
        BALANCE,
    )

    print("=" * 70)
    print("LIVE SIGNAL ENGINE DIAGNOSTIC")
    print("=" * 70)

    if signal is None:

        print(
            "Signal engine returned None."
        )

        return

    print(
        "Pair:",
        getattr(signal, "pair", PAIR),
    )

    print(
        "Direction:",
        getattr(signal, "direction", ""),
    )

    print(
        "Confidence:",
        getattr(signal, "confidence", 0),
    )

    print(
        "Confluence:",
        getattr(signal, "confluence", 0),
    )

    print(
        "MTF aligned:",
        getattr(signal, "mtf_aligned", False),
    )

    print(
        "No trade:",
        getattr(signal, "no_trade", False),
    )

    print()

    print("=" * 70)
    print("NO-TRADE REASONS")
    print("=" * 70)

    reasons = getattr(
        signal,
        "no_trade_reasons",
        [],
    )

    if reasons:

        for reason in reasons:
            print(
                reason
            )

    else:

        print(
            "None"
        )

    print()

    print("=" * 70)
    print("WARNINGS")
    print("=" * 70)

    warnings = getattr(
        signal,
        "warnings",
        [],
    )

    if warnings:

        for warning in warnings:
            print(
                warning
            )

    else:

        print(
            "None"
        )

    print()

    print("=" * 70)
    print("INDICATORS")
    print("=" * 70)

    for name in [
        "rsi",
        "adx",
        "macd_signal",
        "stoch_signal",
        "cci_signal",
        "williams_signal",
        "bb_signal",
        "candle_pattern",
        "trend",
        "volatility",
        "session",
    ]:

        print(
            f"{name:20s}: "
            f"{getattr(signal, name, '')}"
        )

    print()

    print("=" * 70)
    print("MULTI-TIMEFRAME")
    print("=" * 70)

    tf_breakdown = getattr(
        signal,
        "tf_breakdown",
        {},
    )

    if tf_breakdown:

        for tf, values in tf_breakdown.items():

            print(
                tf,
                "=>",
                values,
            )

    else:

        print(
            "No timeframe breakdown."
        )

    print()

    print("=" * 70)
    print("PRICE LEVELS")
    print("=" * 70)

    for name in [
        "entry",
        "sl",
        "tp1",
        "tp2",
        "tp3",
        "partial_tp",
        "invalidation",
    ]:

        print(
            f"{name:20s}: "
            f"{getattr(signal, name, None)}"
        )


if __name__ == "__main__":
    asyncio.run(
        main()
    )