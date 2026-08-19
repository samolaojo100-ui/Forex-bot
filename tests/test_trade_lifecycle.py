from execution.trade_database import TradeDatabase
from execution.trade_history import TradeHistory
from execution.trade_models import Trade


def test_trade_lifecycle_persists_open_and_close(tmp_path):

    database_path = tmp_path / "lifecycle_test.db"

    database = TradeDatabase(
        database_name=str(database_path)
    )

    history = TradeHistory(
        database=database
    )

    trade = Trade(
        symbol="GBPUSD",
        direction="BUY",
        entry=1.2700,
        stop_loss=1.2680,
        take_profit=1.2740,
        lot_size=0.01,
        risk_percent=1.0,
        confidence=85.0,
    )

    # --------------------------------------------------------
    # OPEN
    # --------------------------------------------------------

    trade.execute(
        ticket="TEST-LIFECYCLE-001"
    )

    history.save_trade(
        trade
    )

    saved_open = database.get_trade(
        "TEST-LIFECYCLE-001"
    )

    assert saved_open is not None

    assert saved_open["ticket"] == (
        "TEST-LIFECYCLE-001"
    )

    assert saved_open["status"] == (
        "EXECUTED"
    )

    assert saved_open["entry"] == 1.2700

    assert saved_open["exit_price"] is None

    assert saved_open["profit"] == 0.0

    assert saved_open["opened_at"] is not None

    assert saved_open["closed_at"] is None

    # --------------------------------------------------------
    # CLOSE
    # --------------------------------------------------------

    trade.close(
        exit_price=1.2740,
        profit=40.0,
    )

    history.save_trade(
        trade
    )

    saved_closed = database.get_trade(
        "TEST-LIFECYCLE-001"
    )

    assert saved_closed is not None

    assert saved_closed["status"] == (
        "CLOSED"
    )

    assert saved_closed["entry"] == 1.2700

    assert saved_closed["exit_price"] == 1.2740

    assert saved_closed["profit"] == 40.0

    assert saved_closed["opened_at"] is not None

    assert saved_closed["closed_at"] is not None

    # --------------------------------------------------------
    # IMPORTANT:
    # Closing the trade must UPDATE the same record,
    # not create a second database row.
    # --------------------------------------------------------

    assert database.count_trades() == 1