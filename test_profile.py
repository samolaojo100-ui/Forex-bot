from execution.trading_profile import TradingProfile


profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)


approved, message = profile.can_trade()


print(approved)
print(message)