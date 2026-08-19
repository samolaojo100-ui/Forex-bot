"""
Root-level backtester test.

Uses the same MT5 CSV format as analytics/test_backtester.py.
"""

import pandas as pd

from analytics.backtester import Backtester


# ============================================================
# LOAD MT5 DATA
# ============================================================

FILE = "EURUSD_H1.csv"


try:

    df = pd.read_csv(
        FILE,
        encoding="utf-16",
    )

except UnicodeDecodeError:

    df = pd.read_csv(
        FILE,
        encoding="utf-8-sig",
    )


# ============================================================
# CLEAN DATA
# ============================================================

df.columns = [
    str(column).strip()
    for column in df.columns
]


df["datetime"] = pd.to_datetime(
    df["datetime"],
    errors="coerce",
)


for column in (
    "open",
    "high",
    "low",
    "close",
):

    df[column] = pd.to_numeric(
        df[column],
        errors="coerce",
    )


df = df.dropna(
    subset=[
        "datetime",
        "open",
        "high",
        "low",
        "close",
    ]
)


df = (
    df.sort_values(
        "datetime"
    )
    .reset_index(
        drop=True
    )
)


# ============================================================
# DISPLAY
# ============================================================

print(
    "=" * 60
)

print(
    "REAL MT5 DATA"
)

print(
    "=" * 60
)

print(
    df.head()
)

print()

print(
    "Candles:",
    len(df)
)


# ============================================================
# RUN BACKTEST
# ============================================================

tester = Backtester(
    initial_balance=10000.0,
    lot_size=1.0,
)


trades = tester.run(
    symbol="EUR/USD",
    df=df,
)


# ============================================================
# RESULTS
# ============================================================

print()

print(
    "=" * 60
)

print(
    "BACKTEST COMPLETE"
)

print(
    "=" * 60
)

print(
    "Trades:",
    len(trades)
)


print(
    "Summary:",
    tester.summary()
)


# ============================================================
# TRADE DETAILS
# ============================================================

for number, trade in enumerate(
    trades,
    start=1,
):

    print()

    print(
        f"Trade #{number}"
    )

    print(
        trade
    )