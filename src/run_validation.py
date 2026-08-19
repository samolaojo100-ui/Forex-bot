# src/run_validation.py

import os
import sys

import pandas as pd


# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ============================================================
# PROJECT IMPORTS
# ============================================================

from src.loader import load_data
from src.indicators import add_indicators
from src.strategy import generate_signals
from src.backtest import run_backtest
from src.validator import strategy_stability_score


# ============================================================
# SETTINGS
# ============================================================

DATA_FILE = os.path.join(
    PROJECT_ROOT,
    "data",
    "EURUSD_H1.csv"
)

REPORT_DIR = os.path.join(
    PROJECT_ROOT,
    "reports"
)

VALIDATION_DIR = os.path.join(
    REPORT_DIR,
    "validation"
)

WARMUP_CANDLES = 250

WINDOWS = 4


# ============================================================
# PERFORMANCE
# ============================================================

def calculate_performance(trades):

    if trades is None or trades.empty:

        return {
            "trades": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "total_pnl": 0.0,
            "average_win": 0.0,
            "average_loss": 0.0,
            "expectancy": 0.0,
            "max_drawdown": 0.0
        }


    total_trades = len(trades)


    wins = trades[
        trades["pnl"] > 0
    ]


    losses = trades[
        trades["pnl"] < 0
    ]


    win_rate = (
        len(wins)
        /
        total_trades
        *
        100
    )


    gross_profit = (
        wins["pnl"].sum()
        if not wins.empty
        else 0.0
    )


    gross_loss = (
        abs(losses["pnl"].sum())
        if not losses.empty
        else 0.0
    )


    if gross_loss > 0:

        profit_factor = (
            gross_profit
            /
            gross_loss
        )

    else:

        profit_factor = 0.0


    average_win = (
        wins["pnl"].mean()
        if not wins.empty
        else 0.0
    )


    average_loss = (
        losses["pnl"].mean()
        if not losses.empty
        else 0.0
    )


    expectancy = trades["pnl"].mean()


    if "balance" in trades.columns:

        equity = trades["balance"]

        running_peak = equity.cummax()

        drawdown = (
            equity
            -
            running_peak
        )

        max_drawdown = abs(
            drawdown.min()
        )

    else:

        max_drawdown = 0.0


    return {

        "trades":
            int(total_trades),

        "win_rate":
            round(
                win_rate,
                2
            ),

        "profit_factor":
            round(
                profit_factor,
                2
            ),

        "total_pnl":
            round(
                trades["pnl"].sum(),
                2
            ),

        "average_win":
            round(
                average_win,
                2
            ),

        "average_loss":
            round(
                average_loss,
                2
            ),

        "expectancy":
            round(
                expectancy,
                2
            ),

        "max_drawdown":
            round(
                max_drawdown,
                2
            )
    }


# ============================================================
# RUN ONE VALIDATION WINDOW
# ============================================================

def run_window(
    full_df,
    test_start,
    test_end,
    window_id
):

    print()
    print(
        f"===== WINDOW {window_id} ====="
    )


    # --------------------------------------------------------
    # WINDOW WITH WARMUP
    # --------------------------------------------------------

    window_start = max(
        0,
        test_start - WARMUP_CANDLES
    )


    window_df = full_df.iloc[
        window_start:test_end
    ].copy()


    warmup_count = (
        test_start
        -
        window_start
    )


    test_count = (
        test_end
        -
        test_start
    )


    print(
        "Warmup candles:",
        warmup_count
    )


    print(
        "Test candles:",
        test_count
    )


    print(
        "Total candles:",
        len(window_df)
    )


    # --------------------------------------------------------
    # GENERATE SIGNALS
    # --------------------------------------------------------

    signals, ai_context = generate_signals(
    window_df,
    start_index=warmup_count,
    end_index=len(window_df) - 2
)

    # --------------------------------------------------------
    # IMPORTANT
    #
    # The strategy needs 200+ candles of history.
    #
    # We allow it to analyze the warmup candles, but signals
    # from the warmup section are NOT allowed to become trades.
    # --------------------------------------------------------

    test_start_local = (
        test_start
        -
        window_start
    )


    test_end_local = (
        test_end
        -
        window_start
    )


    test_signals = [
        0
    ] * len(window_df)


    for i in range(
        test_start_local,
        min(
            test_end_local,
            len(signals)
        )
    ):

        try:

            if int(signals[i]) == 1:

                test_signals[i] = 1

        except Exception:

            test_signals[i] = 0


    signal_count = sum(
        test_signals
    )


    print(
        "Test signals:",
        signal_count
    )


    # --------------------------------------------------------
    # BACKTEST
    # --------------------------------------------------------

    trades, balance = run_backtest(

        df=window_df,

        signals=test_signals,

        ai_context=ai_context

    )


    # --------------------------------------------------------
    # SAFETY FILTER
    #
    # A trade must actually belong to the test section.
    # --------------------------------------------------------

    if trades is not None and not trades.empty:

        test_start_time = full_df.datetime.iloc[
            test_start
        ]

        test_end_time = full_df.datetime.iloc[
            test_end - 1
        ]


        trades = trades[
            (
                trades["entry_time"]
                >=
                test_start_time
            )
            &
            (
                trades["entry_time"]
                <=
                test_end_time
            )
        ].copy()


    # --------------------------------------------------------
    # PERFORMANCE
    # --------------------------------------------------------

    performance = calculate_performance(
        trades
    )


    performance["window"] = window_id

    performance["warmup_candles"] = warmup_count

    performance["test_candles"] = test_count

    performance["signals"] = signal_count


    return (
        performance,
        trades
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print(
        "=============================="
    )

    print(
        " AI WALK FORWARD VALIDATION "
    )

    print(
        "=============================="
    )

    print()


    # ========================================================
    # LOAD DATA
    # ========================================================

    print(
        "Loading:",
        DATA_FILE
    )


    df = load_data(
        DATA_FILE
    )


    print(
        "Candles:",
        len(df)
    )


    if len(df) < 500:

        raise ValueError(
            "Not enough candles for walk-forward validation."
        )


    # ========================================================
    # INDICATORS
    # ========================================================

    print(
        "[+] Adding indicators..."
    )


    df = add_indicators(
        df
    )


    # ========================================================
    # VALIDATION SIZE
    # ========================================================

    available_test_candles = (
        len(df)
        -
        WARMUP_CANDLES
    )


    candles_per_window = (
        available_test_candles
        //
        WINDOWS
    )


    print(
        "[+] Warmup candles:",
        WARMUP_CANDLES
    )


    print(
        "[+] Validation windows:",
        WINDOWS
    )


    print(
        "[+] Candles per test window:",
        candles_per_window
    )


    if candles_per_window < 50:

        raise ValueError(
            "Test windows are too small."
        )


    # ========================================================
    # WALK FORWARD
    # ========================================================

    results = []

    all_trades = []


    for window_id in range(
        1,
        WINDOWS + 1
    ):

        test_start = (
            WARMUP_CANDLES
            +
            (
                window_id - 1
            )
            *
            candles_per_window
        )


        if window_id == WINDOWS:

            test_end = len(df)

        else:

            test_end = (
                test_start
                +
                candles_per_window
            )


        performance, trades = run_window(

            full_df=df,

            test_start=test_start,

            test_end=test_end,

            window_id=window_id

        )


        results.append(
            performance
        )


        if trades is not None and not trades.empty:

            all_trades.append(
                trades
            )


    # ========================================================
    # RESULTS
    # ========================================================

    report = pd.DataFrame(
        results
    )


    print()
    print(
        "## WINDOW RESULTS"
    )

    print()


    print(
        report.to_string(
            index=False
        )
    )


    # ========================================================
    # STABILITY
    # ========================================================

    stability_input = report[
        [
            "window",
            "trades",
            "win_rate",
            "profit_factor",
            "total_pnl",
            "average_win",
            "average_loss",
            "expectancy",
            "max_drawdown"
        ]
    ].copy()


    score = strategy_stability_score(
        stability_input
    )


    # ========================================================
    # SAVE REPORT DIRECTORY
    # ========================================================

    os.makedirs(
        VALIDATION_DIR,
        exist_ok=True
    )


    report_file = os.path.join(
        VALIDATION_DIR,
        "validation_report.csv"
    )


    report.to_csv(
        report_file,
        index=False
    )


    # ========================================================
    # SAVE DIAGNOSTICS
    # ========================================================

    diagnostics = report[
        [
            "window",
            "warmup_candles",
            "test_candles",
            "signals",
            "trades"
        ]
    ].copy()


    diagnostics_file = os.path.join(
        VALIDATION_DIR,
        "validation_diagnostics.csv"
    )


    diagnostics.to_csv(
        diagnostics_file,
        index=False
    )


    # ========================================================
    # SAVE ALL VALIDATION TRADES
    # ========================================================

    trades_file = os.path.join(
        VALIDATION_DIR,
        "validation_trades.csv"
    )


    if all_trades:

        combined_trades = pd.concat(
            all_trades,
            ignore_index=True
        )


        combined_trades.to_csv(
            trades_file,
            index=False
        )

    else:

        pd.DataFrame().to_csv(
            trades_file,
            index=False
        )


    # ========================================================
    # SUMMARY
    # ========================================================

    total_trades = int(
        report["trades"].sum()
    )


    profitable_windows = int(
        (
            report["total_pnl"]
            >
            0
        ).sum()
    )


    print()
    print(
        "=============================="
    )

    print(
        "VALIDATION SUMMARY"
    )

    print(
        "=============================="
    )


    print(
        "Total test trades:",
        total_trades
    )


    print(
        "Profitable windows:",
        f"{profitable_windows} / {WINDOWS}"
    )


    print(
        "Stability score:",
        score
    )


    if total_trades < 10:

        print()
        print(
            "WARNING:"
        )

        print(
            "There are too few trades to make"
        )

        print(
            "a reliable statistical judgment."
        )

        print(
            "The strategy may currently be too selective."
        )


    print()
    print(
        "Saved:",
        report_file
    )


    print(
        "Saved:",
        diagnostics_file
    )


    print(
        "Saved:",
        trades_file
    )


    print()
    print(
        "Validation complete."
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()