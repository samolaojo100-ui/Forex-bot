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

    data = await fetch_multiple_pairs(
        pairs
    )

    print("=" * 80)
    print("CONFIDENCE / STRUCTURE CALIBRATION AUDIT")
    print("=" * 80)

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
            print(pair, "ERROR:", exc)
            continue

        confidence = float(
            getattr(signal, "confidence", 0)
        )

        confluence = int(
            getattr(signal, "confluence", 0)
        )

        mtf = bool(
            getattr(signal, "mtf_aligned", False)
        )

        reasons = list(
            getattr(
                signal,
                "no_trade_reasons",
                [],
            )
        )

        support_block = any(
            "support" in str(r).lower()
            for r in reasons
        )

        resistance_block = any(
            "resistance" in str(r).lower()
            for r in reasons
        )

        tp_block = any(
            "tp1" in str(r).lower()
            for r in reasons
        )

        confidence_block = any(
            "confidence" in str(r).lower()
            for r in reasons
        )

        print()
        print("-" * 80)
        print(
            f"{pair:10s} "
            f"{signal.direction:5s} "
            f"confidence={confidence:5.1f}% "
            f"confluence={confluence}/8 "
            f"MTF={mtf}"
        )

        print(
            "Support block:",
            support_block,
        )

        print(
            "Resistance block:",
            resistance_block,
        )

        print(
            "TP1 block:",
            tp_block,
        )

        print(
            "Confidence block:",
            confidence_block,
        )

        print(
            "Tradeable:",
            not bool(
                getattr(
                    signal,
                    "no_trade",
                    True,
                )
            ),
        )

        if reasons:

            print("Reasons:")

            for reason in reasons:
                print(
                    "  -",
                    reason,
                )


if __name__ == "__main__":
    asyncio.run(main())