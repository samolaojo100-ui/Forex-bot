from execution.trade_models import Trade
from execution.executor import TradeExecutor


trade = Trade(
    symbol="GBPUSD",
    direction="BUY",
    entry=1.2700,
    stop_loss=1.2680,
    take_profit=1.2740,
    lot_size=0.01,
    risk_percent=1,
    confidence=90,
    reason="EMA + RSI confirmation",
    mode="AUTO"
)

from execution.trading_profile import TradingProfile


profile = TradingProfile(
    user_id="samuel",
    mode="AUTO",
    max_trades_per_day=3,
    risk_percent=1
)


executor = TradeExecutor()

result = executor.process_trade(trade, profile)

print(result)
print("Status:", result.status)
print("Ticket:", result.ticket)