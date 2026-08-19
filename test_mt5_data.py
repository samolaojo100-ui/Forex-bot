import pandas as pd


FILE = "EURUSD_H1.csv"


print("=" * 40)
print("MT5 DATA TEST")
print("=" * 40)



# ======================================
# LOAD MT5 CSV
# ======================================

df = pd.read_csv(
    FILE,
    encoding="utf-16"
)



print()

print("RAW DATA")

print(df.head())

print()

print("COLUMNS")

print(df.columns)



# ======================================
# CLEAN COLUMN NAMES
# ======================================

df.columns = [
    c.strip().lower()
    for c in df.columns
]


print()

print("CLEAN COLUMNS")

print(df.columns)



# ======================================
# CHECK DATA
# ======================================

print()

print(df.tail())

print()

print("ROWS:")
print(len(df))


print()

print("MT5 IMPORT SUCCESS")