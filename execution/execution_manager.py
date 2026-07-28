"""
Execution Manager for TrendGuard AI.

Controls trade permissions using user profile settings
and risk management rules.
"""

from execution.risk_manager import RiskManager


class ExecutionManager:

    def __init__(self, profile, account):

        self.profile = profile
        self.account = account
        self.trades_today = 0

        # Create risk manager using account data
        self.risk_manager = RiskManager(
            account=account,
            risk_percent=profile.risk_percent,
            max_drawdown_percent=profile.max_drawdown_percent
        )


    def can_execute(self, trade):

        # Step 1: Check user profile
        approved, message = self.profile.can_trade()

        if not approved:
            return False, message


        # Step 2: Check account status
        approved, message = self.account.can_trade()

        if not approved:
            return False, message


        # Step 3: Check daily trade limit
        if self.trades_today >= self.profile.max_trades_per_day:
            return False, "Daily trade limit reached."


        # Step 4: Check signal confidence
        if trade.confidence < 70:
            return False, "Confidence below minimum."


        # Step 5: Check account risk protection
        allowed, message = self.risk_manager.can_continue_trading()

        if not allowed:
            return False, message


        # Step 6: Calculate safe lot size
        if hasattr(trade, "sl_pips"):

            lot = self.risk_manager.calculate_lot_size(
                stop_loss_pips=trade.sl_pips
            )

            trade.lot_size = lot


        return True, "Approved"


    def record_trade(self):

        self.trades_today += 1