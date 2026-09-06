"""
Trade Database System for TrendGuard AI.

Provides persistent storage for the trade lifecycle.

One ticket represents one logical trade.

Lifecycle:

    EXECUTED
        ↓
    CLOSED

Opening a trade creates the database record.

Closing a trade updates the existing record.

This module does not communicate with MT5.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


DATABASE_NAME = "trades.db"


class TradeDatabase:
    """
    Persistent SQLite storage for TrendGuard trades.

    The database uses the trade ticket as the logical
    identifier for a trade.
    """

    def __init__(
        self,
        database_name: str = DATABASE_NAME,
    ) -> None:

        self.database_name = str(
            database_name
        )

        self.create_table()
        self._migrate_schema()
        self._deduplicate_tickets()
        self._create_indexes()

    # ========================================================
    # CONNECTION
    # ========================================================

    def get_connection(self) -> sqlite3.Connection:
        """
        Return a new SQLite connection.

        Row factory is enabled so future extensions can
        access columns by name when needed.
        """

        connection = sqlite3.connect(
            self.database_name
        )

        connection.row_factory = sqlite3.Row

        return connection

    # ========================================================
    # TABLE
    # ========================================================

    def create_table(self) -> None:
        """
        Create the trades table if it does not exist.
        """

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS trades (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    ticket TEXT NOT NULL,

                    symbol TEXT,

                    direction TEXT,

                    entry REAL,

                    stop_loss REAL,

                    take_profit REAL,

                    lot_size REAL,

                    status TEXT,

                    time TEXT,

                    exit_price REAL,

                    profit REAL,

                    opened_at TEXT,

                    closed_at TEXT

                )
                """
            )

            connection.commit()

        finally:

            connection.close()

    # ========================================================
    # SCHEMA MIGRATION
    # ========================================================

    def _migrate_schema(self) -> None:
        """
        Add lifecycle columns to an older trades table.

        Existing databases from earlier versions of TrendGuard
        are upgraded without deleting their data.
        """

        required_columns = {
            "exit_price": "REAL",
            "profit": "REAL",
            "opened_at": "TEXT",
            "closed_at": "TEXT",
        }

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                "PRAGMA table_info(trades)"
            )

            existing_columns = {
                row["name"]
                for row in cursor.fetchall()
            }

            for column_name, column_type in (
                required_columns.items()
            ):

                if column_name not in existing_columns:

                    cursor.execute(
                        f"""
                        ALTER TABLE trades
                        ADD COLUMN {column_name}
                        {column_type}
                        """
                    )

            connection.commit()

        finally:

            connection.close()

    # ========================================================
    # DEDUPLICATION
    # ========================================================

    def _deduplicate_tickets(self) -> None:
        """
        Remove duplicate ticket records created by older
        INSERT-only versions of the database.

        The newest row for each ticket is retained.

        This is especially important for the existing
        development database, which contains repeated
        test tickets such as SIM-12345.
        """

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                DELETE FROM trades
                WHERE id NOT IN (

                    SELECT MAX(id)
                    FROM trades
                    WHERE ticket IS NOT NULL
                    GROUP BY ticket

                )
                """
            )

            connection.commit()

        finally:

            connection.close()

    # ========================================================
    # INDEXES
    # ========================================================

    def _create_indexes(self) -> None:
        """
        Create indexes used by the trade lifecycle.
        """

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_trades_ticket
                ON trades(ticket)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_trades_status
                ON trades(status)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_trades_symbol
                ON trades(symbol)
                """
            )

            connection.commit()

        finally:

            connection.close()

    # ========================================================
    # SAVE / UPSERT
    # ========================================================

    def save_trade(
        self,
        trade: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Insert a new trade or update an existing trade.

        The ticket is the logical trade identifier.

        This means:

            first save  → INSERT
            later save  → UPDATE

        Therefore closing a trade does not create a duplicate
        database record.
        """

        if not isinstance(
            trade,
            dict,
        ):

            raise TypeError(
                "trade must be a dictionary."
            )

        ticket = trade.get(
            "ticket"
        )

        if ticket is None:

            raise ValueError(
                "Trade must contain a ticket."
            )

        ticket = str(ticket)

        if not ticket.strip():

            raise ValueError(
                "Trade ticket cannot be empty."
            )

        record = {
            "ticket": ticket,

            "symbol": trade.get(
                "symbol"
            ),

            "direction": trade.get(
                "direction"
            ),

            "entry": trade.get(
                "entry"
            ),

            "stop_loss": trade.get(
                "stop_loss"
            ),

            "take_profit": trade.get(
                "take_profit"
            ),

            "lot_size": trade.get(
                "lot_size"
            ),

            "status": trade.get(
                "status"
            ),

            "time": trade.get(
                "time"
            ),

            "exit_price": trade.get(
                "exit_price"
            ),

            "profit": trade.get(
                "profit",
                0.0,
            ),

            "opened_at": trade.get(
                "opened_at"
            ),

            "closed_at": trade.get(
                "closed_at"
            ),
        }

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                UPDATE trades

                SET
                    symbol = ?,
                    direction = ?,
                    entry = ?,
                    stop_loss = ?,
                    take_profit = ?,
                    lot_size = ?,
                    status = ?,
                    time = ?,
                    exit_price = ?,
                    profit = ?,
                    opened_at = ?,
                    closed_at = ?

                WHERE ticket = ?
                """,
                (
                    record["symbol"],
                    record["direction"],
                    record["entry"],
                    record["stop_loss"],
                    record["take_profit"],
                    record["lot_size"],
                    record["status"],
                    record["time"],
                    record["exit_price"],
                    record["profit"],
                    record["opened_at"],
                    record["closed_at"],
                    ticket,
                ),
            )

            if cursor.rowcount == 0:

                cursor.execute(
                    """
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
                        time,
                        exit_price,
                        profit,
                        opened_at,
                        closed_at
                    )

                    VALUES
                    (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?
                    )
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
                        record["time"],
                        record["exit_price"],
                        record["profit"],
                        record["opened_at"],
                        record["closed_at"],
                    ),
                )

            connection.commit()

        finally:

            connection.close()

        return record

    # ========================================================
    # GET ALL
    # ========================================================

    def get_all_trades(
        self,
    ) -> list[dict[str, Any]]:
        """
        Return all persisted trades.

        Newest database records are returned first.
        """

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    ticket,
                    symbol,
                    direction,
                    entry,
                    stop_loss,
                    take_profit,
                    lot_size,
                    status,
                    time,
                    exit_price,
                    profit,
                    opened_at,
                    closed_at

                FROM trades

                ORDER BY id DESC
                """
            )

            rows = cursor.fetchall()

        finally:

            connection.close()

        trades = []

        for row in rows:

            trades.append(
                {
                    "ticket": row["ticket"],
                    "symbol": row["symbol"],
                    "direction": row["direction"],
                    "entry": row["entry"],
                    "stop_loss": row["stop_loss"],
                    "take_profit": row["take_profit"],
                    "lot_size": row["lot_size"],
                    "status": row["status"],
                    "time": row["time"],
                    "exit_price": row["exit_price"],
                    "profit": row["profit"],
                    "opened_at": row["opened_at"],
                    "closed_at": row["closed_at"],
                }
            )

        return trades

    # ========================================================
    # GET ONE
    # ========================================================

    def get_trade(
        self,
        ticket: str,
    ) -> dict[str, Any] | None:
        """
        Return one trade by ticket.
        """

        if ticket is None:
            return None

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    ticket,
                    symbol,
                    direction,
                    entry,
                    stop_loss,
                    take_profit,
                    lot_size,
                    status,
                    time,
                    exit_price,
                    profit,
                    opened_at,
                    closed_at

                FROM trades

                WHERE ticket = ?

                LIMIT 1
                """,
                (
                    str(ticket),
                ),
            )

            row = cursor.fetchone()

        finally:

            connection.close()

        if row is None:
            return None

        return {
            "ticket": row["ticket"],
            "symbol": row["symbol"],
            "direction": row["direction"],
            "entry": row["entry"],
            "stop_loss": row["stop_loss"],
            "take_profit": row["take_profit"],
            "lot_size": row["lot_size"],
            "status": row["status"],
            "time": row["time"],
            "exit_price": row["exit_price"],
            "profit": row["profit"],
            "opened_at": row["opened_at"],
            "closed_at": row["closed_at"],
        }

    # ========================================================
    # COUNT
    # ========================================================

    def count_trades(self) -> int:
        """
        Return the number of logical trades.
        """

        connection = self.get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM trades
                """
            )

            count = cursor.fetchone()[0]

        finally:

            connection.close()

        return int(count)