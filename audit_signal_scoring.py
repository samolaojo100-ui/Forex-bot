import asyncio

from config import ALL_PAIRS, CRYPTO_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair


BALANCE = 1208.89


def get_reason_flags(reasons):
    reasons = [
        str(reason).lower()
        for reason in reasons
    ]

    support_entry = any(
        "entry on support" in r
        for r in reasons
    )

    resistance_entry = any(
        "entry on resistance" in r
        for r in reasons
    )

    tp_block = any(
        "tp1 has nearby structural" in r
        for r in reasons
    )

    confidence_block = any(
        "confidence below threshold" in r
        for r in reasons
    )

    low_confidence = any(
        "confidence too low" in r
        for r in reasons
    )

    return {
        "support_entry": support_entry,
        "resistance_entry": resistance_entry,
        "tp_block": tp_block,
        "confidence_block": confidence_block,
        "low_confidence": low_confidence,
    }


async def main():

    pairs = list(
        dict.fromkeys(
            ALL_PAIRS + CRYPTO_PAIRS
        )
    )

    data = await fetch_multiple_pairs(
        pairs
    )

    print("=" * 90)
    print("SIGNAL SCORING AUDIT")
    print("=" * 90)

    for pair in pairs:

        pair_data = data.get(pair)

        if not pair_data:
            continue

        try:
            signal = await analyze_pair(
                pair,
                pair_data,
                BALANCE,
            )
        except Exception as exc:
            print()
            print(pair, "ERROR:", exc)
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

        mtf_aligned = bool(
            getattr(
                signal,
                "mtf_aligned",
                False,
            )
        )

        entry = float(
            getattr(
                signal,
                "entry",
                0,
            )
            or 0
        )

        sl = float(
            getattr(
                signal,
                "sl",
                0,
            )
            or 0
        )

        tp1 = float(
            getattr(
                signal,
                "tp1",
                0,
            )
            or 0
        )

        invalidation = float(
            getattr(
                signal,
                "invalidation",
                0,
            )
            or 0
        )

        reasons = list(
            getattr(
                signal,
                "no_trade_reasons",
                [],
            )
        )

        flags = get_reason_flags(
            reasons
        )

        print()
        print("-" * 90)

        print(
            f"{pair:10s} "
            f"{str(getattr(signal, 'direction', '')):5s} "
            f"confidence={confidence:5.1f}% "
            f"confluence={confluence}/8 "
            f"MTF={mtf_aligned}"
        )

        print(
            f"entry={entry:.8f} "
            f"sl={sl:.8f} "
            f"tp1={tp1:.8f} "
            f"invalidation={invalidation:.8f}"
        )

        if entry > 0:

            if flags["support_entry"]:

                print(
                    "STRUCTURE: entry on SUPPORT"
                )

            if flags["resistance_entry"]:

                print(
                    "STRUCTURE: entry on RESISTANCE"
                )

        if tp1:

            print(
                "TP1 structural block:",
                flags["tp_block"],
            )

        print(
            "Confidence gate:",
            flags["confidence_block"],
        )

        print(
            "Low-confidence gate:",
            flags["low_confidence"],
        )

        print(
            "Final no_trade:",
            getattr(
                signal,
                "no_trade",
                True,
            )
        )

        print(
            "Reasons:"
        )

        if reasons:

            for reason in reasons:

                print(
                    "  -",
                    reason,
                )

        else:

            print(
                "  none"
            )

    print()
    print("=" * 90)
    print("KEY CANDIDATES")
    print("=" * 90)

    candidates = []

    for pair in pairs:

        pair_data = data.get(pair)

        if not pair_data:
            continue

        try:
            signal = await analyze_pair(
                pair,
                pair_data,
                BALANCE,
            )
        except Exception:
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

        mtf = bool(
            getattr(
                signal,
                "mtf_aligned",
                False,
            )
        )

        if (
            confidence >= 55
            and confluence >= 4
            and mtf
        ):

            candidates.append(
                (
                    pair,
                    confidence,
                    confluence,
                    mtf,
                    getattr(
                        signal,
                        "no_trade_reasons",
                        [],
                    ),
                )
            )

    for (
        pair,
        confidence,
        confluence,
        mtf,
        reasons,
    ) in sorted(
        candidates,
        key=lambda x: x[1],
        reverse=True,
    ):

        print(
            f"{pair:10s} "
            f"{confidence:5.1f}% "
            f"{confluence}/8 "
            f"MTF={mtf}"
        )

        for reason in reasons:

            print(
                "   -",
                reason,
            )


if __name__ == "__main__":
    asyncio.run(
        main()
    )