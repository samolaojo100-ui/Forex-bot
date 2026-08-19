from execution.risk_manager import RiskManager
from execution.account_manager import AccountManager


def test_account(
    balance: float,
    stop_loss_pips: float,
    risk_percent: float = 1.0,
):

    account = AccountManager(
        user_id="samuel",
        starting_balance=balance,
    )

    risk = RiskManager(
        account=account,
        risk_percent=risk_percent,
        max_drawdown_percent=5,
        max_trades_per_day=3,

        # Temporary generic forex broker settings.
        # These will eventually come from MT5.
        volume_min=0.01,
        volume_max=100.0,
        volume_step=0.01,
    )

    print()
    print("=" * 60)
    print(
        f"ACCOUNT: ${balance:.2f}"
    )
    print("=" * 60)

    print(
        "Balance status:",
        account.get_balance_status(),
    )

    print(
        "Risk amount:",
        risk.calculate_risk_amount(),
    )

    print(
        "Raw lot size:",
        risk.calculate_raw_lot_size(
            stop_loss_pips
        ),
    )

    print(
        "Executable lot size:",
        risk.calculate_lot_size(
            stop_loss_pips
        ),
    )

    print(
        "Position details:",
        risk.calculate_position_details(
            stop_loss_pips
        ),
    )

    print(
        "Trading check:",
        risk.can_continue_trading(),
    )

    print(
        "Risk summary:",
        risk.get_risk_summary(
            stop_loss_pips
        ),
    )


# ============================================================
# TEST ACCOUNTS
# ============================================================

test_account(
    balance=10,
    stop_loss_pips=20,
)

test_account(
    balance=20,
    stop_loss_pips=20,
)

test_account(
    balance=30,
    stop_loss_pips=20,
)

test_account(
    balance=100,
    stop_loss_pips=20,
)