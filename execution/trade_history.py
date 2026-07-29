"""
Trade History System for TrendGuard AI.

Stores executed trade records
and persists them into SQLite.
"""

from datetime import datetime

from execution.trade_database import TradeDatabase



class TradeHistory:


    def __init__(self):

        self.trades = []

        self.database = TradeDatabase()

        # Load existing trades from database
        self.trades = self.database.get_all_trades()



    def add_trade(self, trade):

        record = {

            "ticket": trade.ticket,
            "symbol": trade.symbol,
            "direction": trade.direction,
            "entry": trade.entry,
            "stop_loss": trade.stop_loss,
            "take_profit": trade.take_profit,
            "lot_size": trade.lot_size,
            "status": trade.status,
            "time": datetime.now().isoformat()

        }


        self.trades.append(record)

        # Save permanently
        self.database.save_trade(record)


        return record



    def save_trade(self, trade):

        return self.add_trade(trade)



    def get_all_trades(self):

        return self.trades



    def get_trade_count(self):

        return len(self.trades)