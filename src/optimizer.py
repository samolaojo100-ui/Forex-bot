# src/optimizer.py

import os
import sys
import itertools

import pandas as pd


# ============================================================
# PROJECT ROOT
# ============================================================

ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if ROOT not in sys.path:
    sys.path.insert(
        0,
        ROOT
    )


# ============================================================
# PROJECT IMPORTS
# ============================================================

from src.loader import load_data
from src.indicators import add_indicators
from src.strategy import (
    generate_signals,
    STRATEGY_PARAMS,
)
from src.backtest import run_backtest
from src.validator import calculate_performance


# ============================================================
# FILES
# ============================================================

DATA_FILE = os.path.join(
    ROOT,
    "data",
    "EURUSD_H1.csv"
)

REPORT_FILE = os.path.join(
    ROOT,
    "reports",
    "optimizer_results.csv"
)


# ============================================================
# OPTIMIZATION GRID
# ============================================================

PARAM_GRID = {

    "rsi_low": [
        30,
        35,
        40,
    ],

    "rsi_high": [
        60,
        65,
        70,
    ],

    "pullback_low": [
        0.15,
        0.20,
        0.25,
    ],

    "pullback_high": [
        0.60,
        0.65,
        0.70,
    ],

    "candle_strength": [
        0.20,
        0.25,
        0.30,
    ],

    "confidence_min": [
        55,
        60,
        65,
    ],
}


# ============================================================
# HELPERS
# ============================================================

def validate_dataframe(df):
    """
    Validate the dataset before running 729 combinations.
    """

    required = [
        "open",
        "high",
        "low",
        "close",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Dataset missing required columns: {missing}"
        )

    if len(df) < 250:
        raise ValueError(
            f"Not enough candles for optimization: {len(df)}"
        )


def clean_metrics(metrics):
    """
    Convert metric values into CSV-safe scalar values.
    """

    if metrics is None:
        return {}

    cleaned = {}

    for key, value in metrics.items():

        if isinstance(
            value,
            (
                list,
                tuple,
                dict,
                set,
            )
        ):
            cleaned[key] = str(value)

        else:
            cleaned[key] = value

    return cleaned


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 60)
    print("FOREX BOT PARAMETER OPTIMIZER")
    print("=" * 60)
    print()

    # --------------------------------------------------------
    # Reports directory
    # --------------------------------------------------------

    os.makedirs(
        os.path.dirname(
            REPORT_FILE
        ),
        exist_ok=True
    )

    # --------------------------------------------------------
    # Load data
    # --------------------------------------------------------

    print(
        "Loading data..."
    )

    if not os.path.exists(
        DATA_FILE
    ):
        raise FileNotFoundError(
            f"Data file not found:\n{DATA_FILE}"
        )

    df = load_data(
        DATA_FILE
    )

    if df is None:
        raise ValueError(
            "load_data() returned None."
        )

    if df.empty:
        raise ValueError(
            "load_data() returned an empty DataFrame."
        )

    print(
        "Raw candles:",
        len(df)
    )

    # --------------------------------------------------------
    # Indicators
    # --------------------------------------------------------

    print(
        "Computing indicators..."
    )

    df = add_indicators(
        df
    )

    validate_dataframe(
        df
    )

    print(
        "Indicator candles:",
        len(df)
    )

    # --------------------------------------------------------
    # Confirm strategy columns
    # --------------------------------------------------------

    strategy_columns = [
        "EMA20",
        "EMA50",
        "EMA200",
        "RSI",
        "ATR",
    ]

    missing_strategy_columns = [
        column
        for column in strategy_columns
        if column not in df.columns
    ]

    if missing_strategy_columns:

        raise ValueError(
            "Indicator compatibility failure. "
            "Missing strategy columns: "
            f"{missing_strategy_columns}"
        )

    print(
        "Strategy indicator columns: OK"
    )

    # --------------------------------------------------------
    # Parameter combinations
    # --------------------------------------------------------

    keys = list(
        PARAM_GRID.keys()
    )

    combinations = list(
        itertools.product(
            *PARAM_GRID.values()
        )
    )

    print(
        "Total combinations:",
        len(combinations)
    )

    print()

    # --------------------------------------------------------
    # Preserve original strategy parameters
    # --------------------------------------------------------

    original_params = dict(
        STRATEGY_PARAMS
    )

    results = []

    # --------------------------------------------------------
    # Optimization loop
    # --------------------------------------------------------

    for number, values in enumerate(
        combinations,
        start=1
    ):

        params = dict(
            zip(
                keys,
                values
            )
        )

        # Start each combination from the original
        # strategy configuration, not from the previous
        # combination.
        STRATEGY_PARAMS.clear()

        STRATEGY_PARAMS.update(
            original_params
        )

        STRATEGY_PARAMS.update(
            params
        )

        try:

            signals, context = generate_signals(
                df
            )

            trades, balance = run_backtest(
                df=df,
                signals=signals,
                ai_context=context,
            )

            metrics = calculate_performance(
                trades
            )

            metrics = clean_metrics(
                metrics
            )

            metrics.update(
                params
            )

            metrics["ending_balance"] = (
                balance
            )

            results.append(
                metrics
            )

            print(
                f"{number}/{len(combinations)} "
                f"Trades: {metrics.get('trades', 0)} "
                f"PNL: {metrics.get('total_pnl', 0)}"
            )

        except KeyboardInterrupt:
            print()
            print(
                "Optimization interrupted by user."
            )
            break

        except Exception as exc:

            print(
                f"{number}/{len(combinations)} "
                f"FAILED: {type(exc).__name__}: {exc}"
            )

            # Keep the failed combination in the report
            # instead of terminating a potentially long
            # optimization run.
            results.append(
                {
                    **params,
                    "trades": 0,
                    "total_pnl": 0.0,
                    "expectancy": -999999.0,
                    "ending_balance": None,
                    "error": (
                        f"{type(exc).__name__}: {exc}"
                    ),
                }
            )

    # --------------------------------------------------------
    # Restore original parameters
    # --------------------------------------------------------

    STRATEGY_PARAMS.clear()

    STRATEGY_PARAMS.update(
        original_params
    )

    # --------------------------------------------------------
    # No results
    # --------------------------------------------------------

    if not results:

        print()
        print(
            "No optimization results were produced."
        )

        return

    # --------------------------------------------------------
    # Build report
    # --------------------------------------------------------

    report = pd.DataFrame(
        results
    )

    # Ensure sorting columns exist.
    for column, default in [
        ("expectancy", -999999.0),
        ("total_pnl", 0.0),
        ("trades", 0),
    ]:

        if column not in report.columns:

            report[column] = default

    report["expectancy"] = pd.to_numeric(
        report["expectancy"],
        errors="coerce"
    ).fillna(
        -999999.0
    )

    report["total_pnl"] = pd.to_numeric(
        report["total_pnl"],
        errors="coerce"
    ).fillna(
        0.0
    )

    report["trades"] = pd.to_numeric(
        report["trades"],
        errors="coerce"
    ).fillna(
        0
    )

    # --------------------------------------------------------
    # Sort
    # --------------------------------------------------------

    report = report.sort_values(
        [
            "expectancy",
            "total_pnl",
            "trades",
        ],
        ascending=False
    ).reset_index(
        drop=True
    )

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    report.to_csv(
        REPORT_FILE,
        index=False
    )

    # --------------------------------------------------------
    # Display
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("BEST SETTINGS")
    print("=" * 60)
    print()

    print(
        report.head(10).to_string(
            index=False
        )
    )

    print()
    print(
        "Saved:",
        REPORT_FILE
    )
    print()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()