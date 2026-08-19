import pandas as pd

from src.loader import load_data
from src.indicators import add_indicators
from src.strategy import generate_signals


df = load_data("data/EURUSD_H1.csv")
df = add_indicators(df)

signals, context = generate_signals(
    df,
    start_index=200,
    end_index=len(df) - 1,
)

print("\n" + "=" * 80)
print("ENTRY DIAGNOSTICS")
print("=" * 80)

for i, signal in enumerate(signals):

    if signal != 1:
        continue

    row = df.iloc[i]

    print("\n" + "-" * 80)
    print("INDEX:", i)
    print("TIME:", row["datetime"])
    print("-" * 80)

    columns = [
        "open",
        "high",
        "low",
        "close",
        "EMA20",
        "EMA50",
        "EMA200",
        "RSI",
        "ATR",
    ]

    for column in columns:

        if column in df.columns:
            print(
                f"{column:10s}: {row[column]}"
            )

    price = float(row["close"])
    ema50 = float(row["EMA50"])

    pullback_distance = (
        abs(price - ema50)
        / price
        * 100
    )

    print(
        f"{'pullback_%':10s}: "
        f"{pullback_distance:.4f}"
    )

    if i > 0:

        previous_close = float(
            df["close"].iloc[i - 1]
        )

        print(
            f"{'prev_close':10s}: "
            f"{previous_close}"
        )

        print(
            f"{'close_change':10s}: "
            f"{price - previous_close:.5f}"
        )

    candle_range = (
        float(row["high"])
        - float(row["low"])
    )

    body = abs(
        float(row["close"])
        - float(row["open"])
    )

    lower_wick = (
        min(
            float(row["open"]),
            float(row["close"]),
        )
        - float(row["low"])
    )

    print(
        f"{'range':10s}: "
        f"{candle_range:.5f}"
    )

    print(
        f"{'body':10s}: "
        f"{body:.5f}"
    )

    print(
        f"{'body_ratio':10s}: "
        f"{body / candle_range:.3f}"
    )

    print(
        f"{'lower_wick':10s}: "
        f"{lower_wick:.5f}"
    )

    print(
        f"{'wick/body':10s}: "
        f"{lower_wick / body:.3f}"
        if body > 0
        else "wick/body : undefined"
    )

    print(
        f"{'confidence':10s}: "
        f"{context.get(i)}"
    )

print("\n" + "=" * 80)
print("END")
print("=" * 80)