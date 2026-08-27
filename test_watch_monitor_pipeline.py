from __future__ import annotations

import ast
import inspect
from dataclasses import dataclass

import setup_watcher
import watch_monitor


@dataclass
class FakeSignal:
    pair: str = "ETH/USD"
    direction: str = "BUY"
    confidence: float = 82.0
    confluence: int = 6
    mtf_aligned: bool = True
    entry: float = 2442.72
    sl: float = 2400.18
    tp1: float = 2527.27
    no_trade: bool = False
    no_trade_reasons: list[str] | None = None

    def __post_init__(self):
        if self.no_trade_reasons is None:
            self.no_trade_reasons = []


@dataclass
class FakeSafetyResult:
    passed: bool
    reason: str = ""


def find_actual_order_send_calls(function) -> list[str]:
    """
    Inspect a function's AST and return only real executable
    order_send() calls.

    This deliberately ignores:
        - docstrings
        - comments
        - string literals
        - documentation mentioning order_send()

    Example of something that must NOT be detected:

        "It must never call order_send()."

    Example of something that MUST be detected:

        adapter.order_send(...)
    """

    source = inspect.getsource(function)

    tree = ast.parse(source)

    calls: list[str] = []

    for node in ast.walk(tree):

        if not isinstance(node, ast.Call):
            continue

        function_node = node.func

        # Direct call:
        #
        # order_send(...)
        #
        if isinstance(function_node, ast.Name):
            if function_node.id == "order_send":
                calls.append(
                    ast.unparse(node)
                )

        # Attribute call:
        #
        # adapter.order_send(...)
        # mt5.order_send(...)
        #
        elif isinstance(function_node, ast.Attribute):
            if function_node.attr == "order_send":
                calls.append(
                    ast.unparse(node)
                )

    return calls


def reset_test_setup():
    """
    Remove the ETH/USD BUY setup created by this test so that
    repeated executions remain deterministic.
    """

    try:
        watch_monitor.remove_setup(
            "ETH/USD",
            "BUY",
        )
    except Exception:
        pass

    try:
        setup_watcher.remove_setup(
            "ETH/USD",
            "BUY",
        )
    except Exception:
        pass


def main():
    print("=" * 70)
    print("WATCH MONITOR PIPELINE TEST")
    print("=" * 70)

    # =========================================================
    # 1. Function/interface checks
    # =========================================================

    print("\n[1] Checking pipeline functions...")

    print(
        "monitor_watched_setups:",
        inspect.signature(
            watch_monitor.monitor_watched_setups
        ),
    )

    print(
        "validate_qualified_signal:",
        inspect.signature(
            watch_monitor.validate_qualified_signal
        ),
    )

    print(
        "route_validated_signal:",
        inspect.signature(
            watch_monitor.route_validated_signal
        ),
    )

    assert callable(
        watch_monitor.monitor_watched_setups
    )

    assert callable(
        watch_monitor.validate_qualified_signal
    )

    assert callable(
        watch_monitor.route_validated_signal
    )

    print("Pipeline functions: OK")

    # =========================================================
    # 2. Async monitor check
    # =========================================================

    print("\n[2] Checking async monitor...")

    assert inspect.iscoroutinefunction(
        watch_monitor.monitor_watched_setups
    )

    print("monitor_watched_setups async: True")

    # =========================================================
    # 3. Reset test state
    # =========================================================

    print("\n[3] Resetting test setup...")

    reset_test_setup()

    print("Test setup reset.")

    # =========================================================
    # 4. WATCH lifecycle
    # =========================================================

    print("\n[4] Creating WATCH setup...")

    watch_signal = FakeSignal(
        confidence=70.0,
        no_trade=True,
        no_trade_reasons=[
            "Strategy gate active",
        ],
    )

    watch_entry = setup_watcher.update_from_signal(
        watch_signal
    )

    assert watch_entry is not None

    assert watch_entry.status == "WATCH", (
        f"Expected WATCH, got {watch_entry.status}"
    )

    print(
        "status:",
        watch_entry.status,
    )

    print(
        "reason:",
        watch_entry.last_reason,
    )

    pending = (
        setup_watcher.get_pending_delivery_setups()
    )

    matching_pending = [
        item
        for item in pending
        if (
            item.pair == "ETH/USD"
            and item.direction == "BUY"
        )
    ]

    assert not matching_pending, (
        "WATCH setup incorrectly appeared in "
        "the delivery queue"
    )

    print(
        "WATCH setup correctly excluded "
        "from delivery."
    )

    # =========================================================
    # 5. QUALIFIED lifecycle
    # =========================================================

    print("\n[5] Creating QUALIFIED setup...")

    qualified_signal = FakeSignal(
        confidence=82.0,
        no_trade=False,
        no_trade_reasons=[],
    )

    qualified_entry = (
        setup_watcher.update_from_signal(
            qualified_signal
        )
    )

    assert qualified_entry is not None

    assert qualified_entry.status == "QUALIFIED", (
        f"Expected QUALIFIED, got "
        f"{qualified_entry.status}"
    )

    assert qualified_entry.qualified_fingerprint, (
        "Qualified setup did not receive a fingerprint"
    )

    print(
        "status:",
        qualified_entry.status,
    )

    print(
        "confidence:",
        qualified_entry.confidence,
    )

    print(
        "fingerprint:",
        qualified_entry.qualified_fingerprint,
    )

    # =========================================================
    # 6. Delivery queue
    # =========================================================

    print(
        "\n[6] Checking qualified delivery queue..."
    )

    pending = (
        setup_watcher.get_pending_delivery_setups()
    )

    matching_pending = [
        item
        for item in pending
        if (
            item.pair == "ETH/USD"
            and item.direction == "BUY"
        )
    ]

    assert len(matching_pending) == 1, (
        "Expected exactly one pending "
        "QUALIFIED setup"
    )

    print(
        "Pending matching setups:",
        len(matching_pending),
    )

    print(
        "QUALIFIED setup correctly queued."
    )

    # =========================================================
    # 7. Safety boundary inspection
    # =========================================================

    print(
        "\n[7] Inspecting validation safety boundary..."
    )

    actual_order_send_calls = (
        find_actual_order_send_calls(
            watch_monitor.validate_qualified_signal
        )
    )

    print(
        "Actual order_send() calls:",
        actual_order_send_calls,
    )

    assert not actual_order_send_calls, (
        "validate_qualified_signal() contains "
        "an actual order_send() call"
    )

    print(
        "Validation gate does not call order_send()."
    )

    # =========================================================
    # 8. Routing boundary inspection
    # =========================================================

    print(
        "\n[8] Inspecting routing boundary..."
    )

    actual_order_send_calls = (
        find_actual_order_send_calls(
            watch_monitor.route_validated_signal
        )
    )

    print(
        "Actual order_send() calls:",
        actual_order_send_calls,
    )

    assert not actual_order_send_calls, (
        "route_validated_signal() contains "
        "an actual order_send() call"
    )

    print(
        "Routing layer does not call order_send()."
    )

    # =========================================================
    # 9. Routing rejected signal
    # =========================================================

    print(
        "\n[9] Testing rejected safety result..."
    )

    rejected_result = (
        watch_monitor.route_validated_signal(
            qualified_signal,
            FakeSafetyResult(
                passed=False,
                reason="Safety gate rejected test signal.",
            ),
        )
    )

    print(
        "routing result:",
        rejected_result,
    )

    assert rejected_result["action"] == "REJECT"

    assert (
        rejected_result["reason"]
        == "Safety gate rejected test signal."
    )

    print(
        "Rejected signal routing: OK"
    )

    # =========================================================
    # 10. Routing passed signal
    # =========================================================

    print(
        "\n[10] Testing passed safety result..."
    )

    passed_result = (
        watch_monitor.route_validated_signal(
            qualified_signal,
            FakeSafetyResult(
                passed=True,
                reason="Safety gate passed.",
            ),
        )
    )

    print(
        "routing result:",
        passed_result,
    )

    assert passed_result["action"] in (
        "SEND_SIGNAL",
        "READY_FOR_EXECUTION",
    )

    print(
        "Passed signal routing: OK"
    )

    # =========================================================
    # 11. Duplicate qualification behavior
    # =========================================================

    print(
        "\n[11] Testing duplicate qualification..."
    )

    first_fingerprint = (
        qualified_entry.qualified_fingerprint
    )

    second_entry = (
        setup_watcher.update_from_signal(
            qualified_signal
        )
    )

    assert second_entry is not None

    assert (
        second_entry.status
        == "QUALIFIED"
    )

    assert (
        second_entry.qualified_fingerprint
        == first_fingerprint
    ), (
        "Repeated qualification generated "
        "a different fingerprint"
    )

    print(
        "fingerprint preserved:",
        second_entry.qualified_fingerprint,
    )

    print(
        "Duplicate qualification correctly "
        "preserved."
    )

    # =========================================================
    # 12. Delivery verification
    # =========================================================

    print(
        "\n[12] Testing delivery state..."
    )

    delivered = (
        setup_watcher.mark_signal_delivered(
            second_entry.pair,
            second_entry.direction,
            second_entry.qualified_fingerprint,
        )
    )

    assert delivered is True, (
        "mark_signal_delivered() failed"
    )

    assert setup_watcher.is_signal_delivered(
        second_entry.pair,
        second_entry.direction,
        second_entry.qualified_fingerprint,
    ), (
        "Signal was marked delivered but "
        "is_signal_delivered() returned False"
    )

    print(
        "mark_signal_delivered:",
        delivered,
    )

    print(
        "is_signal_delivered: True"
    )

    # =========================================================
    # 13. Final cleanup
    # =========================================================

    print(
        "\n[13] Cleaning test setup..."
    )

    reset_test_setup()

    print("Cleanup complete.")

    print("\n" + "=" * 70)
    print("ALL WATCH MONITOR PIPELINE CHECKS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()