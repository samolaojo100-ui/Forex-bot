import pandas as pd

from orderblocks import detect_order_blocks
from fvg import detect_fvg
from liquidity import detect_liquidity_sweeps



data = []


# create sweep + displacement pattern

prices = [

    1.1000,
    1.1010,
    1.1020,
    1.1030,
    1.1040,

    # liquidity sweep down
    1.0980,

    # bullish displacement
    1.1060,
    1.1090,
    1.1120,
    1.1150,

]


for i,p in enumerate(prices):

    data.append({

        "datetime":
        f"2026-01-01 {i}:00:00",

        "open":
        p-0.001,

        "high":
        p+0.002,

        "low":
        p-0.002,

        "close":
        p,

        "volume":
        5000
    })


df = pd.DataFrame(data)



print("===================")
print("ORDER BLOCK")
print("===================")

print(
    detect_order_blocks(df)
)



print("===================")
print("FVG")
print("===================")

print(
    detect_fvg(df)
)



print("===================")
print("LIQUIDITY")
print("===================")

print(
    detect_liquidity_sweeps(df)
)