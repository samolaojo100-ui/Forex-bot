"""
Test Trade Monitor
"""

from execution.trade_monitor import TradeMonitor
from execution.executor import TradeExecutor
from execution.portfolio_manager import PortfolioManager
from execution.account_manager import AccountManager
from execution.trade_models import Trade


print("\n=== TRADE MONITOR TEST ===\n")


account = AccountManager(
    user_id="samuel",
    starting_balance=1000
)


portfolio = PortfolioManager()

executor = TradeExecutor()


monitor = TradeMonitor(
    portfolio,
    executor
)


trade = Trade(
    symbol="GBPUSD",
    direction="BUY",
    entry=1.2700,
    stop_loss=1.2680,
    take_profit=1.2740,
    lot_size=0.01,
    risk_percent=1,
    confidence=90,
    reason="EMA confirmation"
)


trade.ticket = "SIM-001"
trade.status = "EXECUTED"
trade.entry_price = 1.2700


portfolio.add_trade(trade)


print("Before Check:")
print(portfolio.get_open_trades())


closed = monitor.check_positions(
    current_price=1.2745,
    account=account
)


print("\nClosed Trades:")
print(closed)


print("\nRemaining Open Trades:")
print(portfolio.get_open_trades())


print("\n=== TRADE MONITOR TEST COMPLETE ===")