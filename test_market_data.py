"""
Test Market Data Manager for TrendGuard AI.
"""

from market.market_data import MarketData


def main():

    print("\n=== MARKET DATA TEST ===\n")

    market = MarketData()

    print("Symbol:")
    print(market.get_symbol())

    print("\nBid:")
    print(market.get_bid())

    print("\nAsk:")
    print(market.get_ask())

    print("\nSpread:")
    print(market.get_spread())

    print("\nLast Price:")
    print(market.get_last_price())

    print("\nLast Update:")
    print(market.get_last_update())

    print("\nLatest Candle:")
    print(market.get_latest_candle())

    print("\nAll Candles:")

    for candle in market.get_candles():
        print(candle)

    market.refresh()

    print("\nAfter Refresh:")
    print(market.get_last_update())

    print("\n=== MARKET DATA TEST COMPLETE ===")


if __name__ == "__main__":
    main()