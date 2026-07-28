from execution.trade_history import TradeHistory


class FakeTrade:

    ticket = "SIM-12345"
    symbol = "GBPUSD"
    direction = "BUY"

    entry = 1.2700
    stop_loss = 1.2680
    take_profit = 1.2740

    lot_size = 0.01
    status = "EXECUTED"



history = TradeHistory()


trade = FakeTrade()


record = history.add_trade(trade)


print(record)

print(
    "Total trades:",
    history.get_trade_count()
)