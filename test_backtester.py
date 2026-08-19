import pandas as pd

from analytics.backtester import Backtester


# ======================================
# LOAD REAL MT5 DATA
# ======================================

FILE = "EURUSD_H1.csv"


df = pd.read_csv(
    FILE,
    encoding="utf-16"
)


# ======================================
# CLEAN MT5 DATA
# ======================================

df.columns = [
    c.strip()
    for c in df.columns
]


df["datetime"] = pd.to_datetime(
    df["datetime"],
    format="%Y.%m.%d %H:%M"
)


df = df.sort_values(
    "datetime"
).reset_index(
    drop=True
)


print("==============================")
print("REAL MT5 DATA")
print("==============================")

print(df.head())

print()

print(
    "Candles:",
    len(df)
)


# ======================================
# RUN BACKTEST
# ======================================

tester = Backtester(
    initial_balance=10000,
    lot_size=1
)


trades = tester.run(
    symbol="EUR/USD",
    df=df
)


# ======================================
# RESULTS
# ======================================

print()
print("==============================")
print("BACKTEST COMPLETE")
print("==============================")


print(
    tester.summary()
)


print()

print(
    "Trades:",
    len(trades)
)


for trade in trades:

    print()

    print(trade)