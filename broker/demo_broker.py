from typing import Optional

from .demo_account import DemoAccount, Position


class DemoBroker:
    """
    Simulated broker for testing the trading system.

    This broker never sends orders to a real market.
    """

    def __init__(self, account: DemoAccount):
        self.account = account

    def get_account(self) -> dict:
        return self.account.summary()

    def get_positions(self) -> list[dict]:
        return [
            {
                "pair": position.pair,
                "direction": position.direction,
                "quantity": position.quantity,
                "entry_price": position.entry_price,
                "current_price": position.current_price,
                "stop_loss": position.stop_loss,
                "take_profit": position.take_profit,
                "unrealized_pnl": round(position.unrealized_pnl, 2),
            }
            for position in self.account.positions.values()
        ]

    def open_position(
        self,
        pair: str,
        direction: str,
        quantity: float,
        entry_price: float,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> Position:

        pair = pair.upper()
        direction = direction.upper()

        if direction not in {"BUY", "SELL"}:
            raise ValueError("direction must be BUY or SELL")

        if quantity <= 0:
            raise ValueError("quantity must be greater than zero")

        if entry_price <= 0:
            raise ValueError("entry_price must be greater than zero")

        if pair in self.account.positions:
            raise ValueError(f"Position already exists for {pair}")

        position = Position(
            pair=pair,
            direction=direction,
            quantity=quantity,
            entry_price=entry_price,
            current_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
        )

        self.account.positions[pair] = position

        return position

    def update_price(self, pair: str, current_price: float) -> Position:
        pair = pair.upper()

        if current_price <= 0:
            raise ValueError("current_price must be greater than zero")

        position = self.account.positions.get(pair)

        if position is None:
            raise ValueError(f"No open position for {pair}")

        position.current_price = current_price

        return position

    def close_position(self, pair: str) -> dict:
        pair = pair.upper()

        position = self.account.positions.get(pair)

        if position is None:
            raise ValueError(f"No open position for {pair}")

        pnl = position.unrealized_pnl

        self.account.balance += pnl

        trade = {
            "pair": position.pair,
            "direction": position.direction,
            "quantity": position.quantity,
            "entry_price": position.entry_price,
            "exit_price": position.current_price,
            "pnl": round(pnl, 2),
        }

        self.account.trade_history.append(trade)

        del self.account.positions[pair]

        return trade