import numpy as np
import pandas as pd


# ============================================================
# INDICATORS
# ============================================================

def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute TrendGuard's technical indicators on an OHLC dataframe.

    Required columns:
        open, high, low, close

    Volume is optional because none of the indicators below
    requires volume.
    """

    if df is None or df.empty:
        return df

    required = {"open", "high", "low", "close"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required OHLC columns: {sorted(missing)}"
        )

    df = df.copy()

    close = pd.to_numeric(
        df["close"],
        errors="coerce",
    )

    high = pd.to_numeric(
        df["high"],
        errors="coerce",
    )

    low = pd.to_numeric(
        df["low"],
        errors="coerce",
    )

    # ========================================================
    # RSI(14)
    # ========================================================

    delta = close.diff()

    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    avg_gain = gain.ewm(
        com=13,
        adjust=False,
        min_periods=14,
    ).mean()

    avg_loss = loss.ewm(
        com=13,
        adjust=False,
        min_periods=14,
    ).mean()

    rs = avg_gain / avg_loss.replace(
        0,
        np.nan,
    )

    df["rsi"] = (
        100
        - (
            100
            / (1 + rs)
        )
    )

    # ========================================================
    # MACD(12,26,9)
    # ========================================================

    ema12 = close.ewm(
        span=12,
        adjust=False,
    ).mean()

    ema26 = close.ewm(
        span=26,
        adjust=False,
    ).mean()

    df["macd"] = ema12 - ema26

    df["macd_signal"] = df[
        "macd"
    ].ewm(
        span=9,
        adjust=False,
    ).mean()

    df["macd_hist"] = (
        df["macd"]
        - df["macd_signal"]
    )

    # ========================================================
    # STOCHASTIC(9,6)
    # ========================================================

    low9 = low.rolling(
        9,
        min_periods=9,
    ).min()

    high9 = high.rolling(
        9,
        min_periods=9,
    ).max()

    stoch_range = (
        high9 - low9
    ).replace(
        0,
        np.nan,
    )

    df["stoch_k"] = (
        100
        * (close - low9)
        / stoch_range
    )

    df["stoch_d"] = df[
        "stoch_k"
    ].rolling(
        6,
        min_periods=6,
    ).mean()

    # ========================================================
    # BOLLINGER BANDS(20,2)
    # ========================================================

    bb_mid = close.rolling(
        20,
        min_periods=20,
    ).mean()

    bb_std = close.rolling(
        20,
        min_periods=20,
    ).std()

    df["bb_mid"] = bb_mid

    df["bb_upper"] = (
        bb_mid
        + 2 * bb_std
    )

    df["bb_lower"] = (
        bb_mid
        - 2 * bb_std
    )

    bb_range = (
        df["bb_upper"]
        - df["bb_lower"]
    ).replace(
        0,
        np.nan,
    )

    df["bb_pct"] = (
        close
        - df["bb_lower"]
    ) / bb_range

    # ========================================================
    # ATR(14)
    # ========================================================

    previous_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (
                high
                - previous_close
            ).abs(),
            (
                low
                - previous_close
            ).abs(),
        ],
        axis=1,
    ).max(axis=1)

    df["atr"] = true_range.ewm(
        com=13,
        adjust=False,
        min_periods=14,
    ).mean()

    # ========================================================
    # ADX(14), +DI, -DI
    # ========================================================

    high_diff = high.diff()
    low_diff = low.diff()

    plus_dm = pd.Series(
        np.where(
            (
                (high_diff > low_diff)
                & (high_diff > 0)
            ),
            high_diff,
            0.0,
        ),
        index=df.index,
    )

    minus_dm = pd.Series(
        np.where(
            (
                (low_diff > high_diff)
                & (low_diff > 0)
            ),
            low_diff,
            0.0,
        ),
        index=df.index,
    )

    atr14 = df["atr"].replace(
        0,
        np.nan,
    )

    plus_dm_smoothed = (
        plus_dm.ewm(
            com=13,
            adjust=False,
            min_periods=14,
        ).mean()
    )

    minus_dm_smoothed = (
        minus_dm.ewm(
            com=13,
            adjust=False,
            min_periods=14,
        ).mean()
    )

    df["plus_di"] = (
        100
        * plus_dm_smoothed
        / atr14
    )

    df["minus_di"] = (
        100
        * minus_dm_smoothed
        / atr14
    )

    di_sum = (
        df["plus_di"]
        + df["minus_di"]
    ).replace(
        0,
        np.nan,
    )

    dx = (
        (
            df["plus_di"]
            - df["minus_di"]
        ).abs()
        / di_sum
        * 100
    )

    df["adx"] = dx.ewm(
        com=13,
        adjust=False,
        min_periods=14,
    ).mean()

    # ========================================================
    # CCI(14)
    # ========================================================

    typical_price = (
        high
        + low
        + close
    ) / 3

    tp_mean = typical_price.rolling(
        14,
        min_periods=14,
    ).mean()

    tp_mad = typical_price.rolling(
        14,
        min_periods=14,
    ).apply(
        lambda x: np.mean(
            np.abs(
                x - x.mean()
            )
        ),
        raw=True,
    )

    df["cci"] = (
        (
            typical_price
            - tp_mean
        )
        / (
            0.015
            * tp_mad.replace(
                0,
                np.nan,
            )
        )
    )

    # ========================================================
    # WILLIAMS %R(14)
    # ========================================================

    high14 = high.rolling(
        14,
        min_periods=14,
    ).max()

    low14 = low.rolling(
        14,
        min_periods=14,
    ).min()

    wr_range = (
        high14 - low14
    ).replace(
        0,
        np.nan,
    )

    df["williams_r"] = (
        -100
        * (
            high14 - close
        )
        / wr_range
    )

    # ========================================================
    # TREND EMAs
    # ========================================================

    df["ema9"] = close.ewm(
        span=9,
        adjust=False,
    ).mean()

    df["ema21"] = close.ewm(
        span=21,
        adjust=False,
    ).mean()

    df["ema50"] = close.ewm(
        span=50,
        adjust=False,
    ).mean()

    df["ema200"] = close.ewm(
        span=200,
        adjust=False,
    ).mean()

    # ========================================================
    # CLEAN OUTPUT
    # ========================================================

    return (
        df.replace(
            [np.inf, -np.inf],
            np.nan,
        )
        .fillna(0)
    )


# ============================================================
# CANDLE PATTERN DETECTION
# ============================================================

def detect_candle_pattern(
    df: pd.DataFrame,
) -> str:
    """
    Detect basic candle patterns using
    the most recent three candles.
    """

    if df is None or len(df) < 3:
        return ""

    o = pd.to_numeric(
        df["open"],
        errors="coerce",
    ).to_numpy()

    h = pd.to_numeric(
        df["high"],
        errors="coerce",
    ).to_numpy()

    c = pd.to_numeric(
        df["close"],
        errors="coerce",
    ).to_numpy()

    l = pd.to_numeric(
        df["low"],
        errors="coerce",
    ).to_numpy()

    # --------------------------------------------------------
    # Bullish engulfing
    # --------------------------------------------------------

    if (
        c[-2] < o[-2]
        and c[-1] > o[-1]
        and o[-1] < c[-2]
        and c[-1] > o[-2]
    ):
        return "bullish_engulfing"

    # --------------------------------------------------------
    # Bearish engulfing
    # --------------------------------------------------------

    if (
        c[-2] > o[-2]
        and c[-1] < o[-1]
        and o[-1] > c[-2]
        and c[-1] < o[-2]
    ):
        return "bearish_engulfing"

    # --------------------------------------------------------
    # Doji
    # --------------------------------------------------------

    body = abs(
        c[-1] - o[-1]
    )

    wick = (
        h[-1] - l[-1]
    )

    if (
        wick > 0
        and body / wick < 0.10
    ):
        return "doji"

    # --------------------------------------------------------
    # Three black crows
    # --------------------------------------------------------

    if (
        all(
            c[i] < o[i]
            for i in (-3, -2, -1)
        )
        and c[-1] < c[-2] < c[-3]
    ):
        return "three_black_crows"

    # --------------------------------------------------------
    # Three white soldiers
    # --------------------------------------------------------

    if (
        all(
            c[i] > o[i]
            for i in (-3, -2, -1)
        )
        and c[-1] > c[-2] > c[-3]
    ):
        return "three_white_soldiers"

    # --------------------------------------------------------
    # Hammer
    # --------------------------------------------------------

    lower_wick = (
        min(o[-1], c[-1])
        - l[-1]
    )

    upper_wick = (
        h[-1]
        - max(o[-1], c[-1])
    )

    if (
        lower_wick > 2 * body
        and upper_wick < body
    ):
        return "hammer"

    # --------------------------------------------------------
    # Shooting star
    # --------------------------------------------------------

    if (
        upper_wick > 2 * body
        and lower_wick < body
    ):
        return "shooting_star"

    return ""


# ============================================================
# SWING DETECTION
# ============================================================

def _find_swing_levels(
    df: pd.DataFrame,
    lookback: int = 2,
    max_levels: int = 20,
):
    """
    Detect local swing highs and lows.

    A swing high is a candle whose high is greater than
    the highs around it.

    A swing low is a candle whose low is lower than
    the lows around it.

    Returns:
        swing_lows,
        swing_highs

    Each list contains raw float price levels ordered from
    oldest to newest.
    """

    if (
        df is None
        or df.empty
        or len(df) < (
            lookback * 2 + 1
        )
    ):
        return [], []

    highs = pd.to_numeric(
        df["high"],
        errors="coerce",
    )

    lows = pd.to_numeric(
        df["low"],
        errors="coerce",
    )

    swing_highs = []
    swing_lows = []

    for i in range(
        lookback,
        len(df) - lookback,
    ):
        current_high = highs.iloc[i]
        current_low = lows.iloc[i]

        if not np.isfinite(
            current_high
        ) or not np.isfinite(
            current_low
        ):
            continue

        left_highs = highs.iloc[
            i - lookback:i
        ]

        right_highs = highs.iloc[
            i + 1:i + lookback + 1
        ]

        left_lows = lows.iloc[
            i - lookback:i
        ]

        right_lows = lows.iloc[
            i + 1:i + lookback + 1
        ]

        # ----------------------------------------------------
        # Swing high
        # ----------------------------------------------------

        if (
            current_high >= left_highs.max()
            and current_high >= right_highs.max()
        ):
            swing_highs.append(
                float(current_high)
            )

        # ----------------------------------------------------
        # Swing low
        # ----------------------------------------------------

        if (
            current_low <= left_lows.min()
            and current_low <= right_lows.min()
        ):
            swing_lows.append(
                float(current_low)
            )

    # Keep only the most recent structural levels.
    swing_highs = swing_highs[
        -max_levels:
    ]

    swing_lows = swing_lows[
        -max_levels:
    ]

    return (
        swing_lows,
        swing_highs,
    )


# ============================================================
# NEAREST STRUCTURAL LEVELS
# ============================================================

def _nearest_support(
    levels,
    price: float,
):
    """
    Return the nearest structural support below price.
    """

    candidates = [
        float(level)
        for level in levels
        if np.isfinite(level)
        and level < price
    ]

    if not candidates:
        return None

    return max(candidates)


def _nearest_resistance(
    levels,
    price: float,
):
    """
    Return the nearest structural resistance above price.
    """

    candidates = [
        float(level)
        for level in levels
        if np.isfinite(level)
        and level > price
    ]

    if not candidates:
        return None

    return min(candidates)


# ============================================================
# SUPPORT / RESISTANCE
# ============================================================

def support_resistance(
    df: pd.DataFrame,
):
    """
    Return the nearest meaningful recent support
    and resistance.

    Priority:

    1. Recent swing structure.
    2. Recent rolling extreme as fallback.

    Unlike the old implementation, this does NOT simply
    return the lowest/highest value from the rolling window.

    Example:

        price = 100

        supports = [94, 97, 99]
        resistances = [101, 105, 112]

        result:
            support = 99
            resistance = 101

    This gives the signal engine the nearby structural levels
    that actually matter to the current entry.
    """

    if (
        df is None
        or df.empty
    ):
        return 0.0, 0.0

    high = pd.to_numeric(
        df["high"],
        errors="coerce",
    )

    low = pd.to_numeric(
        df["low"],
        errors="coerce",
    )

    close = pd.to_numeric(
        df["close"],
        errors="coerce",
    )

    price = float(
        close.iloc[-1]
    )

    if not np.isfinite(price):
        return 0.0, 0.0

    # --------------------------------------------------------
    # Detect recent swings
    # --------------------------------------------------------

    swing_lows, swing_highs = (
        _find_swing_levels(
            df,
            lookback=2,
            max_levels=20,
        )
    )

    # --------------------------------------------------------
    # Nearest structural levels
    # --------------------------------------------------------

    support = _nearest_support(
        swing_lows,
        price,
    )

    resistance = _nearest_resistance(
        swing_highs,
        price,
    )

    # --------------------------------------------------------
    # Rolling fallback
    # --------------------------------------------------------

    recent_window = min(
        20,
        len(df),
    )

    recent_high = high.iloc[
        -recent_window:
    ]

    recent_low = low.iloc[
        -recent_window:
    ]

    # --------------------------------------------------------
    # Support fallback
    # --------------------------------------------------------

    if support is None:
        prior_lows = [
            float(x)
            for x in recent_low.to_numpy()
            if np.isfinite(x)
            and x < price
        ]

        if prior_lows:
            support = max(
                prior_lows
            )
        else:
            support = float(
                recent_low.min()
            )

    # --------------------------------------------------------
    # Resistance fallback
    # --------------------------------------------------------

    if resistance is None:
        prior_highs = [
            float(x)
            for x in recent_high.to_numpy()
            if np.isfinite(x)
            and x > price
        ]

        if prior_highs:
            resistance = min(
                prior_highs
            )
        else:
            resistance = float(
                recent_high.max()
            )

    # --------------------------------------------------------
    # Safety
    # --------------------------------------------------------

    if not np.isfinite(
        support
    ):
        support = 0.0

    if not np.isfinite(
        resistance
    ):
        resistance = 0.0

    return (
        float(support),
        float(resistance),
    )