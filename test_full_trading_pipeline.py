"""
Full Trading Pipeline Test
TrendGuard AI

Tests complete flow:
Signal -> Trade -> Risk -> Execution -> Portfolio -> History -> Database
"""


from execution.trade_models import Trade
from execution.executor import TradeExecutor
from execution.trading_profile import TradingProfile
from execution.account_manager import AccountManager
from execution.trade_database import TradeDatabase



def main():

    print("\n=== TRENDGUARD FULL PIPELINE TEST ===\n")


    # 1. Create account

    account = AccountManager(
        user_id="TEST_USER",
        starting_balance=1000
    )


    print("Account created:")
    print(account.balance)


    # 2. Create trading profile

    profile = TradingProfile(
        max_daily_trades=5,
        risk_percent=1
    )


    print("\nProfile created")


    # 3. Create trade signal

    trade = Trade(

        symbol="GBPUSD",
        direction="BUY",

        entry=1.2700,
        stop_loss=1.2680,
        take_profit=1.2740,

        lot_size=0.01,

        risk_percent=1,
        confidence=90,

        reason="EMA + RSI confirmation"

    )


    print("\nOriginal Trade:")
    print(trade)



    # 4. Execute pipeline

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



    # 5. Portfolio check

    print("\nPortfolio:")

    print(
        executor.portfolio.get_open_trades()
    )


    print(
        "Open trades:",
        executor.portfolio.get_open_trade_count()
    )



    # 6. History check

    print("\nHistory:")

    history = executor.history.get_all_trades()

    for item in history:
        print(item)



    # 7. Database check

    database = TradeDatabase()


    saved = database.get_all_trades()


    print("\nDatabase Records:")

    for item in saved:
        print(item)



    print("\n=== PIPELINE TEST COMPLETE ===")



if __name__ == "__main__":
    main()