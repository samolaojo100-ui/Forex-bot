"""
TrendGuard AI — Broker Settings

Stores non-secret broker configuration.

Secrets remain in environment variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


# ============================================================
# BROKER PROFILE
# ============================================================

@dataclass
class BrokerProfile:

    name: str

    platform: str

    server: str

    terminal_path: str

    account_login: int | None

    account_currency: str

    enabled: bool


# ============================================================
# LOAD PROFILE
# ============================================================

def load_broker_profile() -> BrokerProfile:

    login_raw = os.getenv(
        "MT5_LOGIN",
        "",
    ).strip()

    login = None

    if login_raw:

        try:

            login = int(
                login_raw
            )

        except ValueError:

            raise ValueError(
                "MT5_LOGIN must contain only numbers."
            )

    return BrokerProfile(

        name=os.getenv(
            "BROKER_NAME",
            "Headway",
        ),

        platform=os.getenv(
            "BROKER_PLATFORM",
            "MetaTrader 5",
        ),

        server=os.getenv(
            "MT5_SERVER",
            "",
        ).strip(),

        terminal_path=os.getenv(
            "MT5_TERMINAL_PATH",
            "",
        ).strip(),

        account_login=login,

        account_currency=os.getenv(
            "ACCOUNT_CURRENCY",
            "USD",
        ).strip().upper(),

        enabled=os.getenv(
            "BROKER_ENABLED",
            "true",
        ).strip().lower()
        in (
            "1",
            "true",
            "yes",
            "on",
        ),
    )


# ============================================================
# VALIDATION
# ============================================================

def validate_broker_profile(
    profile: BrokerProfile,
) -> tuple[bool, list[str]]:

    errors: list[str] = []

    if not profile.server:

        errors.append(
            "MT5_SERVER is not configured."
        )

    if profile.account_login is None:

        errors.append(
            "MT5_LOGIN is not configured."
        )

    if not profile.account_currency:

        errors.append(
            "ACCOUNT_CURRENCY is missing."
        )

    if not profile.enabled:

        errors.append(
            "Broker integration is disabled."
        )

    return (
        len(errors) == 0,
        errors,
    )


# ============================================================
# DISPLAY
# ============================================================

def describe_broker(
    profile: BrokerProfile,
) -> str:

    login = (
        str(profile.account_login)
        if profile.account_login is not None
        else "NOT SET"
    )

    return (
        f"Broker={profile.name} | "
        f"Platform={profile.platform} | "
        f"Server={profile.server or 'NOT SET'} | "
        f"Login={login} | "
        f"Currency={profile.account_currency}"
    )


if __name__ == "__main__":

    profile = load_broker_profile()

    valid, errors = (
        validate_broker_profile(
            profile
        )
    )

    print(
        describe_broker(
            profile
        )
    )

    print(
        "Valid:",
        valid,
    )

    if errors:

        print(
            "Errors:"
        )

        for error in errors:

            print(
                " -",
                error,
            )