from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Position:
    pair: str
    direction: str
    quantity: float
    entry_price: float
    current_price: float
    stop_loss: float | None = None
    take_profit: float | None = None

    @property
    def unrealized_pnl(self) -> float:
        if self.direction.upper() == "BUY":
            return (self.current_price - self.entry_price) * self.quantity

        return (self.entry_price - self.current_price) * self.quantity


@dataclass
class DemoAccount:
    account_id: str
    starting_balance: float = 10_000.0

    balance: float = field(init=False)
    positions: Dict[str, Position] = field(default_factory=dict)
    trade_history: List[dict] = field(default_factory=list)

    def __post_init__(self):
        self.balance = self.starting_balance

    @property
    def unrealized_pnl(self) -> float:
        return sum(
            position.unrealized_pnl
            for position in self.positions.values()
        )

    @property
    def equity(self) -> float:
        return self.balance + self.unrealized_pnl

    def summary(self) -> dict:
        return {
            "account_id": self.account_id,
            "balance": round(self.balance, 2),
            "equity": round(self.equity, 2),
            "unrealized_pnl": round(self.unrealized_pnl, 2),
            "open_positions": len(self.positions),
            "trade_count": len(self.trade_history),
        }