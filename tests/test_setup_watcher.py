from types import SimpleNamespace

from setup_watcher import (
    STATUS_IGNORE,
    STATUS_WATCH,
    STATUS_QUALIFIED,
    reset_setups,
    update_from_signal,
    get_setup,
    can_send_notification,
    mark_notification_sent,
)


def make_signal(
    pair: str,
    confidence: float,
    direction: str = "BUY",
):

    return SimpleNamespace(
        pair=pair,
        confidence=confidence,
        direction=direction,
        invalidated=False,
        news_blocked=False,
        hard_invalidated=False,
        is_invalidated=False,
    )


def main():

    print("\n==============================")
    print("TEST 1 — IGNORE")
    print("==============================")

    reset_setups()

    signal = make_signal(
        "EUR/USD",
        50,
    )

    setup, previous = update_from_signal(
        signal
    )

    print(
        "Previous:",
        previous,
    )

    print(
        "Current:",
        setup.status,
    )

    assert (
        setup.status
        == STATUS_IGNORE
    )


    print("\n==============================")
    print("TEST 2 — WATCH")
    print("==============================")

    reset_setups()

    signal = make_signal(
        "EUR/USD",
        65,
    )

    setup, previous = update_from_signal(
        signal
    )

    print(
        "Previous:",
        previous,
    )

    print(
        "Current:",
        setup.status,
    )

    assert (
        setup.status
        == STATUS_WATCH
    )


    print("\n==============================")
    print("TEST 3 — WATCH TO QUALIFIED")
    print("==============================")

    signal = make_signal(
        "EUR/USD",
        80,
    )

    setup, previous = update_from_signal(
        signal
    )

    print(
        "Previous:",
        previous,
    )

    print(
        "Current:",
        setup.status,
    )

    print(
        "Can notify:",
        can_send_notification(
            "EUR/USD"
        ),
    )

    assert (
        previous
        == STATUS_WATCH
    )

    assert (
        setup.status
        == STATUS_QUALIFIED
    )

    assert can_send_notification(
        "EUR/USD"
    )

    mark_notification_sent(
        "EUR/USD"
    )

    print(
        "Notification marked sent:",
        get_setup(
            "EUR/USD"
        ).notification_sent,
    )


    print("\n==============================")
    print("TEST 4 — STILL QUALIFIED")
    print("==============================")

    signal = make_signal(
        "EUR/USD",
        85,
    )

    setup, previous = update_from_signal(
        signal
    )

    print(
        "Previous:",
        previous,
    )

    print(
        "Current:",
        setup.status,
    )

    print(
        "Can notify:",
        can_send_notification(
            "EUR/USD"
        ),
    )

    assert (
        previous
        == STATUS_QUALIFIED
    )

    assert (
        setup.status
        == STATUS_QUALIFIED
    )

    assert not can_send_notification(
        "EUR/USD"
    )


    print("\n==============================")
    print("ALL TESTS PASSED")
    print("==============================")


if __name__ == "__main__":

    main()