import asyncio

from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair


PAIR = "EUR/USD"
BALANCE = 1208.89

EXPECTED_TIMEFRAMES = (
    "15M",
    "1H",
    "4H",
    "D1",
)


def direction_votes(
    tf_breakdown: dict,
):
    buy = 0
    sell = 0
    neutral = 0

    details = []

    for tf in EXPECTED_TIMEFRAMES:

        values = tf_breakdown.get(
            tf,
            {},
        )

        direction = str(
            values.get(
                "direction",
                "NEUTRAL",
            )
        ).upper()

        agree = values.get(
            "agree",
            False,
        )

        if direction == "BUY":
            buy += 1

        elif direction == "SELL":
            sell += 1

        else:
            neutral += 1

        details.append(
            {
                "timeframe": tf,
                "direction": direction,
                "agree": agree,
                "votes": values.get(
                    "votes",
                    "0/8",
                ),
                "rsi": values.get(
                    "rsi"
                ),
                "adx": values.get(
                    "adx"
                ),
                "regime": values.get(
                    "regime"
                ),
            }
        )

    return buy, sell, neutral, details


async def main():

    data = await fetch_multiple_pairs(
        [PAIR]
    )

    if PAIR not in data:

        print(
            f"No data returned for {PAIR}"
        )

        return

    signal = await analyze_pair(
        PAIR,
        data[PAIR],
        BALANCE,
    )

    print("=" * 70)
    print("MTF ALIGNMENT AUDIT")
    print("=" * 70)

    print(
        "Pair:",
        getattr(signal, "pair", PAIR),
    )

    print(
        "Signal direction:",
        getattr(
            signal,
            "direction",
            "UNKNOWN",
        ),
    )

    print(
        "Reported MTF aligned:",
        getattr(
            signal,
            "mtf_aligned",
            False,
        ),
    )

    print()

    breakdown = getattr(
        signal,
        "tf_breakdown",
        {},
    )

    buy, sell, neutral, details = (
        direction_votes(
            breakdown
        )
    )

    print(
        "BUY timeframes:",
        buy,
    )

    print(
        "SELL timeframes:",
        sell,
    )

    print(
        "NEUTRAL timeframes:",
        neutral,
    )

    print()

    for item in details:

        print(
            f"{item['timeframe']:>4} | "
            f"{item['direction']:<7} | "
            f"agree={str(item['agree']):<5} | "
            f"votes={item['votes']:<4} | "
            f"RSI={item['rsi']} | "
            f"ADX={item['adx']} | "
            f"{item['regime']}"
        )

    print()

    # --------------------------------------------------------
    # Reconstruct common alignment rules
    # --------------------------------------------------------

    signal_direction = str(
        getattr(
            signal,
            "direction",
            "",
        )
    ).upper()

    same_direction = sum(
        1
        for item in details
        if item["direction"]
        == signal_direction
    )

    agree_count = sum(
        1
        for item in details
        if item["agree"]
    )

    print("=" * 70)
    print("ALIGNMENT RULE COMPARISON")
    print("=" * 70)

    print(
        "Same-direction count:",
        same_direction,
        "/",
        len(details),
    )

    print(
        "Agree flag count:",
        agree_count,
        "/",
        len(details),
    )

    print()

    for minimum in range(
        1,
        len(details) + 1,
    ):

        result = (
            same_direction
            >= minimum
        )

        print(
            f"same-direction >= {minimum}: "
            f"{result}"
        )

    print()

    for minimum in range(
        1,
        len(details) + 1,
    ):

        result = (
            agree_count
            >= minimum
        )

        print(
            f"agree flags >= {minimum}: "
            f"{result}"
        )

    print()

    print("=" * 70)
    print("CURRENT SIGNAL STATE")
    print("=" * 70)

    print(
        "Confidence:",
        getattr(
            signal,
            "confidence",
            0,
        ),
    )

    print(
        "Confluence:",
        getattr(
            signal,
            "confluence",
            0,
        ),
    )

    print(
        "No trade:",
        getattr(
            signal,
            "no_trade",
            False,
        ),
    )

    print(
        "Reasons:",
        getattr(
            signal,
            "no_trade_reasons",
            [],
        ),
    )


if __name__ == "__main__":
    asyncio.run(
        main()
    )