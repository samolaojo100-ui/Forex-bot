# src/ai/learning_memory.py

import json
import os
from datetime import datetime


MEMORY_FILE = "data/ai_memory.json"



def load_memory():

    if not os.path.exists(MEMORY_FILE):

        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "patterns": {},
            "last_update": None
        }


    with open(MEMORY_FILE, "r") as file:

        return json.load(file)





def save_memory(memory):

    os.makedirs(
        "data",
        exist_ok=True
    )

    with open(
        MEMORY_FILE,
        "w"
    ) as file:

        json.dump(
            memory,
            file,
            indent=4
        )





def update_memory(trades):

    memory = load_memory()


    if trades.empty:

        return 0



    wins = 0
    losses = 0



    for _, trade in trades.iterrows():

        pnl = float(
            trade["pnl"]
        )


        if pnl > 0:

            wins += 1

        else:

            losses += 1




    memory["total_trades"] += len(trades)

    memory["wins"] += wins

    memory["losses"] += losses



    accuracy = (

        memory["wins"]

        /

        memory["total_trades"]

        *

        100

    ) if memory["total_trades"] else 0




    memory["last_update"] = str(
        datetime.now()
    )


    save_memory(
        memory
    )


    return round(
        accuracy,
        2
    )