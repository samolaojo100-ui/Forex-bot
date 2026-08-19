"""
Test the complete Smart Money Concepts pipeline.

Requirements:
pip install pandas

Files required:
- twelvedata_client.py
- market_structure.py
- orderblocks.py
- fvg.py
- liquidity.py
- signals.py
"""

from twelvedata_client import get_market_data
from market_structure import analyze_market_structure
from orderblocks import detect_order_blocks
from fvg import detect_fvg
from liquidity import detect_liquidity_sweeps
from signals import generate_signal


SYMBOL = "EUR/USD"
INTERVAL = "1h"
BARS = 200


def main():

    print("=" * 60)
    print("Downloading market data...")
    print("=" * 60)

    df = get_market_data(
        symbol=SYMBOL,
        interval=INTERVAL,
        outputsize=BARS,
    )

    if df is None or df.empty:
        print("No market data received.")
        return

    print(f"\nDownloaded {len(df)} candles.\n")

    # -------------------------------------------------------
    # Market Structure
    # -------------------------------------------------------

    structure = analyze_market_structure(df)

    print("=" * 60)
    print("MARKET STRUCTURE")
    print("=" * 60)

    if structure:

        for event in structure[-10:]:

            print(
                f"{event.index:>5} | "
                f"{event.event:<6} | "
                f"{event.direction:<8} | "
                f"{event.price}"
            )

    else:

        print("No structure events found.")

    # -------------------------------------------------------
    # Order Blocks
    # -------------------------------------------------------

    obs = detect_order_blocks(df)

    print("\n")
    print("=" * 60)
    print("ORDER BLOCKS")
    print("=" * 60)

    if obs:

        for ob in obs[-5:]:

            print(ob)

    else:

        print("No Order Blocks")

    # -------------------------------------------------------
    # Fair Value Gaps
    # -------------------------------------------------------

    fvgs = detect_fvg(df)

    print("\n")
    print("=" * 60)
    print("FAIR VALUE GAPS")
    print("=" * 60)

    if fvgs:

        for gap in fvgs[-5:]:

            print(gap)

    else:

        print("No FVGs")

    # -------------------------------------------------------
    # Liquidity
    # -------------------------------------------------------

    sweeps = detect_liquidity_sweeps(df)

    print("\n")
    print("=" * 60)
    print("LIQUIDITY SWEEPS")
    print("=" * 60)

    if sweeps:

        for sweep in sweeps[-5:]:

            print(sweep)

    else:

        print("No Liquidity Sweeps")

    # -------------------------------------------------------
    # Signal
    # -------------------------------------------------------

    signal = generate_signal(
        SYMBOL,
        df,
    )

    print("\n")
    print("=" * 60)
    print("TRADING SIGNAL")
    print("=" * 60)

    if signal is None:

        print("No signal generated.")

    else:

        print(signal)


if __name__ == "__main__":
    main()