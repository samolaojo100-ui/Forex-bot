import asyncio

from data_fetcher import fetch_multiple_pairs
from signal_engine import (
    analyze_pair,
    find_swing_points,
    _structure_levels,
)


async def main():
    pair = "ETH/USD"

    print(f"Fetching {pair} market data...")

    data = await fetch_multiple_pairs([pair])

    print(
        "DATA:",
        {
            symbol: list(frames.keys())
            for symbol, frames in data.items()
        },
    )

    pair_data = data.get(pair, {})

    if not pair_data:
        print("ERROR: No market data returned.")
        return

    df_1h = pair_data.get("1h")

    if df_1h is None:
        print("ERROR: 1h dataframe is missing.")
        return

    print()
    print("1H candles:", len(df_1h))

    current_price = float(df_1h["close"].iloc[-1])

    print("Current 1H close:", current_price)

    print()
    print("Detecting swing points...")

    swing_highs, swing_lows = find_swing_points(
        df_1h,
        strength=3,
    )

    print()
    print("--- ALL SWING HIGHS ---")

    for swing in swing_highs:
        price = float(swing["price"])

        if price > current_price:
            distance = price - current_price
            distance_pct = (
                distance / current_price
            ) * 100

            print(
                f"price={price:.2f} | "
                f"distance={distance:.2f} | "
                f"distance_pct={distance_pct:.4f}% | "
                f"index={swing.get('index')}"
            )

    print()
    print("--- ALL SWING LOWS ---")

    for swing in swing_lows:
        price = float(swing["price"])

        if price < current_price:
            distance = current_price - price
            distance_pct = (
                distance / current_price
            ) * 100

            print(
                f"price={price:.2f} | "
                f"distance={distance:.2f} | "
                f"distance_pct={distance_pct:.4f}% | "
                f"index={swing.get('index')}"
            )

    print()
    print("--- STRUCTURE LEVELS ---")

    (
        support,
        resistance,
        support_candidates,
        resistance_candidates,
        events,
    ) = _structure_levels(
        df_1h,
        current_price,
    )

    print("Support:", support)
    print("Resistance:", resistance)

    print()
    print("Support candidates:")
    print(support_candidates)

    print()
    print("Resistance candidates:")
    print(resistance_candidates)

    print()
    print("Structure events:")
    print(events)

    print()
    print("Analyzing signal...")

    signal = await analyze_pair(
        pair,
        pair_data,
        10.0,
    )

    if signal is None:
        print("SIGNAL: None")
        return

    print()
    print("--- SIGNAL ---")

    print("direction:", signal.direction)
    print("confidence:", signal.confidence)
    print("confluence:", signal.confluence)
    print("entry:", signal.entry)
    print("sl:", signal.sl)
    print("tp1:", signal.tp1)
    print("no_trade:", signal.no_trade)
    print("no_trade_reasons:", signal.no_trade_reasons)
    print("warnings:", signal.warnings)
    print("location_score:", signal.location_score)
    print("tp_reachable:", signal.tp_reachable)
    print("tp_reach_reason:", signal.tp_reach_reason)


if __name__ == "__main__":
    asyncio.run(main())