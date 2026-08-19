# tests/test_market_brain.py

import sys
from pathlib import Path


# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


from src.ai.market_brain import MarketBrain


def main():

    print("=" * 40)
    print("FOREX BOT AI TEST")
    print("=" * 40)


    # Create AI brain
    brain = MarketBrain()


    print("\nAI NAME:")
    print(brain.name)


    print("\nTEST 1: Bullish Setup")

    result = brain.analyze_market(
        trend="bullish",
        rsi=55,
        volatility=0.0012
    )

    print(result)



    print("\nTEST 2: Bearish Setup")

    result = brain.analyze_market(
        trend="bearish",
        rsi=75,
        volatility=0.004
    )

    print(result)



    print("\nTEST 3: Neutral Setup")

    result = brain.analyze_market(
        trend="neutral",
        rsi=40,
        volatility=0.0001
    )

    print(result)



    print("=" * 40)
    print("AI TEST COMPLETE")
    print("=" * 40)



if __name__ == "__main__":
    main()