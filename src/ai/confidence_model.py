# src/ai/confidence_model.py


class ConfidenceModel:


    def __init__(self, learning=None):

        self.learning = learning



    def calculate(
        self,
        trend,
        structure,
        rsi,
        pullback,
        volume,
        candle,
        decision=None,
        ai_score=0
    ):


        score = 0



        # ==========================
        # MARKET CONDITIONS
        # ==========================

        if trend:

            score += 15


        if structure:

            score += 15





        # ==========================
        # RSI QUALITY
        # ==========================

        if 45 <= rsi <= 60:

            score += 15


        elif 40 <= rsi < 45:

            score += 8


        elif 60 < rsi <= 65:

            score += 8


        else:

            score -= 10





        # ==========================
        # ENTRY QUALITY
        # ==========================

        if pullback:

            score += 10


        if volume:

            score += 10


        if candle:

            score += 10





        # ==========================
        # AI SCORE BOOST
        # ==========================

        if ai_score >= 85:

            score += 10


        elif ai_score >= 70:

            score += 5





        # ==========================
        # LEARNING MEMORY
        # ==========================

        learning_accuracy = 50

        total_trades = 0



        if self.learning:


            try:


                total_trades = (

                    self.learning.memory

                    .get(

                        "total_trades",

                        0

                    )

                )


                if decision:


                    learning_accuracy = (

                        self.learning

                        .get_pattern_accuracy(

                            decision

                        )

                    )


            except Exception:


                pass





        if total_trades >= 10:


            if learning_accuracy >= 60:

                score += 5


            elif learning_accuracy < 40:

                score -= 10





        # ==========================
        # FINAL CONFIDENCE
        # ==========================

        confidence = max(

            0,

            min(

                score,

                100

            )

        )




        if confidence >= 85:

            level = "VERY HIGH"


        elif confidence >= 70:

            level = "HIGH"


        elif confidence >= 55:

            level = "MEDIUM"


        else:

            level = "LOW"





        return {


            "confidence":

                confidence,


            "level":

                level,


            "learning_accuracy":

                learning_accuracy,


            "overall_accuracy":

                self.learning.get_accuracy()

                if self.learning

                else 0,


            "trade_count":

                total_trades

        }