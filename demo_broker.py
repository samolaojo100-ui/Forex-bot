from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4


@dataclass
class DemoPosition:
    id: str
    pair: str
    direction: str
    volume: float
    entry_price: float
    current_price: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    opened_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    unrealized_pnl: float = 0.0
    status: str = "OPEN"


class DemoBroker:
    """
    Local paper-trading broker.

    This does NOT connect to a real broker.
    It only simulates account and position behavior.
    """

    def __init__(self, starting_balance: float = 10.0):
        if starting_balance <= 0:
            raise ValueError("Starting balance must be greater than zero.")

        self.starting_balance = float(starting_balance)
        self.balance = float(starting_balance)

        self.positions: dict[str, DemoPosition] = {}
        self.closed_positions: list[DemoPosition] = []

    def account(self) -> dict:
        equity = self.balance + sum(
            position.unrealized_pnl
            for position in self.positions.values()
            if position.status == "OPEN"
        )

        return {
            "starting_balance": round(self.starting_balance, 2),
            "balance": round(self.balance, 2),
            "equity": round(equity, 2),
            "open_positions": len(self.positions),
        }

    def open_position(
        self,
        pair: str,
        direction: str,
        volume: float,
        price: float,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> DemoPosition:

        direction = direction.upper()

        if direction not in {"BUY", "SELL"}:
            raise ValueError("Direction must be BUY or SELL.")

        if volume <= 0:
            raise ValueError("Volume must be greater than zero.")

        if price <= 0:
            raise ValueError("Price must be greater than zero.")

        position = DemoPosition(
            id=str(uuid4()),
            pair=pair,
            direction=direction,
            volume=float(volume),
            entry_price=float(price),
            current_price=float(price),
            stop_loss=stop_loss,
            take_profit=take_profit,
        )

        self.positions[position.id] = position

        return position

    def update_price(self, pair: str, price: float) -> list[DemoPosition]:
        """
        Update all open positions for a pair.

        This recalculates unrealized P/L and automatically closes
        positions when their simulated SL or TP is reached.
        """

        if price <= 0:
            raise ValueError("Price must be greater than zero.")

        affected = []

        for position in list(self.positions.values()):

            if position.pair != pair:
                continue

            if position.status != "OPEN":
                continue

            position.current_price = float(price)

            if position.direction == "BUY":
                price_difference = (
                    position.current_price - position.entry_price
                )
            else:
                price_difference = (
                    position.entry_price - position.current_price
                )

            position.unrealized_pnl = round(
                price_difference * position.volume,
                4,
            )

            affected.append(position)

            if self._stop_loss_hit(position):
                self.close_position(
                    position.id,
                    reason="STOP_LOSS",
                )

            elif self._take_profit_hit(position):
                self.close_position(
                    position.id,
                    reason="TAKE_PROFIT",
                )

        return affected

    def close_position(
        self,
        position_id: str,
        reason: str = "MANUAL",
    ) -> DemoPosition:

        position = self.positions.get(position_id)

        if position is None:
            raise ValueError("Position not found.")

        if position.status != "OPEN":
            raise ValueError("Position is already closed.")

        self.balance += position.unrealized_pnl

        position.status = "CLOSED"

        self.closed_positions.append(position)

        del self.positions[position_id]

        return position

    def _stop_loss_hit(self, position: DemoPosition) -> bool:

        if position.stop_loss is None:
            return False

        if position.direction == "BUY":
            return position.current_price <= position.stop_loss

        return position.current_price >= position.stop_loss

    def _take_profit_hit(self, position: DemoPosition) -> bool:

        if position.take_profit is None:
            return False

        if position.direction == "BUY":
            return position.current_price >= position.take_profit

        return position.current_price <= position.take_profit

    def open_positions(self) -> list[dict]:
        return [
            self._position_to_dict(position)
            for position in self.positions.values()
        ]

    def history(self) -> list[dict]:
        return [
            self._position_to_dict(position)
            for position in self.closed_positions
        ]

    @staticmethod
    def _position_to_dict(position: DemoPosition) -> dict:
        return {
            "id": position.id,
            "pair": position.pair,
            "direction": position.direction,
            "volume": position.volume,
            "entry_price": position.entry_price,
            "current_price": position.current_price,
            "stop_loss": position.stop_loss,
            "take_profit": position.take_profit,
            "unrealized_pnl": round(position.unrealized_pnl, 4),
            "opened_at": position.opened_at.isoformat(),
            "status": position.status,
        }


# One local demo account for development.
demo_broker = DemoBroker(starting_balance=10.0)