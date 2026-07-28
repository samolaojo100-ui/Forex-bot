from execution.trade_history import TradeHistory


history = TradeHistory()


trade = {
    "ticket": "SIM-99999",
    "symbol": "EURUSD",
    "direction": "BUY",
    "entry": 1.0800,
    "stop_loss": 1.0780,
    "take_profit": 1.0840,
    "lot_size": 0.01,
    "status": "EXECUTED",
    "time": "2026-07-27"
}


history.save_trade(trade)


print("Trade saved successfully")