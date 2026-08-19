from broker.demo_account import DemoAccount
from broker.demo_broker import DemoBroker

account = DemoAccount(account_id="demo-001")
broker = DemoBroker(account)

print("Initial account:")
print(broker.get_account())

broker.open_position(
    pair="EUR/USD",
    direction="BUY",
    quantity=1000,
    entry_price=1.1000,
)

broker.update_price(
    pair="EUR/USD",
    current_price=1.1050,
)

print("\nOpen positions:")
print(broker.get_positions())

trade = broker.close_position("EUR/USD")

print("\nClosed trade:")
print(trade)

print("\nFinal account:")
print(broker.get_account())