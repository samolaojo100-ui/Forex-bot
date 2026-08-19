import pandas as pd

from market_structure import analyze_market_structure

try:
    from orderblocks import detect_order_blocks
except:
    detect_order_blocks = None

try:
    from fvg import detect_fvg
except:
    detect_fvg = None

try:
    from liquidity import detect_liquidity_sweeps
except:
    detect_liquidity_sweeps = None


data = []

price = 1.1000


for i in range(120):

    price += 0.001


    data.append({

        "datetime":
        f"2026-01-01 {i}:00:00",

        "open":
        price - 0.001,

        "high":
        price + 0.003,

        "low":
        price - 0.002,

        "close":
        price,

        "volume":
        2000

    })


df = pd.DataFrame(data)



print("==============================")
print("MARKET STRUCTURE")
print("==============================")


structure = analyze_market_structure(df)

print(structure)



print("==============================")
print("ORDER BLOCKS")
print("==============================")


if detect_order_blocks:

    print(
        detect_order_blocks(df)
    )

else:

    print("NOT FOUND")



print("==============================")
print("FVG")
print("==============================")


if detect_fvg:

    print(
        detect_fvg(df)
    )

else:

    print("NOT FOUND")



print("==============================")
print("LIQUIDITY")
print("==============================")


if detect_liquidity_sweeps:

    print(
        detect_liquidity_sweeps(df)
    )

else:

    print("NOT FOUND")