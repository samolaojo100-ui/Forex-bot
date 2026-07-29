"""
Test Portfolio Manager for TrendGuard AI.
"""

from execution.portfolio_manager import PortfolioManager
from execution.trade_models import Trade


# Create portfolio manager
portfolio = PortfolioManager()


# Create test trade 1
trade1 = Trade(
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


# Add trade
portfolio.add_trade(trade1)


print("Open trades:")
print(portfolio.get_open_trades())


print(
    "Trade count:",
    portfolio.get_open_trade_count()
)


print(
    "Trade exists:",
    portfolio.trade_exists(
        trade1.ticket
    )
)


# Close trade
closed = portfolio.close_trade(
    trade1.ticket
)


print(
    "Closed trade:",
    closed
)


print(
    "Remaining trades:",
    portfolio.get_open_trade_count()
)