from execution.trade_models import Trade
from execution.executor import TradeExecutor
from execution.trading_profile import TradingProfile
from execution.account_manager import AccountManager


trade = Trade(
    symbol="GBPUSD",
    direction="BUY",
    entry=1.2700,
    stop_loss=1.2680,
    take_profit=1.2740,
    lot_size=0.01,
    risk_percent=1,
    confidence=90,
    reason="EMA + RSI confirmation",
    mode="AUTO"
)


# Create trading profile
profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)


# Create account
account = AccountManager(
    user_id="samuel",
    starting_balance=100
)


# Execute trade
executor = TradeExecutor()

result = executor.process_trade(
    trade,
    profile,
    account
)


print(result)
print("Status:", result.status)
print("Ticket:", result.ticket)