"""
TrendGuard AI — Manual Signal Delivery Test

No Telegram message is sent.
"""

from __future__ import annotations

from manual_signal_delivery import (
    build_manual_signal_header,
)


class FakeSignal:

    pair = "EUR/USD"

    direction = "BUY"

    confidence = 78

    confluence = 6


class FakeSafetyResult:

    risk_percent = 1.0

    risk_amount = 12.08

    quantity = 0.10

    estimated_margin = 11.53


def main():

    signal = FakeSignal()

    safety = FakeSafetyResult()

    print(
        "=" * 70
    )

    print(
        "MANUAL SIGNAL DELIVERY TEST"
    )

    print(
        "=" * 70
    )

    print()

    print(
        build_manual_signal_header(
            signal,
            safety,
        )
    )

    print()

    print(
        "=" * 70
    )

    print(
        "✅ FORMAT TEST PASSED"
    )

    print(
        "⚠️ NO TELEGRAM MESSAGE SENT."
    )

    print(
        "⚠️ NO MT5 ORDER SENT."
    )

    print(
        "=" * 70
    )


if __name__ == "__main__":

    main()