from execution.signal_engine import SignalEngine


engine = SignalEngine()


trade = engine.generate_signal(
    symbol="GBPUSD",
    price=1.27000,
    ema_fast=1.27100,
    ema_slow=1.26900,
    rsi=55
)


print("Generated Signal:")
print(trade)


if trade:

    print("Direction:", trade.direction)

    print("Entry:", trade.entry)

    print("SL:", trade.stop_loss)

    print("TP:", trade.take_profit)

    print("Confidence:", trade.confidence)

    print("Reason:", trade.reason)