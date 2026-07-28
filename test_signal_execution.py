from execution.signal_converter import SignalConverter
from execution.executor import TradeExecutor


class FakeSignal:
    """
    Temporary signal for testing.
    Later this will be replaced
    by your real Signal class.
    """

    pair = "GBPUSD"
    direction = "BUY"

    confidence = 92

    entry = 1.2700
    sl = 1.2680
    tp1 = 1.2740

    lot_size = 0.01


signal = FakeSignal()


converter = SignalConverter()
trade = converter.convert(signal)


executor = TradeExecutor()
result = executor.process_trade(trade)


print(result)
print("Status:", result.status)
print("Ticket:", result.ticket)