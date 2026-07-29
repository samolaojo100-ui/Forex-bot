from analytics.risk_report import RiskReport
from execution.trade_models import Trade
from execution.account_manager import AccountManager



def main():


    account = AccountManager(
        user_id="samuel",
        starting_balance=100
    )


    trades = []


    trade = Trade(
        symbol="GBPUSD",
        direction="BUY",
        entry=1.27,
        stop_loss=1.268,
        take_profit=1.274,
        lot_size=0.01,
        risk_percent=1,
        confidence=90,
        status="CLOSED",
        reason="TP",
        ticket="SIM-001",
        mode="AUTO"
    )


    trade.profit = 5


    trades.append(trade)



    report = RiskReport(
        trades,
        account
    )


    print("\n=== RISK REPORT TEST ===")

    print(
        report.report()
    )


    print(
        "\n=== RISK REPORT COMPLETE ==="
    )



if __name__ == "__main__":

    main()