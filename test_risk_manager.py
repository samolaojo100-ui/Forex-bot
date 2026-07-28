from execution.risk_manager import RiskManager


risk = RiskManager(
    balance=100,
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
    risk.can_continue_trading(80)
)