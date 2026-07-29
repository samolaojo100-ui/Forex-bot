"""
Test Trade Monitor for TrendGuard AI.
"""

from execution.trade_models import Trade
from execution.portfolio_manager import PortfolioManager
from execution.trade_monitor import TradeMonitor
from execution.account_manager import AccountManager


def main():

    print("\n=== TRADE MONITOR TEST ===\n")

    # Create account
    account = AccountManager(
        user_id="samuel",
        starting_balance=100
    )

    # Create portfolio
    portfolio = PortfolioManager()


    # Create executor placeholder
    executor = None


    # Create monitor
    monitor = TradeMonitor(
        portfolio,
        executor
    )


    # Create trade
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


    # Add trade
    portfolio.add_trade(trade)


    print("Before Check:")
    print(
        portfolio.get_open_trades()
    )


    # Monitor market price
    closed = monitor.check_positions(
        current_price=1.2745,
        account=account
    )


    print("\nClosed Trades:")
    print(closed)


    print("\nRemaining Open Trades:")
    print(
        portfolio.get_open_trades()
    )


    print("\n=== TRADE MONITOR TEST COMPLETE ===")


if __name__ == "__main__":
    main()