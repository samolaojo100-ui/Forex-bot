# src/ai/market_brain.py


class MarketBrain:


    def __init__(self):

        self.name = "Forex Market Brain AI"



    def analyze_market(

        self,

        trend,

        rsi,

        volatility,

        structure=True,

        pullback=True,

        volume=True,

        location_score=0

    ):


        score = 50

        reasons = []



        # ==========================
        # TREND
        # ==========================

        if trend == "bullish":

            score += 10

            reasons.append(
                "bullish trend"
            )


        elif trend == "bearish":

            score -= 15

            reasons.append(
                "bearish trend"
            )



        # ==========================
        # STRUCTURE
        # ==========================

        if structure:

            score += 10

            reasons.append(
                "structure confirmed"
            )


        else:

            score -= 15

            reasons.append(
                "weak structure"
            )



        # ==========================
        # RSI
        # ==========================

        if 45 <= rsi <= 60:

            score += 10

            reasons.append(
                "healthy RSI"
            )


        elif 60 < rsi <= 68:

            score += 5

            reasons.append(
                "strong momentum"
            )


        elif rsi > 70:

            score -= 20

            reasons.append(
                "overbought"
            )


        elif rsi < 35:

            score -= 15

            reasons.append(
                "weak RSI"
            )



        # ==========================
        # PULLBACK QUALITY
        # ==========================

        if pullback:

            score += 8

            reasons.append(
                "pullback"
            )


        else:

            score -= 8



        # ==========================
        # VOLUME
        # ==========================

        if volume:

            score += 5

            reasons.append(
                "volume support"
            )



        # ==========================
        # VOLATILITY
        # ==========================

        if volatility < 0.003:

            score += 5

            reasons.append(
                "stable volatility"
            )


        elif volatility > 0.008:

            score -= 20

            reasons.append(
                "high volatility risk"
            )



        # ==========================
        # LOCATION
        # ==========================

        score += location_score



        # ==========================
        # LIMIT SCORE
        # ==========================

        score = max(
            0,
            min(
                score,
                100
            )
        )



        # ==========================
        # DECISION
        # ==========================

        if score >= 85:

            decision = "STRONG_BUY"


        elif score >= 70:

            decision = "BUY"


        elif score <= 35:

            decision = "SELL"


        else:

            decision = "WAIT"



        return {


            "ai":
                self.name,


            "score":
                score,


            "decision":
                decision,


            "confidence":
                score,


            "reasons":
                reasons,


            "market": {

                "trend": trend,

                "rsi": rsi,

                "volatility": volatility,

                "structure": structure,

                "pullback": pullback,

                "volume": volume,

                "location_score": location_score

            }

        }