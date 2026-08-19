from analytics.trade_simulator import TradeSimulator


def test_buy_stop_loss():

    simulator = TradeSimulator()

    simulator.open_trade(
        symbol="EUR/USD",
        direction="BUY",
        entry=1.1000,
        stop_loss=1.0990,
        take_profit=1.1020,
        candle_index=1,
        candle_time="2026-01-01 01:00",
        lot_size=1.0,
    )

    closed = simulator.update_trade(
        high=1.1005,
        low=1.0985,
        candle_index=2,
        candle_time="2026-01-01 02:00",
    )

    assert closed is not None
    assert closed.status == "STOP_LOSS"

    # 10 pips * $10 = -$100
    assert closed.profit == -100.0


def test_buy_take_profit():

    simulator = TradeSimulator()

    simulator.open_trade(
        symbol="EUR/USD",
        direction="BUY",
        entry=1.1000,
        stop_loss=1.0990,
        take_profit=1.1020,
        candle_index=1,
        candle_time="2026-01-01 01:00",
        lot_size=1.0,
    )

    closed = simulator.update_trade(
        high=1.1025,
        low=1.1005,
        candle_index=2,
        candle_time="2026-01-01 02:00",
    )

    assert closed is not None
    assert closed.status == "TAKE_PROFIT"

    # 20 pips * $10 = +$200
    assert closed.profit == 200.0


def test_sell_stop_loss():

    simulator = TradeSimulator()

    simulator.open_trade(
        symbol="EUR/USD",
        direction="SELL",
        entry=1.1000,
        stop_loss=1.1010,
        take_profit=1.0980,
        candle_index=1,
        candle_time="2026-01-01 01:00",
        lot_size=1.0,
    )

    closed = simulator.update_trade(
        high=1.1015,
        low=1.0995,
        candle_index=2,
        candle_time="2026-01-01 02:00",
    )

    assert closed is not None
    assert closed.status == "STOP_LOSS"

    assert closed.profit == -100.0


def test_sell_take_profit():

    simulator = TradeSimulator()

    simulator.open_trade(
        symbol="EUR/USD",
        direction="SELL",
        entry=1.1000,
        stop_loss=1.1010,
        take_profit=1.0980,
        candle_index=1,
        candle_time="2026-01-01 01:00",
        lot_size=1.0,
    )

    closed = simulator.update_trade(
        high=1.0995,
        low=1.0975,
        candle_index=2,
        candle_time="2026-01-01 02:00",
    )

    assert closed is not None
    assert closed.status == "TAKE_PROFIT"

    assert closed.profit == 200.0