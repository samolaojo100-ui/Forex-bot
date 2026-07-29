"""
Trade Database System for TrendGuard AI.

Handles persistent storage of executed trades.
"""

import sqlite3


DATABASE_NAME = "trades.db"


class TradeDatabase:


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



    def save_trade(self, trade):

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
            trade["ticket"],
            trade["symbol"],
            trade["direction"],
            trade["entry"],
            trade["stop_loss"],
            trade["take_profit"],
            trade["lot_size"],
            trade["status"],
            trade["time"]
        ))


        connection.commit()
        connection.close()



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



    def count_trades(self):

        connection = self.get_connection()
        cursor = connection.cursor()


        cursor.execute(
            "SELECT COUNT(*) FROM trades"
        )


        count = cursor.fetchone()[0]

        connection.close()


        return count