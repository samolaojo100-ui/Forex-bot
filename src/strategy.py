from market_structure import analyze_market_structure


STRATEGY_PARAMS = {
    # ============================================================
    # RSI
    # ============================================================

    "rsi_low": 25,
    "rsi_high": 75,

    # ============================================================
    # EMA50 PULLBACK
    # ============================================================

    "pullback_low": 0.0,
    "pullback_high": 1.5,

    # ============================================================
    # CANDLE QUALITY
    # ============================================================

    # Minimum body/range ratio considered a reasonably strong candle.
    "candle_strength": 0.20,

    # Lower-wick/body ratio used for candle-quality scoring.
    #
    # IMPORTANT:
    # This is NO LONGER a mandatory filter.
    "lower_wick_ratio": 0.80,

    # ============================================================
    # CONFIDENCE
    # ============================================================

    "confidence_min": 70,

    # ============================================================
    # COOLDOWN
    # ============================================================

    "cooldown": 5,

    # ============================================================
    # CONFIRMATION
    # ============================================================

    "confirmation_bars": 2,

    # Confirmation is a confidence bonus, not a mandatory filter.
    "confirmation_bonus": 5,

    # ============================================================
    # EMA20 EXTENSION
    # ============================================================

    # Maximum distance from EMA20 measured in ATR.
    "max_entry_extension_atr": 1.5,

    # Extra confidence when price is very close to EMA20.
    "clean_extension_atr": 0.75,
}


def generate_signals(
    df,
    start_index=200,
    end_index=None,
):
    """
    Generate bullish BUY signals.

    Entry model:

    1. EMA20 > EMA50 > EMA200
    2. Price above EMA50
    3. Market structure is bullish
    4. RSI inside configured range
    5. Price reasonably close to EMA50
    6. Price not excessively extended from EMA20
    7. Volume acceptable when volume exists
    8. Candle quality contributes to confidence
    9. Confirmation contributes to confidence
    10. Final confidence must meet confidence_min

    IMPORTANT:

    Candle quality is NOT a hard filter.

    The old strategy required all of these:

        bullish candle
        body strength >= threshold
        lower wick >= body * 0.8
        close > previous close

    That was extremely restrictive.

    This version scores each candle characteristic separately.

    Returns:
        signals: list[int]
        ai_context: dict
    """

    if end_index is None:
        end_index = len(df) - 1

    signals = [0] * len(df)
    ai_context = {}

    # ============================================================
    # DEBUG COUNTERS
    # ============================================================

    trend_pass = 0
    structure_pass = 0
    rsi_pass = 0
    pullback_pass = 0
    extension_pass = 0
    volume_pass = 0

    candle_stage = 0

    candle_bullish = 0
    candle_body_strength = 0
    candle_lower_wick = 0
    candle_previous_close = 0

    confirmation_pass = 0
    confidence_pass = 0
    signal_pass = 0

    # ============================================================
    # MARKET STRUCTURE
    # ============================================================

    try:
        events = analyze_market_structure(df)

        bullish_structure = {
            e.index
            for e in events
            if e.direction == "BULLISH"
        }

    except Exception:
        bullish_structure = set()

    # ============================================================
    # RANGE SAFETY
    # ============================================================

    last_trade = -100

    start_index = max(
        200,
        int(start_index),
    )

    end_index = min(
        int(end_index),
        len(df) - 1,
    )

    # ============================================================
    # MAIN LOOP
    # ============================================================

    for i in range(
        start_index,
        end_index + 1,
    ):

        # --------------------------------------------------------
        # COOLDOWN
        # --------------------------------------------------------

        if (
            i - last_trade
            <
            STRATEGY_PARAMS["cooldown"]
        ):
            continue

        if i <= 0:
            continue

        # --------------------------------------------------------
        # BASIC DATA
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
            continue

        trend_pass += 1

        # ========================================================
        # MARKET STRUCTURE
        # ========================================================

        structure = False

        for x in range(
            max(0, i - 50),
            i,
        ):

            if x in bullish_structure:
                structure = True
                break

        # --------------------------------------------------------
        # Detector safety fallback
        # --------------------------------------------------------

        if not bullish_structure:
            structure = True

        if not structure:
            continue

        structure_pass += 1

        # ========================================================
        # RSI
        # ========================================================

        if not (
            STRATEGY_PARAMS["rsi_low"]
            <
            rsi
            <
            STRATEGY_PARAMS["rsi_high"]
        ):
            continue

        rsi_pass += 1

        # ========================================================
        # EMA50 PULLBACK
        # ========================================================

        pullback_distance = (
            abs(price - ema50)
            /
            price
            *
            100
        )

        pullback = (
            STRATEGY_PARAMS["pullback_low"]
            <=
            pullback_distance
            <=
            STRATEGY_PARAMS["pullback_high"]
        )

        if not pullback:
            continue

        pullback_pass += 1

        # ========================================================
        # EMA20 EXTENSION
        # ========================================================

        ema20_extension_atr = (
            price - ema20
        ) / atr

        extension_ok = (
            ema20_extension_atr
            <=
            STRATEGY_PARAMS[
                "max_entry_extension_atr"
            ]
        )

        if not extension_ok:
            continue

        extension_pass += 1

        # ========================================================
        # VOLUME
        # ========================================================

        volume_ok = True
        volume_ratio = None

        if "volume" in df.columns:

            try:
                volume_window = (
                    df.volume.iloc[i - 20:i]
                )

                avg_volume = (
                    volume_window.mean()
                )

                current_volume = float(
                    df.volume.iloc[i]
                )

                if avg_volume > 0:

                    volume_ratio = (
                        current_volume
                        /
                        float(avg_volume)
                    )

                    volume_ok = (
                        volume_ratio >= 0.8
                    )

            except Exception:
                volume_ok = True

        if not volume_ok:
            continue

        volume_pass += 1

        # ========================================================
        # CURRENT CANDLE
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

        candle_range = (
            high_price - low_price
        )

        if candle_range <= 0:
            continue

        body = abs(
            close_price - open_price
        )

        candle_strength = (
            body
            /
            candle_range
        )

        lower_wick = (
            min(
                open_price,
                close_price,
            )
            -
            low_price
        )

        # Protect against tiny floating-point negatives.
        lower_wick = max(
            0.0,
            lower_wick,
        )

        bullish_body = (
            close_price > open_price
        )

        strong_body = (
            candle_strength
            >=
            STRATEGY_PARAMS[
                "candle_strength"
            ]
        )

        lower_wick_good = (
            lower_wick
            >=
            body
            *
            STRATEGY_PARAMS[
                "lower_wick_ratio"
            ]
        )

        higher_close = (
            close_price
            >
            previous_close
        )

        candle_stage += 1

        # ========================================================
        # CANDLE QUALITY BREAKDOWN
        #
        # These are diagnostic counters only.
        #
        # NONE of these conditions rejects the setup.
        # ========================================================

        if bullish_body:
            candle_bullish += 1

        if strong_body:
            candle_body_strength += 1

        if lower_wick_good:
            candle_lower_wick += 1

        if higher_close:
            candle_previous_close += 1

        # ========================================================
        # CONFIRMATION
        #
        # Confirmation is a BONUS, not a hard filter.
        # ========================================================

        confirmation_bars = max(
            1,
            int(
                STRATEGY_PARAMS[
                    "confirmation_bars"
                ]
            ),
        )

        confirmation = True

        confirmation_start = max(
            1,
            i - confirmation_bars + 1,
        )

        for c in range(
            confirmation_start,
            i + 1,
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

                c_atr = float(
                    df.ATR.iloc[c]
                )

            except Exception:
                confirmation = False
                break

            if c_atr <= 0:
                continue

            # Weak confirmation if price closes below
            # either major short-term EMA.
            if (
                c_close <= c_ema20
                or
                c_close <= c_ema50
            ):
                confirmation = False
                break

            # Reject violent deterioration.
            if (
                c_close
                <
                previous_c_close
                -
                c_atr * 0.25
            ):
                confirmation = False
                break

        if confirmation:
            confirmation_pass += 1

        # ========================================================
        # CONFIDENCE
        # ========================================================

        confidence = 40

        # --------------------------------------------------------
        # TREND
        # --------------------------------------------------------

        if trend:
            confidence += 10

        # --------------------------------------------------------
        # MARKET STRUCTURE
        # --------------------------------------------------------

        if structure:
            confidence += 10

        # --------------------------------------------------------
        # RSI SWEET SPOT
        # --------------------------------------------------------

        if 40 < rsi < 65:
            confidence += 10

        # --------------------------------------------------------
        # STRONG PULLBACK LOCATION
        # --------------------------------------------------------

        if pullback_distance <= 0.4:
            confidence += 5

        # --------------------------------------------------------
        # VOLUME
        # --------------------------------------------------------

        if volume_ok:
            confidence += 5

        # ========================================================
        # CANDLE QUALITY
        #
        # IMPORTANT:
        #
        # Candle quality is now a SCORE.
        #
        # Maximum candle contribution = +10.
        #
        # This prevents a single candle characteristic from
        # completely killing otherwise good market conditions.
        # ========================================================

        candle_score = 0

        # Bullish body
        if bullish_body:
            candle_score += 3

        # Strong body
        if strong_body:
            candle_score += 2

        # Good lower wick / rejection
        if lower_wick_good:
            candle_score += 3

        # Close above previous candle
        if higher_close:
            candle_score += 2

        confidence += candle_score

        # --------------------------------------------------------
        # Confirmation
        # --------------------------------------------------------

        if confirmation:
            confidence += STRATEGY_PARAMS[
                "confirmation_bonus"
            ]

        # --------------------------------------------------------
        # Clean EMA20 extension
        # --------------------------------------------------------

        if (
            ema20_extension_atr
            <=
            STRATEGY_PARAMS[
                "clean_extension_atr"
            ]
        ):
            confidence += 5

        # --------------------------------------------------------
        # Cap confidence
        # --------------------------------------------------------

        confidence = min(
            100,
            confidence,
        )

        # --------------------------------------------------------
        # FINAL CONFIDENCE FILTER
        # --------------------------------------------------------

        if (
            confidence
            <
            STRATEGY_PARAMS[
                "confidence_min"
            ]
        ):
            continue

        confidence_pass += 1

        # ========================================================
        # FINAL SIGNAL
        # ========================================================

        signals[i] = 1

        signal_pass += 1

        last_trade = i

        # ========================================================
        # AI CONTEXT
        # ========================================================

        ai_context[i] = {
            "confidence": int(
                confidence
            ),

            "level": (
                "HIGH"
                if confidence >= 85
                else "MEDIUM"
            ),

            "decision": "STRONG_BUY",

            "score": int(
                confidence
            ),

            "trend": bool(
                trend
            ),

            "structure": bool(
                structure
            ),

            "rsi": round(
                rsi,
                2,
            ),

            "pullback_distance": round(
                pullback_distance,
                4,
            ),

            "volume_ok": bool(
                volume_ok
            ),

            "volume_ratio": (
                round(
                    volume_ratio,
                    3,
                )
                if volume_ratio is not None
                else None
            ),

            "candle_strength": round(
                candle_strength,
                4,
            ),

            "candle_score": int(
                candle_score
            ),

            "bullish_candle": bool(
                bullish_body
            ),

            "strong_body": bool(
                strong_body
            ),

            "lower_wick_good": bool(
                lower_wick_good
            ),

            "higher_close": bool(
                higher_close
            ),

            "confirmation": bool(
                confirmation
            ),

            "ema20_extension_atr": round(
                ema20_extension_atr,
                3,
            ),
        }

    # ============================================================
    # DEBUG
    # ============================================================

    print()
    print("SIGNAL DEBUG")
    print("----------------")

    print(
        "range:",
        start_index,
        "->",
        end_index,
    )

    print(
        "trend:",
        trend_pass,
    )

    print(
        "structure:",
        structure_pass,
    )

    print(
        "rsi:",
        rsi_pass,
    )

    print(
        "pullback:",
        pullback_pass,
    )

    print(
        "extension:",
        extension_pass,
    )

    print(
        "volume:",
        volume_pass,
    )

    print(
        "candle_stage:",
        candle_stage,
    )

    print(
        "candle_bullish:",
        candle_bullish,
    )

    print(
        "candle_body_strength:",
        candle_body_strength,
    )

    print(
        "candle_lower_wick:",
        candle_lower_wick,
    )

    print(
        "candle_previous_close:",
        candle_previous_close,
    )

    print(
        "confirmation:",
        confirmation_pass,
    )

    print(
        "confidence:",
        confidence_pass,
    )

    print(
        "signals:",
        signal_pass,
    )

    print("----------------")

    return signals, ai_context