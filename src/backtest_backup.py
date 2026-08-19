# src/backtest.py

import pandas as pd


def run_backtest(
    df,
    signals,
    starting_balance=10000,
    risk_percent=1,
    atr_sl_multiplier=1.5,
    atr_tp_multiplier=3,
    max_bars_hold=50
):

    trades = []

    balance = starting_balance

    trade_id = 0


    for i, signal in enumerate(signals):


        # Only buy signals

        if signal != 1:
            continue



        # Safety check

        if i >= len(df)-1:
            continue



        entry = float(
            df.close.iloc[i]
        )


        atr = float(
            df.ATR.iloc[i]
        )


        if atr <= 0:
            continue



        # =========================
        # INITIAL SL / TP
        # =========================


        initial_stop_loss = (

            entry -
            (
                atr_sl_multiplier
                *
                atr
            )

        )


        take_profit = (

            entry +
            (
                atr_tp_multiplier
                *
                atr
            )

        )



        risk_distance = (

            entry -
            initial_stop_loss

        )



        if risk_distance <= 0:
            continue




        # =========================
        # POSITION SIZE
        # =========================


        risk_amount = (

            balance
            *
            risk_percent
            /
            100

        )


        position_size = (

            risk_amount
            /
            risk_distance

        )


        if position_size <= 0:
            continue




        # Current stop

        stop_loss = initial_stop_loss



        exit_price = None

        exit_time = None

        reason = None




        # =========================
        # TRADE MANAGEMENT
        # =========================


        end = min(

            i + max_bars_hold,

            len(df)-1

        )



        for j in range(
            i+1,
            end+1
        ):


            high = float(
                df.high.iloc[j]
            )


            low = float(
                df.low.iloc[j]
            )


            close = float(
                df.close.iloc[j]
            )



            # =====================
            # BREAK EVEN AFTER 1R
            # =====================


            one_r_target = (

                entry
                +
                risk_distance

            )


            if close >= one_r_target:


                stop_loss = max(

                    stop_loss,

                    entry

                )




            # =====================
            # TRAILING STOP AFTER 2R
            # =====================


            two_r_target = (

                entry
                +
                (
                    risk_distance
                    *
                    2
                )

            )


            if close >= two_r_target:


                trailing_stop = (

                    close
                    -
                    (
                        atr
                        *
                        1.5
                    )

                )


                stop_loss = max(

                    stop_loss,

                    trailing_stop

                )





            # =====================
            # STOP LOSS CHECK
            # =====================


            if low <= stop_loss:


                exit_price = stop_loss

                exit_time = df.datetime.iloc[j]

                reason = "STOP LOSS"

                break





            # =====================
            # TAKE PROFIT CHECK
            # =====================


            if high >= take_profit:


                exit_price = take_profit

                exit_time = df.datetime.iloc[j]

                reason = "TAKE PROFIT"

                break





        # =====================
        # TIME EXIT
        # =====================


        if exit_price is None:


            exit_price = float(

                df.close.iloc[end]

            )


            exit_time = df.datetime.iloc[end]


            reason = "TIME EXIT"





        # =====================
        # PROFIT CALCULATION
        # =====================


        pnl = (

            exit_price
            -
            entry

        ) * position_size




        balance += pnl



        trade_id += 1



        trades.append({

            "trade_id":
            trade_id,


            "entry_time":
            df.datetime.iloc[i],


            "exit_time":
            exit_time,


            "entry":
            round(entry,5),


            "stop_loss":
            round(stop_loss,5),


            "take_profit":
            round(take_profit,5),


            "exit":
            round(exit_price,5),


            "reason":
            reason,


            "position_size":
            round(position_size,2),


            "pnl":
            round(pnl,2),


            "balance":
            round(balance,2)

        })




    trades_df = pd.DataFrame(
        trades
    )



    return trades_df, balance