"""
TrendGuard AI — Signal Diagnostic Scanner

Purpose:
    Diagnose why signal_engine.scan_pairs() returns zero signals.

This does NOT:
    - place trades
    - call order_send()
    - send Telegram messages
    - modify database state

It only fetches current market data and prints the
full analysis/rejection reason for every active pair.
"""

from __future__ import annotations

import asyncio
import logging

from broker_adapter import create_mt5_adapter
from config import ALL_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import force_scan_pairs


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger("diagnose_scan")


async def main():
    print()
    print("=" * 80)
    print("TRENDGUARD AI — SIGNAL DIAGNOSTIC SCAN")
    print("=" * 80)
    print()

    # --------------------------------------------------------
    # PAIRS
    # --------------------------------------------------------

    pairs = list(ALL_PAIRS)

    print(f"Pairs configured: {len(pairs)}")
    print("Pairs:", ", ".join(pairs))
    print()

    # --------------------------------------------------------
    # MARKET DATA
    # --------------------------------------------------------

    print("-" * 80)
    print("1. FETCHING MARKET DATA")
    print("-" * 80)

    try:
        data_map = await fetch_multiple_pairs(pairs)
    except Exception as exc:
        print()
        print("❌ MARKET DATA FETCH FAILED")
        print(exc)
        return

    if not data_map:
        print()
        print("❌ NO MARKET DATA RETURNED")
        return

    print()
    print(
        f"Market data returned for "
        f"{len(data_map)}/{len(pairs)} pair(s)."
    )

    for pair, timeframe_data in data_map.items():
        print(
            f"  {pair}: "
            f"{', '.join(timeframe_data.keys())}"
        )

    print()

    # --------------------------------------------------------
    # MT5 ACCOUNT
    # --------------------------------------------------------

    print("-" * 80)
    print("2. READING MT5 ACCOUNT")
    print("-" * 80)

    adapter = None
    balance = None

    try:
        adapter = create_mt5_adapter()

        if not adapter.connect():
            print("❌ Could not connect to MT5.")
            return

        account = adapter.get_account()

        balance = float(account.balance)

        print(
            f"✅ MT5 account connected"
        )

        print(
            f"   Login:   {getattr(account, 'login', 'UNKNOWN')}"
        )

        print(
            f"   Balance: ${balance:.2f}"
        )

        print(
            f"   Server:  {getattr(account, 'server', 'UNKNOWN')}"
        )

    except Exception as exc:
        print()
        print("❌ MT5 ACCOUNT READ FAILED")
        print(exc)
        return

    finally:
        if adapter is not None:
            try:
                adapter.disconnect()
            except Exception:
                pass

    if balance is None:
        print("❌ Could not determine account balance.")
        return

    print()

    # --------------------------------------------------------
    # FORCE SCAN
    # --------------------------------------------------------

    print("-" * 80)
    print("3. RUNNING FORCE SCAN")
    print("-" * 80)

    print()
    print(
        "force_scan_pairs() returns signals even when "
        "no_trade=True."
    )
    print(
        "This allows us to see exactly why normal "
        "scan_pairs() rejects them."
    )
    print()

    try:
        signals = await force_scan_pairs(
            data_map,
            balance,
        )
    except Exception as exc:
        print()
        print("❌ FORCE SCAN FAILED")
        print(exc)
        return

    # --------------------------------------------------------
    # RESULTS
    # --------------------------------------------------------

    print()
    print("=" * 80)
    print("DIAGNOSTIC RESULTS")
    print("=" * 80)

    if not signals:
        print()
        print("❌ analyze_pair() produced NO Signal objects.")
        print()
        print(
            "That means we have an analysis-level problem, "
            "rather than simply a qualification gate."
        )
        print()
        return

    print()
    print(f"Signal objects returned: {len(signals)}")
    print()

    for index, signal in enumerate(signals, start=1):

        print("=" * 80)
        print(
            f"{index}. {signal.pair} — "
            f"{signal.direction}"
        )
        print("=" * 80)

        print()
        print("CORE")
        print(
            f"  Confidence:       {signal.confidence}%"
        )
        print(
            f"  Confluence:       {signal.confluence}/8"
        )
        print(
            f"  MTF aligned:      {signal.mtf_aligned}"
        )
        print(
            f"  Trend:             {signal.trend}"
        )
        print(
            f"  Volatility:        {signal.volatility}"
        )

        print()
        print("PRICE")
        print(
            f"  Entry:             {signal.entry}"
        )
        print(
            f"  SL:                {signal.sl}"
        )
        print(
            f"  TP1:               {signal.tp1}"
        )
        print(
            f"  TP2:               {signal.tp2}"
        )
        print(
            f"  TP3:               {signal.tp3}"
        )

        print()
        print("RISK")
        print(
            f"  SL pips:           {signal.sl_pips}"
        )
        print(
            f"  TP1 pips:          {signal.tp1_pips}"
        )
        print(
            f"  TP2 pips:          {signal.tp2_pips}"
        )
        print(
            f"  TP3 pips:          {signal.tp3_pips}"
        )
        print(
            f"  R:R:               {signal.rr_ratio}"
        )
        print(
            f"  Lot size:          {signal.lot_size}"
        )
        print(
            f"  Risk USD:          ${signal.risk_usd:.2f}"
        )

        print()
        print("NEWS")
        print(
            f"  News blocked:      {signal.news_blocked}"
        )
        print(
            f"  News reason:       {signal.news_reason or 'None'}"
        )
        print(
            f"  Bullish events:    {signal.news_bullish}"
        )
        print(
            f"  Bearish events:    {signal.news_bearish}"
        )
        print(
            f"  Sentiment:         {signal.news_sentiment}"
        )

        print()
        print("MTF BREAKDOWN")

        if signal.tf_breakdown:
            for tf, details in signal.tf_breakdown.items():
                print(
                    f"  {tf}: "
                    f"{details.get('direction')} "
                    f""
                    f"{details.get('votes')} "
                    f""
                    f"RSI={details.get('rsi')} "
                    f""
                    f"ADX={details.get('adx')} "
                    f""
                    f"agree={details.get('agree')}"
                )
        else:
            print("  None")

        print()
        print("STATUS")
        print(
            f"  no_trade:         {signal.no_trade}"
        )
        print(
            f"  TP reachable:     {signal.tp_reachable}"
        )
        print(
            f"  TP reason:        "
            f"{signal.tp_reach_reason or 'None'}"
        )

        print()
        print("REJECTION REASONS")

        if signal.no_trade_reasons:

            for reason in signal.no_trade_reasons:
                print(
                    f"  ❌ {reason}"
                )

        else:
            print(
                "  ✅ No rejection reasons"
            )

        print()
        print("WARNINGS")

        if signal.warnings:

            for warning in signal.warnings:
                print(
                    f"  ⚠️ {warning}"
                )

        else:
            print(
                "  None"
            )

        print()

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    rejected = [
        signal
        for signal in signals
        if signal.no_trade
    ]

    clean = [
        signal
        for signal in signals
        if not signal.no_trade
    ]

    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print()

    print(
        f"Total Signal objects: {len(signals)}"
    )

    print(
        f"Rejected by gates:    {len(rejected)}"
    )

    print(
        f"Passed all gates:     {len(clean)}"
    )

    print()

    if rejected:

        print("Most important rejection reasons:")

        counts = {}

        for signal in rejected:
            for reason in signal.no_trade_reasons:

                # Keep the full reason because it contains
                # useful values such as confidence/R:R.
                counts[reason] = (
                    counts.get(reason, 0) + 1
                )

        for reason, count in sorted(
            counts.items(),
            key=lambda item: item[1],
            reverse=True,
        ):

            print(
                f"  {count}x — {reason}"
            )

    print()
    print("=" * 80)
    print("DIAGNOSTIC SCAN COMPLETE")
    print("=" * 80)
    print()


if __name__ == "__main__":
    asyncio.run(main())