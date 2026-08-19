import pandas as pd


def run_backtest(
    df,
    signals,
    ai_context=None,
    starting_balance=10000,
    risk_percent=1,
    atr_sl_multiplier=1.5,
    atr_tp_multiplier=2.5,
    max_bars_hold=80,
    breakeven_trigger=1.5,
    profit_lock_R=0.3,
    trailing_start=2.0,
    trailing_atr_multiplier=1.2,
    failure_exit_bars=2,
    spread=0.00008,
    slippage=0.00002,
):
    """
    Run a long-only backtest.

    Entry:
        close + spread + slippage

    Risk:
        Fixed percentage of current balance.

    Management:
        - ATR-based stop loss
        - ATR-based take profit
        - Breakeven/profit lock
        - ATR trailing stop
        - Failed-entry exit after consecutive losing closes
        - Maximum holding period

    Returns:
        trades DataFrame
        final balance
    """

    trades = []

    balance = float(starting_balance)
    trade_id = 0

    if ai_context is None:
        ai_context = {}

    last_exit = -1

    # ---------------------------------------------------------
    # BASIC DATA CHECKS
    # ---------------------------------------------------------

    required_columns = [
        "datetime",
        "open",
        "high",
        "low",
        "close",
        "ATR",
    ]

    missing = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required backtest columns: {missing}"
        )

    # ---------------------------------------------------------
    # MAIN LOOP
    # ---------------------------------------------------------

    for i, signal in enumerate(signals):

        if signal != 1:
            continue

        # Do not enter while previous trade is still active.
        if i <= last_exit:
            continue

        # Need at least one future candle.
        if i >= len(df) - 1:
            continue

        # -----------------------------------------------------
        # ENTRY
        # -----------------------------------------------------

        entry = (
            float(df["close"].iloc[i])
            + spread
            + slippage
        )

        atr = float(df["ATR"].iloc[i])

        if atr <= 0:
            continue

        # -----------------------------------------------------
        # INITIAL RISK
        # -----------------------------------------------------

        stop_loss = (
            entry
            - atr * atr_sl_multiplier
        )

        take_profit = (
            entry
            + atr * atr_tp_multiplier
        )

        risk_distance = (
            entry
            - stop_loss
        )

        if risk_distance <= 0:
            continue

        # Risk is calculated from current balance.
        risk_amount = (
            balance
            * risk_percent
            / 100.0
        )

        if risk_amount <= 0:
            continue

        position_size = (
            risk_amount
            / risk_distance
        )

        if position_size <= 0:
            continue

        # -----------------------------------------------------
        # TRADE STATE
        # -----------------------------------------------------

        current_stop = stop_loss

        highest_price = entry

        exit_price = None
        exit_time = None
        reason = None

        losing_bars = 0

        max_favorable = 0.0
        max_adverse = 0.0

        holding_bars = 0

        end = min(
            i + max_bars_hold,
            len(df) - 1,
        )

        # -----------------------------------------------------
        # TRADE MANAGEMENT
        # -----------------------------------------------------

        for j in range(
            i + 1,
            end + 1,
        ):

            holding_bars += 1

            high = float(
                df["high"].iloc[j]
            )

            low = float(
                df["low"].iloc[j]
            )

            close = float(
                df["close"].iloc[j]
            )

            # -------------------------------------------------
            # MAE / MFE
            # -------------------------------------------------

            favorable = (
                high - entry
            )

            adverse = (
                entry - low
            )

            max_favorable = max(
                max_favorable,
                favorable,
            )

            max_adverse = max(
                max_adverse,
                adverse,
            )

            # -------------------------------------------------
            # HIGHEST PRICE
            # -------------------------------------------------

            if high > highest_price:
                highest_price = high

            # -------------------------------------------------
            # CURRENT R
            # -------------------------------------------------

            profit = (
                close - entry
            )

            current_R = (
                profit
                / risk_distance
            )

            # -------------------------------------------------
            # FAILURE EXIT
            # -------------------------------------------------

            if close < entry:
                losing_bars += 1
            else:
                losing_bars = 0

            if (
                failure_exit_bars > 0
                and losing_bars >= failure_exit_bars
            ):
                exit_price = close
                exit_time = df["datetime"].iloc[j]
                reason = "FAILED_ENTRY"
                break

            # -------------------------------------------------
            # PROFIT LOCK
            # -------------------------------------------------

            if current_R >= breakeven_trigger:

                lock_price = (
                    entry
                    + risk_distance * profit_lock_R
                )

                current_stop = max(
                    current_stop,
                    lock_price,
                )

            # -------------------------------------------------
            # TRAILING STOP
            # -------------------------------------------------

            if current_R >= trailing_start:

                trail = (
                    highest_price
                    - atr * trailing_atr_multiplier
                )

                current_stop = max(
                    current_stop,
                    trail,
                )

            # -------------------------------------------------
            # STOP LOSS / PROFIT LOCK
            # -------------------------------------------------

            if low <= current_stop:

                exit_price = current_stop
                exit_time = df["datetime"].iloc[j]

                if current_stop > entry:
                    reason = "PROFIT_LOCK"
                else:
                    reason = "STOP_LOSS"

                break

            # -------------------------------------------------
            # TAKE PROFIT
            # -------------------------------------------------

            if high >= take_profit:

                exit_price = take_profit
                exit_time = df["datetime"].iloc[j]

                reason = "TAKE_PROFIT"

                break

        # -----------------------------------------------------
        # TIME EXIT
        # -----------------------------------------------------

        if exit_price is None:

            exit_price = float(
                df["close"].iloc[end]
            )

            exit_time = df["datetime"].iloc[end]

            reason = "TIME_EXIT"

        # Prevent another signal from opening while this trade
        # is still considered active.
        last_exit = end

        # -----------------------------------------------------
        # PNL
        # -----------------------------------------------------

        pnl = (
            exit_price - entry
        ) * position_size

        balance += pnl

        # -----------------------------------------------------
        # R RESULT
        # -----------------------------------------------------

        if risk_amount > 0:

            R_result = (
                pnl
                / risk_amount
            )

        else:

            R_result = 0.0

        # -----------------------------------------------------
        # AI CONTEXT
        # -----------------------------------------------------

        context = ai_context.get(
            i,
            {},
        )

        # -----------------------------------------------------
        # RECORD TRADE
        # -----------------------------------------------------

        trade_id += 1

        trades.append(
            {
                "trade_id": trade_id,

                "entry_time":
                    df["datetime"].iloc[i],

                "exit_time":
                    exit_time,

                "entry":
                    round(entry, 5),

                "exit":
                    round(exit_price, 5),

                "stop_loss":
                    round(stop_loss, 5),

                "take_profit":
                    round(take_profit, 5),

                "reason":
                    reason,

                "position_size":
                    round(position_size, 2),

                "pnl":
                    round(pnl, 2),

                "R":
                    round(R_result, 2),

                "MAE":
                    round(max_adverse, 5),

                "MFE":
                    round(max_favorable, 5),

                "holding_bars":
                    holding_bars,

                "balance":
                    round(balance, 2),

                "ai_confidence":
                    context.get(
                        "confidence",
                        0,
                    ),

                "ai_level":
                    context.get(
                        "level",
                        "UNKNOWN",
                    ),

                "ai_decision":
                    context.get(
                        "decision",
                        "UNKNOWN",
                    ),
            }
        )

    # ---------------------------------------------------------
    # RETURN
    # ---------------------------------------------------------

    return (
        pd.DataFrame(trades),
        balance,
    )