"""
Test Strategy Manager for TrendGuard AI.
"""

from strategies.strategy_manager import StrategyManager


def main():

    print("\n=== STRATEGY MANAGER TEST ===\n")

    manager = StrategyManager()

    print("Available Strategies:")
    print(manager.get_available_strategies())

    print("\nDefault Strategy:")
    print(manager.get_current_strategy())

    print("\nManual Strategy Change:")

    manager.set_strategy("SCALPING")

    print(manager.get_current_strategy())

    print("\nAutomatic Strategy Selection")

    print("\nCase 1: Strong Trend")
    strategy = manager.choose_strategy(
        trend_strength=85,
        volatility=30,
        rsi=55
    )
    print(strategy)

    print("\nCase 2: High Volatility")
    strategy = manager.choose_strategy(
        trend_strength=40,
        volatility=90,
        rsi=55
    )
    print(strategy)

    print("\nCase 3: Medium Volatility")
    strategy = manager.choose_strategy(
        trend_strength=40,
        volatility=65,
        rsi=50
    )
    print(strategy)

    print("\nCase 4: Overbought")
    strategy = manager.choose_strategy(
        trend_strength=40,
        volatility=30,
        rsi=82
    )
    print(strategy)

    print("\nCase 5: Sideways Market")
    strategy = manager.choose_strategy(
        trend_strength=35,
        volatility=25,
        rsi=50
    )
    print(strategy)

    print("\nReset Strategy")

    manager.reset()

    print(manager.get_current_strategy())

    print("\n=== STRATEGY MANAGER TEST COMPLETE ===")


if __name__ == "__main__":
    main()