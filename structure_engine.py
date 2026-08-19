"""
TrendGuard AI — Market Structure Engine

Purpose:
    Detect swing highs/lows, market structure, structural breaks,
    and calculate structure-based stop-loss / take-profit candidates.

This module is intentionally quantitative.
It does NOT decide whether a trade should ultimately be taken.
The signal engine remains responsible for confluence, confidence,
news, MTF alignment, and final no-trade decisions.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


# ============================================================
# DATA MODELS
# ============================================================


@dataclass
class SwingPoint:
    index: int
    price: float
    kind: str
    strength: int = 1


@dataclass
class StructureResult:
    structure: str

    last_swing_high: Optional[float] = None
    last_swing_low: Optional[float] = None

    previous_swing_high: Optional[float] = None
    previous_swing_low: Optional[float] = None

    higher_high: bool = False
    higher_low: bool = False
    lower_high: bool = False
    lower_low: bool = False

    bullish_break: bool = False
    bearish_break: bool = False

    swing_highs: List[SwingPoint] = field(
        default_factory=list
    )

    swing_lows: List[SwingPoint] = field(
        default_factory=list
    )

    confidence: int = 0
    reason: str = ""


@dataclass
class LevelResult:
    entry: float
    stop_loss: Optional[float]

    tp1: Optional[float]
    tp2: Optional[float]
    tp3: Optional[float]

    sl_distance: float
    tp1_distance: float
    tp2_distance: float
    tp3_distance: float

    rr1: float
    rr2: float
    rr3: float

    valid: bool
    reason: str = ""


# ============================================================
# SAFE HELPERS
# ============================================================


def _finite(value) -> bool:
    try:
        return np.isfinite(float(value))
    except (
        TypeError,
        ValueError,
    ):
        return False


def _price(df: pd.DataFrame, column: str, index: int):
    try:
        value = float(df.iloc[index][column])
        return value if np.isfinite(value) else None
    except (
        KeyError,
        IndexError,
        TypeError,
        ValueError,
    ):
        return None


# ============================================================
# SWING DETECTION
# ============================================================


def detect_swings(
    df: pd.DataFrame,
    left: int = 3,
    right: int = 3,
    min_separation: int = 2,
) -> Tuple[
    List[SwingPoint],
    List[SwingPoint],
]:
    """
    Detect local swing highs and lows.

    A swing high is higher than the surrounding candles.

    A swing low is lower than the surrounding candles.

    Parameters
    ----------
    df:
        OHLC dataframe.

    left:
        Number of candles required on the left.

    right:
        Number of candles required on the right.

    min_separation:
        Minimum index separation between accepted
        swing points of the same type.
    """

    if df is None or len(df) < left + right + 3:
        return [], []

    required = {
        "high",
        "low",
    }

    if not required.issubset(df.columns):
        logger.warning(
            "Swing detection requires columns: %s",
            required,
        )
        return [], []

    highs: List[SwingPoint] = []
    lows: List[SwingPoint] = []

    start = left
    end = len(df) - right

    for i in range(start, end):

        current_high = _price(
            df,
            "high",
            i,
        )

        current_low = _price(
            df,
            "low",
            i,
        )

        if (
            current_high is None
            or current_low is None
        ):
            continue

        window_high = df[
            "high"
        ].iloc[
            i - left:
            i + right + 1
        ]

        window_low = df[
            "low"
        ].iloc[
            i - left:
            i + right + 1
        ]

        if (
            current_high
            >= float(window_high.max())
        ):
            highs.append(
                SwingPoint(
                    index=i,
                    price=current_high,
                    kind="HIGH",
                )
            )

        if (
            current_low
            <= float(window_low.min())
        ):
            lows.append(
                SwingPoint(
                    index=i,
                    price=current_low,
                    kind="LOW",
                )
            )

    highs = _filter_swing_separation(
        highs,
        min_separation,
        prefer_extreme="HIGH",
    )

    lows = _filter_swing_separation(
        lows,
        min_separation,
        prefer_extreme="LOW",
    )

    return highs, lows


def _filter_swing_separation(
    points: List[SwingPoint],
    min_separation: int,
    prefer_extreme: str,
) -> List[SwingPoint]:
    """
    Remove clusters of nearby swing points.

    When multiple swing points occur within the
    separation window, retain the more extreme one.
    """

    if not points:
        return []

    points = sorted(
        points,
        key=lambda p: p.index,
    )

    result: List[SwingPoint] = []

    for point in points:

        if not result:
            result.append(point)
            continue

        previous = result[-1]

        if (
            point.index - previous.index
            >= min_separation
        ):
            result.append(point)
            continue

        if prefer_extreme == "HIGH":

            if point.price > previous.price:
                result[-1] = point

        else:

            if point.price < previous.price:
                result[-1] = point

    return result


# ============================================================
# MARKET STRUCTURE
# ============================================================


def analyze_structure(
    df: pd.DataFrame,
    left: int = 3,
    right: int = 3,
) -> StructureResult:
    """
    Determine the current market structure from swing points.

    Structure classifications:

        BULLISH_STRUCTURE
        BEARISH_STRUCTURE
        RANGE
        BREAKOUT_BULLISH
        BREAKOUT_BEARISH
        UNKNOWN
    """

    highs, lows = detect_swings(
        df,
        left=left,
        right=right,
    )

    if len(highs) < 2 or len(lows) < 2:

        return StructureResult(
            structure="UNKNOWN",
            swing_highs=highs,
            swing_lows=lows,
            reason=(
                "Insufficient swing structure"
            ),
        )

    last_high = highs[-1]
    previous_high = highs[-2]

    last_low = lows[-1]
    previous_low = lows[-2]

    higher_high = (
        last_high.price
        > previous_high.price
    )

    lower_high = (
        last_high.price
        < previous_high.price
    )

    higher_low = (
        last_low.price
        > previous_low.price
    )

    lower_low = (
        last_low.price
        < previous_low.price
    )

    close = _price(
        df,
        "close",
        len(df) - 1,
    )

    if close is None:
        close = (
            last_high.price
            + last_low.price
        ) / 2.0

    bullish_break = (
        close > last_high.price
    )

    bearish_break = (
        close < last_low.price
    )

    # --------------------------------------------------------
    # STRUCTURE CLASSIFICATION
    # --------------------------------------------------------

    if bullish_break:

        structure = "BREAKOUT_BULLISH"

        reason = (
            "Price broke above the latest "
            "confirmed swing high"
        )

        confidence = 90

    elif bearish_break:

        structure = "BREAKOUT_BEARISH"

        reason = (
            "Price broke below the latest "
            "confirmed swing low"
        )

        confidence = 90

    elif (
        higher_high
        and higher_low
    ):

        structure = "BULLISH_STRUCTURE"

        reason = (
            "Higher high + higher low"
        )

        confidence = 85

    elif (
        lower_high
        and lower_low
    ):

        structure = "BEARISH_STRUCTURE"

        reason = (
            "Lower high + lower low"
        )

        confidence = 85

    else:

        structure = "RANGE"

        reason = (
            "No consistent higher-high/"
            "higher-low or lower-high/"
            "lower-low sequence"
        )

        confidence = 60

    return StructureResult(
        structure=structure,

        last_swing_high=last_high.price,
        last_swing_low=last_low.price,

        previous_swing_high=(
            previous_high.price
        ),
        previous_swing_low=(
            previous_low.price
        ),

        higher_high=higher_high,
        higher_low=higher_low,

        lower_high=lower_high,
        lower_low=lower_low,

        bullish_break=bullish_break,
        bearish_break=bearish_break,

        swing_highs=highs,
        swing_lows=lows,

        confidence=confidence,
        reason=reason,
    )


# ============================================================
# STRUCTURAL STOP
# ============================================================


def structure_stop(
    direction: str,
    entry: float,
    structure: StructureResult,
    atr: float,
    atr_buffer: float = 0.20,
) -> Optional[float]:
    """
    Calculate a structure-based stop.

    BUY:
        latest meaningful swing low - ATR buffer

    SELL:
        latest meaningful swing high + ATR buffer
    """

    if (
        not _finite(entry)
        or not _finite(atr)
        or atr <= 0
    ):
        return None

    direction = str(
        direction
    ).upper()

    buffer = float(atr) * float(
        atr_buffer
    )

    if direction == "BUY":

        swing = structure.last_swing_low

        if swing is None:
            return None

        stop = (
            float(swing)
            - buffer
        )

        if stop >= entry:
            return None

        return stop

    if direction == "SELL":

        swing = structure.last_swing_high

        if swing is None:
            return None

        stop = (
            float(swing)
            + buffer
        )

        if stop <= entry:
            return None

        return stop

    return None


# ============================================================
# STRUCTURAL TARGETS
# ============================================================


def _future_resistance_levels(
    structure: StructureResult,
    entry: float,
) -> List[float]:
    """
    Return meaningful highs above entry.
    """

    levels = []

    for swing in structure.swing_highs:

        if swing.price > entry:
            levels.append(
                float(swing.price)
            )

    return sorted(
        set(levels)
    )


def _future_support_levels(
    structure: StructureResult,
    entry: float,
) -> List[float]:
    """
    Return meaningful lows below entry.
    """

    levels = []

    for swing in structure.swing_lows:

        if swing.price < entry:
            levels.append(
                float(swing.price)
            )

    return sorted(
        set(levels),
        reverse=True,
    )


def structure_targets(
    direction: str,
    entry: float,
    structure: StructureResult,
    atr: float,
) -> Tuple[
    Optional[float],
    Optional[float],
    Optional[float],
]:
    """
    Find structural TP candidates.

    The nearest opposing structures are preferred.

    ATR is used as a fallback when insufficient
    structural levels exist.
    """

    if not _finite(entry):
        return None, None, None

    direction = str(
        direction
    ).upper()

    atr = (
        float(atr)
        if _finite(atr) and atr > 0
        else 0.0
    )

    if direction == "BUY":

        levels = _future_resistance_levels(
            structure,
            entry,
        )

        if levels:

            tp1 = levels[0]

            tp2 = (
                levels[1]
                if len(levels) >= 2
                else tp1 + atr * 1.0
            )

            tp3 = (
                levels[2]
                if len(levels) >= 3
                else tp2 + atr * 1.0
            )

            return (
                tp1,
                tp2,
                tp3,
            )

        if atr > 0:

            return (
                entry + atr,
                entry + atr * 2.0,
                entry + atr * 3.0,
            )

    elif direction == "SELL":

        levels = _future_support_levels(
            structure,
            entry,
        )

        if levels:

            tp1 = levels[0]

            tp2 = (
                levels[1]
                if len(levels) >= 2
                else tp1 - atr
            )

            tp3 = (
                levels[2]
                if len(levels) >= 3
                else tp2 - atr
            )

            return (
                tp1,
                tp2,
                tp3,
            )

        if atr > 0:

            return (
                entry - atr,
                entry - atr * 2.0,
                entry - atr * 3.0,
            )

    return None, None, None


# ============================================================
# COMPLETE STRUCTURE LEVEL ENGINE
# ============================================================


def build_structure_levels(
    direction: str,
    entry: float,
    structure: StructureResult,
    atr: float,
    min_rr: float = 1.5,
    atr_buffer: float = 0.20,
) -> LevelResult:
    """
    Build SL/TP levels and validate risk/reward.
    """

    direction = str(
        direction
    ).upper()

    entry = float(entry)

    stop = structure_stop(
        direction=direction,
        entry=entry,
        structure=structure,
        atr=atr,
        atr_buffer=atr_buffer,
    )

    if stop is None:

        return LevelResult(
            entry=entry,
            stop_loss=None,
            tp1=None,
            tp2=None,
            tp3=None,
            sl_distance=0.0,
            tp1_distance=0.0,
            tp2_distance=0.0,
            tp3_distance=0.0,
            rr1=0.0,
            rr2=0.0,
            rr3=0.0,
            valid=False,
            reason=(
                "Unable to calculate "
                "structure-based stop"
            ),
        )

    tp1, tp2, tp3 = structure_targets(
        direction=direction,
        entry=entry,
        structure=structure,
        atr=atr,
    )

    if (
        tp1 is None
        or tp2 is None
        or tp3 is None
    ):

        return LevelResult(
            entry=entry,
            stop_loss=stop,
            tp1=tp1,
            tp2=tp2,
            tp3=tp3,
            sl_distance=abs(entry - stop),
            tp1_distance=0.0,
            tp2_distance=0.0,
            tp3_distance=0.0,
            rr1=0.0,
            rr2=0.0,
            rr3=0.0,
            valid=False,
            reason=(
                "Insufficient target structure"
            ),
        )

    sl_distance = abs(
        entry - stop
    )

    tp1_distance = abs(
        tp1 - entry
    )

    tp2_distance = abs(
        tp2 - entry
    )

    tp3_distance = abs(
        tp3 - entry
    )

    if sl_distance <= 0:
        return LevelResult(
            entry=entry,
            stop_loss=stop,
            tp1=tp1,
            tp2=tp2,
            tp3=tp3,
            sl_distance=0.0,
            tp1_distance=tp1_distance,
            tp2_distance=tp2_distance,
            tp3_distance=tp3_distance,
            rr1=0.0,
            rr2=0.0,
            rr3=0.0,
            valid=False,
            reason="Invalid stop distance",
        )

    rr1 = (
        tp1_distance
        / sl_distance
    )

    rr2 = (
        tp2_distance
        / sl_distance
    )

    rr3 = (
        tp3_distance
        / sl_distance
    )

    # --------------------------------------------------------
    # DIRECTION VALIDATION
    # --------------------------------------------------------

    if direction == "BUY":

        if not (
            stop < entry
            < tp1
            <= tp2
            <= tp3
        ):
            return LevelResult(
                entry=entry,
                stop_loss=stop,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                sl_distance=sl_distance,
                tp1_distance=tp1_distance,
                tp2_distance=tp2_distance,
                tp3_distance=tp3_distance,
                rr1=rr1,
                rr2=rr2,
                rr3=rr3,
                valid=False,
                reason=(
                    "Invalid BUY level ordering"
                ),
            )

    elif direction == "SELL":

        if not (
            tp3
            <= tp2
            <= tp1
            < entry
            < stop
        ):
            return LevelResult(
                entry=entry,
                stop_loss=stop,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                sl_distance=sl_distance,
                tp1_distance=tp1_distance,
                tp2_distance=tp2_distance,
                tp3_distance=tp3_distance,
                rr1=rr1,
                rr2=rr2,
                rr3=rr3,
                valid=False,
                reason=(
                    "Invalid SELL level ordering"
                ),
            )

    else:

        return LevelResult(
            entry=entry,
            stop_loss=stop,
            tp1=tp1,
            tp2=tp2,
            tp3=tp3,
            sl_distance=sl_distance,
            tp1_distance=tp1_distance,
            tp2_distance=tp2_distance,
            tp3_distance=tp3_distance,
            rr1=rr1,
            rr2=rr2,
            rr3=rr3,
            valid=False,
            reason="Unknown direction",
        )

    # --------------------------------------------------------
    # R:R GATE
    # --------------------------------------------------------

    if rr2 < float(min_rr):

        return LevelResult(
            entry=entry,
            stop_loss=stop,
            tp1=tp1,
            tp2=tp2,
            tp3=tp3,
            sl_distance=sl_distance,
            tp1_distance=tp1_distance,
            tp2_distance=tp2_distance,
            tp3_distance=tp3_distance,
            rr1=round(rr1, 2),
            rr2=round(rr2, 2),
            rr3=round(rr3, 2),
            valid=False,
            reason=(
                f"Structural TP2 R:R "
                f"{rr2:.2f} < minimum "
                f"{float(min_rr):.2f}"
            ),
        )

    return LevelResult(
        entry=entry,
        stop_loss=stop,
        tp1=tp1,
        tp2=tp2,
        tp3=tp3,
        sl_distance=sl_distance,
        tp1_distance=tp1_distance,
        tp2_distance=tp2_distance,
        tp3_distance=tp3_distance,
        rr1=round(rr1, 2),
        rr2=round(rr2, 2),
        rr3=round(rr3, 2),
        valid=True,
        reason="Structure levels valid",
    )


# ============================================================
# CONVENIENCE FUNCTION
# ============================================================


def analyze_structure_levels(
    df: pd.DataFrame,
    direction: str,
    entry: Optional[float] = None,
    atr: Optional[float] = None,
    min_rr: float = 1.5,
) -> Tuple[
    StructureResult,
    LevelResult,
]:
    """
    One-call interface for the signal engine.
    """

    if df is None or len(df) == 0:

        structure = StructureResult(
            structure="UNKNOWN",
            reason="Empty dataframe",
        )

        levels = LevelResult(
            entry=0.0,
            stop_loss=None,
            tp1=None,
            tp2=None,
            tp3=None,
            sl_distance=0.0,
            tp1_distance=0.0,
            tp2_distance=0.0,
            tp3_distance=0.0,
            rr1=0.0,
            rr2=0.0,
            rr3=0.0,
            valid=False,
            reason="Empty dataframe",
        )

        return structure, levels

    if entry is None:

        entry = _price(
            df,
            "close",
            len(df) - 1,
        )

    if entry is None:

        structure = StructureResult(
            structure="UNKNOWN",
            reason="Invalid entry price",
        )

        levels = LevelResult(
            entry=0.0,
            stop_loss=None,
            tp1=None,
            tp2=None,
            tp3=None,
            sl_distance=0.0,
            tp1_distance=0.0,
            tp2_distance=0.0,
            tp3_distance=0.0,
            rr1=0.0,
            rr2=0.0,
            rr3=0.0,
            valid=False,
            reason="Invalid entry price",
        )

        return structure, levels

    if atr is None:

        if "atr" in df.columns:

            atr = _price(
                df,
                "atr",
                len(df) - 1,
            )

        else:

            atr = 0.0

    structure = analyze_structure(
        df
    )

    levels = build_structure_levels(
        direction=direction,
        entry=float(entry),
        structure=structure,
        atr=float(atr or 0.0),
        min_rr=min_rr,
    )

    return structure, levels