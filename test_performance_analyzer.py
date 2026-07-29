from analytics.performance_analyzer import PerformanceAnalyzer
from execution.trade_models import Trade



def main():


    trades = []


    trade1 = Trade(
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

    trade1.profit = 5


    trade2 = Trade(
        symbol="GBPUSD",
        direction="BUY",
        entry=1.27,
        stop_loss=1.268,
        take_profit=1.274,
        lot_size=0.01,
        risk_percent=1,
        confidence=80,
        status="CLOSED",
        reason="SL",
        ticket="SIM-002",
        mode="AUTO"
    )

    trade2.profit = -2


    trades.append(trade1)
    trades.append(trade2)



    analyzer = PerformanceAnalyzer(
        trades
    )


    print("\n=== PERFORMANCE TEST ===")

    print(
        analyzer.report()
    )


    print(
        "\n=== PERFORMANCE TEST COMPLETE ==="
    )



if __name__ == "__main__":

    main()