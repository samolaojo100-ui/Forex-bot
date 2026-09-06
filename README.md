# TrendCraft AI

**TrendCraft AI** is a modular AI-assisted market analysis, signal generation, setup monitoring, risk-validation, broker-validation, and trading-system development platform.

The project combines:

- Multi-timeframe market analysis
- Technical indicator confluence
- Market-regime detection
- Support and resistance analysis
- ATR-based volatility analysis
- Signal confidence scoring
- WATCH / QUALIFIED setup lifecycle management
- Risk management
- Broker-aware position sizing
- MetaTrader 5 broker validation
- MT5 `order_check()` dry-run validation
- Telegram signal delivery
- PostgreSQL persistence
- FastAPI backend
- React/Vite dashboard
- APScheduler background monitoring

> **Current execution status: CONTROLLED DRY-RUN / VALIDATION MVP**
>
> The current system may perform market analysis, risk validation, broker validation, and MT5 `order_check()` validation, but it does **not** submit live orders through `MetaTrader5.order_send()`.

---
