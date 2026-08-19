import pandas as pd
from src.loader import load_data

df = load_data("data/EURUSD_H1.csv")
df["datetime"] = pd.to_datetime(df["datetime"])

times = [
    "2026-07-06 10:00:00",
    "2026-07-16 18:00:00",
    "2026-07-30 14:00:00",
]

for t in times:
    print("\n" + "=" * 70)
    print("TRADE:", t)
    print("=" * 70)

    start = pd.Timestamp(t)
    end = start + pd.Timedelta(hours=4)

    x = df[
        (df["datetime"] >= start)
        & (df["datetime"] <= end)
    ]

    print(
        x[
            [
                "datetime",
                "open",
                "high",
                "low",
                "close",
            ]
        ].to_string(index=False)
    )