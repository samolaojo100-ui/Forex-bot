"""
Test Performance Analyzer
"""

from analytics.performance_analyzer import PerformanceAnalyzer


def main():

    print("\n=== PERFORMANCE ANALYZER TEST ===\n")


    trades = [

        {
            "ticket": "SIM-001",
            "symbol": "GBPUSD",
            "status": "CLOSED",
            "profit": 10
        },

        {
            "ticket": "SIM-002",
            "symbol": "GBPUSD",
            "status": "CLOSED",
            "profit": -5
        }

    ]


    analyzer = PerformanceAnalyzer(
        trades
    )


    result = analyzer.summary()


    print("Performance Report:")
    print(result)


    print("\n=== PERFORMANCE TEST COMPLETE ===")


if __name__ == "__main__":
    main()