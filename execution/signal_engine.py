"""
Signal Decision Engine for TrendGuard AI.

Converts market analysis into trading decisions.
"""


from execution.trade_models import Trade


class SignalEngine:


    def __init__(self):

        self.name = "TrendGuard Signal Engine"



    def generate_signal(
        self,
        symbol,
        price,
        ema_fast,
        ema_slow,
        rsi
    ):

        direction = None
        confidence = 0
        reason = ""


        # BUY condition
        if ema_fast > ema_slow and rsi < 70:

            direction = "BUY"

            confidence = 80

            reason = (
                "EMA bullish crossover "
                "with RSI confirmation"
            )


        # SELL condition
        elif ema_fast < ema_slow and rsi > 30:

            direction = "SELL"

            confidence = 80

            reason = (
                "EMA bearish crossover "
                "with RSI confirmation"
            )


        else:

            return None



        stop_loss = self.calculate_stop_loss(
            price,
            direction
        )


        take_profit = self.calculate_take_profit(
            price,
            direction
        )


        trade = Trade(

            symbol=symbol,

            direction=direction,

            entry=price,

            stop_loss=stop_loss,

            take_profit=take_profit,

            lot_size=0.01,

            risk_percent=1,

            confidence=confidence,

            reason=reason

        )


        return trade




    def calculate_stop_loss(
        self,
        price,
        direction
    ):

        if direction == "BUY":

            return round(
                price - 0.002,
                5
            )

        else:

            return round(
                price + 0.002,
                5
            )




    def calculate_take_profit(
        self,
        price,
        direction
    ):

        if direction == "BUY":

            return round(
                price + 0.004,
                5
            )

        else:

            return round(
                price - 0.004,
                5
            )