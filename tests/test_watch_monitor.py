import ast
import asyncio
from types import SimpleNamespace

import setup_watcher
import watch_monitor


def signal(pair="EUR/USD", confidence=70.0, direction="BUY"):
    return SimpleNamespace(
        pair=pair,
        confidence=confidence,
        direction=direction,
    )


def setup_function():
    setup_watcher.reset_setups()


def teardown_function():
    setup_watcher.reset_setups()


def test_get_watched_pairs():
    setup_watcher.update_from_signal(
        signal("EUR/USD", 65)
    )

    setup_watcher.update_from_signal(
        signal("GBP/USD", 65)
    )

    pairs = watch_monitor.get_watched_pairs()

    assert pairs == ["EUR/USD", "GBP/USD"]


def test_watch_to_qualified_notifies_once(monkeypatch):
    setup_watcher.update_from_signal(
        signal(confidence=70)
    )

    async def fake_fetch(pairs):
        return {
            "EUR/USD": {
                "15min": [],
                "1h": [],
                "4h": [],
                "1day": [],
            }
        }

    async def fake_analyze(pair, tf_data, balance):
        return signal(
            pair=pair,
            confidence=80,
        )

    notifications = []

    async def callback(sig):
        notifications.append(sig)

    monkeypatch.setattr(
        watch_monitor,
        "fetch_multiple_pairs",
        fake_fetch,
    )

    monkeypatch.setattr(
        watch_monitor,
        "analyze_pair",
        fake_analyze,
    )

    result = asyncio.run(
        watch_monitor.monitor_watched_setups(
            balance=1000,
            notification_callback=callback,
        )
    )

    assert len(result) == 1
    assert len(notifications) == 1

    setup = setup_watcher.get_setup("EUR/USD")

    assert setup.status == setup_watcher.STATUS_QUALIFIED
    assert setup.notification_sent is True


def test_duplicate_notification_is_prevented(monkeypatch):
    setup_watcher.update_from_signal(
        signal(confidence=70)
    )

    async def fake_fetch(pairs):
        return {
            "EUR/USD": {
                "15min": [],
                "1h": [],
                "4h": [],
                "1day": [],
            }
        }

    async def fake_analyze(pair, tf_data, balance):
        return signal(
            pair=pair,
            confidence=80,
        )

    notifications = []

    async def callback(sig):
        notifications.append(sig)

    monkeypatch.setattr(
        watch_monitor,
        "fetch_multiple_pairs",
        fake_fetch,
    )

    monkeypatch.setattr(
        watch_monitor,
        "analyze_pair",
        fake_analyze,
    )

    asyncio.run(
        watch_monitor.monitor_watched_setups(
            balance=1000,
            notification_callback=callback,
        )
    )

    # The setup is now QUALIFIED, therefore it is no longer
    # returned by get_watched_setups().
    asyncio.run(
        watch_monitor.monitor_watched_setups(
            balance=1000,
            notification_callback=callback,
        )
    )

    assert len(notifications) == 1


def test_failed_notification_can_retry(monkeypatch):
    setup_watcher.update_from_signal(
        signal(confidence=70)
    )

    async def fake_fetch(pairs):
        return {
            "EUR/USD": {
                "15min": [],
                "1h": [],
                "4h": [],
                "1day": [],
            }
        }

    async def fake_analyze(pair, tf_data, balance):
        return signal(
            pair=pair,
            confidence=80,
        )

    calls = []

    async def callback(sig):
        calls.append(sig)

        if len(calls) == 1:
            raise RuntimeError(
                "temporary notification failure"
            )

    monkeypatch.setattr(
        watch_monitor,
        "fetch_multiple_pairs",
        fake_fetch,
    )

    monkeypatch.setattr(
        watch_monitor,
        "analyze_pair",
        fake_analyze,
    )

    asyncio.run(
        watch_monitor.monitor_watched_setups(
            balance=1000,
            notification_callback=callback,
        )
    )

    assert len(calls) == 1

    setup = setup_watcher.get_setup("EUR/USD")

    assert setup.notification_sent is False


def test_no_callback_does_not_mark_notification_sent(
    monkeypatch,
):
    setup_watcher.update_from_signal(
        signal(confidence=70)
    )

    async def fake_fetch(pairs):
        return {
            "EUR/USD": {
                "15min": [],
                "1h": [],
                "4h": [],
                "1day": [],
            }
        }

    async def fake_analyze(pair, tf_data, balance):
        return signal(
            pair=pair,
            confidence=80,
        )

    monkeypatch.setattr(
        watch_monitor,
        "fetch_multiple_pairs",
        fake_fetch,
    )

    monkeypatch.setattr(
        watch_monitor,
        "analyze_pair",
        fake_analyze,
    )

    asyncio.run(
        watch_monitor.monitor_watched_setups(
            balance=1000
        )
    )

    setup = setup_watcher.get_setup("EUR/USD")

    assert setup.notification_sent is False


def test_monitor_source_has_no_order_send_call():
    with open(
        "watch_monitor.py",
        "r",
        encoding="utf-8-sig",
    ) as file:
        source = file.read()

    tree = ast.parse(source)

    order_send_calls = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func

            if (
                isinstance(func, ast.Attribute)
                and func.attr == "order_send"
            ):
                order_send_calls.append(node)

            elif (
                isinstance(func, ast.Name)
                and func.id == "order_send"
            ):
                order_send_calls.append(node)

    assert order_send_calls == []
