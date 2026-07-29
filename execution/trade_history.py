"""
Trade History System for TrendGuard AI.

Stores executed trade records using SQLite database.
"""

from datetime import datetime
import sqlite3


DATABASE_NAME = "trades.db"


class TradeHistory:

    def __init__(self):

        self.create_table()


    def get_connection(self):

        return sqlite3.connect(DATABASE_NAME)


    def create_table(self):

        connection = self.get_connection()
        cursor = connection.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            ticket TEXT,

            symbol TEXT,

            direction TEXT,

            entry REAL,

            stop_loss REAL,

            take_profit REAL,

            lot_size REAL,

            status TEXT,

            time TEXT

        )
        """)

        connection.commit()
        connection.close()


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


        connection = self.get_connection()
        cursor = connection.cursor()


        cursor.execute("""
        INSERT INTO trades
        (
            ticket,
            symbol,
            direction,
            entry,
            stop_loss,
            take_profit,
            lot_size,
            status,
            time
        )

        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

        """,

        (
            record["ticket"],
            record["symbol"],
            record["direction"],
            record["entry"],
            record["stop_loss"],
            record["take_profit"],
            record["lot_size"],
            record["status"],
            record["time"]
        ))


        connection.commit()
        connection.close()


        return record



    def save_trade(self, trade):

        return self.add_trade(trade)



    def get_all_trades(self):

        connection = self.get_connection()
        cursor = connection.cursor()


        cursor.execute("""
        SELECT
            ticket,
            symbol,
            direction,
            entry,
            stop_loss,
            take_profit,
            lot_size,
            status,
            time

        FROM trades

        ORDER BY id DESC

        """)


        rows = cursor.fetchall()

        connection.close()


        trades = []


        for row in rows:

            trades.append({

                "ticket": row[0],
                "symbol": row[1],
                "direction": row[2],
                "entry": row[3],
                "stop_loss": row[4],
                "take_profit": row[5],
                "lot_size": row[6],
                "status": row[7],
                "time": row[8]

            })


        return trades



    def get_trade_count(self):

        connection = self.get_connection()
        cursor = connection.cursor()


        cursor.execute("""
        SELECT COUNT(*) FROM trades
        """)


        count = cursor.fetchone()[0]


        connection.close()


        return count