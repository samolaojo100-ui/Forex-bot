"""
TrendGuard AI — Trading Mode Test

This tests routing only.

No MT5 order is placed.
"""

from __future__ import annotations

from trading_mode import (
    AUTOMATIC_EXECUTION_ENABLED,
    describe_mode,
    get_mode_config,
)


class FakeSafetyResult:

    passed = True

    reason = ""


def main():

    print("=" * 70)
    print("TRENDGUARD TRADING MODE TEST")
    print("=" * 70)

    print(
        "Automatic execution hard switch:",
        AUTOMATIC_EXECUTION_ENABLED,
    )

    print()

    config = get_mode_config()

    print(
        "Current mode:",
        config.mode.value,
    )

    print(
        "Execution enabled:",
        config.execution_enabled,
    )

    print(
        "Description:",
        config.description,
    )

    print()

    print(
        describe_mode()
    )

    print()

    # --------------------------------------------------------
    # Routing
    # --------------------------------------------------------

    from trading_mode import (
        route_validated_signal,
    )

    result = route_validated_signal(
        signal=None,
        safety_result=FakeSafetyResult(),
    )

    print(
        "Routing result:"
    )

    for key, value in result.items():

        print(
            f"{key}: {value}"
        )

    print()

    print(
        "⚠️ NO MT5 ORDER WAS SENT."
    )

    print("=" * 70)


if __name__ == "__main__":

    main()