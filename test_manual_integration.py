"""
TrendGuard AI — Manual Integration Test

Tests:

    validated signal
        ↓
    MANUAL routing
        ↓
    Telegram delivery function

Uses a fake Telegram bot.

NO real Telegram message is sent.
NO MT5 order is sent.
"""

from __future__ import annotations

import asyncio

from manual_signal_delivery import (
    send_manual_signal,
)

from trading_mode import (
    route_validated_signal,
)


# ============================================================
# FAKE TELEGRAM BOT
# ============================================================

class FakeBot:

    def __init__(self):

        self.messages = []

    async def send_message(
        self,
        chat_id,
        text,
        parse_mode=None,
    ):

        self.messages.append(
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": parse_mode,
            }
        )

        print()
        print("=" * 70)
        print("FAKE TELEGRAM MESSAGE")
        print("=" * 70)

        print(
            f"chat_id: {chat_id}"
        )

        print(
            f"parse_mode: {parse_mode}"
        )

        print()

        print(text)

        print("=" * 70)


# ============================================================
# FAKE SIGNAL
# ============================================================

class FakeSignal:

    pair = "USD/CAD"

    direction = "BUY"

    confidence = 78.0

    confluence = 6

    entry = 1.39300

    sl = 1.39100

    tp1 = 1.39500

    tp2 = 1.39700

    tp3 = 1.39900


# ============================================================
# FAKE SAFETY RESULT
# ============================================================

class FakeSafetyResult:

    passed = True

    reason = ""

    risk_percent = 1.0

    risk_amount = 12.13

    quantity = 0.10

    notional = 13930.0

    estimated_margin = 13.94

    account_currency = "USD"


# ============================================================
# MAIN
# ============================================================

async def main():

    signal = FakeSignal()

    safety = FakeSafetyResult()

    bot = FakeBot()

    print()
    print("=" * 70)
    print("MANUAL INTEGRATION TEST")
    print("=" * 70)

    # ========================================================
    # 1. ROUTING
    # ========================================================

    route = route_validated_signal(
        signal,
        safety,
    )

    print()
    print("ROUTING RESULT")

    for key, value in route.items():

        print(
            f"{key}: {value}"
        )

    if route["action"] != "SEND_SIGNAL":

        raise RuntimeError(
            "Manual routing failed: "
            f"{route['action']}"
        )

    if route["mode"] != "MANUAL":

        raise RuntimeError(
            "Expected MANUAL mode."
        )

    if route["execution_enabled"]:

        raise RuntimeError(
            "Automatic execution must remain disabled."
        )

    # ========================================================
    # 2. FAKE TELEGRAM DELIVERY
    # ========================================================

    success = await send_manual_signal(
        bot=bot,
        chat_id=123456789,
        signal=signal,
        safety_result=safety,
    )

    if not success:

        raise RuntimeError(
            "Manual delivery function failed."
        )

    # ========================================================
    # 3. MESSAGE CAPTURE
    # ========================================================

    if not bot.messages:

        raise RuntimeError(
            "Fake bot captured no message."
        )

    message = bot.messages[0]["text"]

    # Case-insensitive validation.
    normalized = (
        message.lower()
    )

    required_strings = [
        "usd/cad",
        "buy",
        "78%",
        "entry:",
        "stop loss:",
        "tp1:",
        "tp2:",
        "tp3:",
        "manual mode",
        "risk validation passed",
        "mt5 order check passed",
    ]

    missing = []

    for required in required_strings:

        if required.lower() not in normalized:

            missing.append(
                required
            )

    if missing:

        raise RuntimeError(
            "Message missing required content: "
            + ", ".join(
                missing
            )
        )

    # ========================================================
    # 4. FINAL RESULT
    # ========================================================

    print()
    print("=" * 70)
    print("✅ MANUAL INTEGRATION TEST PASSED")
    print("=" * 70)

    print(
        "Routing: PASS"
    )

    print(
        "MANUAL mode: PASS"
    )

    print(
        "Execution disabled: PASS"
    )

    print(
        "Message generation: PASS"
    )

    print(
        "Fake Telegram delivery: PASS"
    )

    print(
        "Required fields: PASS"
    )

    print(
        "Real Telegram message: NO"
    )

    print(
        "MT5 order: NO"
    )

    print("=" * 70)


if __name__ == "__main__":

    asyncio.run(
        main()
    )