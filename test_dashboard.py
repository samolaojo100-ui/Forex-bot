from analytics.dashboard import TradingDashboard


class MockAccount:

    balance = 1000



class MockPortfolio:


    def get_open_trade_count(self):

        return 1


    def get_closed_trade_count(self):

        return 5


    def get_open_trades(self):

        return [
            "GBPUSD BUY"
        ]



class MockRisk:


    def account_health(self):

        return "HEALTHY"


    def report(self):

        return {

            "risk": 1,
            "status": "HEALTHY"
        }



class MockPerformance:


    def __repr__(self):

        return str({

            "win_rate": 60,
            "profit": 25
        })



def main():


    dashboard = TradingDashboard(

        MockAccount(),

        MockPortfolio(),

        MockPerformance(),

        MockRisk()
    )


    print("\n=== DASHBOARD TEST ===")

    print(
        dashboard.get_full_dashboard()
    )

    print(
        "\n=== DASHBOARD COMPLETE ==="
    )



if __name__ == "__main__":

    main()