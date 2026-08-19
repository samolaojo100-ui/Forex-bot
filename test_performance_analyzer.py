from analytics.performance_analyzer import PerformanceAnalyzer


class Trade:
    def __init__(self, symbol, profit):
        self.symbol = symbol
        self.profit = profit


trades = [
    Trade("EURUSD", 25),
    Trade("GBPUSD", -10),
    Trade("USDJPY", 10)
]


analyzer = PerformanceAnalyzer(trades)


print("Performance Report:")
print("===================")


report = analyzer.report()


for key, value in report.items():
    print(f"{key}: {value}")