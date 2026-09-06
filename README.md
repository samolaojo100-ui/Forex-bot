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
> Live autonomous order placement is intentionally disabled.
>
> The current system may perform market analysis, risk validation, broker validation, and MT5 `order_check()` validation, but it does **not** submit live orders through `MetaTrader5.order_send()`.

---

# Table of Contents

1. [Project Overview](#project-overview)
2. [Current Project Status](#current-project-status)
3. [What TrendCraft AI Does](#what-trendcraft-ai-does)
4. [Core System Architecture](#core-system-architecture)
5. [System Data Flow](#system-data-flow)
6. [Signal Generation](#signal-generation)
7. [Technical Indicators](#technical-indicators)
8. [Multi-Timeframe Analysis](#multi-timeframe-analysis)
9. [Confidence Scoring](#confidence-scoring)
10. [Signal Lifecycle](#signal-lifecycle)
11. [WATCH Monitoring](#watch-monitoring)
12. [QUALIFIED Signals](#qualified-signals)
13. [Risk Management](#risk-management)
14. [Broker-Aware Position Sizing](#broker-aware-position-sizing)
15. [MetaTrader 5 Validation](#metatrader-5-validation)
16. [Execution Validation Pipeline](#execution-validation-pipeline)
17. [Live Execution Safety Boundary](#live-execution-safety-boundary)
18. [Market Sessions](#market-sessions)
19. [Supported Markets](#supported-markets)
20. [Telegram Bot](#telegram-bot)
21. [FastAPI Backend](#fastapi-backend)
22. [React/Vite Dashboard](#reactvite-dashboard)
23. [PostgreSQL Database](#postgresql-database)
24. [Scheduler](#scheduler)
25. [Outcome Monitoring](#outcome-monitoring)
26. [Project Structure](#project-structure)
27. [Module Responsibilities](#module-responsibilities)
28. [Installation Requirements](#installation-requirements)
29. [Python Installation](#python-installation)
30. [Frontend Installation](#frontend-installation)
31. [Environment Variables](#environment-variables)
32. [Running TrendCraft AI](#running-trendcraft-ai)
33. [Running the FastAPI API](#running-the-fastapi-api)
34. [Running the Frontend](#running-the-frontend)
35. [Building the Frontend](#building-the-frontend)
36. [Testing](#testing)
37. [Negative-Path Testing](#negative-path-testing)
38. [Database Configuration](#database-configuration)
39. [Railway Deployment](#railway-deployment)
40. [Vercel Frontend Deployment](#vercel-frontend-deployment)
41. [Security](#security)
42. [Credential Management](#credential-management)
43. [Known Limitations](#known-limitations)
44. [Technical Debt](#technical-debt)
45. [Production Readiness Checklist](#production-readiness-checklist)
46. [Future Development](#future-development)
47. [Development Philosophy](#development-philosophy)
48. [Disclaimer](#disclaimer)

---

# Project Overview

TrendCraft AI is designed as a layered market-analysis and validation system.

The fundamental architecture separates:

```text
MARKET DATA
     ↓
ANALYSIS
     ↓
SIGNAL GENERATION
     ↓
SETUP CLASSIFICATION
     ↓
RISK VALIDATION
     ↓
BROKER VALIDATION
     ↓
MT5 ORDER VALIDATION
     ↓
NOTIFICATION
     ↓
PERSISTENCE
     ↓
API
     ↓
DASHBOARD


                         ┌──────────────────────┐
                         │    MARKET DATA       │
                         │ Twelve Data / MT5    │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │   data_fetcher.py    │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │   signal_engine.py   │
                         │                      │
                         │ Indicators           │
                         │ MTF Analysis         │
                         │ Market Regime        │
                         │ Support/Resistance   │
                         │ Confidence            │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │  setup_watcher.py    │
                         │                      │
                         │ IGNORE               │
                         │ WATCH                │
                         │ QUALIFIED            │
                         │ INVALIDATED          │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │     scheduler.py     │
                         │                      │
                         │ Discovery            │
                         │ WATCH Monitoring     │
                         │ Outcome Monitoring   │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ ExecutionManager     │
                         └──────────┬───────────┘
                                    │
                ┌───────────────────┼───────────────────┐
                │                   │                   │
                ▼                   ▼                   ▼
       ┌────────────────┐  ┌────────────────┐  ┌────────────────┐
       │  RiskManager   │  │ TradingProfile │  │ AccountManager │
       └────────────────┘  └────────────────┘  └────────────────┘
                │                   │                   │
                └───────────────────┼───────────────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ MT5BrokerValidator   │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │    order_check()     │
                         └──────────┬───────────┘
                                    │
                                    ▼
                          Manual / Safe Delivery
                                    │
                       ┌────────────┴────────────┐
                       │                         │
                       ▼                         ▼
                ┌─────────────┐          ┌──────────────┐
                │  Telegram   │          │ PostgreSQL   │
                └─────────────┘          └──────┬───────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │   FastAPI   │
                                         └──────┬──────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │ React/Vite  │
                                         │  Dashboard  │
                                         └─────────────┘



                                         Market Data
    ↓
Data Normalization
    ↓
Technical Indicators
    ↓
Multi-Timeframe Analysis
    ↓
Market Regime
    ↓
Support / Resistance
    ↓
Signal Direction
    ↓
Confidence Calculation
    ↓
No-Trade Evaluation
    ↓
Setup Classification
    ↓
IGNORE / WATCH / QUALIFIED
    ↓
Risk Validation
    ↓
Account Validation
    ↓
Broker Metadata
    ↓
Position Sizing
    ↓
Margin Validation
    ↓
MT5 order_check()
    ↓
Signal Notification
    ↓
Database Persistence
    ↓
API
    ↓
Dashboard
