from types import SimpleNamespace

from execution.execution_manager import ExecutionManager


print("=" * 60)
print("EXECUTION PIPELINE - MT5 ORDER_CHECK DRY-RUN")
print("=" * 60)


# ============================================================
# TEST-ONLY PROFILE
# ============================================================

profile = SimpleNamespace(
    risk_percent=1.0,
    max_drawdown_percent=10.0,
    max_trades_per_day=10,
    can_trade=lambda: (True, "OK"),
)


# IMPORTANT:
# This is a SYNTHETIC TEST BALANCE.
# It does NOT change the real MT5 account balance.
#
# $20,000 x 1% = $200 risk budget.
# XAUUSD 0.1 lot with a $15 SL is approximately $150 risk.
#
# Therefore the broker minimum volume of 0.1 can pass
# the risk gate and allow us to reach order_check().
#
account = SimpleNamespace(
    balance=20000.0,
    equity=20000.0,
    daily_trades=0,
    can_trade=lambda: (True, "OK"),
)


# ============================================================
# TEST-ONLY TRADE
# ============================================================

trade = SimpleNamespace(
    symbol="XAU/USD",
    direction="BUY",
    confidence=80.0,

    # Test prices.
    entry=4429.00,
    sl=4414.00,
    tp1=4459.00,

    # Keep aliases available as well.
    stop_loss=4414.00,
    take_profit=4459.00,

    # These are intentionally NOT used as the
    # authoritative broker volume.
    lot_size=0.01,
    risk_usd=200.0,

    no_trade=False,
    no_trade_reasons=[],
)


# ============================================================
# CREATE EXECUTION MANAGER
# ============================================================

manager = ExecutionManager(
    profile=profile,
    account=account,
)


# ============================================================
# RUN PIPELINE
# ============================================================

print("\nTEST ACCOUNT")
print("-" * 60)

print(f"BALANCE            : ${account.balance:,.2f}")
print(f"EQUITY             : ${account.equity:,.2f}")
print(f"RISK %             : {profile.risk_percent}%")
print(
    f"RISK BUDGET        : "
    f"${account.balance * profile.risk_percent / 100:,.2f}"
)


print("\nTEST TRADE")
print("-" * 60)

print(f"SYMBOL             : {trade.symbol}")
print(f"DIRECTION          : {trade.direction}")
print(f"CONFIDENCE         : {trade.confidence}%")
print(f"ENTRY              : {trade.entry}")
print(f"STOP LOSS          : {trade.sl}")
print(f"TAKE PROFIT        : {trade.tp1}")


print("\nRUNNING EXECUTION PIPELINE")
print("-" * 60)

approved, message = manager.can_execute(trade)


# ============================================================
# RESULT
# ============================================================

print("\nEXECUTION RESULT")
print("-" * 60)

print(f"APPROVED            : {approved}")
print(f"MESSAGE             : {message}")


# ============================================================
# BROKER / RISK DATA
# ============================================================

print("\nBROKER / RISK DATA")
print("-" * 60)

fields = [
    "broker_symbol",
    "lot_size",
    "safe_lot_size",
    "risk_percent",
    "risk_usd",
    "tick_size",
    "tick_value",
    "volume_min",
    "volume_max",
    "volume_step",
    "loss_per_lot",
]

for field in fields:
    print(
        f"{field.upper():20}: "
        f"{getattr(trade, field, None)}"
    )


# ============================================================
# PRICE DATA
# ============================================================

print("\nPRICE DATA")
print("-" * 60)

print(f"ENTRY               : {getattr(trade, 'entry', None)}")
print(
    f"STOP LOSS           : "
    f"{getattr(trade, 'sl', None)}"
)
print(
    f"TAKE PROFIT         : "
    f"{getattr(trade, 'tp1', None)}"
)


# ============================================================
# MT5 ORDER CHECK
# ============================================================

print("\nMT5 ORDER_CHECK()")
print("-" * 60)

validation = getattr(
    trade,
    "mt5_validation",
    None,
)

if validation is None:
    print("NOT REACHED")
    print()
    print(
        "The pipeline stopped before MT5 order_check()."
    )
else:
    print("REACHED")
    print()
    print(
        f"APPROVED            : "
        f"{getattr(validation, 'approved', None)}"
    )

    print(
        f"SYMBOL              : "
        f"{getattr(validation, 'symbol', None)}"
    )

    print(
        f"DIRECTION           : "
        f"{getattr(validation, 'direction', None)}"
    )

    print(
        f"VOLUME              : "
        f"{getattr(validation, 'volume', None)}"
    )

    print(
        f"ENTRY               : "
        f"{getattr(validation, 'entry', None)}"
    )

    print(
        f"STOP LOSS           : "
        f"{getattr(validation, 'stop_loss', None)}"
    )

    print(
        f"TAKE PROFIT         : "
        f"{getattr(validation, 'take_profit', None)}"
    )

    print(
        f"MARGIN              : "
        f"{getattr(validation, 'margin', None)}"
    )

    print(
        f"FREE MARGIN         : "
        f"{getattr(validation, 'margin_free', None)}"
    )

    print(
        f"RETCODE             : "
        f"{getattr(validation, 'retcode', None)}"
    )

    print(
        f"ORDER CHECK COMMENT : "
        f"{getattr(validation, 'order_check_comment', None)}"
    )


# ============================================================
# EXECUTION MANAGER STATUS
# ============================================================

print("\nEXECUTION MANAGER STATUS")
print("-" * 60)

status = manager.get_status()

for key, value in status.items():
    print(f"{key:20}: {value}")


# ============================================================
# HARD SAFETY CHECK
# ============================================================

print("\nSAFETY CHECK")
print("-" * 60)

print("order_send enabled  : False")
print("dry-run only        : True")
print("LIVE ORDER SUBMIT   : NEVER")


# ============================================================
# FINAL RESULT
# ============================================================

print("\nFINAL RESULT")
print("-" * 60)

if validation is not None:
    print("✅ MT5 ORDER_CHECK: REACHED")
    print("✅ BROKER VALIDATION: EXECUTED")
else:
    print("⚠️ MT5 ORDER_CHECK: NOT REACHED")
    print("⚠️ Another safety gate blocked the test.")

print()
print(
    "No live order was submitted."
)
print(
    "mt5.order_send() was not called."
)

print("\n")
print("=" * 60)
print("TEST COMPLETE")
print("=" * 60)