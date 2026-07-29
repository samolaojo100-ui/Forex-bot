from execution.trade_database import TradeDatabase


database = TradeDatabase()


print("Total saved trades:")

print(database.count_trades())


print("\nTrade history:")

trades = database.get_all_trades()


for trade in trades:

    print(trade)