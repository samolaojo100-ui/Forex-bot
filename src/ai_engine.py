# src/ai_engine.py

from src.ai.market_brain import MarketBrain



class AIEngine:


    def __init__(self):

        self.market_brain = MarketBrain()




    def evaluate_trade(
        self,
        trend,
        rsi,
        volatility,
        structure=True,
        pullback=True,
        volume=True,
        candle=True
    ):


        result = self.market_brain.analyze_market(

            trend=trend,

            rsi=rsi,

            volatility=volatility,

            structure=structure,

            pullback=pullback,

            volume=volume

        )



        score = result["score"]



        # ==========================
        # CANDLE CONFIRMATION
        # ==========================

        if candle:

            result["reasons"].append(
                "bullish candle confirmation"
            )

        else:

            score -= 10

            result["reasons"].append(
                "weak candle"
            )




        # ==========================
        # VOLATILITY FILTER
        # ==========================

        if volatility > 0.0008:

            score += 5

            result["reasons"].append(
                "healthy volatility"
            )


        elif volatility < 0.0003:

            score -= 10

            result["reasons"].append(
                "low volatility"
            )




        score = max(
            0,
            min(
                score,
                100
            )
        )



        result["score"] = score

        result["confidence"] = score




        # ==========================
        # DECISION
        # ==========================

        if score >= 85:

            decision = "STRONG_BUY"


        elif score >= 70:

            decision = "BUY"


        else:

            decision = "WAIT"




        result["decision"] = decision



        return result