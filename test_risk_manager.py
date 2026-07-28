from execution.risk_manager import RiskManager
from execution.account_manager import AccountManager


# Create account
account = AccountManager(
    user_id="samuel",
    starting_balance=100
)


# Create risk manager
risk = RiskManager(
    account=account,
    risk_percent=1
)


print(
    "Risk amount:",
    risk.calculate_risk_amount()
)


print(
    "Lot size:",
    risk.calculate_lot_size(
        stop_loss_pips=20
    )
)


print(
    risk.can_continue_trading()
)