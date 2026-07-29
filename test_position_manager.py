"""
Test Position Manager for TrendGuard AI.
"""

from execution.trade_models import Trade
from position.position_manager import PositionManager


def main():

    print("\n=== POSITION MANAGER TEST ===\n")

    manager = PositionManager()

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

    trade.ticket = "SIM-001"
    trade.status = "EXECUTED"
    trade.profit = 15.5

    print("Adding Position...")
    manager.add_position(trade)


    print("\nPosition Count:")
    print(manager.get_position_count())


    print("\nOpen Positions:")
    print(manager.get_all_positions())


    print("\nMove Stop Loss to Break Even")

    manager.move_to_break_even("SIM-001")


    position = manager.get_position("SIM-001")


    print("New Stop Loss:")

    if position:
        print(position.stop_loss)
    else:
        print("Position not found")


    print("\nUpdate Trailing Stop")

    manager.update_trailing_stop(
        "SIM-001",
        1.2715
    )


    print("Trailing Stop:")

    position = manager.get_position("SIM-001")

    if position:
        print(position.stop_loss)
    else:
        print("Position not found")


    print("\nTotal Floating Profit:")
    print(manager.total_profit())


    print("\nHas Open Positions?")
    print(manager.has_open_positions())


    print("\nClose Position")

    closed = manager.close_position("SIM-001")

    print(closed)


    print("\nRemaining Positions:")
    print(manager.get_position_count())


    print("\n=== POSITION MANAGER TEST COMPLETE ===")


if __name__ == "__main__":
    main()