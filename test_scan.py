import asyncio

from config import ALL_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import scan_pairs


async def main():

    print("=" * 60)
    print("TRENDGUARD AI FULL SCANNER TEST")
    print("=" * 60)

    print()
    print("Pairs:")

    for pair in ALL_PAIRS:
        print(f"  - {pair}")

    print()
    print("Fetching market data...")

    data_map = await fetch_multiple_pairs(
        ALL_PAIRS
    )

    print()
    print(
        f"Complete pairs received: "
        f"{len(data_map)}/{len(ALL_PAIRS)}"
    )

    for pair, timeframes in data_map.items():

        print(
            f"  {pair}: "
            f"{list(timeframes.keys())}"
        )

    print()
    print("Running scanner...")

    signals = await scan_pairs(
        data_map,
        100.0,
    )

    print()
    print("=" * 60)

    print(
        f"QUALIFIED SIGNALS FOUND: "
        f"{len(signals)}"
    )

    print("=" * 60)

    if not signals:

        print()
        print(
            "No qualified signals currently found."
        )

        print(
            "This is NOT a system error."
        )

        print(
            "Current market conditions did not meet "
            "the strategy requirements."
        )

    else:

        for index, signal in enumerate(
            signals,
            start=1,
        ):

            print()

            print(
                f"{index}. {signal.pair}"
            )

            print(
                f"   Direction: "
                f"{signal.direction}"
            )

            print(
                f"   Confidence: "
                f"{signal.confidence}%"
            )

            print(
                f"   Entry: "
                f"{signal.entry}"
            )

            print(
                f"   SL: "
                f"{signal.sl}"
            )

            print(
                f"   TP1: "
                f"{signal.tp1}"
            )

            print(
                f"   TP2: "
                f"{signal.tp2}"
            )

            print(
                f"   Risk/Reward: "
                f"1:{signal.rr_ratio}"
            )

    print()
    print("=" * 60)
    print("FULL SCANNER TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":

    asyncio.run(
        main()
    )
