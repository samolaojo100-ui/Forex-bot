import pandas as pd
import numpy as np


# ============================================================
# NUMERIC HELPERS
# ============================================================

def _ensure_numeric(
    df: pd.DataFrame,
    columns,
) -> pd.DataFrame:

    for column in columns:
        if column in df.columns:
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce",
            )

    return df


# ============================================================
# INDICATORS
# ============================================================

def compute_indicators(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute all indicators used by the trading system.

    Supported OHLC columns:
        open
        high
        low
        close
        volume

    Volume is optional.

    Returns:
        DataFrame containing lowercase indicators plus
        uppercase compatibility aliases.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "df must be a pandas DataFrame"
        )

    df = df.copy()

    # ========================================================
    # NORMALIZE COLUMN NAMES
    # ========================================================

    df.columns = [
        str(column).strip()
        for column in df.columns
    ]

    rename_map = {}

    aliases = {
        "Open": "open",
        "OPEN": "open",

        "High": "high",
        "HIGH": "high",

        "Low": "low",
        "LOW": "low",

        "Close": "close",
        "CLOSE": "close",

        "Volume": "volume",
        "VOLUME": "volume",

        "tick_volume": "volume",
        "TickVolume": "volume",
        "TICK_VOLUME": "volume",
    }

    for source, target in aliases.items():

        if (
            source in df.columns
            and target not in df.columns
        ):
            rename_map[source] = target

    if rename_map:
        df = df.rename(
            columns=rename_map
        )

    # ========================================================
    # REQUIRED OHLC
    # ========================================================

    required = [
        "open",
        "high",
        "low",
        "close",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required OHLC columns: {missing}"
        )

    df = _ensure_numeric(
        df,
        required,
    )

    # ========================================================
    # VOLUME
    # ========================================================

    if "volume" in df.columns:

        df["volume"] = pd.to_numeric(
            df["volume"],
            errors="coerce",
        )

        df["volume"] = (
            df["volume"]
            .replace(
                [np.inf, -np.inf],
                np.nan,
            )
            .fillna(0.0)
        )

    else:

        # Forex datasets sometimes have no volume.
        df["volume"] = 1.0

    # ========================================================
    # CLEAN OHLC
    # ========================================================

    df = (
        df
        .replace(
            [np.inf, -np.inf],
            np.nan,
        )
        .dropna(
            subset=required,
        )
        .reset_index(
            drop=True,
        )
    )

    if df.empty:
        raise ValueError(
            "No valid OHLC rows remain after cleaning."
        )

    open_price = df["open"]
    high = df["high"]
    low = df["low"]
    close = df["close"]

    # ========================================================
    # RSI(14)
    # ========================================================

    delta = close.diff()

    gain = delta.clip(
        lower=0.0,
    )

    loss = (
        -delta
    ).clip(
        lower=0.0,
    )

    avg_gain = (
        gain
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    avg_loss = (
        loss
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    rs = (
        avg_gain
        /
        avg_loss.replace(
            0.0,
            np.nan,
        )
    )

    rsi = (
        100.0
        -
        (
            100.0
            /
            (1.0 + rs)
        )
    )

    # If average loss is zero while gains exist,
    # RSI is effectively 100.
    rsi = rsi.mask(
        (
            avg_loss.eq(0.0)
            &
            avg_gain.gt(0.0)
        ),
        100.0,
    )

    # If both gain and loss are zero, RSI is neutral.
    rsi = rsi.mask(
        (
            avg_loss.eq(0.0)
            &
            avg_gain.eq(0.0)
        ),
        50.0,
    )

    df["rsi"] = rsi

    # ========================================================
    # MACD(12,26,9)
    # ========================================================

    ema12 = (
        close
        .ewm(
            span=12,
            adjust=False,
        )
        .mean()
    )

    ema26 = (
        close
        .ewm(
            span=26,
            adjust=False,
        )
        .mean()
    )

    df["macd"] = (
        ema12
        -
        ema26
    )

    df["macd_signal"] = (
        df["macd"]
        .ewm(
            span=9,
            adjust=False,
        )
        .mean()
    )

    df["macd_hist"] = (
        df["macd"]
        -
        df["macd_signal"]
    )

    # ========================================================
    # STOCHASTIC(9,6)
    # ========================================================

    low9 = (
        low
        .rolling(
            window=9,
            min_periods=9,
        )
        .min()
    )

    high9 = (
        high
        .rolling(
            window=9,
            min_periods=9,
        )
        .max()
    )

    stochastic_range = (
        high9
        -
        low9
    ).replace(
        0.0,
        np.nan,
    )

    df["stoch_k"] = (
        100.0
        *
        (
            close
            -
            low9
        )
        /
        stochastic_range
    )

    df["stoch_d"] = (
        df["stoch_k"]
        .rolling(
            window=6,
            min_periods=6,
        )
        .mean()
    )

    # ========================================================
    # BOLLINGER BANDS(20,2)
    # ========================================================

    bb_mid = (
        close
        .rolling(
            window=20,
            min_periods=20,
        )
        .mean()
    )

    bb_std = (
        close
        .rolling(
            window=20,
            min_periods=20,
        )
        .std()
    )

    df["bb_mid"] = bb_mid

    df["bb_upper"] = (
        bb_mid
        +
        2.0 * bb_std
    )

    df["bb_lower"] = (
        bb_mid
        -
        2.0 * bb_std
    )

    bb_range = (
        df["bb_upper"]
        -
        df["bb_lower"]
    ).replace(
        0.0,
        np.nan,
    )

    df["bb_pct"] = (
        close
        -
        df["bb_lower"]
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
                -
                previous_close
            ).abs(),

            (
                low
                -
                previous_close
            ).abs(),
        ],
        axis=1,
    ).max(
        axis=1,
    )

    df["atr"] = (
        true_range
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    # ========================================================
    # ADX / +DI / -DI
    # ========================================================

    high_diff = high.diff()
    low_diff = low.diff()

    # Wilder directional movement.
    plus_dm_raw = high_diff
    minus_dm_raw = -low_diff

    # IMPORTANT:
    # The comparisons are explicitly parenthesized.
    # This avoids the pandas/bitwise '&' precedence error.

    plus_dm = plus_dm_raw.where(
        (
            plus_dm_raw > minus_dm_raw
        )
        &
        (
            plus_dm_raw > 0.0
        ),
        0.0,
    )

    minus_dm = minus_dm_raw.where(
        (
            minus_dm_raw > plus_dm_raw
        )
        &
        (
            minus_dm_raw > 0.0
        ),
        0.0,
    )

    atr_for_di = (
        df["atr"]
        .replace(
            0.0,
            np.nan,
        )
    )

    plus_di_ema = (
        plus_dm
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    minus_di_ema = (
        minus_dm
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    df["plus_di"] = (
        100.0
        *
        plus_di_ema
        /
        atr_for_di
    )

    df["minus_di"] = (
        100.0
        *
        minus_di_ema
        /
        atr_for_di
    )

    di_sum = (
        df["plus_di"]
        +
        df["minus_di"]
    ).replace(
        0.0,
        np.nan,
    )

    dx = (
        (
            df["plus_di"]
            -
            df["minus_di"]
        ).abs()
        /
        di_sum
    ) * 100.0

    df["adx"] = (
        dx
        .ewm(
            com=13,
            adjust=False,
            min_periods=14,
        )
        .mean()
    )

    # ========================================================
    # CCI(14)
    # ========================================================

    typical_price = (
        high
        +
        low
        +
        close
    ) / 3.0

    tp_mean = (
        typical_price
        .rolling(
            window=14,
            min_periods=14,
        )
        .mean()
    )

    tp_mad = (
        typical_price
        .rolling(
            window=14,
            min_periods=14,
        )
        .apply(
            lambda values: np.mean(
                np.abs(
                    values
                    -
                    values.mean()
                )
            ),
            raw=True,
        )
    )

    df["cci"] = (
        (
            typical_price
            -
            tp_mean
        )
        /
        (
            0.015
            *
            tp_mad.replace(
                0.0,
                np.nan,
            )
        )
    )

    # ========================================================
    # WILLIAMS %R(14)
    # ========================================================

    high14 = (
        high
        .rolling(
            window=14,
            min_periods=14,
        )
        .max()
    )

    low14 = (
        low
        .rolling(
            window=14,
            min_periods=14,
        )
        .min()
    )

    williams_range = (
        high14
        -
        low14
    ).replace(
        0.0,
        np.nan,
    )

    df["williams_r"] = (
        -100.0
        *
        (
            high14
            -
            close
        )
        /
        williams_range
    )

    # ========================================================
    # TREND EMAs
    # ========================================================

    df["ema9"] = (
        close
        .ewm(
            span=9,
            adjust=False,
        )
        .mean()
    )

    df["ema20"] = (
        close
        .ewm(
            span=20,
            adjust=False,
        )
        .mean()
    )

    df["ema21"] = (
        close
        .ewm(
            span=21,
            adjust=False,
        )
        .mean()
    )

    df["ema50"] = (
        close
        .ewm(
            span=50,
            adjust=False,
        )
        .mean()
    )

    df["ema200"] = (
        close
        .ewm(
            span=200,
            adjust=False,
        )
        .mean()
    )

    # ========================================================
    # UPPERCASE COMPATIBILITY ALIASES
    # ========================================================

    df["RSI"] = df["rsi"]

    df["MACD"] = df["macd"]

    df["MACD_SIGNAL"] = (
        df["macd_signal"]
    )

    df["MACD_HIST"] = (
        df["macd_hist"]
    )

    df["STOCH_K"] = (
        df["stoch_k"]
    )

    df["STOCH_D"] = (
        df["stoch_d"]
    )

    df["BB_UPPER"] = (
        df["bb_upper"]
    )

    df["BB_LOWER"] = (
        df["bb_lower"]
    )

    df["BB_MID"] = (
        df["bb_mid"]
    )

    df["BB_PCT"] = (
        df["bb_pct"]
    )

    df["ATR"] = df["atr"]

    df["PLUS_DI"] = (
        df["plus_di"]
    )

    df["MINUS_DI"] = (
        df["minus_di"]
    )

    df["ADX"] = df["adx"]

    df["CCI"] = df["cci"]

    df["WILLIAMS_R"] = (
        df["williams_r"]
    )

    df["EMA9"] = df["ema9"]

    df["EMA20"] = df["ema20"]

    df["EMA21"] = df["ema21"]

    df["EMA50"] = df["ema50"]

    df["EMA200"] = df["ema200"]

    # ========================================================
    # FINAL INDICATOR CLEANUP
    # ========================================================

    indicator_columns = [
        "rsi",
        "macd",
        "macd_signal",
        "macd_hist",

        "stoch_k",
        "stoch_d",

        "bb_upper",
        "bb_lower",
        "bb_mid",
        "bb_pct",

        "atr",

        "plus_di",
        "minus_di",
        "adx",

        "cci",
        "williams_r",

        "ema9",
        "ema20",
        "ema21",
        "ema50",
        "ema200",

        "RSI",
        "MACD",
        "MACD_SIGNAL",
        "MACD_HIST",

        "STOCH_K",
        "STOCH_D",

        "BB_UPPER",
        "BB_LOWER",
        "BB_MID",
        "BB_PCT",

        "ATR",

        "PLUS_DI",
        "MINUS_DI",
        "ADX",

        "CCI",
        "WILLIAMS_R",

        "EMA9",
        "EMA20",
        "EMA21",
        "EMA50",
        "EMA200",
    ]

    existing = [
        column
        for column in indicator_columns
        if column in df.columns
    ]

    # Do not convert legitimate early-period NaN values
    # into zero. Only remove infinities.
    df[existing] = (
        df[existing]
        .replace(
            [np.inf, -np.inf],
            np.nan,
        )
    )

    return df


# ============================================================
# OPTIMIZER COMPATIBILITY
# ============================================================

def add_indicators(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compatibility entry point used by src.optimizer.py.

    optimizer.py imports:

        from src.indicators import add_indicators
    """

    return compute_indicators(df)


# ============================================================
# CANDLE PATTERN DETECTION
# ============================================================

def detect_candle_pattern(
    df: pd.DataFrame,
) -> str:
    """
    Detect basic candle patterns using the most recent candles.

    Returns:
        bullish_engulfing
        bearish_engulfing
        doji
        three_black_crows
        three_white_soldiers
        hammer
        shooting_star
        ""
    """

    if len(df) < 3:
        return ""

    required = [
        "open",
        "high",
        "low",
        "close",
    ]

    if any(
        column not in df.columns
        for column in required
    ):
        return ""

    # --------------------------------------------------------
    # Convert explicitly to NumPy arrays.
    #
    # This ensures:
    #     c[-2]
    #     c[-1]
    #
    # mean positional indexing.
    # --------------------------------------------------------

    o = pd.to_numeric(
        df["open"],
        errors="coerce",
    ).to_numpy(
        dtype=float,
    )

    h = pd.to_numeric(
        df["high"],
        errors="coerce",
    ).to_numpy(
        dtype=float,
    )

    l = pd.to_numeric(
        df["low"],
        errors="coerce",
    ).to_numpy(
        dtype=float,
    )

    c = pd.to_numeric(
        df["close"],
        errors="coerce",
    ).to_numpy(
        dtype=float,
    )

    # --------------------------------------------------------
    # Validate latest candles.
    # --------------------------------------------------------

    recent_indices = [
        -3,
        -2,
        -1,
    ]

    for index in recent_indices:

        if not (
            np.isfinite(o[index])
            and
            np.isfinite(h[index])
            and
            np.isfinite(l[index])
            and
            np.isfinite(c[index])
        ):
            return ""

    # ========================================================
    # BULLISH ENGULFING
    # ========================================================

    if (
        c[-2] < o[-2]
        and
        c[-1] > o[-1]
        and
        o[-1] <= c[-2]
        and
        c[-1] >= o[-2]
    ):
        return "bullish_engulfing"

    # ========================================================
    # BEARISH ENGULFING
    # ========================================================

    if (
        c[-2] > o[-2]
        and
        c[-1] < o[-1]
        and
        o[-1] >= c[-2]
        and
        c[-1] <= o[-2]
    ):
        return "bearish_engulfing"

    # ========================================================
    # DOJI
    # ========================================================

    body = abs(
        c[-1]
        -
        o[-1]
    )

    candle_range = (
        h[-1]
        -
        l[-1]
    )

    if (
        candle_range > 0.0
        and
        body / candle_range < 0.10
    ):
        return "doji"

    # ========================================================
    # THREE BLACK CROWS
    # ========================================================

    if (
        all(
            c[index] < o[index]
            for index in [-3, -2, -1]
        )
        and
        c[-1] < c[-2] < c[-3]
    ):
        return "three_black_crows"

    # ========================================================
    # THREE WHITE SOLDIERS
    # ========================================================

    if (
        all(
            c[index] > o[index]
            for index in [-3, -2, -1]
        )
        and
        c[-1] > c[-2] > c[-3]
    ):
        return "three_white_soldiers"

    # ========================================================
    # HAMMER
    # ========================================================

    lower_wick = (
        min(
            o[-1],
            c[-1],
        )
        -
        l[-1]
    )

    upper_wick = (
        h[-1]
        -
        max(
            o[-1],
            c[-1],
        )
    )

    if (
        body > 0.0
        and
        lower_wick >= 2.0 * body
        and
        upper_wick <= body
    ):
        return "hammer"

    # ========================================================
    # SHOOTING STAR
    # ========================================================

    if (
        body > 0.0
        and
        upper_wick >= 2.0 * body
        and
        lower_wick <= body
    ):
        return "shooting_star"

    return ""


# ============================================================
# SUPPORT / RESISTANCE
# ============================================================

def support_resistance(
    df: pd.DataFrame,
):
    """
    Return recent rolling support and resistance.
    """

    if df.empty:
        return 0.0, 0.0

    if (
        "high" not in df.columns
        or
        "low" not in df.columns
    ):
        return 0.0, 0.0

    highs = (
        pd.to_numeric(
            df["high"],
            errors="coerce",
        )
        .rolling(
            window=10,
            min_periods=1,
        )
        .max()
    )

    lows = (
        pd.to_numeric(
            df["low"],
            errors="coerce",
        )
        .rolling(
            window=10,
            min_periods=1,
        )
        .min()
    )

    support = lows.iloc[-1]
    resistance = highs.iloc[-1]

    if pd.isna(support):
        support = 0.0

    if pd.isna(resistance):
        resistance = 0.0

    return (
        float(support),
        float(resistance),
    )