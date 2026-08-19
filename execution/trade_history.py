"""
Trade History System for TrendGuard AI.

Maintains an in-memory representation of trades while
persisting each trade through TradeDatabase.

A trade ticket identifies one logical trade.
"""

from __future__ import annotations

from datetime import datetime, timezone

from execution.trade_database import TradeDatabase


class TradeHistory:

    def __init__(
        self,
        database: TradeDatabase | None = None,
    ) -> None:

        self.database = (
            database
            if database is not None
            else TradeDatabase()
        )

        self.trades = (
            self.database.get_all_trades()
        )

    # ========================================================
    # ADD / UPDATE TRADE
    # ========================================================

    def add_trade(
        self,
        trade,
    ) -> dict:

        record = self._trade_to_record(
            trade
        )

        ticket = record["ticket"]

        # ----------------------------------------------------
        # Update existing in-memory record.
        # ----------------------------------------------------

        existing_index = None

        for index, existing in enumerate(
            self.trades
        ):

            if str(
                existing.get("ticket")
            ) == str(ticket):

                existing_index = index

                break

        if existing_index is None:

            self.trades.append(
                record
            )

        else:

            self.trades[
                existing_index
            ] = record

        # ----------------------------------------------------
        # Persist.
        # ----------------------------------------------------

        self.database.save_trade(
            record
        )

        return record

    # ========================================================
    # SAVE TRADE
    # ========================================================

    def save_trade(
        self,
        trade,
    ) -> dict:

        return self.add_trade(
            trade
        )

    # ========================================================
    # CONVERT
    # ========================================================

    def _trade_to_record(
        self,
        trade,
    ) -> dict:

        if trade is None:

            raise ValueError(
                "Trade cannot be None."
            )

        ticket = getattr(
            trade,
            "ticket",
            None,
        )

        if ticket is None:

            raise ValueError(
                "Trade must have a ticket before "
                "being saved to history."
            )

        return {

            "ticket": str(
                ticket
            ),

            "symbol": str(
                getattr(
                    trade,
                    "symbol",
                    "",
                )
            ),

            "direction": str(
                getattr(
                    trade,
                    "direction",
                    "",
                )
            ),

            "entry": float(
                getattr(
                    trade,
                    "entry",
                    0,
                )
            ),

            "stop_loss": float(
                getattr(
                    trade,
                    "stop_loss",
                    0,
                )
            ),

            "take_profit": float(
                getattr(
                    trade,
                    "take_profit",
                    0,
                )
            ),

            "lot_size": float(
                getattr(
                    trade,
                    "lot_size",
                    0,
                )
            ),

            "status": str(
                getattr(
                    trade,
                    "status",
                    "",
                )
            ),

            "time": self._get_time(
                trade
            ),

            # ------------------------------------------------
            # Lifecycle fields
            # ------------------------------------------------

            "exit_price": (
                float(trade.exit_price)
                if getattr(
                    trade,
                    "exit_price",
                    None,
                ) is not None
                else None
            ),

            "profit": float(
                getattr(
                    trade,
                    "profit",
                    0.0,
                )
            ),

            "opened_at": self._datetime_to_string(
                getattr(
                    trade,
                    "opened_at",
                    None,
                )
            ),

            "closed_at": self._datetime_to_string(
                getattr(
                    trade,
                    "closed_at",
                    None,
                )
            ),
        }

    # ========================================================
    # TIME
    # ========================================================

    def _get_time(
        self,
        trade,
    ) -> str:

        opened_at = getattr(
            trade,
            "opened_at",
            None,
        )

        if opened_at is not None:

            return opened_at.isoformat()

        return datetime.now(
            timezone.utc
        ).isoformat()

    # ========================================================
    # DATETIME SERIALIZATION
    # ========================================================

    def _datetime_to_string(
        self,
        value,
    ) -> str | None:

        if value is None:

            return None

        if isinstance(
            value,
            datetime,
        ):

            return value.isoformat()

        return str(
            value
        )

    # ========================================================
    # READ
    # ========================================================

    def get_all_trades(self):

        return list(
            self.trades
        )

    def get_trade(
        self,
        ticket,
    ):

        for trade in self.trades:

            if str(
                trade.get("ticket")
            ) == str(ticket):

                return dict(
                    trade
                )

        return None

    # ========================================================
    # COUNT
    # ========================================================

    def get_trade_count(self):

        return len(
            self.trades
        )