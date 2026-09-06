from __future__ import annotations

import logging
from dataclasses import dataclass, field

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


logger = logging.getLogger(__name__)


# ============================================================
# ASSET CONFIGURATION
# ============================================================

GOLD_PAIRS = {
    "XAU/USD",
    "XAUUSD",
}

SILVER_PAIRS = {
    "XAG/USD",
    "XAGUSD",
}


# ============================================================
# SIGNAL MODEL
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

    tf_breakdown: dict = field(
        default_factory=dict
    )

    news_blocked: bool = False
    news_reason: str = ""

    news_bullish: int = 0
    news_bearish: int = 0

    news_sentiment: str = ""

    tp_reachable: bool = True
    tp_reach_reason: str = ""

    no_trade: bool = False

    no_trade_reasons: list = field(
        default_factory=list
    )

    warnings: list = field(
        default_factory=list
    )

    symbol: str = ""


# ============================================================
# ASSET HELPERS
# ============================================================

def is_crypto(
    pair: str,
) -> bool:

    normalized = str(
        pair
    ).upper().replace(
        "/",
        "",
    )

    normalized_crypto = {
        str(item).upper().replace(
            "/",
            "",
        )
        for item in CRYPTO_PAIRS
    }

    return normalized in normalized_crypto


def is_gold(
    pair: str,
) -> bool:

    normalized = str(
        pair
    ).upper().replace(
        "/",
        "",
    )

    return normalized == "XAUUSD"


def is_silver(
    pair: str,
) -> bool:

    normalized = str(
        pair
    ).upper().replace(
        "/",
        "",
    )

    return normalized == "XAGUSD"


# ============================================================
# PRICE / PIP HELPERS
# ============================================================

def pip_value(
    pair: str,
    price: float,
) -> float:

    if is_crypto(pair):
        return 1.0

    if is_gold(pair):
        return 0.1

    if is_silver(pair):
        return 0.01

    normalized = str(
        pair
    ).upper()

    if "JPY" in normalized:
        return 0.01

    return 0.0001


def price_to_pips(
    pair: str,
    a: float,
    b: float,
) -> float:

    pip = pip_value(
        pair,
        (
            a + b
        )
        / 2,
    )

    if pip <= 0:
        return 0.0

    return round(
        abs(
            a - b
        )
        / pip,
        1,
    )


def decimal_places(
    pair: str,
    price: float,
) -> int:

    normalized = str(
        pair
    ).upper()

    if is_crypto(pair):

        if price > 100:
            return 2

        return 4

    if is_gold(pair):
        return 2

    if is_silver(pair):
        return 3

    if "JPY" in normalized:
        return 3

    return 5


# ============================================================
# LOT SIZE
# ============================================================

def calc_lot(
    pair: str,
    sl_pips: float,
    balance: float,
    price: float,
) -> float:

    risk_usd = (
        float(balance)
        * float(RISK_PERCENT)
        / 100
    )

    safe_sl = max(
        float(sl_pips),
        0.01,
    )

    if is_crypto(pair):

        return round(
            risk_usd / safe_sl,
            4,
        )

    if is_gold(pair):

        return max(
            0.01,
            round(
                risk_usd
                / safe_sl,
                2,
            ),
        )

    if is_silver(pair):

        return max(
            0.01,
            round(
                risk_usd
                / safe_sl,
                2,
            ),
        )

    normalized = str(
        pair
    ).upper()

    if "JPY" in normalized:
        pip_usd = 9.09

    else:
        pip_usd = 10.0

    lot = (
        risk_usd
        / (
            safe_sl
            * pip_usd
        )
    )

    return max(
        0.01,
        round(
            lot,
            2,
        ),
    )


# ============================================================
# SAFE INDICATOR ACCESS
# ============================================================

def _get_indicator_value(
    row,
    key: str,
    default: float = 0.0,
) -> float:

    try:

        if hasattr(
            row,
            "__getitem__",
        ):

            value = row[key]

        else:

            value = getattr(
                row,
                key,
            )

        if isinstance(
            value,
            pd.Series,
        ):

            value = value.iloc[-1]

        if pd.isna(value):

            return default

        return float(value)

    except Exception:

        return default


# ============================================================
# INDICATOR SCORING
# ============================================================

def score_indicators(
    row,
    direction: str,
):

    buy_votes = 0

    sell_votes = 0

    signals = {}


    # --------------------------------------------------------
    # RSI
    # --------------------------------------------------------

    rsi = _get_indicator_value(
        row,
        "rsi",
        50.0,
    )

    if rsi < 30:

        buy_votes += 1

        signals["rsi"] = "BUY"

    elif 30 <= rsi < 45:

        buy_votes += 1

        signals["rsi"] = "BUY"

    elif 45 <= rsi <= 55:

        signals["rsi"] = "NEUTRAL"

    elif 55 < rsi <= 70:

        sell_votes += 1

        signals["rsi"] = "SELL"

    else:

        sell_votes += 1

        signals["rsi"] = "SELL"


    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------

    macd = _get_indicator_value(
        row,
        "macd",
    )

    macd_signal = _get_indicator_value(
        row,
        "macd_signal",
    )

    macd_hist = _get_indicator_value(
        row,
        "macd_hist",
    )

    if (
        macd > macd_signal
        and macd_hist > 0
    ):

        buy_votes += 1

        signals["macd"] = "BUY"

    elif (
        macd < macd_signal
        and macd_hist < 0
    ):

        sell_votes += 1

        signals["macd"] = "SELL"

    else:

        signals["macd"] = "NEUTRAL"


    # --------------------------------------------------------
    # STOCHASTIC
    # --------------------------------------------------------

    stoch_k = _get_indicator_value(
        row,
        "stoch_k",
        50.0,
    )

    stoch_d = _get_indicator_value(
        row,
        "stoch_d",
        50.0,
    )

    if (
        stoch_k > stoch_d
        and stoch_k < 80
    ):

        buy_votes += 1

        signals["stoch"] = "BUY"

    elif (
        stoch_k < stoch_d
        and stoch_k > 20
    ):

        sell_votes += 1

        signals["stoch"] = "SELL"

    else:

        signals["stoch"] = "NEUTRAL"


    # --------------------------------------------------------
    # BOLLINGER BANDS
    # --------------------------------------------------------

    bb_pct = _get_indicator_value(
        row,
        "bb_pct",
        0.5,
    )

    if bb_pct < 0.2:

        buy_votes += 1

        signals["bb"] = "BUY"

    elif bb_pct > 0.8:

        sell_votes += 1

        signals["bb"] = "SELL"

    else:

        signals["bb"] = "NEUTRAL"


    # --------------------------------------------------------
    # ATR
    # --------------------------------------------------------

    # ATR is intentionally not a directional vote.
    signals["atr"] = "NEUTRAL"


    # --------------------------------------------------------
    # ADX / DIRECTIONAL INDEX
    # --------------------------------------------------------

    adx = _get_indicator_value(
        row,
        "adx",
    )

    plus_di = _get_indicator_value(
        row,
        "plus_di",
    )

    minus_di = _get_indicator_value(
        row,
        "minus_di",
    )

    if (
        adx > 25
        and plus_di > minus_di
    ):

        buy_votes += 1

        signals["adx"] = "BUY"

    elif (
        adx > 25
        and minus_di > plus_di
    ):

        sell_votes += 1

        signals["adx"] = "SELL"

    else:

        signals["adx"] = "NEUTRAL"


    # --------------------------------------------------------
    # CCI
    # --------------------------------------------------------

    cci = _get_indicator_value(
        row,
        "cci",
    )

    if cci < -100:

        buy_votes += 1

        signals["cci"] = "BUY"

    elif cci <= -50:

        buy_votes += 1

        signals["cci"] = "BUY"

    elif cci > 100:

        sell_votes += 1

        signals["cci"] = "SELL"

    elif cci >= 50:

        sell_votes += 1

        signals["cci"] = "SELL"

    else:

        signals["cci"] = "NEUTRAL"


    # --------------------------------------------------------
    # WILLIAMS %R
    # --------------------------------------------------------

    williams_r = _get_indicator_value(
        row,
        "williams_r",
        -50,
    )

    if williams_r < -80:

        buy_votes += 1

        signals["williams"] = "BUY"

    elif williams_r > -20:

        sell_votes += 1

        signals["williams"] = "SELL"

    else:

        signals["williams"] = "NEUTRAL"


    return (
        buy_votes,
        sell_votes,
        signals,
    )


# ============================================================
# MARKET REGIME
# ============================================================

def market_regime(
    df: pd.DataFrame,
):

    row = df.iloc[-1]

    ema9 = _get_indicator_value(
        row,
        "ema9",
    )

    ema21 = _get_indicator_value(
        row,
        "ema21",
    )

    ema50 = _get_indicator_value(
        row,
        "ema50",
    )

    ema200 = _get_indicator_value(
        row,
        "ema200",
    )

    adx = _get_indicator_value(
        row,
        "adx",
    )

    atr = _get_indicator_value(
        row,
        "atr",
    )

    close = _get_indicator_value(
        row,
        "close",
    )


    if (
        ema9 > ema21 > ema50
        and close > ema200
    ):

        trend = "Trending Up 📈"

    elif (
        ema9 < ema21 < ema50
        and close < ema200
    ):

        trend = "Trending Down 📉"

    elif adx > 25:

        trend = "Trending"

    else:

        trend = "Ranging ↔️"


    atr_pct = (
        atr / close
    ) * 100 if close > 0 else 0


    if atr_pct > 1.0:

        volatility = "High ⚡"

    elif atr_pct > 0.3:

        volatility = "Normal"

    else:

        volatility = "Low 😴"


    return (
        trend,
        volatility,
    )


# ============================================================
# DAILY BIAS
# ============================================================

def get_daily_bias(
    df_daily,
) -> str:

    if (
        df_daily is None
        or len(df_daily) < 2
    ):

        return "NEUTRAL"


    row = df_daily.iloc[-1]

    close = _get_indicator_value(
        row,
        "close",
    )

    ema50 = _get_indicator_value(
        row,
        "ema50",
    )

    ema200 = _get_indicator_value(
        row,
        "ema200",
    )


    if (
        close > ema200
        and ema50 > ema200
    ):

        return "BUY"


    if (
        close < ema200
        and ema50 < ema200
    ):

        return "SELL"


    return "NEUTRAL"


# ============================================================
# NEWS SENTIMENT
# ============================================================

async def _score_news_sentiment(
    pair: str,
):

    try:

        from news_filter import (
            get_upcoming_events,
        )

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


        currencies = str(
            pair
        ).replace(
            "/",
            "",
        ).upper()


        for event in events:

            event_name = str(
                event.get(
                    "event",
                    "",
                )
            ).lower()


            currency = str(
                event.get(
                    "currency",
                    "",
                )
            ).upper()


            if (
                currency
                and currency not in currencies
            ):

                continue


            for keyword in bullish_keywords:

                if keyword in event_name:

                    bullish += 1

                    break


            for keyword in bearish_keywords:

                if keyword in event_name:

                    bearish += 1

                    break


        if (
            bullish == 0
            and bearish == 0
        ):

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


    except Exception as exc:

        logger.debug(
            "News sentiment unavailable for %s: %s",
            pair,
            exc,
        )

        return (
            0,
            0,
            "NEUTRAL",
        )


# ============================================================
# TP REACHABILITY
# ============================================================

def _check_tp_reachable(
    direction: str,
    entry: float,
    tp1: float,
    support: float,
    resistance: float,
    atr: float,
    pair: str,
):

    decimals = decimal_places(
        pair,
        entry,
    )


    if direction == "BUY":

        tp_distance = (
            tp1
            - entry
        )


        if (
            resistance > entry
            and resistance < tp1
        ):

            resistance_distance = (
                resistance
                - entry
            )


            if (
                resistance_distance
                < tp_distance * 0.4
            ):

                return (
                    False,
                    f"Resistance at "
                    f"{resistance:.{decimals}f} "
                    f"blocks TP1",
                )


    else:

        tp_distance = (
            entry
            - tp1
        )


        if (
            support < entry
            and support > tp1
        ):

            support_distance = (
                entry
                - support
            )


            if (
                support_distance
                < tp_distance * 0.4
            ):

                return (
                    False,
                    f"Support at "
                    f"{support:.{decimals}f} "
                    f"blocks TP1",
                )


    return (
        True,
        "",
    )


# ============================================================
# TIMEFRAME BREAKDOWN
# ============================================================

TF_LABELS = {

    "15min": "15M",

    "1h": "1H",

    "4h": "4H",

    "1day": "D1",

}


def build_tf_breakdown(
    processed: dict,
    final_direction: str,
):

    breakdown = {}


    for timeframe in [

        "15min",

        "1h",

        "4h",

        "1day",

    ]:

        if timeframe not in processed:

            continue


        df = processed[
            timeframe
        ]


        if df is None or df.empty:

            continue


        row = df.iloc[-1]


        buy_votes, sell_votes, _ = (
            score_indicators(
                row,
                "BUY",
            )
        )


        if buy_votes >= sell_votes:

            tf_direction = "BUY"

            votes = buy_votes

        else:

            tf_direction = "SELL"

            votes = sell_votes


        label = TF_LABELS.get(
            timeframe,
            timeframe.upper(),
        )


        breakdown[label] = {

            "direction": tf_direction,

            "votes": f"{votes}/7",

            "rsi": round(
                _get_indicator_value(
                    row,
                    "rsi",
                    50,
                ),
                1,
            ),

            "adx": round(
                _get_indicator_value(
                    row,
                    "adx",
                ),
                1,
            ),

            "agree": (
                tf_direction
                == final_direction
            ),

        }


    return breakdown


# ============================================================
# ANALYZE PAIR
# ============================================================

async def analyze_pair(
    pair: str,
    tf_data: dict,
    balance: float,
):

    from news_filter import (
        check_news_block,
    )


    no_trade_reasons = []

    warnings = []

    confidence_penalty = 0


    crypto = is_crypto(
        pair
    )

    gold = is_gold(
        pair
    )


    # --------------------------------------------------------
    # VALIDATE INPUT
    # --------------------------------------------------------

    if not tf_data:

        logger.warning(
            "%s has no timeframe data.",
            pair,
        )

        return None


    # --------------------------------------------------------
    # COMPUTE INDICATORS
    # --------------------------------------------------------

    try:

        processed = {}


        for timeframe, dataframe in tf_data.items():

            if (
                dataframe is None
                or dataframe.empty
            ):

                continue


            processed[
                timeframe
            ] = compute_indicators(
                dataframe.copy()
            )


    except Exception as exc:

        logger.warning(
            "%s indicators error: %s",
            pair,
            exc,
        )

        return None


    if not processed:

        logger.warning(
            "%s has no usable processed data.",
            pair,
        )

        return None


    # --------------------------------------------------------
    # NEWS BLOCK
    # --------------------------------------------------------

    news_blocked, news_reason = (
        await check_news_block(
            pair
        )
    )


    if (
        news_blocked
        and not crypto
    ):

        no_trade_reasons.append(
            news_reason
        )


    elif (
        news_blocked
        and crypto
    ):

        warnings.append(
            f"📰 News caution: "
            f"{news_reason}"
        )

        confidence_penalty += 5


    (
        news_bullish,
        news_bearish,
        news_sentiment,
    ) = await _score_news_sentiment(
        pair
    )


    # --------------------------------------------------------
    # SELECT PRIMARY TIMEFRAME
    # --------------------------------------------------------

    if "1h" in processed:

        df_primary = processed[
            "1h"
        ]

    elif "4h" in processed:

        df_primary = processed[
            "4h"
        ]

    elif "15min" in processed:

        df_primary = processed[
            "15min"
        ]

    else:

        df_primary = list(
            processed.values()
        )[-1]


    if (
        df_primary is None
        or df_primary.empty
    ):

        return None


    row = df_primary.iloc[-1]


    close = _get_indicator_value(
        row,
        "close",
    )


    if close <= 0:

        logger.warning(
            "%s invalid close price.",
            pair,
        )

        return None


    decimals = decimal_places(
        pair,
        close,
    )


    # --------------------------------------------------------
    # MULTI-TIMEFRAME DIRECTION
    # --------------------------------------------------------

    tf_buy_votes = 0

    tf_sell_votes = 0

    directional_timeframes = 0


    for timeframe, dataframe in processed.items():

        if timeframe == "1day":

            continue


        if (
            dataframe is None
            or dataframe.empty
        ):

            continue


        directional_timeframes += 1


        current_row = dataframe.iloc[-1]


        buy_votes, sell_votes, _ = (
            score_indicators(
                current_row,
                "BUY",
            )
        )


        if buy_votes > sell_votes:

            tf_buy_votes += 1


        elif sell_votes > buy_votes:

            tf_sell_votes += 1


    total_tfs = max(
        directional_timeframes,
        1,
    )


    # --------------------------------------------------------
    # FINAL DIRECTION
    # --------------------------------------------------------

    if (
        tf_buy_votes
        == tf_sell_votes
    ):

        primary_buy_votes, primary_sell_votes, _ = (
            score_indicators(
                row,
                "BUY",
            )
        )


        if (
            primary_buy_votes
            >= primary_sell_votes
        ):

            direction = "BUY"

        else:

            direction = "SELL"


    else:

        direction = (
            "BUY"
            if tf_buy_votes > tf_sell_votes
            else "SELL"
        )


    # --------------------------------------------------------
    # MTF ALIGNMENT
    # --------------------------------------------------------

    difference = abs(
        tf_buy_votes
        - tf_sell_votes
    )


    if total_tfs >= 3:

        mtf_aligned = (
            difference >= 2
        )

    else:

        mtf_aligned = (
            difference >= 1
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
                f"{daily_bias} — conflicts with "
                f"{direction}"
            )

            confidence_penalty += 20


    # --------------------------------------------------------
    # NEWS SENTIMENT
    # --------------------------------------------------------

    if (
        news_sentiment == "BEARISH"
        and direction == "BUY"
    ):

        warnings.append(
            "⚠️ News sentiment bearish "
            "— conflicts with BUY"
        )

        confidence_penalty += 8


    elif (
        news_sentiment == "BULLISH"
        and direction == "SELL"
    ):

        warnings.append(
            "⚠️ News sentiment bullish "
            "— conflicts with SELL"
        )

        confidence_penalty += 8


    elif news_sentiment == "MIXED":

        warnings.append(
            "⚠️ Mixed news sentiment "
            "— caution"
        )

        confidence_penalty += 4


    # --------------------------------------------------------
    # PRIMARY INDICATOR SCORE
    # --------------------------------------------------------

    (
        buy_votes,
        sell_votes,
        indicator_signals,
    ) = score_indicators(
        row,
        direction,
    )


    if direction == "BUY":

        confluence = buy_votes

        tf_agree = tf_buy_votes

    else:

        confluence = sell_votes

        tf_agree = tf_sell_votes


    # --------------------------------------------------------
    # CONFIDENCE
    # --------------------------------------------------------

    indicator_score = (
        confluence
        / 7
    )


    mtf_score = (
        tf_agree
        / total_tfs
    )


    # --------------------------------------------------------
    # EMA REGIME SCORE
    # --------------------------------------------------------

    ema9 = _get_indicator_value(
        row,
        "ema9",
    )

    ema21 = _get_indicator_value(
        row,
        "ema21",
    )

    ema50 = _get_indicator_value(
        row,
        "ema50",
    )

    ema200 = _get_indicator_value(
        row,
        "ema200",
    )


    ema_score = 0.0


    if (
        ema9 > 0
        and ema21 > 0
        and ema50 > 0
        and ema200 > 0
    ):

        bullish_structure = (
            ema9 > ema21 > ema50
            and close > ema200
        )


        bearish_structure = (
            ema9 < ema21 < ema50
            and close < ema200
        )


        if (
            direction == "BUY"
            and bullish_structure
        ):

            ema_score = 1.0


        elif (
            direction == "SELL"
            and bearish_structure
        ):

            ema_score = 1.0


        elif (
            direction == "BUY"
            and close > ema200
        ):

            ema_score = 0.5


        elif (
            direction == "SELL"
            and close < ema200
        ):

            ema_score = 0.5


        else:

            ema_score = 0.0


    else:

        ema_score = 0.0


    confidence = int(
        (
            indicator_score * 0.50
            + mtf_score * 0.30
            + ema_score * 0.20
        )
        * 100
    )


    confidence -= (
        confidence_penalty
    )


    confidence = max(
        0,
        confidence,
    )


    confidence = min(
        confidence,
        99,
    )


    # --------------------------------------------------------
    # CONFLUENCE GATE
    # --------------------------------------------------------

    if (
        confluence
        < MIN_CONFLUENCE
    ):

        no_trade_reasons.append(
            f"📊 Only {confluence}/7 "
            f"indicators confirm "
            f"— need ≥{MIN_CONFLUENCE}"
        )


    # --------------------------------------------------------
    # MTF GATE
    # --------------------------------------------------------

    if (
        REQUIRE_MTF_ALIGNED
        and not mtf_aligned
    ):

        no_trade_reasons.append(
            f"📊 Timeframes not aligned "
            f"(BUY {tf_buy_votes} vs "
            f"SELL {tf_sell_votes}) "
            f"— MTF alignment required"
        )


    # --------------------------------------------------------
    # SUPPORT / RESISTANCE
    # --------------------------------------------------------

    try:

        support, resistance = (
            support_resistance(
                df_primary
            )
        )


        support = float(
            support
        )


        resistance = float(
            resistance
        )


    except Exception as exc:

        logger.warning(
            "%s support/resistance error: %s",
            pair,
            exc,
        )

        support = close

        resistance = close


    # --------------------------------------------------------
    # ENTRY LOCATION CHECK
    # --------------------------------------------------------

    if direction == "BUY":

        distance_pct = (
            (resistance - close)
            / close
            if close > 0
            else 1
        )


        if distance_pct < 0.001:

            no_trade_reasons.append(
                f"⚠️ Entry on resistance "
                f"({resistance:.{decimals}f})"
            )


        elif distance_pct < 0.003:

            warnings.append(
                f"⚠️ Entry near resistance "
                f"({resistance:.{decimals}f})"
            )

            confidence = max(
                0,
                confidence - 5,
            )


    else:

        distance_pct = (
            (close - support)
            / close
            if close > 0
            else 1
        )


        if distance_pct < 0.001:

            no_trade_reasons.append(
                f"⚠️ Entry on support "
                f"({support:.{decimals}f})"
            )


        elif distance_pct < 0.003:

            warnings.append(
                f"⚠️ Entry near support "
                f"({support:.{decimals}f})"
            )

            confidence = max(
                0,
                confidence - 5,
            )


    # --------------------------------------------------------
    # ATR / STOP LOSS
    # --------------------------------------------------------

    atr = _get_indicator_value(
        row,
        "atr",
    )


    atr = max(
        atr,
        close * 0.001,
    )


    sl_distance = (
        atr * 1.5
    )


    # --------------------------------------------------------
    # TAKE PROFITS
    # --------------------------------------------------------

    if direction == "BUY":

        sl = round(
            close - sl_distance,
            decimals,
        )


        partial_tp = round(
            close
            + sl_distance * 0.5,
            decimals,
        )


        tp1 = round(
            close
            + sl_distance * 1.0,
            decimals,
        )


        tp2 = round(
            close
            + sl_distance * 2.0,
            decimals,
        )


        tp3 = round(
            close
            + sl_distance * 3.0,
            decimals,
        )


        invalidation = round(
            sl
            - sl_distance * 0.5,
            decimals,
        )


    else:

        sl = round(
            close
            + sl_distance,
            decimals,
        )


        partial_tp = round(
            close
            - sl_distance * 0.5,
            decimals,
        )


        tp1 = round(
            close
            - sl_distance * 1.0,
            decimals,
        )


        tp2 = round(
            close
            - sl_distance * 2.0,
            decimals,
        )


        tp3 = round(
            close
            - sl_distance * 3.0,
            decimals,
        )


        invalidation = round(
            sl
            + sl_distance * 0.5,
            decimals,
        )


    # --------------------------------------------------------
    # PIPS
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
    # RISK / REWARD
    # --------------------------------------------------------

    if sl_pips > 0:

        rr_ratio = round(
            tp2_pips
            / sl_pips,
            2,
        )

    else:

        rr_ratio = 0.0


    # --------------------------------------------------------
    # LOT SIZE
    # --------------------------------------------------------

    lot_size = calc_lot(
        pair,
        sl_pips,
        balance,
        close,
    )


    risk_usd = round(
        float(balance)
        * float(RISK_PERCENT)
        / 100,
        2,
    )


    # --------------------------------------------------------
    # TP REACHABILITY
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

        warnings.append(
            f"🎯 {tp_reach_reason}"
        )

        confidence = max(
            0,
            confidence - 8,
        )


    # --------------------------------------------------------
    # FINAL CONFIDENCE GATES
    #
    # IMPORTANT:
    # These gates run AFTER every confidence adjustment,
    # including support/resistance and TP reachability.
    # Therefore the explanation always matches the final
    # confidence returned by Signal.
    # --------------------------------------------------------

    if confidence < 30:

        no_trade_reasons.append(
            f"📊 Confidence too low "
            f"({confidence}%) "
            f"— need ≥30%"
        )


    if (
        confidence
        < CONFIDENCE_THRESHOLD
    ):

        no_trade_reasons.append(
            f"📊 Confidence below threshold "
            f"({confidence}% < "
            f"{CONFIDENCE_THRESHOLD}%)"
        )


    # --------------------------------------------------------
    # MARKET REGIME
    # --------------------------------------------------------

    trend, volatility = market_regime(
        df_primary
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

    try:

        candle_pattern = (
            detect_candle_pattern(
                df_primary
            )
        )

    except Exception:

        candle_pattern = "NONE"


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
    # FINAL SIGNAL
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
            decimals,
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


        rr_ratio=rr_ratio,


        lot_size=lot_size,

        risk_usd=risk_usd,


        asset_type=asset_type,


        trend=trend,

        volatility=volatility,


        session=session_name,

        session_quality=session_quality,


        adx=round(
            _get_indicator_value(
                row,
                "adx",
            ),
            1,
        ),


        rsi=round(
            _get_indicator_value(
                row,
                "rsi",
                50,
            ),
            2,
        ),


        macd_signal=indicator_signals.get(
            "macd",
            "NEUTRAL",
        ),


        stoch_signal=indicator_signals.get(
            "stoch",
            "NEUTRAL",
        ),


        cci_signal=indicator_signals.get(
            "cci",
            "NEUTRAL",
        ),


        williams_signal=indicator_signals.get(
            "williams",
            "NEUTRAL",
        ),


        bb_signal=indicator_signals.get(
            "bb",
            "NEUTRAL",
        ),


        candle_pattern=candle_pattern,


        tf_breakdown=tf_breakdown,


        news_blocked=news_blocked,

        news_reason=news_reason,


        news_bullish=news_bullish,

        news_bearish=news_bearish,

        news_sentiment=news_sentiment,


        tp_reachable=tp_reachable,

        tp_reach_reason=tp_reach_reason,


        no_trade=(
            len(no_trade_reasons)
            > 0
        ),


        no_trade_reasons=no_trade_reasons,


        warnings=warnings,

    )


# ============================================================
# NORMAL SCAN
# ============================================================

async def scan_pairs(
    data_map: dict,
    balance: float,
):

    signals = []


    for pair, timeframes in data_map.items():

        try:

            signal = await analyze_pair(
                pair,
                timeframes,
                balance,
            )


            if (
                signal is not None
                and not signal.no_trade
            ):

                signals.append(
                    signal
                )


        except Exception as exc:

            logger.exception(
                "%s scan error: %s",
                pair,
                exc,
            )


    signals.sort(
        key=lambda item: item.confidence,
        reverse=True,
    )


    return signals


# ============================================================
# FORCE SCAN
# ============================================================

async def force_scan_pairs(
    data_map: dict,
    balance: float,
):

    signals = []


    for pair, timeframes in data_map.items():

        try:

            signal = await analyze_pair(
                pair,
                timeframes,
                balance,
            )


            if signal is not None:

                # IMPORTANT:
                #
                # force_scan_pairs() must not erase
                # safety decisions made by analyze_pair().
                #
                # This function returns diagnostic signals,
                # including signals marked no_trade=True.
                #
                # It does NOT bypass:
                #
                # - news blocks
                # - confidence gates
                # - confluence gates
                # - MTF gates
                # - support/resistance blocks
                # - daily bias protection
                # - TP reachability warnings
                #
                signals.append(
                    signal
                )


        except Exception as exc:

            logger.exception(
                "%s force scan error: %s",
                pair,
                exc,
            )


    signals.sort(
        key=lambda item: item.confidence,
        reverse=True,
    )


    return signals