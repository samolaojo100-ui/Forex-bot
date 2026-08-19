import pandas as pd

from src.loader import load_data
from src.indicators import add_indicators
from src.strategy import STRATEGY_PARAMS
from market_structure import analyze_market_structure


DATA_FILE = "data/EURUSD_H1.csv"
START_INDEX = 250


def main():

    print()
    print("=" * 60)
    print("SIGNAL FUNNEL AUDIT")
    print("=" * 60)

    # ============================================================
    # LOAD DATA
    # ============================================================

    print()
    print("Loading:", DATA_FILE)

    df = load_data(DATA_FILE)
    df = add_indicators(df)

    print("Candles:", len(df))
    print(
        "Audit range:",
        START_INDEX,
        "->",
        len(df) - 1
    )

    # ============================================================
    # COUNTERS
    # ============================================================

    counters = {
        "candidates": 0,
        "cooldown": 0,
        "trend": 0,
        "structure": 0,
        "rsi": 0,
        "pullback": 0,
        "extension": 0,
        "volume": 0,

        # Combined candle result
        "candle": 0,

        # Individual candle conditions
        "candle_bullish": 0,
        "candle_body_strength": 0,
        "candle_lower_wick": 0,
        "candle_previous_close": 0,

        # Confirmation / confidence
        "confirmation": 0,
        "confidence": 0,
        "final": 0,
    }

    # ============================================================
    # REJECTION EXAMPLES
    # ============================================================

    rejected_examples = {
        "trend": [],
        "structure": [],
        "rsi": [],
        "pullback": [],
        "extension": [],
        "volume": [],

        "candle_bullish": [],
        "candle_body_strength": [],
        "candle_lower_wick": [],
        "candle_previous_close": [],

        "candle": [],
        "confirmation": [],
        "confidence": [],
        "final": [],
    }

    # ============================================================
    # PARAMETERS
    # ============================================================

    confirmation_bars = int(
        STRATEGY_PARAMS.get(
            "confirmation_bars",
            2
        )
    )

    cooldown = int(
        STRATEGY_PARAMS.get(
            "cooldown",
            5
        )
    )

    rsi_low = float(
        STRATEGY_PARAMS.get(
            "rsi_low",
            25
        )
    )

    rsi_high = float(
        STRATEGY_PARAMS.get(
            "rsi_high",
            75
        )
    )

    pullback_low = float(
        STRATEGY_PARAMS.get(
            "pullback_low",
            0.0
        )
    )

    pullback_high = float(
        STRATEGY_PARAMS.get(
            "pullback_high",
            1.5
        )
    )

    candle_strength_min = float(
        STRATEGY_PARAMS.get(
            "candle_strength",
            0.20
        )
    )

    confidence_min = float(
        STRATEGY_PARAMS.get(
            "confidence_min",
            70
        )
    )

    max_entry_extension_atr = float(
        STRATEGY_PARAMS.get(
            "max_entry_extension_atr",
            1.5
        )
    )

    confirmation_bonus = float(
        STRATEGY_PARAMS.get(
            "confirmation_bonus",
            5
        )
    )

    clean_extension_atr = float(
        STRATEGY_PARAMS.get(
            "clean_extension_atr",
            0.75
        )
    )

    # ============================================================
    # MARKET STRUCTURE
    # ============================================================

    bullish_structure = set()

    if analyze_market_structure is not None:

        print()
        print("Loading market structure...")

        try:
            events = analyze_market_structure(df)

            print(
                "Market-structure events:",
                len(events)
            )

            bullish_structure = {
                e.index
                for e in events
                if e.direction == "BULLISH"
            }

            print(
                "Bullish structure events:",
                len(bullish_structure)
            )

        except Exception as exc:

            print()
            print(
                "WARNING: market structure failed:"
            )
            print(exc)
            print(
                "Structure will be treated as PASS."
            )

    else:

        print()
        print(
            "WARNING: src.market_structure "
            "could not be imported."
        )
        print(
            "Structure will be treated as PASS."
        )

    # ============================================================
    # AUDIT
    # ============================================================

    last_trade = -100

    start_index = max(
        200,
        START_INDEX
    )

    end_index = len(df) - 1

    for i in range(
        start_index,
        end_index
    ):

        counters["candidates"] += 1

        # --------------------------------------------------------
        # COOLDOWN
        # --------------------------------------------------------

        if (
            i - last_trade
            <
            cooldown
        ):

            counters["cooldown"] += 1
            continue

        # --------------------------------------------------------
        # INDICATORS
        # --------------------------------------------------------

        try:

            price = float(
                df.close.iloc[i]
            )

            ema20 = float(
                df.EMA20.iloc[i]
            )

            ema50 = float(
                df.EMA50.iloc[i]
            )

            ema200 = float(
                df.EMA200.iloc[i]
            )

            rsi = float(
                df.RSI.iloc[i]
            )

            atr = float(
                df.ATR.iloc[i]
            )

        except Exception:
            continue

        if atr <= 0:
            continue

        timestamp = str(
            df.datetime.iloc[i]
        )

        # ========================================================
        # TREND
        # ========================================================

        trend = (
            ema20 > ema50
            and
            ema50 > ema200
            and
            price > ema50
        )

        if not trend:

            if len(
                rejected_examples["trend"]
            ) < 5:

                rejected_examples["trend"].append(
                    (
                        i,
                        timestamp,
                        round(price, 5),
                        round(ema20, 5),
                        round(ema50, 5),
                        round(ema200, 5),
                    )
                )

            continue

        counters["trend"] += 1

        # ========================================================
        # MARKET STRUCTURE
        # ========================================================

        if not bullish_structure:

            structure = True

        else:

            structure = any(
                x in bullish_structure
                for x in range(
                    max(0, i - 50),
                    i
                )
            )

        if not structure:

            if len(
                rejected_examples["structure"]
            ) < 5:

                rejected_examples["structure"].append(
                    (
                        i,
                        timestamp,
                    )
                )

            continue

        counters["structure"] += 1

        # ========================================================
        # RSI
        # ========================================================

        rsi_ok = (
            rsi_low
            <
            rsi
            <
            rsi_high
        )

        if not rsi_ok:

            if len(
                rejected_examples["rsi"]
            ) < 5:

                rejected_examples["rsi"].append(
                    (
                        i,
                        timestamp,
                        round(rsi, 2),
                    )
                )

            continue

        counters["rsi"] += 1

        # ========================================================
        # PULLBACK
        # ========================================================

        pullback_distance = (
            abs(price - ema50)
            /
            price
            *
            100
        )

        pullback_ok = (
            pullback_low
            <=
            pullback_distance
            <=
            pullback_high
        )

        if not pullback_ok:

            if len(
                rejected_examples["pullback"]
            ) < 5:

                rejected_examples["pullback"].append(
                    (
                        i,
                        timestamp,
                        round(
                            pullback_distance,
                            4
                        ),
                    )
                )

            continue

        counters["pullback"] += 1

        # ========================================================
        # EMA20 EXTENSION
        # ========================================================

        ema20_extension_atr = (
            price - ema20
        ) / atr

        extension_ok = (
            ema20_extension_atr
            <=
            max_entry_extension_atr
        )

        if not extension_ok:

            if len(
                rejected_examples["extension"]
            ) < 5:

                rejected_examples["extension"].append(
                    (
                        i,
                        timestamp,
                        round(
                            ema20_extension_atr,
                            3
                        ),
                    )
                )

            continue

        counters["extension"] += 1

        # ========================================================
        # VOLUME
        # ========================================================

        volume_ok = True

        if "volume" in df.columns:

            if i >= 20:

                try:

                    avg_volume = (
                        df.volume.iloc[i - 20:i]
                        .mean()
                    )

                    if avg_volume > 0:

                        volume_ok = (
                            float(
                                df.volume.iloc[i]
                            )
                            >
                            float(avg_volume)
                            *
                            0.8
                        )

                except Exception:

                    volume_ok = True

        if not volume_ok:

            if len(
                rejected_examples["volume"]
            ) < 5:

                rejected_examples["volume"].append(
                    (
                        i,
                        timestamp,
                    )
                )

            continue

        counters["volume"] += 1

        # ========================================================
        # CANDLE DATA
        # ========================================================

        try:

            open_price = float(
                df.open.iloc[i]
            )

            close_price = float(
                df.close.iloc[i]
            )

            high_price = float(
                df.high.iloc[i]
            )

            low_price = float(
                df.low.iloc[i]
            )

            previous_close = float(
                df.close.iloc[i - 1]
            )

        except Exception:
            continue

        body = abs(
            close_price - open_price
        )

        candle_range = (
            high_price - low_price
        )

        if candle_range <= 0:
            continue

        lower_wick = (
            min(
                open_price,
                close_price
            )
            -
            low_price
        )

        candle_strength = (
            body
            /
            candle_range
        )

        # ========================================================
        # CANDLE CONDITION #1
        # BULLISH BODY
        # ========================================================

        candle_bullish = (
            close_price
            >
            open_price
        )

        if candle_bullish:

            counters["candle_bullish"] += 1

        else:

            if len(
                rejected_examples[
                    "candle_bullish"
                ]
            ) < 10:

                rejected_examples[
                    "candle_bullish"
                ].append(
                    (
                        i,
                        timestamp,
                        round(open_price, 5),
                        round(close_price, 5),
                    )
                )

        # ========================================================
        # CANDLE CONDITION #2
        # BODY STRENGTH
        # ========================================================

        candle_body_ok = (
            candle_strength
            >=
            candle_strength_min
        )

        if candle_body_ok:

            counters[
                "candle_body_strength"
            ] += 1

        else:

            if len(
                rejected_examples[
                    "candle_body_strength"
                ]
            ) < 10:

                rejected_examples[
                    "candle_body_strength"
                ].append(
                    (
                        i,
                        timestamp,
                        round(
                            candle_strength,
                            4
                        ),
                        round(
                            candle_strength_min,
                            4
                        ),
                    )
                )

        # ========================================================
        # CANDLE CONDITION #3
        # LOWER WICK
        # ========================================================

        lower_wick_ok = (
            lower_wick
            >
            body * 0.8
        )

        if lower_wick_ok:

            counters[
                "candle_lower_wick"
            ] += 1

        else:

            if len(
                rejected_examples[
                    "candle_lower_wick"
                ]
            ) < 10:

                rejected_examples[
                    "candle_lower_wick"
                ].append(
                    (
                        i,
                        timestamp,
                        round(
                            lower_wick,
                            5
                        ),
                        round(
                            body,
                            5
                        ),
                        round(
                            lower_wick / body,
                            3
                        )
                        if body > 0
                        else None,
                    )
                )

        # ========================================================
        # CANDLE CONDITION #4
        # CLOSE > PREVIOUS CLOSE
        # ========================================================

        previous_close_ok = (
            close_price
            >
            previous_close
        )

        if previous_close_ok:

            counters[
                "candle_previous_close"
            ] += 1

        else:

            if len(
                rejected_examples[
                    "candle_previous_close"
                ]
            ) < 10:

                rejected_examples[
                    "candle_previous_close"
                ].append(
                    (
                        i,
                        timestamp,
                        round(
                            close_price,
                            5
                        ),
                        round(
                            previous_close,
                            5
                        ),
                    )
                )

        # ========================================================
        # COMBINED CANDLE CONDITION
        # ========================================================

        bullish_candle = (
            candle_bullish
            and
            candle_body_ok
            and
            lower_wick_ok
            and
            previous_close_ok
        )

        if not bullish_candle:

            if len(
                rejected_examples["candle"]
            ) < 20:

                failed_conditions = []

                if not candle_bullish:
                    failed_conditions.append(
                        "bullish"
                    )

                if not candle_body_ok:
                    failed_conditions.append(
                        "body_strength"
                    )

                if not lower_wick_ok:
                    failed_conditions.append(
                        "lower_wick"
                    )

                if not previous_close_ok:
                    failed_conditions.append(
                        "previous_close"
                    )

                rejected_examples["candle"].append(
                    (
                        i,
                        timestamp,
                        "failed:",
                        ",".join(
                            failed_conditions
                        ),
                        "strength=",
                        round(
                            candle_strength,
                            4
                        ),
                        "wick=",
                        round(
                            lower_wick,
                            5
                        ),
                        "body=",
                        round(
                            body,
                            5
                        ),
                    )
                )

            continue

        counters["candle"] += 1

        # ========================================================
        # CONFIRMATION
        # ========================================================

        confirmation = True

        confirmation_start = max(
            1,
            i - confirmation_bars + 1
        )

        for c in range(
            confirmation_start,
            i + 1
        ):

            try:

                c_close = float(
                    df.close.iloc[c]
                )

                c_ema20 = float(
                    df.EMA20.iloc[c]
                )

                c_ema50 = float(
                    df.EMA50.iloc[c]
                )

                previous_c_close = float(
                    df.close.iloc[c - 1]
                )

            except Exception:

                confirmation = False
                break

            if (
                c_close <= c_ema20
                or
                c_close <= c_ema50
            ):

                confirmation = False
                break

            if (
                c_close
                <
                previous_c_close
                -
                atr * 0.25
            ):

                confirmation = False
                break

        if confirmation:

            counters["confirmation"] += 1

        else:

            if len(
                rejected_examples[
                    "confirmation"
                ]
            ) < 10:

                rejected_examples[
                    "confirmation"
                ].append(
                    (
                        i,
                        timestamp,
                        round(price, 5),
                        round(ema20, 5),
                        round(ema50, 5),
                        round(rsi, 2),
                    )
                )

        # ========================================================
        # CONFIDENCE
        # ========================================================

        confidence = 40

        if trend:
            confidence += 10

        if structure:
            confidence += 10

        if 40 < rsi < 65:
            confidence += 10

        if pullback_distance <= 0.4:
            confidence += 5

        if volume_ok:
            confidence += 5

        if bullish_candle:
            confidence += 5

        if confirmation:
            confidence += confirmation_bonus

        if (
            ema20_extension_atr
            <=
            clean_extension_atr
        ):
            confidence += 5

        confidence = min(
            100,
            confidence
        )

        # ========================================================
        # CONFIDENCE FILTER
        # ========================================================

        if confidence < confidence_min:

            if len(
                rejected_examples[
                    "confidence"
                ]
            ) < 10:

                rejected_examples[
                    "confidence"
                ].append(
                    (
                        i,
                        timestamp,
                        confidence,
                    )
                )

            continue

        counters["confidence"] += 1

        # ========================================================
        # FINAL SIGNAL
        # ========================================================

        counters["final"] += 1

        last_trade = i

        if len(
            rejected_examples["final"]
        ) < 10:

            rejected_examples["final"].append(
                (
                    i,
                    timestamp,
                    confidence,
                    round(rsi, 2),
                    round(
                        pullback_distance,
                        4
                    ),
                    round(
                        ema20_extension_atr,
                        3
                    ),
                    confirmation,
                )
            )

    # ============================================================
    # FUNNEL RESULTS
    # ============================================================

    print()
    print("=" * 60)
    print("FUNNEL RESULTS")
    print("=" * 60)

    for key, value in counters.items():

        print(
            f"{key:24s}: {value}"
        )

    # ============================================================
    # PASS RATES
    # ============================================================

    print()
    print("=" * 60)
    print("PASS RATES")
    print("=" * 60)

    previous = counters["candidates"]

    ordered = [
        "trend",
        "structure",
        "rsi",
        "pullback",
        "extension",
        "volume",
        "candle",
        "confirmation",
        "confidence",
        "final",
    ]

    for key in ordered:

        current = counters[key]

        if previous > 0:

            rate = (
                current
                /
                previous
                *
                100
            )

        else:

            rate = 0.0

        print(
            f"{key:24s}: "
            f"{current:5d} / "
            f"{previous:5d} "
            f"({rate:6.2f}%)"
        )

        # Important:
        #
        # Confirmation is NOT a hard filter.
        #
        # Therefore we should NOT use the confirmation
        # count as the denominator for confidence.
        #
        # Confidence is evaluated after the candle stage.

        if key == "candle":

            previous = current

        elif key == "confirmation":

            continue

        else:

            previous = current

    # ============================================================
    # CANDLE BREAKDOWN
    # ============================================================

    print()
    print("=" * 60)
    print("CANDLE FILTER BREAKDOWN")
    print("=" * 60)

    candle_candidates = counters["volume"]

    candle_conditions = [
        (
            "bullish body",
            "candle_bullish"
        ),
        (
            "body strength",
            "candle_body_strength"
        ),
        (
            "lower wick",
            "candle_lower_wick"
        ),
        (
            "previous close",
            "candle_previous_close"
        ),
        (
            "ALL CONDITIONS",
            "candle"
        ),
    ]

    for label, key in candle_conditions:

        value = counters[key]

        if candle_candidates > 0:

            rate = (
                value
                /
                candle_candidates
                *
                100
            )

        else:

            rate = 0.0

        print(
            f"{label:24s}: "
            f"{value:5d} / "
            f"{candle_candidates:5d} "
            f"({rate:6.2f}%)"
        )

    # ============================================================
    # CONFIDENCE MODEL
    # ============================================================

    print()
    print("=" * 60)
    print("CONFIDENCE MODEL")
    print("=" * 60)

    print(
        "Minimum confidence:",
        confidence_min
    )

    print(
        "Base confidence:",
        40
    )

    print(
        "Trend bonus:",
        10
    )

    print(
        "Structure bonus:",
        10
    )

    print(
        "RSI sweet-spot bonus:",
        10
    )

    print(
        "Clean pullback bonus:",
        5
    )

    print(
        "Volume bonus:",
        5
    )

    print(
        "Candle bonus:",
        5
    )

    print(
        "Confirmation bonus:",
        confirmation_bonus
    )

    print(
        "Clean EMA20 bonus:",
        5
    )

    maximum_possible = (
        40
        + 10
        + 10
        + 10
        + 5
        + 5
        + 5
        + confirmation_bonus
        + 5
    )

    print(
        "Maximum possible:",
        maximum_possible
    )

    # ============================================================
    # REJECTION EXAMPLES
    # ============================================================

    rejection_keys = [
        "trend",
        "structure",
        "rsi",
        "pullback",
        "extension",
        "volume",
        "candle_bullish",
        "candle_body_strength",
        "candle_lower_wick",
        "candle_previous_close",
        "candle",
        "confirmation",
        "confidence",
    ]

    for key in rejection_keys:

        print()
        print("=" * 60)
        print(
            "REJECTED AT:",
            key.upper()
        )
        print("=" * 60)

        rows = rejected_examples[key]

        if not rows:

            print("No examples.")

        else:

            for row in rows:

                print(row)

    # ============================================================
    # FINAL SIGNALS
    # ============================================================

    print()
    print("=" * 60)
    print("FINAL SIGNALS")
    print("=" * 60)

    if rejected_examples["final"]:

        for row in rejected_examples["final"]:

            print(row)

    else:

        print("No final signals.")

    # ============================================================
    # COMPLETE
    # ============================================================

    print()
    print("=" * 60)
    print("AUDIT COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()