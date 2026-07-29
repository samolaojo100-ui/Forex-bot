"""
Test Trading Engine for TrendGuard AI.
"""

from execution.trading_engine import TradingEngine
from execution.signal_engine import SignalEngine
from execution.risk_manager import RiskManager
from execution.executor import TradeExecutor
from execution.account_manager import AccountManager
from execution.portfolio_manager import PortfolioManager
from execution.trading_profile import TradingProfile


print("\n=== TRADING ENGINE TEST ===\n")


# Create account

account = AccountManager(
    user_id="samuel",
    starting_balance=1000
)


# Create trading profile

profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)


# Create modules

signal_engine = SignalEngine()


risk_manager = RiskManager(
    account=account,
    risk_percent=1
)


executor = TradeExecutor()


portfolio_manager = PortfolioManager()



# Create Trading Engine

engine = TradingEngine(
    signal_engine,
    risk_manager,
    executor,
    portfolio_manager,
    profile,
    account
)



# Market data

market_data = {

    "symbol": "GBPUSD",

    "price": 1.2700,

    "ema_fast": 1.2710,

    "ema_slow": 1.2690,

    "rsi": 55

}



# Process market

result = engine.process_market(
    market_data
)



print("Trade Result:")
print(result)



print("\nOpen Portfolio:")

print(
    portfolio_manager.get_open_trades()
)



print("\nOpen Trade Count:")

print(
    portfolio_manager.get_open_trade_count()
)



print("\n=== TRADING ENGINE TEST COMPLETE ===")