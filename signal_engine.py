import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from indicators import (
    compute_indicators,
    support_resistance,
    detect_candle_pattern,
)

from config import (
    RISK_PERCENT,
    CRYPTO_PAIRS,
    DEFAULT_RR_RATIO,
    CONFIDENCE_THRESHOLD,
    MIN_CONFLUENCE,
    REQUIRE_MTF_ALIGNED,
)

from session_manager import get_current_session
from market_structure import find_swing_points, analyze_structure


logger = logging.getLogger(__name__)


GOLD_PAIRS = {"XAU/USD", "XAUUSD"}
SILVER_PAIRS = {"XAG/USD", "XAGUSD"}


# ============================================================
# SIGNAL DATA MODEL
# ============================================================

@dataclass
class Signal:
    pair: str
    direction: str

    confidence: int
    confluence: int
    mtf_aligned: bool

    entry: float
    sl: float

    tp1: float
    tp2: float
    tp3: float

    partial_tp: float
    invalidation: float

    sl_pips: float
    tp1_pips: float
    tp2_pips: float
    tp3_pips: float

    rr_ratio: float

    lot_size: float
    risk_usd: float

    asset_type: str

    trend: str
    volatility: str

    session: str
    session_quality: str

    adx: float
    rsi: float

    macd_signal: str
    stoch_signal: str
    cci_signal: str
    williams_signal: str
    bb_signal: str

    candle_pattern: str

    tf_breakdown: dict = field(default_factory=dict)

    news_blocked: bool = False
    news_reason: str = ""

    news_bullish: int = 0
    news_bearish: int = 0
    news_sentiment: str = ""

    tp_reachable: bool = True
    tp_reach_reason: str = ""

    no_trade: bool = False
    no_trade_reasons: list = field(default_factory=list)

    warnings: list = field(default_factory=list)

    symbol: str = ""


# ============================================================
# ASSET DETECTION
# ============================================================

def is_crypto(pair: str) -> bool:
    return pair in CRYPTO_PAIRS


def is_gold(pair: str) -> bool:
    return pair.upper().replace("/", "") == "XAUUSD"


def is_silver(pair: str) -> bool:
    return pair.upper().replace("/", "") == "XAGUSD"


# ============================================================
# PRICE / PIP HELPERS
# ============================================================

def pip_value(pair: str, price: float) -> float:
    """
    Returns the price movement represented by one displayed pip.

    Forex:
        EUR/USD = 0.0001
        USD/JPY = 0.01

    Gold:
        0.10

    Silver:
        0.01

    Crypto:
        1.00 USD price movement.

    NOTE:
        For crypto, this is primarily a display conversion.
        Position sizing uses actual price distance.
    """

    if is_crypto(pair):
        return 1.0

    if is_gold(pair):
        return 0.1

    if is_silver(pair):
        return 0.01

    if "JPY" in pair.upper():
        return 0.01

    return 0.0001


def price_to_pips(pair: str, a: float, b: float) -> float:
    """
    Converts a price difference into the bot's displayed pip units.
    """

    difference = abs(float(a) - float(b))

    pip_size = pip_value(
        pair,
        (float(a) + float(b)) / 2,
    )

    if pip_size <= 0:
        return 0.0

    return round(difference / pip_size, 1)


# ============================================================
# POSITION SIZING
# ============================================================

def calc_lot(
    pair: str,
    sl_pips: float,
    balance: float,
    price: float,
    entry: Optional[float] = None,
    stop_loss: Optional[float] = None,
) -> float:
    """
    Calculate position size based on the configured account risk.

    IMPORTANT:

    Forex:
        Uses pip-based position sizing.

    Gold/Silver:
        Uses the existing simplified pip model.

    Crypto:
        Uses ACTUAL price distance.

        Example:

            Balance = $400
            Risk = 1%
            Risk amount = $4

            ETH entry = 1879.99
            ETH stop  = 1865.62

            Price risk = 14.37 USD per ETH

            Quantity = 4 / 14.37
                     ≈ 0.278 ETH

        Therefore crypto is NOT calculated as:

            risk / sl_pips

        because crypto "pips" are only a display unit.
    """

    risk_usd = balance * RISK_PERCENT / 100.0

    if risk_usd <= 0:
        return 0.0

    # --------------------------------------------------------
    # CRYPTO
    # --------------------------------------------------------

    if is_crypto(pair):

        # Prefer actual entry/SL values when supplied.
        if entry is not None and stop_loss is not None:
            price_distance = abs(
                float(entry) - float(stop_loss)
            )

        else:
            # Fallback if only sl_pips is available.
            price_distance = (
                abs(float(sl_pips))
                * pip_value(pair, price)
            )

        if price_distance <= 0:
            return 0.0

        quantity = risk_usd / price_distance

        return round(quantity, 4)

    # --------------------------------------------------------
    # GOLD / SILVER
    # --------------------------------------------------------

    if is_gold(pair) or is_silver(pair):

        if sl_pips <= 0:
            return 0.01

        lot = risk_usd / sl_pips

        return max(
            0.01,
            round(lot, 2),
        )

    # --------------------------------------------------------
    # FOREX
    # --------------------------------------------------------

    if sl_pips <= 0:
        return 0.01

    if "JPY" in pair.upper():
        pip_usd = 9.09
    else:
        pip_usd = 10.0

    lot = risk_usd / (
        sl_pips * pip_usd
    )

    return max(
        0.01,
        round(lot, 2),
    )


# ============================================================
# DECIMAL PLACES
# ============================================================

def decimal_places(pair: str, price: float) -> int:

    if is_crypto(pair):
        if price >= 100:
            return 2

        return 4

    if is_gold(pair) or is_silver(pair):
        return 2

    if "JPY" in pair.upper():
        return 3

    return 5


# ============================================================
# INDICATOR SCORING
# ============================================================

def score_indicators(row, direction):

    def get(key):
        value = (
            row[key]
            if hasattr(row, "__getitem__")
            else getattr(row, key)
        )

        if isinstance(value, pd.Series):
            value = value.iloc[0]

        return float(value)

    buy_votes = 0
    sell_votes = 0

    signals = {}

    # --------------------------------------------------------
    # RSI
    # --------------------------------------------------------

    rsi = get("rsi")

    if rsi < 30:
        buy_votes += 1
        signals["rsi"] = "BUY"

    elif 30 <= rsi < 45:
        buy_votes += 1
        signals["rsi"] = "BUY"

    elif 45 <= rsi <= 55:
        signals["rsi"] = "NEUTRAL"

    elif 55 < rsi <= 70:
        buy_votes += 1
        signals["rsi"] = "BUY"

    else:
        sell_votes += 1
        signals["rsi"] = "SELL"

    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------

    macd = get("macd")
    macd_signal = get("macd_signal")
    macd_hist = get("macd_hist")

    if macd > macd_signal and macd_hist > 0:
        buy_votes += 1
        signals["macd"] = "BUY"

    elif macd < macd_signal and macd_hist < 0:
        sell_votes += 1
        signals["macd"] = "SELL"

    else:
        signals["macd"] = "NEUTRAL"

    # --------------------------------------------------------
    # STOCHASTIC
    # --------------------------------------------------------

    stoch_k = get("stoch_k")
    stoch_d = get("stoch_d")

    if stoch_k > stoch_d and stoch_k < 80:
        buy_votes += 1
        signals["stoch"] = "BUY"

    elif stoch_k < stoch_d and stoch_k > 20:
        sell_votes += 1
        signals["stoch"] = "SELL"

    else:
        signals["stoch"] = "NEUTRAL"

    # --------------------------------------------------------
    # BOLLINGER BANDS
    # --------------------------------------------------------

    bb = get("bb_pct")

    if bb < 0.2:
        buy_votes += 1
        signals["bb"] = "BUY"

    elif bb > 0.8:
        sell_votes += 1
        signals["bb"] = "SELL"

    else:
        signals["bb"] = "NEUTRAL"

    # ATR is informational only.
    signals["atr"] = "NEUTRAL"

    # --------------------------------------------------------
    # ADX + DI
    # --------------------------------------------------------

    adx = get("adx")
    plus_di = get("plus_di")
    minus_di = get("minus_di")

    if adx > 25 and plus_di > minus_di:
        buy_votes += 1
        signals["adx"] = "BUY"

    elif adx > 25 and minus_di > plus_di:
        sell_votes += 1
        signals["adx"] = "SELL"

    else:
        signals["adx"] = "NEUTRAL"

    # --------------------------------------------------------
    # CCI
    # --------------------------------------------------------

    cci = get("cci")

    if cci < -100:
        buy_votes += 1
        signals["cci"] = "BUY"

    elif cci > 100:
        sell_votes += 1
        signals["cci"] = "SELL"

    else:
        signals["cci"] = "NEUTRAL"

    # --------------------------------------------------------
    # WILLIAMS %R
    # --------------------------------------------------------

    williams = get("williams_r")

    if williams < -80:
        buy_votes += 1
        signals["williams"] = "BUY"

    elif williams > -20:
        sell_votes += 1
        signals["williams"] = "SELL"

    else:
        signals["williams"] = "NEUTRAL"

    return buy_votes, sell_votes, signals


# ============================================================
# MARKET REGIME
# ============================================================

def market_regime(df):

    row = df.iloc[-1]

    ema9 = float(row["ema9"])
    ema21 = float(row["ema21"])
    ema50 = float(row["ema50"])
    ema200 = float(row["ema200"])

    adx = float(row["adx"])
    atr = float(row["atr"])
    close = float(row["close"])

    if (
        ema9 > ema21
        and ema21 > ema50
        and close > ema200
    ):
        trend = "Trending Up 📈"

    elif (
        ema9 < ema21
        and ema21 < ema50
        and close < ema200
    ):
        trend = "Trending Down 📉"

    elif adx > 25:
        trend = "Trending"

    else:
        trend = "Ranging ↔️"

    atr_pct = (
        (atr / close) * 100
        if close > 0
        else 0
    )

    if atr_pct > 1.0:
        volatility = "High ⚡"

    elif atr_pct > 0.3:
        volatility = "Normal"

    else:
        volatility = "Low 😴"

    return trend, volatility


# ============================================================
# DAILY BIAS
# ============================================================

def get_daily_bias(df_daily):

    if df_daily is None:
        return "NEUTRAL"

    if len(df_daily) < 2:
        return "NEUTRAL"

    row = df_daily.iloc[-1]

    close = float(row["close"])
    ema50 = float(row["ema50"])
    ema200 = float(row["ema200"])

    if close > ema200 and ema50 > ema200:
        return "BUY"

    elif close < ema200 and ema50 < ema200:
        return "SELL"

    return "NEUTRAL"


# ============================================================
# NEWS SENTIMENT
# ============================================================

async def _score_news_sentiment(pair):

    try:

        from news_filter import get_upcoming_events

        events = await get_upcoming_events(
            hours=12
        )

        bullish_keywords = [
            "beat",
            "better",
            "growth",
            "strong",
            "rise",
            "gain",
            "surplus",
            "positive",
            "above forecast",
        ]

        bearish_keywords = [
            "miss",
            "weak",
            "fall",
            "drop",
            "below",
            "cut",
            "deficit",
            "negative",
            "rate hike",
            "hike",
        ]

        bullish = 0
        bearish = 0

        currencies = pair.replace("/", "").upper()

        for event in events:

            name = event.get(
                "event",
                "",
            ).lower()

            currency = event.get(
                "currency",
                "",
            ).upper()

            if currency and currency not in currencies:
                continue

            for keyword in bullish_keywords:

                if keyword in name:
                    bullish += 1
                    break

            for keyword in bearish_keywords:

                if keyword in name:
                    bearish += 1
                    break

        if bullish == 0 and bearish == 0:
            label = "NEUTRAL"

        elif bullish > bearish * 1.5:
            label = "BULLISH"

        elif bearish > bullish * 1.5:
            label = "BEARISH"

        else:
            label = "MIXED"

        return (
            bullish,
            bearish,
            label,
        )

    except Exception:
        return 0, 0, "NEUTRAL"


# ============================================================
# TP REACHABILITY
# ============================================================

def _check_tp_reachable(
    direction,
    entry,
    tp1,
    support,
    resistance,
    atr,
    pair,
):

    if direction == "BUY":

        tp_distance = tp1 - entry

        if (
            resistance > entry
            and resistance < tp1
        ):

            if (
                resistance - entry
                < tp_distance * 0.4
            ):
                return (
                    False,
                    f"Resistance at "
                    f"{resistance:.{decimal_places(pair, entry)}f} "
                    f"blocks TP1",
                )

    else:

        tp_distance = entry - tp1

        if (
            support < entry
            and support > tp1
        ):

            if (
                entry - support
                < tp_distance * 0.4
            ):
                return (
                    False,
                    f"Support at "
                    f"{support:.{decimal_places(pair, entry)}f} "
                    f"blocks TP1",
                )

    return True, ""


# ============================================================
# TIMEFRAME LABELS
# ============================================================

TF_LABELS = {
    "15min": "15M",
    "1h": "1H",
    "4h": "4H",
    "1day": "D1",
}


# ============================================================
# TIMEFRAME BREAKDOWN
# ============================================================

def build_tf_breakdown(
    processed,
    final_direction,
):

    breakdown = {}

    for tf in [
        "15min",
        "1h",
        "4h",
        "1day",
    ]:

        if tf not in processed:
            continue

        df = processed[tf]

        row = df.iloc[-1]

        buy_votes, sell_votes, _ = score_indicators(
            row,
            "BUY",
        )

        if buy_votes >= sell_votes:
            tf_direction = "BUY"
            votes = buy_votes
        else:
            tf_direction = "SELL"
            votes = sell_votes

        label = TF_LABELS.get(
            tf,
            tf.upper(),
        )

        breakdown[label] = {
            "direction": tf_direction,
            "votes": f"{votes}/8",
            "rsi": round(
                float(row["rsi"]),
                1,
            ),
            "adx": round(
                float(row["adx"]),
                1,
            ),
            "agree": (
                tf_direction
                == final_direction
            ),
        }

    return breakdown


# ============================================================
# STRUCTURE / LIQUIDITY REFINEMENT
# ============================================================

def _structure_levels(df: pd.DataFrame, price: float):
    """Return nearest confirmed swing support/resistance and structure events."""
    try:
        swing_highs, swing_lows = find_swing_points(df, strength=3)
    except Exception as exc:
        logger.warning("Structure swing detection failed: %s", exc)
        swing_highs, swing_lows = [], []

    resistance_candidates = sorted(
        [float(x["price"]) for x in swing_highs if float(x["price"]) > price],
        key=lambda x: x,
    )
    support_candidates = sorted(
        [float(x["price"]) for x in swing_lows if float(x["price"]) < price],
        key=lambda x: x,
        reverse=True,
    )

    support = support_candidates[0] if support_candidates else None
    resistance = resistance_candidates[0] if resistance_candidates else None

    # Conservative fallbacks from the existing indicator implementation.
    if support is None or resistance is None:
        fallback_support, fallback_resistance = support_resistance(df)
        if support is None:
            support = float(fallback_support) if fallback_support else None
        if resistance is None:
            resistance = float(fallback_resistance) if fallback_resistance else None

    try:
        events = analyze_structure(df)
    except Exception:
        events = []

    return support, resistance, support_candidates, resistance_candidates, events


def _structure_target_candidates(
    direction: str,
    entry: float,
    atr: float,
    sl_distance: float,
    support_candidates,
    resistance_candidates,
):
    """Build structure-aware target candidates while skipping nearby obstacles."""
    if direction == "BUY":
        levels = resistance_candidates
    else:
        levels = support_candidates

    min_clear_distance = max(atr * 0.75, sl_distance * 1.05)
    clear_levels = [
        level for level in levels
        if abs(level - entry) >= min_clear_distance
    ]

    if not clear_levels:
        return []

    return clear_levels[:3]


def _build_trade_levels(
    direction: str,
    entry: float,
    atr: float,
    dec: int,
    support: Optional[float],
    resistance: Optional[float],
    support_candidates,
    resistance_candidates,
):
    """Build structure-aware SL/TP levels with ATR fallbacks."""
    base_atr = max(float(atr), entry * 0.001)

    # Start from a conventional ATR risk, then move the stop beyond structure
    # when a meaningful swing exists. This preserves a minimum breathing room.
    min_sl_distance = base_atr * 1.25
    buffer = base_atr * 0.20

    if direction == "BUY":
        if support is not None and support < entry:
            structural_sl = support - buffer
            sl_distance = max(entry - structural_sl, min_sl_distance)
        else:
            sl_distance = base_atr * 1.5
        sl = round(entry - sl_distance, dec)

    else:
        if resistance is not None and resistance > entry:
            structural_sl = resistance + buffer
            sl_distance = max(structural_sl - entry, min_sl_distance)
        else:
            sl_distance = base_atr * 1.5
        sl = round(entry + sl_distance, dec)

    target_levels = _structure_target_candidates(
        direction,
        entry,
        base_atr,
        sl_distance,
        support_candidates,
        resistance_candidates,
    )

    # If structure supplies viable levels, use them first. Otherwise fall back
    # to a volatility ladder.
    targets = []
    if direction == "BUY":
        targets = [x for x in target_levels if x > entry]
    else:
        targets = [x for x in target_levels if x < entry]

    if targets:
        tp1_raw = targets[0]
        tp2_raw = targets[1] if len(targets) > 1 else entry + (2.0 * sl_distance) * (1 if direction == "BUY" else -1)
        tp3_raw = targets[2] if len(targets) > 2 else entry + (3.0 * sl_distance) * (1 if direction == "BUY" else -1)
    else:
        sign = 1.0 if direction == "BUY" else -1.0
        tp1_raw = entry + sign * sl_distance * 1.5
        tp2_raw = entry + sign * sl_distance * 2.5
        tp3_raw = entry + sign * sl_distance * 3.5

    # Enforce increasing distance and a minimum 1R TP1.
    sign = 1.0 if direction == "BUY" else -1.0
    min_tp1 = entry + sign * sl_distance * 1.0
    min_tp2 = entry + sign * sl_distance * 2.0
    min_tp3 = entry + sign * sl_distance * 3.0

    if direction == "BUY":
        tp1_raw = max(tp1_raw, min_tp1)
        tp2_raw = max(tp2_raw, min_tp2, tp1_raw + sl_distance * 0.5)
        tp3_raw = max(tp3_raw, min_tp3, tp2_raw + sl_distance * 0.5)
    else:
        tp1_raw = min(tp1_raw, min_tp1)
        tp2_raw = min(tp2_raw, min_tp2, tp1_raw - sl_distance * 0.5)
        tp3_raw = min(tp3_raw, min_tp3, tp2_raw - sl_distance * 0.5)

    partial_tp = round(entry + sign * sl_distance * 0.5, dec)
    tp1 = round(tp1_raw, dec)
    tp2 = round(tp2_raw, dec)
    tp3 = round(tp3_raw, dec)
    invalidation = round(sl - sign * sl_distance * 0.5, dec)

    return sl, partial_tp, tp1, tp2, tp3, invalidation, sl_distance, bool(targets)


# ============================================================
# MAIN PAIR ANALYSIS
# ============================================================

async def analyze_pair(
    pair,
    tf_data,
    balance,
):

    from news_filter import check_news_block

    no_trade_reasons = []
    warnings = []

    confidence_penalty = 0

    crypto = is_crypto(pair)
    gold = is_gold(pair)

    # --------------------------------------------------------
    # INDICATORS
    # --------------------------------------------------------

    try:

        processed = {
            tf: compute_indicators(
                df.copy()
            )
            for tf, df in tf_data.items()
        }

    except Exception as e:

        logger.warning(
            f"{pair} indicators error: {e}"
        )

        return None

    # --------------------------------------------------------
    # NEWS BLOCK
    # --------------------------------------------------------

    news_blocked, news_reason = await check_news_block(
        pair
    )

    if news_blocked and not crypto:

        no_trade_reasons.append(
            news_reason
        )

    elif news_blocked and crypto:

        warnings.append(
            f"📰 News caution: {news_reason}"
        )

        confidence_penalty += 5

    # --------------------------------------------------------
    # NEWS SENTIMENT
    # --------------------------------------------------------

    (
        news_bullish,
        news_bearish,
        news_sentiment,
    ) = await _score_news_sentiment(
        pair
    )

    # --------------------------------------------------------
    # PRIMARY TIMEFRAME
    # --------------------------------------------------------

    if "1h" in processed:

        df_1h = processed["1h"]

    elif "4h" in processed:

        df_1h = processed["4h"]

    else:

        df_1h = list(
            processed.values()
        )[-1]

    row = df_1h.iloc[-1]

    close = float(
        row["close"]
    )

    dec = decimal_places(
        pair,
        close,
    )

    # --------------------------------------------------------
    # MULTI-TIMEFRAME VOTES
    # --------------------------------------------------------

    tf_buy_votes = 0
    tf_sell_votes = 0

    for tf, df in processed.items():

        if tf == "1day":
            continue

        r = df.iloc[-1]

        buy_votes, sell_votes, _ = score_indicators(
            r,
            "BUY",
        )

        if buy_votes > sell_votes:

            tf_buy_votes += 1

        elif sell_votes > buy_votes:

            tf_sell_votes += 1

    total_tfs = max(
        len(processed) - 1,
        1,
    )

    # --------------------------------------------------------
    # FINAL DIRECTION
    # --------------------------------------------------------

    if tf_buy_votes == tf_sell_votes:

        buy_1h, sell_1h, _ = score_indicators(
            row,
            "BUY",
        )

        if buy_1h >= sell_1h:
            direction = "BUY"
        else:
            direction = "SELL"

    else:

        if tf_buy_votes > tf_sell_votes:
            direction = "BUY"
        else:
            direction = "SELL"

    # Require a difference of at least two timeframes
    # for MTF alignment.

    mtf_aligned = (
        abs(
            tf_buy_votes
            - tf_sell_votes
        )
        >= 2
    )

    tf_breakdown = build_tf_breakdown(
        processed,
        direction,
    )

    # --------------------------------------------------------
    # DAILY BIAS
    # --------------------------------------------------------

    df_daily = processed.get(
        "1day"
    )

    daily_bias = get_daily_bias(
        df_daily
    )

    if (
        daily_bias != "NEUTRAL"
        and daily_bias != direction
    ):

        if gold:

            no_trade_reasons.append(
                f"🚫 Daily trend is "
                f"{daily_bias} — "
                f"{direction} on gold blocked"
            )

        else:

            warnings.append(
                f"⚠️ Daily EMA200 bias is "
                f"{daily_bias} — conflicts "
                f"with {direction}"
            )

            confidence_penalty += 20

    # --------------------------------------------------------
    # NEWS DIRECTION CONFLICT
    # --------------------------------------------------------

    if (
        news_sentiment == "BEARISH"
        and direction == "BUY"
    ):

        warnings.append(
            "⚠️ News sentiment bearish — "
            "conflicts with BUY"
        )

        confidence_penalty += 8

    elif (
        news_sentiment == "BULLISH"
        and direction == "SELL"
    ):

        warnings.append(
            "⚠️ News sentiment bullish — "
            "conflicts with SELL"
        )

        confidence_penalty += 8

    elif news_sentiment == "MIXED":

        warnings.append(
            "⚠️ Mixed news sentiment — caution"
        )

        confidence_penalty += 4

    # --------------------------------------------------------
    # INDICATOR CONFLUENCE
    # --------------------------------------------------------

    buy_votes, sell_votes, ind_signals = score_indicators(
        row,
        direction,
    )

    if direction == "BUY":

        confluence = buy_votes

    else:

        confluence = sell_votes

    if direction == "BUY":

        tf_agree = tf_buy_votes

    else:

        tf_agree = tf_sell_votes

    # --------------------------------------------------------
    # CONFIDENCE
    # --------------------------------------------------------

    confidence = int(
        (
            (confluence / 8) * 0.5
            +
            (tf_agree / total_tfs) * 0.5
        )
        * 100
    )

    confidence = max(
        0,
        confidence - confidence_penalty,
    )

    confidence = min(
        confidence,
        99,
    )

    # --------------------------------------------------------
    # QUALITY GATES
    # --------------------------------------------------------

    if confluence < MIN_CONFLUENCE:

        no_trade_reasons.append(
            f"📊 Only {confluence}/8 "
            f"indicators confirm — "
            f"need ≥{MIN_CONFLUENCE}"
        )

    if (
        REQUIRE_MTF_ALIGNED
        and not mtf_aligned
    ):

        no_trade_reasons.append(
            f"📊 Timeframes not aligned "
            f"(BUY {tf_buy_votes} vs "
            f"SELL {tf_sell_votes}) — "
            f"MTF alignment required"
        )

    # --------------------------------------------------------
    # STRUCTURE / LIQUIDITY LEVELS
    # --------------------------------------------------------

    (
        support,
        resistance,
        support_candidates,
        resistance_candidates,
        structure_events,
    ) = _structure_levels(
        df_1h,
        close,
    )

    # Entry location: block only when price is genuinely sitting on
    # the nearest confirmed structure. A nearby-but-not-touching level
    # becomes a warning instead.
    if direction == "BUY" and resistance is not None and resistance > close:
        dist_pct = (resistance - close) / close if close > 0 else 1.0
        if dist_pct <= 0.0005:
            no_trade_reasons.append(
                f"⚠️ Entry on resistance ({resistance:.{dec}f})"
            )
        elif dist_pct <= 0.0025:
            warnings.append(
                f"⚠️ Nearby resistance ({resistance:.{dec}f})"
            )
            confidence = max(0, confidence - 3)

    elif direction == "SELL" and support is not None and support < close:
        dist_pct = (close - support) / close if close > 0 else 1.0
        if dist_pct <= 0.0005:
            no_trade_reasons.append(
                f"⚠️ Entry on support ({support:.{dec}f})"
            )
        elif dist_pct <= 0.0025:
            warnings.append(
                f"⚠️ Nearby support ({support:.{dec}f})"
            )
            confidence = max(0, confidence - 3)

    # Recent BOS/CHOCH events are contextual evidence, not an arbitrary
    # directional override.
    if structure_events:
        latest_event = structure_events[-1]
        if latest_event.direction == "BULLISH" and direction == "BUY":
            warnings.append(
                f"🧱 Structure confirms BUY ({latest_event.event})"
            )
        elif latest_event.direction == "BEARISH" and direction == "SELL":
            warnings.append(
                f"🧱 Structure confirms SELL ({latest_event.event})"
            )
        elif (
            latest_event.direction == "BULLISH" and direction == "SELL"
        ) or (
            latest_event.direction == "BEARISH" and direction == "BUY"
        ):
            warnings.append(
                f"⚠️ Latest structure event {latest_event.event} conflicts with {direction}"
            )
            confidence = max(0, confidence - 5)

    # --------------------------------------------------------
    # CONFIDENCE GATES
    # --------------------------------------------------------

    if confidence < 30:

        no_trade_reasons.append(
            f"📊 Confidence too low "
            f"({confidence}%) — need ≥30%"
        )

    if confidence < CONFIDENCE_THRESHOLD:

        no_trade_reasons.append(
            f"📊 Confidence below threshold "
            f"({confidence}% < "
            f"{CONFIDENCE_THRESHOLD}%)"
        )

    # --------------------------------------------------------
    # STRUCTURE-AWARE SL / TP
    # --------------------------------------------------------

    atr = max(
        float(row["atr"]),
        close * 0.001,
    )

    (
        sl,
        partial_tp,
        tp1,
        tp2,
        tp3,
        invalidation,
        sl_dist,
        used_structure_targets,
    ) = _build_trade_levels(
        direction=direction,
        entry=close,
        atr=atr,
        dec=dec,
        support=support,
        resistance=resistance,
        support_candidates=support_candidates,
        resistance_candidates=resistance_candidates,
    )

    if used_structure_targets:
        warnings.append("🎯 Targets refined from confirmed structure")
    else:
        warnings.append("🎯 No clear structural target; ATR fallback used")

    # --------------------------------------------------------
    # PIP DISTANCES
    # --------------------------------------------------------

    sl_pips = price_to_pips(
        pair,
        close,
        sl,
    )

    tp1_pips = price_to_pips(
        pair,
        close,
        tp1,
    )

    tp2_pips = price_to_pips(
        pair,
        close,
        tp2,
    )

    tp3_pips = price_to_pips(
        pair,
        close,
        tp3,
    )

    # --------------------------------------------------------
    # R:R
    # --------------------------------------------------------

    rr = (
        round(
            tp2_pips / sl_pips,
            1,
        )
        if sl_pips > 0
        else 0
    )

    if rr < DEFAULT_RR_RATIO * 0.90:
        no_trade_reasons.append(
            f"📐 R:R too low ({rr:.1f}) — target {DEFAULT_RR_RATIO:.1f}"
        )

    # --------------------------------------------------------
    # POSITION SIZE
    # --------------------------------------------------------

    lot = calc_lot(
        pair=pair,
        sl_pips=sl_pips,
        balance=balance,
        price=close,
        entry=close,
        stop_loss=sl,
    )

    risk_usd = round(
        balance
        * RISK_PERCENT
        / 100,
        2,
    )

    # --------------------------------------------------------
    # TP REACHABILITY / STRUCTURAL OBSTRUCTION
    # --------------------------------------------------------

    (
        tp_reachable,
        tp_reach_reason,
    ) = _check_tp_reachable(
        direction,
        close,
        tp1,
        support,
        resistance,
        atr,
        pair,
    )

    if not tp_reachable:
        no_trade_reasons.append(
            f"🎯 {tp_reach_reason}"
        )

    # --------------------------------------------------------
    # MARKET REGIME
    # --------------------------------------------------------

    trend, volatility = market_regime(
        df_1h
    )

    # --------------------------------------------------------
    # SESSION
    # --------------------------------------------------------

    session_name, is_active = (
        get_current_session()
    )

    if "Overlap" in session_name:

        session_quality = "High ✅"

    elif is_active:

        session_quality = "Medium"

    else:

        session_quality = "Low"

    # --------------------------------------------------------
    # CANDLE PATTERN
    # --------------------------------------------------------

    candle = detect_candle_pattern(
        df_1h
    )

    # --------------------------------------------------------
    # ASSET TYPE
    # --------------------------------------------------------

    if is_gold(pair):

        asset_type = "GOLD 🥇"

    elif is_silver(pair):

        asset_type = "SILVER 🥈"

    elif is_crypto(pair):

        asset_type = "CRYPTO ₿"

    else:

        asset_type = "FOREX 💱"

    # --------------------------------------------------------
    # RETURN SIGNAL
    # --------------------------------------------------------

    return Signal(
        pair=pair,
        symbol=pair,

        direction=direction,

        confidence=confidence,
        confluence=confluence,
        mtf_aligned=mtf_aligned,

        entry=round(
            close,
            dec,
        ),

        sl=sl,

        tp1=tp1,
        tp2=tp2,
        tp3=tp3,

        partial_tp=partial_tp,
        invalidation=invalidation,

        sl_pips=sl_pips,
        tp1_pips=tp1_pips,
        tp2_pips=tp2_pips,
        tp3_pips=tp3_pips,

        rr_ratio=rr,

        lot_size=lot,
        risk_usd=risk_usd,

        asset_type=asset_type,

        trend=trend,
        volatility=volatility,

        session=session_name,
        session_quality=session_quality,

        adx=round(
            float(row["adx"]),
            1,
        ),

        rsi=round(
            float(row["rsi"]),
            2,
        ),

        macd_signal=ind_signals.get(
            "macd",
            "NEUTRAL",
        ),

        stoch_signal=ind_signals.get(
            "stoch",
            "NEUTRAL",
        ),

        cci_signal=ind_signals.get(
            "cci",
            "NEUTRAL",
        ),

        williams_signal=ind_signals.get(
            "williams",
            "NEUTRAL",
        ),

        bb_signal=ind_signals.get(
            "bb",
            "NEUTRAL",
        ),

        candle_pattern=candle,

        tf_breakdown=tf_breakdown,

        news_blocked=news_blocked,
        news_reason=news_reason,

        news_bullish=news_bullish,
        news_bearish=news_bearish,
        news_sentiment=news_sentiment,

        tp_reachable=tp_reachable,
        tp_reach_reason=tp_reach_reason,

        no_trade=(
            len(no_trade_reasons) > 0
        ),

        no_trade_reasons=no_trade_reasons,

        warnings=warnings,
    )


# ============================================================
# NORMAL SCAN
# ============================================================

async def scan_pairs(
    data_map,
    balance,
):

    signals = []

    for pair, tfs in data_map.items():

        try:

            sig = await analyze_pair(
                pair,
                tfs,
                balance,
            )

            if sig and not sig.no_trade:

                signals.append(sig)

        except Exception as e:

            logger.warning(
                f"{pair} error: {e}"
            )

    signals.sort(
        key=lambda s: s.confidence,
        reverse=True,
    )

    return signals


# ============================================================
# FORCE SCAN
# ============================================================

async def force_scan_pairs(
    data_map,
    balance,
):

    signals = []

    for pair, tfs in data_map.items():

        try:

            sig = await analyze_pair(
                pair,
                tfs,
                balance,
            )

            if sig:
                signals.append(sig)

        except Exception as e:

            logger.warning(
                f"{pair} error: {e}"
            )

    signals.sort(
        key=lambda s: s.confidence,
        reverse=True,
    )

    return signals