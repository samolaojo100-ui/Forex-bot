import asyncio

from config import ALL_PAIRS, CRYPTO_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair


BALANCE = 1208.89


async def main():

    pairs = list(
        dict.fromkeys(
            ALL_PAIRS + CRYPTO_PAIRS
        )
    )

    print("=" * 80)
    print("FULL SIGNAL FUNNEL AUDIT")
    print("=" * 80)

    print(
        "Pairs:",
        pairs,
    )

    data = await fetch_multiple_pairs(
        pairs
    )

    print(
        "Fetched:",
        len(data),
        "/",
        len(pairs),
    )

    print()

    rows = []

    for pair in pairs:

        pair_data = data.get(
            pair
        )

        if not pair_data:

            print(
                pair,
                "→ FETCH FAILED"
            )

            continue

        try:

            signal = await analyze_pair(
                pair,
                pair_data,
                BALANCE,
            )

        except Exception as exc:

            print(
                pair,
                "→ ERROR:",
                exc,
            )

            continue

        confidence = float(
            getattr(
                signal,
                "confidence",
                0,
            )
        )

        confluence = int(
            getattr(
                signal,
                "confluence",
                0,
            )
        )

        aligned = bool(
            getattr(
                signal,
                "mtf_aligned",
                False,
            )
        )

        no_trade = bool(
            getattr(
                signal,
                "no_trade",
                False,
            )
        )

        reasons = getattr(
            signal,
            "no_trade_reasons",
            [],
        )

        rows.append(
            (
                pair,
                signal.direction,
                confidence,
                confluence,
                aligned,
                no_trade,
                reasons,
            )
        )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    print()
    print("=" * 80)
    print("SIGNAL SUMMARY")
    print("=" * 80)

    if not rows:

        print(
            "No signals returned."
        )

        return

    for row in sorted(
        rows,
        key=lambda x: x[2],
        reverse=True,
    ):

        pair = row[0]
        direction = row[1]
        confidence = row[2]
        confluence = row[3]
        aligned = row[4]
        no_trade = row[5]

        print(
            f"{pair:10s} "
            f"{direction:7s} "
            f"confidence={confidence:5.1f}% "
            f"confluence={confluence}/8 "
            f"MTF={str(aligned):5s} "
            f"NO_TRADE={str(no_trade):5s}"
        )

    # --------------------------------------------------------
    # Funnel counts
    # --------------------------------------------------------

    all_count = len(rows)

    above_30 = sum(
        r[2] >= 30
        for r in rows
    )

    above_60 = sum(
        r[2] >= 60
        for r in rows
    )

    above_75 = sum(
        r[2] >= 75
        for r in rows
    )

    confluence_4 = sum(
        r[3] >= 4
        for r in rows
    )

    mtf_aligned = sum(
        r[4]
        for r in rows
    )

    tradeable = sum(
        not r[5]
        for r in rows
    )

    print()
    print("=" * 80)
    print("FUNNEL")
    print("=" * 80)

    print(
        "Total analyzed:",
        all_count,
    )

    print(
        "Confidence >= 30%:",
        above_30,
    )

    print(
        "Confidence >= 60%:",
        above_60,
    )

    print(
        "Confidence >= 75%:",
        above_75,
    )

    print(
        "Confluence >= 4/8:",
        confluence_4,
    )

    print(
        "MTF aligned:",
        mtf_aligned,
    )

    print(
        "Not blocked by no-trade:",
        tradeable,
    )

    # --------------------------------------------------------
    # Rejection reasons
    # --------------------------------------------------------

    print()
    print("=" * 80)
    print("REJECTION REASONS")
    print("=" * 80)

    for pair, direction, confidence, confluence, aligned, no_trade, reasons in rows:

        if not reasons:
            continue

        print()
        print(
            pair,
            direction,
            f"{confidence:.1f}%",
        )

        for reason in reasons:

            print(
                "  -",
                reason,
            )


if __name__ == "__main__":
    asyncio.run(
        main()
    )