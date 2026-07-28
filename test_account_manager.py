from execution.account_manager import AccountManager


account = AccountManager(
    user_id="samuel",
    starting_balance=100
)


account.update_balance(105)


print("Balance:", account.balance)

print(
    "Profit/Loss:",
    account.get_profit_loss()
)

print(
    "Profit/Loss %:",
    account.get_profit_loss_percent()
)

print(
    account.can_trade()
)