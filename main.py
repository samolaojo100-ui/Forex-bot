# main.py

import os
import json
from datetime import datetime

from src.loader import load_data
from src.indicators import add_indicators
from src.strategy import generate_signals
from src.backtest import run_backtest
from src.metrics import calculate_metrics
from src.ai.learning_engine import LearningEngine



print("""
==================================
      FOREX BOT AI ENGINE
==================================
""")


# ==========================================
# SETTINGS
# ==========================================

DATA_FILE = "data/EURUSD_H1.csv"

REPORT_DIR = "reports"


os.makedirs(
    REPORT_DIR,
    exist_ok=True
)



# ==========================================
# LOAD DATA
# ==========================================

print("[1] Loading market data...")


df = load_data(
    DATA_FILE
)


print(
    f"Loaded candles: {len(df)}"
)



# ==========================================
# INDICATORS
# ==========================================

print("[2] Adding indicators...")


df = add_indicators(
    df
)



# ==========================================
# SIGNAL GENERATION
# ==========================================

print("[3] Generating signals...")


signals, ai_context = generate_signals(
    df
)



# CLEAN SIGNALS

clean_signals = []


for signal in signals:

    try:

        clean_signals.append(

            1 if int(signal) == 1 else 0

        )

    except Exception:

        clean_signals.append(0)



signals = clean_signals



print(
    "Buy signals detected:",
    sum(signals)
)



# ==========================================
# BACKTEST
# ==========================================

print("[4] Running backtest...")


trades, balance = run_backtest(

    df=df,

    signals=signals,

    ai_context=ai_context

)



# ==========================================
# AI LEARNING
# ==========================================

print("[AI] Updating learning memory...")


learning = LearningEngine()



if not trades.empty:


    for _, trade in trades.iterrows():


        learning.learn_from_trade(

            trade.to_dict()

        )



print(

    "[AI] Learning accuracy:",

    learning.get_accuracy(),

    "%"

)



# ==========================================
# SAVE TRADES
# ==========================================

print("[5] Saving results...")


trade_file = os.path.join(

    REPORT_DIR,

    "trades_report.csv"

)



trades.to_csv(

    trade_file,

    index=False

)



print(

    f"[+] Trades saved: {trade_file}"

)



# ==========================================
# METRICS
# ==========================================

metrics = calculate_metrics(

    trades

)



print("""
========== AI PERFORMANCE REPORT ==========
""")


for key,value in metrics.items():

    print(

        f"{key}: {value}"

    )



print("""
==========================================
""")



# ==========================================
# SAVE PERFORMANCE
# ==========================================

performance_file = os.path.join(

    REPORT_DIR,

    "performance.json"

)



with open(

    performance_file,

    "w"

) as f:


    json.dump(

        metrics,

        f,

        indent=4

    )



print(

    f"[+] Performance saved: {performance_file}"

)



# ==========================================
# SHOW TRADES
# ==========================================

if not trades.empty:


    print("\nLargest Winners:")


    print(

        trades.sort_values(

            "pnl",

            ascending=False

        ).head()

    )



    print("\nLargest Losers:")


    print(

        trades.sort_values(

            "pnl",

            ascending=True

        ).head()

    )


else:


    print(

        "\nNo trades generated."

    )



# ==========================================
# COMPLETE
# ==========================================

print("""
======================================

BOT RUN COMPLETE:

""")


print(
    datetime.now()
)