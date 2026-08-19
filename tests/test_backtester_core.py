import pandas as pd

from analytics.backtester import Backtester


def make_test_data():

    rows = []

    price = 1.1000

    for i in range(250):

        price += 0.0001

        rows.append(
            {
                "datetime": (
                    pd.Timestamp(
                        "2026-01-01"
                    )
                    +
                    pd.Timedelta(
                        hours=i
                    )
                ),
                "open": price - 0.0002,
                "high": price + 0.0005,
                "low": price - 0.0005,
                "close": price,
                "volume": 1000,
            }
        )

    return pd.DataFrame(rows)


def test_backtester_initializes():

    tester = Backtester(
        initial_balance=10000,
        risk_percent=1,
        max_drawdown_percent=10,
    )

    assert tester.balance == 10000
    assert tester.initial_balance == 10000
    assert tester.config.risk_percent == 1


def test_lot_size_risk_calculation():

    tester = Backtester(
        initial_balance=10000,
        risk_percent=1,
    )

    lot = tester.calculate_lot_size(
        stop_loss_pips=20
    )

    # $100 risk / 20 pips / $10 per pip
    # = 0.50 lots
    assert lot == 0.50


def test_zero_stop_loss_returns_zero_lot():

    tester = Backtester(
        initial_balance=10000,
        risk_percent=1,
    )

    assert (
        tester.calculate_lot_size(0)
        == 0
    )


def test_backtester_can_run():

    df = make_test_data()

    tester = Backtester(
        initial_balance=10000,
        risk_percent=1,
    )

    trades = tester.run(
        symbol="EUR/USD",
        df=df,
    )

    assert isinstance(
        trades,
        list,
    )

    summary = tester.summary()

    assert (
        summary["initial_balance"]
        == 10000
    )

    assert (
        "ending_balance"
        in summary
    )


def test_no_trade_signal_is_not_executed():

    tester = Backtester()

    class FakeSignal:

        direction = "BUY"
        confidence = 100
        no_trade = True
        news_blocked = False
        entry = 1.1000
        sl = 1.0950
        tp1 = 1.1100

    allowed, reason = tester.can_trade(
        FakeSignal()
    )

    assert allowed is False

    assert (
        "NO_TRADE"
        in reason
    )