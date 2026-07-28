import sqlite3


DATABASE_NAME = "trades.db"


def get_connection():

    return sqlite3.connect(DATABASE_NAME)


def create_tables():

    connection = get_connection()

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


if __name__ == "__main__":

    create_tables()

    print("Database created successfully.")