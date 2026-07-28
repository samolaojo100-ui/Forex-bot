from execution.signal_converter import SignalConverter
from execution.executor import TradeExecutor
from execution.trading_profile import TradingProfile
from execution.account_manager import AccountManager


class FakeSignal:

    pair = "GBPUSD"
    direction = "BUY"

    confidence = 92

    entry = 1.2700
    sl = 1.2680
    tp1 = 1.2740

    lot_size = 0.01
    sl_pips = 20


# Create user trading profile
profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)


# Create user account
account = AccountManager(
    user_id="samuel",
    starting_balance=100
)


# Create signal
signal = FakeSignal()


# Convert signal into trade
converter = SignalConverter()
trade = converter.convert(signal)


# Execute trade
executor = TradeExecutor()

result = executor.process_trade(
    trade,
    profile,
    account
)


print(result)
print("Status:", result.status)
print("Ticket:", result.ticket)