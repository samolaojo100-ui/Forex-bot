"""
Signal to Trade converter.

Converts TrendGuard signals into executable trades.
"""

from execution.trade_models import Trade


class SignalConverter:

    def convert(self, signal):

        trade = Trade(
            symbol=signal.pair,
            direction=signal.direction,

            entry=signal.entry,
            stop_loss=signal.sl,
            take_profit=signal.tp1,

            lot_size=signal.lot_size,
            risk_percent=0,

            confidence=signal.confidence,

            reason=f"Confidence: {signal.confidence}%",

            mode="SIGNAL"
        )

        return trade