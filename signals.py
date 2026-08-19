import asyncio
from typing import Optional

import pandas as pd

from signal_engine import analyze_pair


def generate_signal(
    symbol: str,
    df: pd.DataFrame,
):
    """
    Compatibility wrapper for the legacy SMC/backtester/test API.

    Expected by:
        - test_bos.py
        - test_signal.py
        - analytics.backtester

    Returns:
        Signal object or None
    """

    if df is None or df.empty:
        return None

    tf_data = {
        "1h": df.copy()
    }

    try:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            # This function is intentionally synchronous.
            # Do not attempt to nest asyncio.run() inside an
            # already-running event loop.
            return None

        signal = asyncio.run(
            analyze_pair(
                pair=symbol,
                tf_data=tf_data,
                balance=10000.0,
            )
        )

        return signal

    except Exception as exc:
        print(
            f"Signal generation error for {symbol}: {exc}"
        )
        return None


def generate_signals(
    df: pd.DataFrame,
    symbol: str = "EUR/USD",
):
    """
    Legacy dataframe-based signal generator.

    Returns:
        list[int]

    Each element is:

        0 = no valid signal
        1 = valid trade signal

    The optional symbol argument allows the legacy API to work
    with currencies other than EUR/USD without breaking existing
    callers.
    """

    if df is None or df.empty:
        return []

    result = [0] * len(df)

    for i in range(len(df)):
        history = df.iloc[: i + 1]

        # The signal engine needs sufficient history for indicators.
        if len(history) < 200:
            continue

        signal = generate_signal(
            symbol=symbol,
            df=history,
        )

        if signal is not None and not signal.no_trade:
            result[i] = 1

    return result