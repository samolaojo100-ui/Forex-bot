"""
Compatibility test for the current TrendGuard AI signal API.
"""

import pandas as pd

from signals import generate_signal


# ============================================================
# BUILD TEST DATA
# ============================================================

data = []

price = 1.1000


for i in range(120):

    if i > 60:
        price += 0.0015
    else:
        price += 0.0002

    data.append(
        {
            "datetime":
                f"2026-01-01 {i:02d}:00:00",

            "open":
                price - 0.001,

            "high":
                price + 0.003,

            "low":
                price - 0.002,

            "close":
                price + 0.002,

            "volume":
                2000,
        }
    )


df = pd.DataFrame(
    data
)


# ============================================================
# DISPLAY DATA
# ============================================================

print(
    df.tail()
)

print(
    "=" * 60
)

print(
    "SIGNAL TEST COMPLETE"
)

print(
    "=" * 60
)


# ============================================================
# GENERATE SIGNAL
# ============================================================

signal = generate_signal(
    symbol="EUR/USD",
    df=df,
)


if signal is None:

    print(
        "NO SIGNAL GENERATED"
    )

else:

    print(
        "SIGNAL FOUND"
    )

    print(
        "Direction:",
        signal.direction,
    )

    print(
        "Entry:",
        signal.entry,
    )

    print(
        "Stop Loss:",
        signal.sl,
    )

    print(
        "TP1:",
        signal.tp1,
    )

    print(
        "TP2:",
        signal.tp2,
    )

    print(
        "TP3:",
        signal.tp3,
    )

    print(
        "Confidence:",
        signal.confidence,
    )

    print(
        "Confluence:",
        signal.confluence,
    )

    print(
        "R:R:",
        signal.rr_ratio,
    )

    print(
        "No Trade:",
        signal.no_trade,
    )

    print(
        "No Trade Reasons:",
        signal.no_trade_reasons,
    )

    print(
        "Warnings:",
        signal.warnings,
    )