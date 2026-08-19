# src/validator.py

import pandas as pd
import numpy as np


def calculate_performance(trades):

    if trades is None or len(trades) == 0:

        return {

            "trades": 0,

            "win_rate": 0,

            "profit_factor": 0,

            "total_pnl": 0,

            "average_win": 0,

            "average_loss": 0,

            "expectancy": 0,

            "max_drawdown": 0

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




    average_win = (

        wins["pnl"].mean()

        if len(wins)

        else 0

    )




    average_loss = (

        losses["pnl"].mean()

        if len(losses)

        else 0

    )





    gross_profit = (

        wins["pnl"].sum()

        if len(wins)

        else 0

    )



    gross_loss = abs(

        losses["pnl"].sum()

        if len(losses)

        else 0

    )




    if gross_loss == 0:

        profit_factor = 0

    else:

        profit_factor = (

            gross_profit

            /

            gross_loss

        )





    expectancy = (

        trades["pnl"].mean()

    )





    equity = trades["balance"]



    running_peak = equity.cummax()



    drawdown = (

        equity

        -

        running_peak

    )



    max_drawdown = drawdown.min()





    return {


        "trades":

            total_trades,


        "win_rate":

            round(win_rate,2),


        "profit_factor":

            round(profit_factor,2),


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





def split_market_data(

    df,

    train_ratio=0.7

):


    split = int(

        len(df)

        *

        train_ratio

    )



    train = df.iloc[:split].copy()


    test = df.iloc[split:].copy()



    return train, test





def walk_forward_test(

    df,

    strategy_function,

    backtest_function,

    windows=5

):


    results = []



    size = len(df) // windows




    for i in range(windows):


        start = i * size


        end = (

            start

            +

            size

        )



        if end >= len(df):

            break




        test_window = df.iloc[start:end].copy()




        signals, context = strategy_function(

            test_window

        )



        trades, balance = backtest_function(

            test_window,

            signals,

            context

        )




        performance = calculate_performance(

            trades

        )



        performance["window"] = i + 1



        results.append(

            performance

        )




    return pd.DataFrame(results)





def strategy_stability_score(results):


    if len(results)==0:

        return 0



    score = 0



    profitable_windows = results[

        results["total_pnl"] > 0

    ]



    score += (

        len(profitable_windows)

        /

        len(results)

    ) * 50




    avg_expectancy = results[

        "expectancy"

    ].mean()



    if avg_expectancy > 0:

        score += 30




    avg_drawdown = abs(

        results[

            "max_drawdown"

        ].mean()

    )



    if avg_drawdown < 500:

        score += 20




    return round(

        score,

        2

    )