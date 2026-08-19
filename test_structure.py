import sys
from pathlib import Path

import pandas as pd

# Add project root
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analytics.market_structure import analyze_structure


def main():
    df = pd.read_csv("sample.csv")

    structure = analyze_structure(df)

    print("=" * 60)
    print("TREND:", structure.trend)
    print("=" * 60)

    print(f"Total Swings: {len(structure.swings)}")

    print("\nLast 10 swings:\n")

    for swing in structure.swings[-10:]:
        print(
            f"{swing.kind:<5} | "
            f"Index: {swing.index:<5} | "
            f"Price: {swing.price:.5f}"
        )


if __name__ == "__main__":
    main()