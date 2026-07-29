"""
AI Trading Pipeline Test for TrendGuard AI.

Tests:
Market Data
    ↓
Signal Engine
    ↓
Trade Executor
    ↓
Portfolio
    ↓
Trade History
    ↓
Database
"""


from execution.signal_engine import SignalEngine
from execution.executor import TradeExecutor
from execution.account_manager import AccountManager
from execution.trading_profile import TradingProfile



print("\n=== AI TRADING PIPELINE TEST ===\n")


# 1. Create market analysis input

symbol = "GBPUSD"

price = 1.27000

ema_fast = 1.27100

ema_slow = 1.26900

rsi = 55



print("Market Data:")

print("Symbol:", symbol)

print("Price:", price)

print("EMA Fast:", ema_fast)

print("EMA Slow:", ema_slow)

print("RSI:", rsi)



# 2. Generate signal

engine = SignalEngine()


trade = engine.generate_signal(
    symbol=symbol,
    price=price,
    ema_fast=ema_fast,
    ema_slow=ema_slow,
    rsi=rsi
)


print("\nGenerated Trade:")

print(trade)



if trade is None:

    print("No trade signal generated")

    exit()



# 3. Create account

account = AccountManager(
    user_id="samuel",
    starting_balance=1000
)



# 4. Create profile

profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)



# 5. Execute automatically

executor = TradeExecutor()


result = executor.process_trade(
    trade,
    profile,
    account
)



print("\nExecution Result:")

print(result)



print("\nStatus:")

print(result.status)



print("\nTicket:")

print(result.ticket)



# 6. Portfolio check

print("\nPortfolio:")

print(
    executor.portfolio.get_open_trades()
)



print(
    "Open Trades:",
    executor.portfolio.get_open_trade_count()
)



# 7. History check

print("\nTrade History:")

for item in executor.history.get_all_trades():

    print(item)



print("\n=== AI PIPELINE COMPLETE ===")