# src/ai/learning_engine.py

import json
from pathlib import Path
from datetime import datetime



class LearningEngine:


    def __init__(self):

        self.memory_file = Path(
            "data/ai_memory.json"
        )


        self.memory_file.parent.mkdir(
            exist_ok=True
        )


        self.memory = self.load_memory()



    # =================================
    # LOAD MEMORY
    # =================================

    def load_memory(self):

        if self.memory_file.exists():

            try:

                with open(
                    self.memory_file,
                    "r"
                ) as f:

                    memory = json.load(f)


            except Exception:

                memory = {}

        else:

            memory = {}



        # Safety defaults

        defaults = {


            "total_trades": 0,

            "wins": 0,

            "losses": 0,

            "total_profit": 0,

            "patterns": {},

            "last_update": None

        }



        for key,value in defaults.items():

            if key not in memory:

                memory[key] = value



        return memory




    # =================================
    # SAVE MEMORY
    # =================================

    def save_memory(self):


        self.memory["last_update"] = (
            datetime.now()
            .strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        )


        with open(

            self.memory_file,

            "w"

        ) as f:


            json.dump(

                self.memory,

                f,

                indent=4

            )




    # =================================
    # LEARN FROM TRADE
    # =================================

    def learn_from_trade(

        self,

        trade

    ):


        self.memory["total_trades"] += 1



        pnl = float(

            trade.get(

                "pnl",

                0

            )

        )



        self.memory["total_profit"] += pnl



        if pnl > 0:


            self.memory["wins"] += 1

            result = "WIN"



        else:


            self.memory["losses"] += 1

            result = "LOSS"





        decision = trade.get(

            "ai_decision",

            trade.get(

                "decision",

                "UNKNOWN"

            )

        )




        if decision not in self.memory["patterns"]:


            self.memory["patterns"][decision] = {


                "trades": 0,

                "wins": 0,

                "losses": 0,

                "profit": 0


            }





        pattern = self.memory["patterns"][decision]



        pattern["trades"] += 1



        pattern["profit"] += pnl




        if result == "WIN":


            pattern["wins"] += 1


        else:


            pattern["losses"] += 1




        self.save_memory()



        return {


            "learned": True,

            "result": result,

            "decision": decision,

            "memory": self.memory


        }




    # =================================
    # OVERALL ACCURACY
    # =================================

    def get_accuracy(self):


        total = self.memory["total_trades"]



        if total == 0:

            return 0



        return round(

            (

                self.memory["wins"]

                /

                total

            )

            *

            100,

            2

        )




    # =================================
    # PATTERN ACCURACY
    # =================================

    def get_pattern_accuracy(

        self,

        decision

    ):


        pattern = self.memory["patterns"].get(

            decision,

            None

        )



        if pattern is None:

            return 50



        trades = pattern.get(

            "trades",

            0

        )



        if trades == 0:

            return 50



        wins = pattern.get(

            "wins",

            0

        )



        return round(

            (

                wins

                /

                trades

            )

            *

            100,

            2

        )




    # =================================
    # PATTERN SUMMARY
    # =================================

    def get_pattern_report(self):


        report = {}



        for name,data in self.memory["patterns"].items():


            report[name] = {


                "accuracy":

                self.get_pattern_accuracy(

                    name

                ),


                "trades":

                data["trades"],


                "profit":

                data["profit"]


            }



        return report