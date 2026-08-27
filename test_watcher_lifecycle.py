from __future__ import annotations

import setup_watcher


class FakeSignal:
    def __init__(
        self,
        pair: str = "ETH/USD",
        direction: str = "BUY",
        confidence: float = 80.0,
        confluence: int = 7,
        mtf_aligned: bool = True,
        entry: float = 2442.72,
        sl: float = 2400.18,
        tp1: float = 2527.27,
        no_trade: bool = False,
        no_trade_reasons=None,
        warnings=None,
    ):
        self.pair = pair
        self.direction = direction
        self.confidence = confidence
        self.confluence = confluence
        self.mtf_aligned = mtf_aligned
        self.entry = entry
        self.sl = sl
        self.tp1 = tp1
        self.no_trade = no_trade
        self.no_trade_reasons = (
            no_trade_reasons
            if no_trade_reasons is not None
            else []
        )
        self.warnings = (
            warnings
            if warnings is not None
            else []
        )


def main():
    print("=" * 70)
    print("TRENDGUARD WATCHER LIFECYCLE TEST")
    print("=" * 70)

    # ---------------------------------------------------------
    # 1. Test a WATCH signal
    # ---------------------------------------------------------

    watch_signal = FakeSignal(
        confidence=71.0,
        no_trade=True,
        no_trade_reasons=[
            "Entry on resistance (2444.71)",
        ],
    )

    status, reason = setup_watcher.evaluate_signal(
        watch_signal
    )

    print("\n[1] WATCH evaluation")
    print("status:", status)
    print("reason:", reason)

    assert status == "WATCH", (
        f"Expected WATCH, got {status}"
    )

    # ---------------------------------------------------------
    # 2. Test a QUALIFIED signal
    # ---------------------------------------------------------

    qualified_signal = FakeSignal(
        confidence=80.0,
        no_trade=False,
        no_trade_reasons=[],
    )

    status, reason = setup_watcher.evaluate_signal(
        qualified_signal
    )

    print("\n[2] QUALIFIED evaluation")
    print("status:", status)
    print("reason:", reason)

    assert status == "QUALIFIED", (
        f"Expected QUALIFIED, got {status}"
    )

    # ---------------------------------------------------------
    # 3. Create/update watcher entry
    # ---------------------------------------------------------

    entry = setup_watcher.update_from_signal(
        qualified_signal
    )

    print("\n[3] Watcher entry")

    if entry is None:
        raise AssertionError(
            "update_from_signal returned None"
        )

    print("key:", entry.key)
    print("status:", entry.status)
    print("confidence:", entry.confidence)
    print(
        "qualified_fingerprint:",
        entry.qualified_fingerprint,
    )
    print(
        "delivery_status:",
        entry.delivery_status,
    )
    print(
        "delivery_attempts:",
        entry.delivery_attempts,
    )

    assert entry.status == "QUALIFIED"

    assert entry.qualified_fingerprint, (
        "Qualified setup did not receive a fingerprint"
    )

    assert entry.delivery_status == "PENDING", (
        "Newly qualified setup should be pending delivery"
    )

    first_fingerprint = (
        entry.qualified_fingerprint
    )

    # ---------------------------------------------------------
    # 4. Pending delivery must contain the setup
    # ---------------------------------------------------------

    pending = (
        setup_watcher.get_pending_delivery_setups()
    )

    print("\n[4] Pending delivery")
    print("count:", len(pending))

    matching = [
        item
        for item in pending
        if item.key == entry.key
    ]

    print("matching:", len(matching))

    assert matching, (
        "Qualified setup was not found in pending delivery"
    )

    # ---------------------------------------------------------
    # 5. Same QUALIFIED signal must preserve fingerprint
    # ---------------------------------------------------------

    second_entry = (
        setup_watcher.update_from_signal(
            qualified_signal
        )
    )

    if second_entry is None:
        raise AssertionError(
            "Second update_from_signal returned None"
        )

    print("\n[5] Re-evaluate same QUALIFIED signal")

    print(
        "fingerprint before:",
        first_fingerprint,
    )

    print(
        "fingerprint after:",
        second_entry.qualified_fingerprint,
    )

    print(
        "delivery status:",
        second_entry.delivery_status,
    )

    assert (
        second_entry.qualified_fingerprint
        == first_fingerprint
    ), (
        "Repeated qualification generated a different "
        "fingerprint"
    )

    # ---------------------------------------------------------
    # 6. Mark signal delivered
    # ---------------------------------------------------------

    marked = setup_watcher.mark_signal_delivered(
        second_entry.pair,
        second_entry.direction,
        second_entry.qualified_fingerprint,
    )

    print("\n[6] Mark delivered")
    print("result:", marked)

    assert marked is True, (
        "mark_signal_delivered() failed"
    )

    # ---------------------------------------------------------
    # 7. Verify delivered state
    # ---------------------------------------------------------

    delivered = setup_watcher.is_signal_delivered(
        second_entry.pair,
        second_entry.direction,
        second_entry.qualified_fingerprint,
    )

    print("\n[7] Delivery verification")
    print("is_signal_delivered:", delivered)

    assert delivered is True, (
        "Delivered signal was not recognized as delivered"
    )

    # ---------------------------------------------------------
    # 8. Same signal should NOT become pending again
    # ---------------------------------------------------------

    third_entry = (
        setup_watcher.update_from_signal(
            qualified_signal
        )
    )

    if third_entry is None:
        raise AssertionError(
            "Third update_from_signal returned None"
        )

    print("\n[8] Re-evaluate already-delivered signal")

    print(
        "status:",
        third_entry.status,
    )

    print(
        "fingerprint:",
        third_entry.qualified_fingerprint,
    )

    print(
        "delivery_status:",
        third_entry.delivery_status,
    )

    assert (
        third_entry.qualified_fingerprint
        == first_fingerprint
    ), (
        "Already-delivered signal changed its fingerprint"
    )

    assert third_entry.delivery_status == "DELIVERED", (
        "Already-delivered signal became pending again"
    )

    # ---------------------------------------------------------
    # 9. Demote to WATCH
    # ---------------------------------------------------------

    demoted_signal = FakeSignal(
        confidence=71.0,
        no_trade=True,
        no_trade_reasons=[
            "Entry on resistance (2444.71)",
        ],
    )

    demoted_entry = (
        setup_watcher.update_from_signal(
            demoted_signal
        )
    )

    if demoted_entry is None:
        raise AssertionError(
            "Demotion update_from_signal returned None"
        )

    print("\n[9] QUALIFIED -> WATCH")

    print(
        "status:",
        demoted_entry.status,
    )

    print(
        "qualified_fingerprint:",
        demoted_entry.qualified_fingerprint,
    )

    print(
        "delivery_status:",
        demoted_entry.delivery_status,
    )

    assert demoted_entry.status == "WATCH", (
        f"Expected WATCH, got {demoted_entry.status}"
    )

    assert (
        demoted_entry.qualified_fingerprint
        == ""
    ), (
        "Demoted WATCH setup retained its qualified fingerprint"
    )

    # ---------------------------------------------------------
    # 10. Re-qualification must create a new fingerprint
    # ---------------------------------------------------------

    requalified_signal = FakeSignal(
        confidence=82.0,
        no_trade=False,
        no_trade_reasons=[],
        entry=2448.00,
        sl=2400.00,
        tp1=2540.00,
    )

    requalified_entry = (
        setup_watcher.update_from_signal(
            requalified_signal
        )
    )

    if requalified_entry is None:
        raise AssertionError(
            "Requalification update_from_signal returned None"
        )

    print("\n[10] WATCH -> new QUALIFIED")

    print(
        "status:",
        requalified_entry.status,
    )

    print(
        "new fingerprint:",
        requalified_entry.qualified_fingerprint,
    )

    print(
        "old fingerprint:",
        first_fingerprint,
    )

    print(
        "delivery_status:",
        requalified_entry.delivery_status,
    )

    assert requalified_entry.status == "QUALIFIED", (
        f"Expected QUALIFIED, got "
        f"{requalified_entry.status}"
    )

    assert requalified_entry.qualified_fingerprint, (
        "Requalified setup did not receive a fingerprint"
    )

    assert (
        requalified_entry.qualified_fingerprint
        != first_fingerprint
    ), (
        "Requalification incorrectly reused the old "
        "qualified fingerprint"
    )

    # THIS WAS THE BROKEN ASSERTION IN YOUR FILE.
    assert (
        requalified_entry.delivery_status
        == "PENDING"
    ), (
        "Newly requalified setup should be pending delivery"
    )

    # ---------------------------------------------------------
    # Final result
    # ---------------------------------------------------------

    print("\n" + "=" * 70)
    print("ALL WATCHER LIFECYCLE CHECKS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()