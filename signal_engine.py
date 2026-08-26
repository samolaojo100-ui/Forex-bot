"""
TrendCraft AI — Signal Engine

Multi-timeframe signal generation only. No trade execution happens here.

Design:
    MARKET DATA
      -> INDICATORS
      -> MTF DIRECTION
      -> TREND / STRUCTURE
      -> EVIDENCE SCORE
      -> LOCATION / TP QUALITY
      -> QUALITY GATES
      -> RISK / POSITION SIZE
      -> Signal

Compatibility:
    Keeps the existing public Signal model, analyze_pair(), scan_pairs(),
    force_scan_pairs(), score_indicators(), calc_lot(), and helper APIs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from indicators import compute_indicators, support_resistance, detect_candle_pattern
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


# ============================================================
# CONSTANTS
# ============================================================

GOLD_PAIRS = {"XAU/USD", "XAUUSD"}
SILVER_PAIRS = {"XAG/USD", "XAGUSD"}

# MTF hierarchy. Higher timeframes have more directional weight.
MTF_WEIGHTS = {
    "15min": 0.5,   # execution / timing
    "1h": 1.0,      # primary setup timeframe
    "4h": 1.5,      # structural trend
    "1day": 1.5,    # macro bias
}

# Score groups. These sum to 100.
SCORE_WEIGHTS = {
    "indicators": 25.0,
    "mtf": 30.0,
    "trend": 15.0,
    "structure": 15.0,
    "location": 10.0,
    "daily": 5.0,
}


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

    # New diagnostic fields. Defaults preserve downstream compatibility.
    score_breakdown: dict = field(default_factory=dict)
    mtf_score: float = 0.0
    location_score: float = 0.0
    daily_bias: str = "NEUTRAL"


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
    difference = abs(float(a) - float(b))
    pip_size = pip_value(pair, (float(a) + float(b)) / 2)
    return round(difference / pip_size, 1) if pip_size > 0 else 0.0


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
    risk_usd = balance * RISK_PERCENT / 100.0
    if risk_usd <= 0:
        return 0.0

    if is_crypto(pair):
        if entry is not None and stop_loss is not None:
            price_distance = abs(float(entry) - float(stop_loss))
        else:
            price_distance = abs(float(sl_pips)) * pip_value(pair, price)
        return round(risk_usd / price_distance, 4) if price_distance > 0 else 0.0

    if is_gold(pair) or is_silver(pair):
        if sl_pips <= 0:
            return 0.01
        return max(0.01, round(risk_usd / sl_pips, 2))

    if sl_pips <= 0:
        return 0.01

    pip_usd = 9.09 if "JPY" in pair.upper() else 10.0
    return max(0.01, round(risk_usd / (sl_pips * pip_usd), 2))


# ============================================================
# NUMERIC HELPERS
# ============================================================

def decimal_places(pair: str, price: float) -> int:
    if is_crypto(pair):
        return 2 if price >= 100 else 4
    if is_gold(pair) or is_silver(pair):
        return 2
    if "JPY" in pair.upper():
        return 3
    return 5


def _safe_float(row, key: str, default: float = 0.0) -> float:
    try:
        value = row[key] if hasattr(row, "__getitem__") else getattr(row, key)
        if isinstance(value, pd.Series):
            value = value.iloc[0]
        value = float(value)
        return value if np.isfinite(value) else default
    except Exception:
        return default


# ============================================================
# INDICATOR SCORING
# ============================================================

def _infer_regime_from_row(row):
    """Infer the market regime used by directional indicator scoring."""
    ema9 = _safe_float(row, "ema9")
    ema21 = _safe_float(row, "ema21")
    ema50 = _safe_float(row, "ema50")
    ema200 = _safe_float(row, "ema200")
    close = _safe_float(row, "close")
    adx = _safe_float(row, "adx")

    if ema9 > ema21 > ema50 and close > ema200:
        return "Trending Up 📈"
    if ema9 < ema21 < ema50 and close < ema200:
        return "Trending Down 📉"
    if adx >= 25:
        return "Trending"
    return "Ranging ↔️"


def score_indicators(row, direction=None, regime=None):
    """
    Return directional votes for the eight-indicator model.

    The eight votes are:
        RSI, MACD, Stochastic, Bollinger Bands, ADX, CCI,
        Williams %R, EMA structure.

    ATR is deliberately diagnostic-only and never contributes a vote.

    BB, CCI and Williams are regime-aware. In a trend, momentum is treated
    as continuation evidence; in a range, the oscillators use mean-reversion
    thresholds. This prevents a strong uptrend riding the upper Bollinger
    Band from being scored as bearish simply because price is "high".
    """
    if regime is None:
        regime = _infer_regime_from_row(row)

    rsi = _safe_float(row, "rsi", 50.0)
    macd = _safe_float(row, "macd")
    macd_signal = _safe_float(row, "macd_signal")
    macd_hist = _safe_float(row, "macd_hist")
    stoch_k = _safe_float(row, "stoch_k", 50.0)
    stoch_d = _safe_float(row, "stoch_d", 50.0)
    bb = _safe_float(row, "bb_pct", 0.5)
    adx = _safe_float(row, "adx")
    plus_di = _safe_float(row, "plus_di")
    minus_di = _safe_float(row, "minus_di")
    cci = _safe_float(row, "cci")
    williams = _safe_float(row, "williams_r", -50.0)

    buy_votes = 0
    sell_votes = 0
    signals = {}

    # --------------------------------------------------------
    # RSI
    # --------------------------------------------------------
    if regime == "Ranging ↔️":
        if rsi <= 30:
            buy_votes += 1
            signals["rsi"] = "BUY"
        elif rsi >= 70:
            sell_votes += 1
            signals["rsi"] = "SELL"
        else:
            signals["rsi"] = "NEUTRAL"
    else:
        if 52 <= rsi <= 68:
            buy_votes += 1
            signals["rsi"] = "BUY"
        elif 32 <= rsi < 48:
            sell_votes += 1
            signals["rsi"] = "SELL"
        elif rsi < 30:
            buy_votes += 1
            signals["rsi"] = "BUY"
        elif rsi > 70:
            sell_votes += 1
            signals["rsi"] = "SELL"
        else:
            signals["rsi"] = "NEUTRAL"

    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------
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
    if regime == "Ranging ↔️":
        if stoch_k <= 20 and stoch_k > stoch_d:
            buy_votes += 1
            signals["stoch"] = "BUY"
        elif stoch_k >= 80 and stoch_k < stoch_d:
            sell_votes += 1
            signals["stoch"] = "SELL"
        else:
            signals["stoch"] = "NEUTRAL"
    else:
        if stoch_k > stoch_d and stoch_k < 90:
            buy_votes += 1
            signals["stoch"] = "BUY"
        elif stoch_k < stoch_d and stoch_k > 10:
            sell_votes += 1
            signals["stoch"] = "SELL"
        else:
            signals["stoch"] = "NEUTRAL"

    # --------------------------------------------------------
    # BOLLINGER %B
    # --------------------------------------------------------
    if regime == "Ranging ↔️":
        if bb <= 0.20:
            buy_votes += 1
            signals["bb"] = "BUY"
        elif bb >= 0.80:
            sell_votes += 1
            signals["bb"] = "SELL"
        else:
            signals["bb"] = "NEUTRAL"
    elif regime == "Trending Up 📈":
        if bb >= 0.55:
            buy_votes += 1
            signals["bb"] = "BUY"
        elif bb <= 0.25:
            signals["bb"] = "NEUTRAL"
        else:
            signals["bb"] = "NEUTRAL"
    elif regime == "Trending Down 📉":
        if bb <= 0.45:
            sell_votes += 1
            signals["bb"] = "SELL"
        elif bb >= 0.75:
            signals["bb"] = "NEUTRAL"
        else:
            signals["bb"] = "NEUTRAL"
    else:
        if bb >= 0.60:
            buy_votes += 1
            signals["bb"] = "BUY"
        elif bb <= 0.40:
            sell_votes += 1
            signals["bb"] = "SELL"
        else:
            signals["bb"] = "NEUTRAL"

    # ATR is intentionally not a vote. Keep the legacy field for consumers.
    signals["atr"] = "NEUTRAL"

    # --------------------------------------------------------
    # ADX / DI
    # --------------------------------------------------------
    if adx >= 20 and plus_di > minus_di:
        buy_votes += 1
        signals["adx"] = "BUY"
    elif adx >= 20 and minus_di > plus_di:
        sell_votes += 1
        signals["adx"] = "SELL"
    else:
        signals["adx"] = "NEUTRAL"

    # --------------------------------------------------------
    # CCI
    # --------------------------------------------------------
    if regime == "Ranging ↔️":
        if cci <= -100:
            buy_votes += 1
            signals["cci"] = "BUY"
        elif cci >= 100:
            sell_votes += 1
            signals["cci"] = "SELL"
        else:
            signals["cci"] = "NEUTRAL"
    else:
        if cci >= 100:
            buy_votes += 1
            signals["cci"] = "BUY"
        elif cci <= -100:
            sell_votes += 1
            signals["cci"] = "SELL"
        else:
            signals["cci"] = "NEUTRAL"

    # --------------------------------------------------------
    # WILLIAMS %R
    # --------------------------------------------------------
    if regime == "Ranging ↔️":
        if williams <= -80:
            buy_votes += 1
            signals["williams"] = "BUY"
        elif williams >= -20:
            sell_votes += 1
            signals["williams"] = "SELL"
        else:
            signals["williams"] = "NEUTRAL"
    else:
        if williams >= -50:
            buy_votes += 1
            signals["williams"] = "BUY"
        elif williams <= -50:
            sell_votes += 1
            signals["williams"] = "SELL"
        else:
            signals["williams"] = "NEUTRAL"

    # --------------------------------------------------------
    # EMA STRUCTURE — eighth vote
    # --------------------------------------------------------
    ema9 = _safe_float(row, "ema9")
    ema21 = _safe_float(row, "ema21")
    ema50 = _safe_float(row, "ema50")
    ema200 = _safe_float(row, "ema200")
    close = _safe_float(row, "close")

    if ema9 > ema21 > ema50 and close > ema200:
        buy_votes += 1
        signals["ema"] = "BUY"
    elif ema9 < ema21 < ema50 and close < ema200:
        sell_votes += 1
        signals["ema"] = "SELL"
    else:
        signals["ema"] = "NEUTRAL"

    return buy_votes, sell_votes, signals


# ============================================================
# MARKET REGIME / DAILY BIAS
# ============================================================

def market_regime(df):
    row = df.iloc[-1]
    ema9 = _safe_float(row, "ema9")
    ema21 = _safe_float(row, "ema21")
    ema50 = _safe_float(row, "ema50")
    ema200 = _safe_float(row, "ema200")
    adx = _safe_float(row, "adx")
    atr = _safe_float(row, "atr")
    close = _safe_float(row, "close")

    if ema9 > ema21 and ema21 > ema50 and close > ema200:
        trend = "Trending Up 📈"
    elif ema9 < ema21 and ema21 < ema50 and close < ema200:
        trend = "Trending Down 📉"
    elif adx > 25:
        trend = "Trending"
    else:
        trend = "Ranging ↔️"

    atr_pct = (atr / close) * 100 if close > 0 else 0
    if atr_pct > 1.0:
        volatility = "High ⚡"
    elif atr_pct > 0.3:
        volatility = "Normal"
    else:
        volatility = "Low 😴"
    return trend, volatility


def get_daily_bias(df_daily):
    if df_daily is None or len(df_daily) < 2:
        return "NEUTRAL"
    row = df_daily.iloc[-1]
    close = _safe_float(row, "close")
    ema50 = _safe_float(row, "ema50")
    ema200 = _safe_float(row, "ema200")
    if close > ema200 and ema50 > ema200:
        return "BUY"
    if close < ema200 and ema50 < ema200:
        return "SELL"
    return "NEUTRAL"


# ============================================================
# NEWS
# ============================================================

async def _score_news_sentiment(pair):
    try:
        from news_filter import get_upcoming_events
        events = await get_upcoming_events(hours=12)
        bullish_keywords = ["beat", "better", "growth", "strong", "rise", "gain", "surplus", "positive", "above forecast"]
        bearish_keywords = ["miss", "weak", "fall", "drop", "below", "cut", "deficit", "negative", "rate hike", "hike"]
        bullish = bearish = 0
        currencies = pair.replace("/", "").upper()

        for event in events:
            name = str(event.get("event", "")).lower()
            currency = str(event.get("currency", "")).upper()
            if currency and currency not in currencies:
                continue
            if any(k in name for k in bullish_keywords):
                bullish += 1
            if any(k in name for k in bearish_keywords):
                bearish += 1

        if bullish == 0 and bearish == 0:
            label = "NEUTRAL"
        elif bullish > bearish * 1.5:
            label = "BULLISH"
        elif bearish > bullish * 1.5:
            label = "BEARISH"
        else:
            label = "MIXED"
        return bullish, bearish, label
    except Exception:
        return 0, 0, "NEUTRAL"


# ============================================================
# STRUCTURE
# ============================================================

def _structure_levels(df: pd.DataFrame, price: float):
    try:
        swing_highs, swing_lows = find_swing_points(df, strength=3)
    except Exception as exc:
        logger.warning("Structure swing detection failed: %s", exc)
        swing_highs, swing_lows = [], []

    def level_price(x):
        try:
            return float(x["price"])
        except Exception:
            return None

    resistance_candidates = sorted(
        [p for x in swing_highs if (p := level_price(x)) is not None and p > price]
    )
    support_candidates = sorted(
        [p for x in swing_lows if (p := level_price(x)) is not None and p < price],
        reverse=True,
    )

    support = support_candidates[0] if support_candidates else None
    resistance = resistance_candidates[0] if resistance_candidates else None

    if support is None or resistance is None:
        try:
            fallback_support, fallback_resistance = support_resistance(df)
            if support is None and fallback_support:
                support = float(fallback_support)
            if resistance is None and fallback_resistance:
                resistance = float(fallback_resistance)
        except Exception:
            pass

    try:
        events = analyze_structure(df)
    except Exception:
        events = []

    return support, resistance, support_candidates, resistance_candidates, events


def _structure_event_direction(event):
    if isinstance(event, dict):
        direction = event.get("direction", "")
        name = event.get("event", "")
    else:
        direction = getattr(event, "direction", "")
        name = getattr(event, "event", "")
    return str(direction).upper(), str(name).upper()


def _structure_direction_score(structure_events, direction):
    if not structure_events:
        return 7
    event_direction, event_name = _structure_event_direction(structure_events[-1])
    if direction == "BUY":
        if event_direction == "BULLISH":
            return 15 if ("BOS" in event_name or "CHOCH" in event_name) else 12
        if event_direction == "BEARISH":
            return 2
    else:
        if event_direction == "BEARISH":
            return 15 if ("BOS" in event_name or "CHOCH" in event_name) else 12
        if event_direction == "BULLISH":
            return 2
    return 7


# ============================================================
# TREND SCORE
# ============================================================

def _trend_direction_score(df, direction):
    row = df.iloc[-1]
    ema9 = _safe_float(row, "ema9")
    ema21 = _safe_float(row, "ema21")
    ema50 = _safe_float(row, "ema50")
    ema200 = _safe_float(row, "ema200")
    close = _safe_float(row, "close")

    if direction == "BUY":
        if ema9 > ema21 > ema50 and close > ema200:
            return 15
        if ema9 > ema21 and close > ema50:
            return 11
        if close > ema200:
            return 7
        return 2

    if ema9 < ema21 < ema50 and close < ema200:
        return 15
    if ema9 < ema21 and close < ema50:
        return 11
    if close < ema200:
        return 7
    return 2


# ============================================================
# MTF ENGINE
# ============================================================

def _timeframe_direction(df):
    row = df.iloc[-1]
    buy_votes, sell_votes, _ = score_indicators(row, None)
    if buy_votes > sell_votes:
        return "BUY", buy_votes, sell_votes
    if sell_votes > buy_votes:
        return "SELL", buy_votes, sell_votes
    return "NEUTRAL", buy_votes, sell_votes


def _analyze_mtf(processed):
    """
    Hierarchical MTF model:
      D1  = macro
      4H  = structural
      1H  = primary setup
      15M = timing

    MTF quality is based on ALL available timeframes. A neutral timeframe
    therefore does not disappear from the denominator and cannot make one
    directional timeframe look like 100% consensus.
    """
    weighted = {"BUY": 0.0, "SELL": 0.0}
    total_weight = 0.0
    tf_details = {}

    for tf, weight in MTF_WEIGHTS.items():
        df = processed.get(tf)
        if df is None or df.empty:
            continue
        direction, buy_votes, sell_votes = _timeframe_direction(df)
        tf_details[tf] = direction
        total_weight += weight
        if direction in weighted:
            weighted[direction] += weight

    if weighted["BUY"] > weighted["SELL"]:
        direction = "BUY"
    elif weighted["SELL"] > weighted["BUY"]:
        direction = "SELL"
    else:
        direction = "NEUTRAL"
        for preferred_tf in ("1h", "4h", "1day", "15min"):
            candidate = tf_details.get(preferred_tf)
            if candidate in {"BUY", "SELL"}:
                direction = candidate
                break

    higher = [tf_details.get("1day"), tf_details.get("4h"), tf_details.get("1h")]
    higher_valid = [x for x in higher if x in {"BUY", "SELL"}]
    higher_agree = sum(x == direction for x in higher_valid) if direction in {"BUY", "SELL"} else 0
    primary_agrees = tf_details.get("1h") == direction

    # Require genuine consensus across higher timeframes. With all three
    # higher TFs present, at least 2/3 must agree and the 1H must agree.
    higher_required = max(1, int(np.ceil(len(higher_valid) * 0.67))) if higher_valid else 0
    mtf_ratio = (
        weighted[direction] / total_weight
        if direction in weighted and total_weight > 0
        else 0.0
    )
    mtf_aligned = (
        direction in {"BUY", "SELL"}
        and mtf_ratio >= 0.60
        and higher_agree >= higher_required
        and primary_agrees
    )

    buy_count = sum(1 for x in tf_details.values() if x == "BUY")
    sell_count = sum(1 for x in tf_details.values() if x == "SELL")
    total_tfs = max(len(tf_details), 1)

    return buy_count, sell_count, total_tfs, direction, mtf_aligned


def build_tf_breakdown(processed, final_direction):
    breakdown = {}
    for tf in ["15min", "1h", "4h", "1day"]:
        df = processed.get(tf)
        if df is None or df.empty:
            continue
        row = df.iloc[-1]
        buy_votes, sell_votes, _ = score_indicators(row, final_direction)
        tf_direction = "BUY" if buy_votes > sell_votes else "SELL" if sell_votes > buy_votes else "NEUTRAL"
        breakdown[{"15min": "15M", "1h": "1H", "4h": "4H", "1day": "D1"}[tf]] = {
            "direction": tf_direction,
            "votes": f"{max(buy_votes, sell_votes)}/8",
            "rsi": round(_safe_float(row, "rsi", 50.0), 1),
            "adx": round(_safe_float(row, "adx"), 1),
            "agree": tf_direction == final_direction,
            "weight": MTF_WEIGHTS[tf],
        }
    return breakdown


def _mtf_quality(processed, direction):
    """
    Return weighted directional agreement from 0-100.

    Every available timeframe contributes to the denominator. Neutral and
    opposing timeframes therefore reduce quality instead of being ignored.
    """
    if direction not in {"BUY", "SELL"}:
        return 0.0

    weighted_agree = 0.0
    total = 0.0
    for tf, weight in MTF_WEIGHTS.items():
        df = processed.get(tf)
        if df is None or df.empty:
            continue
        total += weight
        tf_direction, _, _ = _timeframe_direction(df)
        if tf_direction == direction:
            weighted_agree += weight

    return (weighted_agree / total * 100.0) if total else 0.0


# ============================================================
# LOCATION / TARGETS
# ============================================================

def _structure_target_candidates(
    direction,
    entry,
    atr,
    sl_distance,
    support_candidates,
    resistance_candidates,
):
    """Return structural targets with enough room to be meaningful TP levels."""
    levels = resistance_candidates if direction == "BUY" else support_candidates
    if not levels:
        return []

    # A structural level inside roughly 1.25R is an obstacle, not a good TP.
    # Do not promote it into TP1 only to reject the trade later.
    minimum_distance = max(float(atr) * 0.75, float(sl_distance) * 1.25)
    valid = []
    for level in levels:
        level = float(level)
        distance = abs(level - entry)
        if distance >= minimum_distance:
            valid.append(level)
    return valid[:3]


def _build_trade_levels(
    direction,
    entry,
    atr,
    dec,
    support,
    resistance,
    support_candidates,
    resistance_candidates,
):
    base_atr = max(float(atr), entry * 0.001)
    min_sl_distance = base_atr * 1.25
    buffer = base_atr * 0.20
    target_buffer = base_atr * 0.10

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

    targets = _structure_target_candidates(
        direction,
        entry,
        base_atr,
        sl_distance,
        support_candidates,
        resistance_candidates,
    )
    targets = (
        [x for x in targets if x > entry]
        if direction == "BUY"
        else [x for x in targets if x < entry]
    )
    sign = 1.0 if direction == "BUY" else -1.0

    # Structural targets are placed slightly before the actual obstacle so
    # the system does not ask price to trade through support/resistance.
    if targets:
        adjusted_targets = []
        for level in targets:
            if direction == "BUY":
                adjusted = level - target_buffer
                if adjusted > entry:
                    adjusted_targets.append(adjusted)
            else:
                adjusted = level + target_buffer
                if adjusted < entry:
                    adjusted_targets.append(adjusted)
        targets = adjusted_targets

    if targets:
        tp1_raw = targets[0]
        tp2_raw = targets[1] if len(targets) > 1 else entry + sign * sl_distance * 2.5
        tp3_raw = targets[2] if len(targets) > 2 else entry + sign * sl_distance * 3.5
    else:
        tp1_raw = entry + sign * sl_distance * 1.5
        tp2_raw = entry + sign * sl_distance * 2.5
        tp3_raw = entry + sign * sl_distance * 3.5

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


def _location_quality(direction, entry, sl, tp1, resistance, support, atr):
    """Score how much usable price space exists around the entry (0-100)."""
    sl_distance = abs(entry - sl)
    tp_distance = abs(tp1 - entry)
    if sl_distance <= 0 or tp_distance <= 0:
        return 0.0, "invalid level geometry"

    score = 100.0
    details = []

    if direction == "BUY" and resistance is not None and resistance > entry:
        obstacle = resistance - entry
        ratio = obstacle / sl_distance
        if ratio < 0.50:
            score -= 45
            details.append("resistance extremely close")
        elif ratio < 1.00:
            score -= 30
            details.append("resistance close")
        elif ratio < 1.50:
            score -= 15
            details.append("nearby resistance")
    elif direction == "SELL" and support is not None and support < entry:
        obstacle = entry - support
        ratio = obstacle / sl_distance
        if ratio < 0.50:
            score -= 45
            details.append("support extremely close")
        elif ratio < 1.00:
            score -= 30
            details.append("support close")
        elif ratio < 1.50:
            score -= 15
            details.append("nearby support")

    rr1 = tp_distance / sl_distance
    if rr1 < 1.0:
        score -= 35
        details.append("TP1 RR below 1.0")
    elif rr1 < 1.25:
        score -= 20
        details.append("TP1 RR weak")
    elif rr1 >= 1.5:
        score += 0

    return max(0.0, min(score, 100.0)), ", ".join(details)


def _check_tp_reachable(direction, entry, tp1, support, resistance, atr, pair):
    """Ensure TP1 has a clear path to the first structural obstacle."""
    precision = decimal_places(pair, entry)

    if direction == "BUY":
        tp_distance = tp1 - entry
        if tp_distance <= 0:
            return False, "TP1 is not above entry"
        if resistance is not None and resistance > entry:
            if resistance < tp1:
                return False, (
                    f"Resistance at {resistance:.{precision}f} blocks TP1 path"
                )
            if abs(resistance - tp1) <= max(float(atr) * 0.05, 10 ** (-precision)):
                return False, (
                    f"TP1 is too close to resistance at {resistance:.{precision}f}"
                )
    else:
        tp_distance = entry - tp1
        if tp_distance <= 0:
            return False, "TP1 is not below entry"
        if support is not None and support < entry:
            if support > tp1:
                return False, (
                    f"Support at {support:.{precision}f} blocks TP1 path"
                )
            if abs(support - tp1) <= max(float(atr) * 0.05, 10 ** (-precision)):
                return False, (
                    f"TP1 is too close to support at {support:.{precision}f}"
                )

    return True, ""


# ============================================================
# CONFIDENCE
# ============================================================

def _calculate_confidence(
    direction,
    confluence,
    mtf_quality,
    trend_score,
    structure_score,
    location_score,
    daily_bias,
    volatility,
):
    """100-point evidence model; unlike the old model, weights sum to 100."""
    indicator_score = min(confluence, 8) / 8.0 * 100.0
    trend_quality = max(0.0, min(trend_score / 15.0 * 100.0, 100.0))
    structure_quality = max(0.0, min(structure_score / 15.0 * 100.0, 100.0))

    if daily_bias == direction:
        daily_score = 100.0
    elif daily_bias == "NEUTRAL":
        daily_score = 50.0
    else:
        daily_score = 0.0

    score = (
        indicator_score * SCORE_WEIGHTS["indicators"] / 100.0
        + mtf_quality * SCORE_WEIGHTS["mtf"] / 100.0
        + trend_quality * SCORE_WEIGHTS["trend"] / 100.0
        + structure_quality * SCORE_WEIGHTS["structure"] / 100.0
        + location_score * SCORE_WEIGHTS["location"] / 100.0
        + daily_score * SCORE_WEIGHTS["daily"] / 100.0
    )

    if volatility == "High ⚡":
        score -= 2.0

    return int(max(0, min(round(score), 99)))


# Backward-compatible wrapper for code that may import the old helper.
def _calculate_confidence_legacy(
    direction, confluence, tf_agree, total_tfs, mtf_aligned,
    trend_score, structure_score, daily_bias, volatility,
):
    # Legacy callers provide timeframe counts. Preserve the API while avoiding
    # the old behavior that treated one agreeing timeframe as 100% MTF quality.
    mtf_quality = (tf_agree / max(total_tfs, 1)) * 100.0
    if mtf_aligned:
        mtf_quality = max(mtf_quality, 75.0)
    return _calculate_confidence(
        direction, confluence, mtf_quality, trend_score,
        structure_score, 75.0, daily_bias, volatility,
    )


# ============================================================
# MAIN ANALYSIS
# ============================================================

async def analyze_pair(pair, tf_data, balance):
    from news_filter import check_news_block

    no_trade_reasons = []
    warnings = []
    confidence_penalty = 0
    crypto = is_crypto(pair)
    gold = is_gold(pair)

    try:
        processed = {
            tf: compute_indicators(df.copy())
            for tf, df in tf_data.items()
            if df is not None and not df.empty
        }
    except Exception as exc:
        logger.warning("%s indicators error: %s", pair, exc)
        return None

    if not processed:
        return None

    news_blocked, news_reason = await check_news_block(pair)
    if news_blocked and not crypto:
        no_trade_reasons.append(news_reason)
    elif news_blocked and crypto:
        warnings.append(f"📰 News caution: {news_reason}")
        confidence_penalty += 5

    news_bullish, news_bearish, news_sentiment = await _score_news_sentiment(pair)

    df_1h = processed.get("1h")
    if df_1h is None or df_1h.empty:
        df_1h = processed.get("4h")
    if df_1h is None or df_1h.empty:
        for candidate_df in processed.values():
            if candidate_df is not None and not candidate_df.empty:
                df_1h = candidate_df
                break
    if df_1h is None or df_1h.empty:
        return None

    row = df_1h.iloc[-1]
    close = _safe_float(row, "close")
    if close <= 0:
        return None
    dec = decimal_places(pair, close)

    tf_buy_votes, tf_sell_votes, total_tfs, direction, mtf_aligned = _analyze_mtf(processed)
    tf_agree = tf_buy_votes if direction == "BUY" else tf_sell_votes
    mtf_quality = _mtf_quality(processed, direction)
    tf_breakdown = build_tf_breakdown(processed, direction)

    df_daily = processed.get("1day")
    daily_bias = get_daily_bias(df_daily)
    if daily_bias != "NEUTRAL" and daily_bias != direction:
        if gold:
            no_trade_reasons.append(f"🚫 Daily trend is {daily_bias} — {direction} on gold blocked")
        else:
            warnings.append(f"⚠️ Daily EMA200 bias is {daily_bias} — conflicts with {direction}")
            confidence_penalty += 4

    if news_sentiment == "BEARISH" and direction == "BUY":
        warnings.append("⚠️ News sentiment bearish — conflicts with BUY")
        confidence_penalty += 8
    elif news_sentiment == "BULLISH" and direction == "SELL":
        warnings.append("⚠️ News sentiment bullish — conflicts with SELL")
        confidence_penalty += 8
    elif news_sentiment == "MIXED":
        warnings.append("⚠️ Mixed news sentiment — caution")
        confidence_penalty += 4

    buy_votes, sell_votes, ind_signals = score_indicators(row, direction)
    confluence = buy_votes if direction == "BUY" else sell_votes

    trend, volatility = market_regime(df_1h)
    trend_score = _trend_direction_score(df_1h, direction)

    support, resistance, support_candidates, resistance_candidates, structure_events = _structure_levels(df_1h, close)
    structure_score = _structure_direction_score(structure_events, direction)

    # Entry location warnings / penalties.
    if direction == "BUY" and resistance is not None and resistance > close:
        dist_pct = (resistance - close) / close
        if dist_pct <= 0.0005:
            no_trade_reasons.append(f"⚠️ Entry on resistance ({resistance:.{dec}f})")
        elif dist_pct <= 0.0025:
            warnings.append(f"⚠️ Nearby resistance ({resistance:.{dec}f})")
            confidence_penalty += 2
    elif direction == "SELL" and support is not None and support < close:
        dist_pct = (close - support) / close
        if dist_pct <= 0.0005:
            no_trade_reasons.append(f"⚠️ Entry on support ({support:.{dec}f})")
        elif dist_pct <= 0.0025:
            warnings.append(f"⚠️ Nearby support ({support:.{dec}f})")
            confidence_penalty += 2

    # Structure event.
    if structure_events:
        event_direction, event_name = _structure_event_direction(structure_events[-1])
        if event_direction == ("BULLISH" if direction == "BUY" else "BEARISH"):
            warnings.append(f"🧱 Structure confirms {direction} ({event_name})")
        elif event_direction in {"BULLISH", "BEARISH"}:
            warnings.append(f"⚠️ Latest structure event {event_name} conflicts with {direction}")
            confidence_penalty += 6
            # Strong structure conflict is also a quality gate when the event
            # is a structural break rather than a simple swing label.
            if "BOS" in event_name or "CHOCH" in event_name:
                no_trade_reasons.append(f"🧱 Strong structure conflict: {event_name} against {direction}")

    # Trade levels are built before the final confidence calculation so the
    # location component measures the actual proposed trade.
    atr = max(_safe_float(row, "atr"), close * 0.001)
    sl, partial_tp, tp1, tp2, tp3, invalidation, sl_dist, used_structure_targets = _build_trade_levels(
        direction, close, atr, dec, support, resistance,
        support_candidates, resistance_candidates,
    )

    if used_structure_targets:
        warnings.append("🎯 Targets refined from confirmed structure")
    else:
        warnings.append("🎯 No clear structural target; ATR fallback used")

    location_score, location_reason = _location_quality(
        direction, close, sl, tp1, resistance, support, atr
    )

    if location_reason:
        warnings.append(f"📍 Location quality: {location_reason}")

    # R:R now exposes all three target levels.
    sl_pips = price_to_pips(pair, close, sl)
    tp1_pips = price_to_pips(pair, close, tp1)
    tp2_pips = price_to_pips(pair, close, tp2)
    tp3_pips = price_to_pips(pair, close, tp3)

    rr1 = tp1_pips / sl_pips if sl_pips > 0 else 0
    rr2 = tp2_pips / sl_pips if sl_pips > 0 else 0
    rr3 = tp3_pips / sl_pips if sl_pips > 0 else 0
    rr = round(rr2, 1)

    if rr2 < DEFAULT_RR_RATIO * 0.90:
        no_trade_reasons.append(f"📐 R:R too low ({rr2:.1f}) — target {DEFAULT_RR_RATIO:.1f}")

    if rr1 < 1.0:
        no_trade_reasons.append(f"📐 TP1 R:R too low ({rr1:.1f})")

    tp_reachable, tp_reach_reason = _check_tp_reachable(
        direction, close, tp1, support, resistance, atr, pair
    )
    if not tp_reachable:
        no_trade_reasons.append(f"🎯 {tp_reach_reason}")

    # A target that cannot clear the first structural obstacle with at least
    # 1R of usable space is not a valid entry, even if the broader signal is
    # directionally attractive. This keeps location quality independent from
    # the confidence score.
    obstacle_distance = None
    if direction == "BUY" and resistance is not None and resistance > close:
        obstacle_distance = resistance - close
    elif direction == "SELL" and support is not None and support < close:
        obstacle_distance = close - support

    if obstacle_distance is not None and sl_dist > 0:
        obstacle_ratio = obstacle_distance / sl_dist
        if obstacle_ratio < 1.0:
            no_trade_reasons.append(
                f"📍 Insufficient target space before first obstacle ({obstacle_ratio:.1f}R)"
            )

    # Hard MTF gate remains controlled by config, but the confidence score
    # uses weighted MTF quality rather than a raw timeframe count.
    if REQUIRE_MTF_ALIGNED and not mtf_aligned:
        no_trade_reasons.append(
            f"📊 Timeframes not sufficiently aligned "
            f"(BUY {tf_buy_votes} vs SELL {tf_sell_votes}) — MTF alignment required"
        )

    # Confluence gate. A one-vote exception is retained only for a genuinely
    # strong trend + MTF alignment, and now requires better location quality.
    confluence_exception = (
        confluence == max(MIN_CONFLUENCE - 1, 1)
        and mtf_aligned
        and mtf_quality >= 75.0
        and trend_score >= 11
        and location_score >= 70.0
    )

    if confluence < MIN_CONFLUENCE:
        if confluence_exception:
            warnings.append(
                f"📊 Confluence {confluence}/8 accepted because strong MTF, trend, and location compensate"
            )
        else:
            no_trade_reasons.append(
                f"📊 Only {confluence}/8 indicators confirm — need ≥{MIN_CONFLUENCE}"
            )

    # Final confidence.
    confidence = _calculate_confidence(
        direction=direction,
        confluence=confluence,
        mtf_quality=mtf_quality,
        trend_score=trend_score,
        structure_score=structure_score,
        location_score=location_score,
        daily_bias=daily_bias,
        volatility=volatility,
    )
    confidence = max(0, min(99, confidence - confidence_penalty))

    if confidence < 30:
        no_trade_reasons.append(f"📊 Confidence too low ({confidence}%) — need ≥30%")
    if confidence < CONFIDENCE_THRESHOLD:
        no_trade_reasons.append(
            f"📊 Confidence below threshold ({confidence}% < {CONFIDENCE_THRESHOLD}%)"
        )

    lot = calc_lot(pair, sl_pips, balance, close, entry=close, stop_loss=sl)
    risk_usd = round(balance * RISK_PERCENT / 100, 2)

    session_name, is_active = get_current_session()
    if "Overlap" in session_name:
        session_quality = "High ✅"
    elif is_active:
        session_quality = "Medium"
    else:
        session_quality = "Low"

    try:
        candle = detect_candle_pattern(df_1h)
    except Exception:
        candle = "NONE"

    if is_gold(pair):
        asset_type = "GOLD 🥇"
    elif is_silver(pair):
        asset_type = "SILVER 🥈"
    elif is_crypto(pair):
        asset_type = "CRYPTO ₿"
    else:
        asset_type = "FOREX 💱"

    score_breakdown = {
        "indicators": round(min(confluence, 8) / 8 * 100, 1),
        "mtf": round(mtf_quality, 1),
        "trend": round(trend_score / 15 * 100, 1),
        "structure": round(structure_score / 15 * 100, 1),
        "location": round(location_score, 1),
        "daily": 100.0 if daily_bias == direction else 50.0 if daily_bias == "NEUTRAL" else 0.0,
        "rr1": round(rr1, 2),
        "rr2": round(rr2, 2),
        "rr3": round(rr3, 2),
    }

    return Signal(
        pair=pair,
        symbol=pair,
        direction=direction,
        confidence=confidence,
        confluence=confluence,
        mtf_aligned=mtf_aligned,
        entry=round(close, dec),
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
        adx=round(_safe_float(row, "adx"), 1),
        rsi=round(_safe_float(row, "rsi", 50.0), 2),
        macd_signal=ind_signals.get("macd", "NEUTRAL"),
        stoch_signal=ind_signals.get("stoch", "NEUTRAL"),
        cci_signal=ind_signals.get("cci", "NEUTRAL"),
        williams_signal=ind_signals.get("williams", "NEUTRAL"),
        bb_signal=ind_signals.get("bb", "NEUTRAL"),
        candle_pattern=candle,
        tf_breakdown=tf_breakdown,
        news_blocked=news_blocked,
        news_reason=news_reason,
        news_bullish=news_bullish,
        news_bearish=news_bearish,
        news_sentiment=news_sentiment,
        tp_reachable=tp_reachable,
        tp_reach_reason=tp_reach_reason,
        no_trade=bool(no_trade_reasons),
        no_trade_reasons=no_trade_reasons,
        warnings=warnings,
        score_breakdown=score_breakdown,
        mtf_score=round(mtf_quality, 1),
        location_score=round(location_score, 1),
        daily_bias=daily_bias,
    )


# ============================================================
# NORMAL / FORCE SCANS
# ============================================================

async def scan_pairs(data_map, balance):
    signals = []
    for pair, tfs in data_map.items():
        try:
            sig = await analyze_pair(pair, tfs, balance)
            if sig and not sig.no_trade:
                signals.append(sig)
        except Exception as exc:
            logger.warning("%s error: %s", pair, exc)
    signals.sort(key=lambda s: s.confidence, reverse=True)
    return signals


async def force_scan_pairs(data_map, balance):
    signals = []
    for pair, tfs in data_map.items():
        try:
            sig = await analyze_pair(pair, tfs, balance)
            if sig:
                signals.append(sig)
        except Exception as exc:
            logger.warning("%s error: %s", pair, exc)
    signals.sort(key=lambda s: s.confidence, reverse=True)
    return signals