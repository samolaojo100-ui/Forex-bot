import asyncio

from config import ALL_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair


async def main():

    pair = ALL_PAIRS[0]

    print("=" * 60)
    print("TRENDGUARD AI SIGNAL ENGINE TEST")
    print("=" * 60)

    print()
    print("Testing pair:")
    print(pair)

    print()
    print("Fetching market data...")

    data_map = await fetch_multiple_pairs(
        [pair]
    )

    if pair not in data_map:

        print()
        print("ERROR:")
        print(
            f"No complete market data returned for {pair}."
        )

        return

    timeframe_data = data_map[
        pair
    ]

    print()
    print("Market data received:")

    for timeframe, dataframe in timeframe_data.items():

        print(
            f"  {timeframe}: "
            f"{len(dataframe)} candles"
        )

    print()
    print("Running signal analysis...")

    balance = 100.0

    signal = await analyze_pair(
        pair,
        timeframe_data,
        balance,
    )

    print()
    print("=" * 60)

    if signal is None:

        print(
            "RESULT: analyze_pair() returned None"
        )

        print("=" * 60)

        return

    print("SIGNAL ANALYSIS COMPLETE")

    print("=" * 60)

    print()

    print(
        f"Pair: {signal.pair}"
    )

    print(
        f"Direction: {signal.direction}"
    )

    print(
        f"Confidence: "
        f"{signal.confidence}%"
    )

    print(
        f"Confluence: "
        f"{signal.confluence}"
    )

    print(
        f"MTF Aligned: "
        f"{signal.mtf_aligned}"
    )

    print()

    print(
        f"Entry: {signal.entry}"
    )

    print(
        f"Stop Loss: {signal.sl}"
    )

    print(
        f"TP1: {signal.tp1}"
    )

    print(
        f"TP2: {signal.tp2}"
    )

    print(
        f"TP3: {signal.tp3}"
    )

    print()

    print(
        f"Risk/Reward: "
        f"1:{signal.rr_ratio}"
    )

    print(
        f"Suggested Lot: "
        f"{signal.lot_size}"
    )

    print(
        f"Risk USD: "
        f"${signal.risk_usd}"
    )

    print()

    print(
        f"Trend: "
        f"{signal.trend}"
    )

    print(
        f"Volatility: "
        f"{signal.volatility}"
    )

    print(
        f"Session: "
        f"{signal.session}"
    )

    print()

    print(
        f"RSI: {signal.rsi}"
    )

    print(
        f"ADX: {signal.adx}"
    )

    print()

    print(
        f"News Sentiment: "
        f"{signal.news_sentiment}"
    )

    print(
        f"News Blocked: "
        f"{signal.news_blocked}"
    )

    print()

    print(
        f"TP Reachable: "
        f"{signal.tp_reachable}"
    )

    print()

    print(
        f"NO TRADE: "
        f"{signal.no_trade}"
    )

    print()

    if signal.no_trade_reasons:

        print(
            "NO TRADE REASONS:"
        )

        for reason in signal.no_trade_reasons:

            print(
                f"  - {reason}"
            )

    print()

    if signal.warnings:

        print(
            "WARNINGS:"
        )

        for warning in signal.warnings:

            print(
                f"  - {warning}"
            )

    print()

    print(
        "TIMEFRAME BREAKDOWN:"
    )

    for timeframe, details in (
        signal.tf_breakdown.items()
    ):

        print(
            f"  {timeframe}: "
            f"{details}"
        )

    print()
    print("=" * 60)


if __name__ == "__main__":

    asyncio.run(
        main()
    )