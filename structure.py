"""
TrendGuard AI — Market Structure / Liquidity Engine

Responsibilities:
- Detect confirmed swing highs/lows.
- Build nearby support/resistance zones.
- Detect likely buy-side / sell-side liquidity pools.
- Detect liquidity sweeps.
- Identify structural obstacles between entry and TP.
- Produce structure-aware SL/TP candidates.

This module does NOT decide whether a trade should be taken.
The signal engine remains responsible for the final decision.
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
    index: object
    price: float
    kind: str  # "HIGH" / "LOW"
    strength: int = 1


@dataclass
class StructureZone:
    price: float
    lower: float
    upper: float
    kind: str  # "SUPPORT" / "RESISTANCE"
    touches: int = 1
    strength: float = 0.0
    source: str = "swing"


@dataclass
class LiquidityPool:
    price: float
    kind: str  # "BUY_SIDE" / "SELL_SIDE"
    strength: float
    source: str
    swing_count: int = 1


@dataclass
class LiquiditySweep:
    direction: str  # "BULLISH" / "BEARISH"
    level: float
    sweep_price: float
    close_price: float
    wick_distance: float
    confirmed: bool
    reason: str


@dataclass
class StructureAnalysis:
    support: float
    resistance: float

    supports: List[StructureZone] = field(default_factory=list)
    resistances: List[StructureZone] = field(default_factory=list)

    buy_side_liquidity: List[LiquidityPool] = field(
        default_factory=list
    )

    sell_side_liquidity: List[LiquidityPool] = field(
        default_factory=list
    )

    bullish_sweep: Optional[LiquiditySweep] = None
    bearish_sweep: Optional[LiquiditySweep] = None

    nearest_support: Optional[StructureZone] = None
    nearest_resistance: Optional[StructureZone] = None

    trend_structure: str = "NEUTRAL"

    warnings: List[str] = field(default_factory=list)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_LOOKBACK = 80

SWING_LEFT = 2
SWING_RIGHT = 2

# Two swing points within this fraction of price are treated
# as belonging to the same structural zone.
DEFAULT_ZONE_TOLERANCE = 0.0015

# Liquidity pools need repeated / clustered swing points.
MIN_LIQUIDITY_TOUCHES = 2

# A structural level this close to the entry is considered
# immediately nearby.
NEAR_LEVEL_ATR_MULTIPLIER = 0.75

# A level occupying less than this percentage of the path
# toward TP is considered relatively distant.
MIN_OBSTRUCTION_PATH_PERCENT = 0.10


# ============================================================
# SAFE NUMERIC HELPERS
# ============================================================

def _series(
    df: pd.DataFrame,
    column: str,
) -> pd.Series:
    if column not in df.columns:
        raise ValueError(
            f"Missing required column: {column}"
        )

    return pd.to_numeric(
        df[column],
        errors="coerce",
    )


def _safe_float(
    value,
    default: float = np.nan,
) -> float:
    try:
        value = float(value)

        if np.isfinite(value):
            return value

    except (TypeError, ValueError):
        pass

    return default


# ============================================================
# SWING DETECTION
# ============================================================

def detect_swing_points(
    df: pd.DataFrame,
    left: int = SWING_LEFT,
    right: int = SWING_RIGHT,
    lookback: int = DEFAULT_LOOKBACK,
) -> List[SwingPoint]:
    """
    Detect confirmed local swing highs and lows.

    A swing high must have a higher high than the candles
    immediately surrounding it.

    A swing low must have a lower low than the candles
    immediately surrounding it.

    Only completed/confirmed swings are returned.
    """

    if df is None or df.empty:
        return []

    if len(df) < left + right + 1:
        return []

    high = _series(df, "high")
    low = _series(df, "low")

    start = max(
        0,
        len(df) - lookback,
    )

    swings: List[SwingPoint] = []

    for i in range(
        start + left,
        len(df) - right,
    ):
        current_high = _safe_float(
            high.iloc[i]
        )

        current_low = _safe_float(
            low.iloc[i]
        )

        if not (
            np.isfinite(current_high)
            and np.isfinite(current_low)
        ):
            continue

        left_highs = high.iloc[
            i - left:i
        ]

        right_highs = high.iloc[
            i + 1:i + right + 1
        ]

        left_lows = low.iloc[
            i - left:i
        ]

        right_lows = low.iloc[
            i + 1:i + right + 1
        ]

        if (
            current_high > left_highs.max()
            and current_high > right_highs.max()
        ):
            swings.append(
                SwingPoint(
                    index=df.index[i],
                    price=current_high,
                    kind="HIGH",
                )
            )

        if (
            current_low < left_lows.min()
            and current_low < right_lows.min()
        ):
            swings.append(
                SwingPoint(
                    index=df.index[i],
                    price=current_low,
                    kind="LOW",
                )
            )

    # Always return swings in dataframe order.
    # We deliberately do NOT sort using SwingPoint.index because
    # the index may be timestamps, integers, strings, etc.
    return swings


# ============================================================
# SWING STRENGTH
# ============================================================

def _calculate_swing_strength(
    swings: List[SwingPoint],
    position: int,
) -> int:
    """
    Estimate structural importance.

    More recent and repeatedly respected levels receive
    greater strength.
    """

    if not swings:
        return 1

    current = swings[position]

    same_kind = [
        s
        for s in swings
        if s.kind == current.kind
    ]

    strength = 1

    for other in same_kind:
        if other is current:
            continue

        distance = abs(
            current.price - other.price
        )

        reference = max(
            abs(current.price),
            1e-12,
        )

        if (
            distance / reference
            <= DEFAULT_ZONE_TOLERANCE
        ):
            strength += 1

    # Position is already in chronological dataframe order.
    age = len(swings) - position

    if age <= 3:
        strength += 1

    return min(
        10,
        strength,
    )


def strengthen_swings(
    swings: List[SwingPoint],
) -> List[SwingPoint]:

    for i in range(len(swings)):
        swings[i].strength = (
            _calculate_swing_strength(
                swings,
                i,
            )
        )

    return swings


# ============================================================
# STRUCTURAL ZONES
# ============================================================

def _cluster_swings(
    swings: List[SwingPoint],
    tolerance: float = DEFAULT_ZONE_TOLERANCE,
) -> List[StructureZone]:
    """
    Cluster nearby swing points into structural zones.
    """

    if not swings:
        return []

    zones: List[StructureZone] = []

    sorted_swings = sorted(
        swings,
        key=lambda s: s.price,
    )

    for swing in sorted_swings:

        matched = None

        for zone in zones:

            reference = max(
                abs(zone.price),
                1e-12,
            )

            distance_pct = (
                abs(swing.price - zone.price)
                / reference
            )

            if distance_pct <= tolerance:
                matched = zone
                break

        if matched is None:

            zones.append(
                StructureZone(
                    price=swing.price,
                    lower=swing.price,
                    upper=swing.price,
                    kind=(
                        "RESISTANCE"
                        if swing.kind == "HIGH"
                        else "SUPPORT"
                    ),
                    touches=1,
                    strength=float(
                        swing.strength
                    ),
                )
            )

        else:

            matched.lower = min(
                matched.lower,
                swing.price,
            )

            matched.upper = max(
                matched.upper,
                swing.price,
            )

            matched.price = (
                matched.price
                * matched.touches
                + swing.price
            ) / (
                matched.touches + 1
            )

            matched.touches += 1

            matched.strength += (
                swing.strength * 0.75
            )

    return zones


def build_structure_zones(
    swings: List[SwingPoint],
    tolerance: float = DEFAULT_ZONE_TOLERANCE,
) -> Tuple[
    List[StructureZone],
    List[StructureZone],
]:

    zones = _cluster_swings(
        swings,
        tolerance,
    )

    supports = [
        zone
        for zone in zones
        if zone.kind == "SUPPORT"
    ]

    resistances = [
        zone
        for zone in zones
        if zone.kind == "RESISTANCE"
    ]

    supports.sort(
        key=lambda z: z.price
    )

    resistances.sort(
        key=lambda z: z.price
    )

    return supports, resistances


# ============================================================
# NEAREST STRUCTURE
# ============================================================

def nearest_structure(
    price: float,
    supports: List[StructureZone],
    resistances: List[StructureZone],
) -> Tuple[
    Optional[StructureZone],
    Optional[StructureZone],
]:

    below = [
        zone
        for zone in supports
        if zone.price < price
    ]

    above = [
        zone
        for zone in resistances
        if zone.price > price
    ]

    nearest_support = (
        max(
            below,
            key=lambda z: z.price,
        )
        if below
        else None
    )

    nearest_resistance = (
        min(
            above,
            key=lambda z: z.price,
        )
        if above
        else None
    )

    return (
        nearest_support,
        nearest_resistance,
    )


# ============================================================
# LIQUIDITY POOLS
# ============================================================

def detect_liquidity_pools(
    swings: List[SwingPoint],
) -> Tuple[
    List[LiquidityPool],
    List[LiquidityPool],
]:
    """
    Repeated swing highs represent potential buy-side
    liquidity.

    Repeated swing lows represent potential sell-side
    liquidity.

    This is a heuristic structural model, not a claim about
    actual order-book liquidity.
    """

    if not swings:
        return [], []

    highs = [
        s
        for s in swings
        if s.kind == "HIGH"
    ]

    lows = [
        s
        for s in swings
        if s.kind == "LOW"
    ]

    def cluster(
        points: List[SwingPoint],
        kind: str,
    ) -> List[LiquidityPool]:

        pools: List[LiquidityPool] = []

        for point in points:

            matched = None

            for pool in pools:

                reference = max(
                    abs(pool.price),
                    1e-12,
                )

                if (
                    abs(point.price - pool.price)
                    / reference
                    <= DEFAULT_ZONE_TOLERANCE
                ):
                    matched = pool
                    break

            if matched is None:

                pools.append(
                    LiquidityPool(
                        price=point.price,
                        kind=kind,
                        strength=float(
                            point.strength
                        ),
                        source="swing_cluster",
                    )
                )

            else:

                matched.price = (
                    matched.price
                    * matched.swing_count
                    + point.price
                ) / (
                    matched.swing_count + 1
                )

                matched.swing_count += 1

                matched.strength += (
                    point.strength * 0.75
                )

        return [
            pool
            for pool in pools
            if pool.swing_count
            >= MIN_LIQUIDITY_TOUCHES
        ]

    buy_side = cluster(
        highs,
        "BUY_SIDE",
    )

    sell_side = cluster(
        lows,
        "SELL_SIDE",
    )

    buy_side.sort(
        key=lambda p: p.price
    )

    sell_side.sort(
        key=lambda p: p.price
    )

    return buy_side, sell_side


# ============================================================
# LIQUIDITY SWEEPS
# ============================================================

def detect_liquidity_sweeps(
    df: pd.DataFrame,
    swings: List[SwingPoint],
    lookback: int = 20,
) -> Tuple[
    Optional[LiquiditySweep],
    Optional[LiquiditySweep],
]:
    """
    Detect simple liquidity sweeps.

    Bullish sweep:
        price trades below a prior swing low,
        then closes back above that level.

    Bearish sweep:
        price trades above a prior swing high,
        then closes back below that level.

    Only the most recent confirmed sweep is returned.
    """

    if (
        df is None
        or df.empty
        or len(df) < 2
        or not swings
    ):
        return None, None

    high = _series(df, "high")
    low = _series(df, "low")
    close = _series(df, "close")

    start = max(
        0,
        len(df) - lookback,
    )

    bullish: Optional[LiquiditySweep] = None
    bearish: Optional[LiquiditySweep] = None

    # IMPORTANT:
    # Do not compare SwingPoint.index values.
    # The dataframe position is the authoritative ordering.
    swing_positions = []

    index_to_positions = {}

    for position, index_value in enumerate(df.index):
        index_to_positions.setdefault(
            index_value,
            []
        ).append(position)

    for swing in swings:

        positions = index_to_positions.get(
            swing.index,
            []
        )

        if positions:
            swing_positions.append(
                (
                    positions[-1],
                    swing,
                )
            )

    for i in range(
        start,
        len(df),
    ):

        candle_high = _safe_float(
            high.iloc[i]
        )

        candle_low = _safe_float(
            low.iloc[i]
        )

        candle_close = _safe_float(
            close.iloc[i]
        )

        if not all(
            np.isfinite(x)
            for x in (
                candle_high,
                candle_low,
                candle_close,
            )
        ):
            continue

        # Only swings that occurred BEFORE this candle.
        prior_lows = [
            (
                position,
                swing,
            )
            for position, swing
            in swing_positions
            if (
                swing.kind == "LOW"
                and position < i
            )
        ]

        prior_highs = [
            (
                position,
                swing,
            )
            for position, swing
            in swing_positions
            if (
                swing.kind == "HIGH"
                and position < i
            )
        ]

        # ----------------------------------------------------
        # BULLISH SWEEP
        # ----------------------------------------------------

        if prior_lows:

            # Use dataframe position, NOT index comparison.
            _, candidate = max(
                prior_lows,
                key=lambda item: item[0],
            )

            if (
                candle_low < candidate.price
                and candle_close > candidate.price
            ):

                bullish = LiquiditySweep(
                    direction="BULLISH",
                    level=candidate.price,
                    sweep_price=candle_low,
                    close_price=candle_close,
                    wick_distance=(
                        candidate.price
                        - candle_low
                    ),
                    confirmed=True,
                    reason=(
                        "Price swept a prior "
                        "swing low and closed "
                        "back above it."
                    ),
                )

        # ----------------------------------------------------
        # BEARISH SWEEP
        # ----------------------------------------------------

        if prior_highs:

            # Use dataframe position, NOT index comparison.
            _, candidate = max(
                prior_highs,
                key=lambda item: item[0],
            )

            if (
                candle_high > candidate.price
                and candle_close < candidate.price
            ):

                bearish = LiquiditySweep(
                    direction="BEARISH",
                    level=candidate.price,
                    sweep_price=candle_high,
                    close_price=candle_close,
                    wick_distance=(
                        candle_high
                        - candidate.price
                    ),
                    confirmed=True,
                    reason=(
                        "Price swept a prior "
                        "swing high and closed "
                        "back below it."
                    ),
                )

    return bullish, bearish


# ============================================================
# STRUCTURAL TREND
# ============================================================

def determine_structure_trend(
    swings: List[SwingPoint],
) -> str:
    """
    Determine basic market structure:

        HH + HL -> BULLISH
        LH + LL -> BEARISH
        otherwise -> MIXED
    """

    highs = [
        s.price
        for s in swings
        if s.kind == "HIGH"
    ]

    lows = [
        s.price
        for s in swings
        if s.kind == "LOW"
    ]

    if len(highs) < 2 or len(lows) < 2:
        return "NEUTRAL"

    previous_high = highs[-2]
    latest_high = highs[-1]

    previous_low = lows[-2]
    latest_low = lows[-1]

    higher_high = (
        latest_high > previous_high
    )

    higher_low = (
        latest_low > previous_low
    )

    lower_high = (
        latest_high < previous_high
    )

    lower_low = (
        latest_low < previous_low
    )

    if higher_high and higher_low:
        return "BULLISH"

    if lower_high and lower_low:
        return "BEARISH"

    return "MIXED"


# ============================================================
# PATH OBSTRUCTION
# ============================================================

def find_path_obstructions(
    direction: str,
    entry: float,
    target: float,
    supports: List[StructureZone],
    resistances: List[StructureZone],
) -> List[StructureZone]:

    if direction == "BUY":

        return sorted(
            [
                zone
                for zone in resistances
                if entry < zone.price < target
            ],
            key=lambda z: z.price,
        )

    return sorted(
        [
            zone
            for zone in supports
            if target < zone.price < entry
        ],
        key=lambda z: z.price,
        reverse=True,
    )


def obstruction_score(
    direction: str,
    entry: float,
    target: float,
    zone: StructureZone,
) -> float:
    """
    Score how important a structural obstruction is.

    Closer obstruction + stronger zone = higher score.
    """

    total_distance = abs(
        target - entry
    )

    if total_distance <= 0:
        return 0.0

    level_distance = abs(
        zone.price - entry
    )

    path_fraction = (
        level_distance
        / total_distance
    )

    if (
        path_fraction
        < MIN_OBSTRUCTION_PATH_PERCENT
    ):
        proximity_factor = 1.5
    else:
        proximity_factor = 1.0

    return round(
        zone.strength
        * proximity_factor
        / max(
            path_fraction,
            0.05,
        ),
        2,
    )


# ============================================================
# ENTRY PROXIMITY
# ============================================================

def nearby_structure_warning(
    direction: str,
    entry: float,
    atr: float,
    nearest_support: Optional[StructureZone],
    nearest_resistance: Optional[StructureZone],
) -> List[str]:
    """
    Produce warnings for structure immediately around entry.
    """

    warnings: List[str] = []

    if atr <= 0:
        return warnings

    max_distance = (
        atr
        * NEAR_LEVEL_ATR_MULTIPLIER
    )

    if direction == "BUY":

        if nearest_resistance:

            distance = (
                nearest_resistance.price
                - entry
            )

            if (
                0 <= distance <= max_distance
            ):
                warnings.append(
                    "Nearby resistance "
                    f"at {nearest_resistance.price:.6f}"
                )

    elif direction == "SELL":

        if nearest_support:

            distance = (
                entry
                - nearest_support.price
            )

            if (
                0 <= distance <= max_distance
            ):
                warnings.append(
                    "Nearby support "
                    f"at {nearest_support.price:.6f}"
                )

    return warnings


# ============================================================
# STRUCTURE-AWARE SL CANDIDATES
# ============================================================

def structural_stop(
    direction: str,
    entry: float,
    atr: float,
    nearest_support: Optional[StructureZone],
    nearest_resistance: Optional[StructureZone],
    buffer_atr: float = 0.20,
) -> Optional[float]:
    """
    Produce a structure-aware stop candidate.

    The stop is placed beyond the nearest meaningful structure
    with an ATR-based buffer.

    This is a CANDIDATE only. The signal engine should still
    validate risk and broker constraints.
    """

    if atr <= 0:
        return None

    buffer = atr * buffer_atr

    if direction == "BUY":

        if nearest_support:
            if nearest_support.price < entry:

                return (
                    nearest_support.lower
                    - buffer
                )

    elif direction == "SELL":

        if nearest_resistance:
            if nearest_resistance.price > entry:

                return (
                    nearest_resistance.upper
                    + buffer
                )

    return None


# ============================================================
# STRUCTURE-AWARE TARGET CANDIDATES
# ============================================================

def structural_target(
    direction: str,
    entry: float,
    supports: List[StructureZone],
    resistances: List[StructureZone],
) -> Optional[float]:
    """
    Return the nearest meaningful structural target.

    BUY  -> nearest resistance above entry.
    SELL -> nearest support below entry.
    """

    if direction == "BUY":

        candidates = [
            z
            for z in resistances
            if z.price > entry
        ]

        if not candidates:
            return None

        return min(
            candidates,
            key=lambda z: z.price,
        ).price

    if direction == "SELL":

        candidates = [
            z
            for z in supports
            if z.price < entry
        ]

        if not candidates:
            return None

        return max(
            candidates,
            key=lambda z: z.price,
        ).price

    return None


# ============================================================
# FULL STRUCTURE ANALYSIS
# ============================================================

def analyze_structure(
    df: pd.DataFrame,
    lookback: int = DEFAULT_LOOKBACK,
    atr: Optional[float] = None,
) -> StructureAnalysis:
    """
    Main public structure-analysis function.
    """

    if df is None or df.empty:
        return StructureAnalysis(
            support=0.0,
            resistance=0.0,
        )

    close = _safe_float(
        df["close"].iloc[-1]
    )

    if not np.isfinite(close):
        return StructureAnalysis(
            support=0.0,
            resistance=0.0,
        )

    swings = detect_swing_points(
        df,
        lookback=lookback,
    )

    swings = strengthen_swings(
        swings
    )

    supports, resistances = (
        build_structure_zones(
            swings
        )
    )

    nearest_support, nearest_resistance = (
        nearest_structure(
            close,
            supports,
            resistances,
        )
    )

    buy_side, sell_side = (
        detect_liquidity_pools(
            swings
        )
    )

    bullish_sweep, bearish_sweep = (
        detect_liquidity_sweeps(
            df,
            swings,
        )
    )

    structure_trend = (
        determine_structure_trend(
            swings
        )
    )

    if atr is None:

        if "atr" in df.columns:
            atr = _safe_float(
                df["atr"].iloc[-1],
                0.0,
            )
        else:
            atr = 0.0

    # For neutral/mixed structure we don't force a
    # directional decision. This warning call simply checks
    # both relevant nearby levels.
    warnings = nearby_structure_warning(
        direction=(
            "BUY"
            if structure_trend == "BULLISH"
            else "SELL"
            if structure_trend == "BEARISH"
            else "BUY"
        ),
        entry=close,
        atr=atr,
        nearest_support=nearest_support,
        nearest_resistance=nearest_resistance,
    )

    support = (
        nearest_support.price
        if nearest_support
        else 0.0
    )

    resistance = (
        nearest_resistance.price
        if nearest_resistance
        else 0.0
    )

    return StructureAnalysis(
        support=float(support),
        resistance=float(resistance),
        supports=supports,
        resistances=resistances,
        buy_side_liquidity=buy_side,
        sell_side_liquidity=sell_side,
        bullish_sweep=bullish_sweep,
        bearish_sweep=bearish_sweep,
        nearest_support=nearest_support,
        nearest_resistance=nearest_resistance,
        trend_structure=structure_trend,
        warnings=warnings,
    )


# ============================================================
# SIGNAL-DIRECTION STRUCTURE VALIDATION
# ============================================================

def validate_structure_for_trade(
    direction: str,
    entry: float,
    tp1: float,
    atr: float,
    structure: StructureAnalysis,
) -> Tuple[
    bool,
    List[str],
    List[str],
]:
    """
    Validate structure around a proposed trade.

    Returns:

        valid,
        warnings,
        no_trade_reasons
    """

    warnings: List[str] = []
    no_trade: List[str] = []

    if direction not in {
        "BUY",
        "SELL",
    }:
        return (
            False,
            [],
            ["Invalid trade direction"],
        )

    # --------------------------------------------------------
    # NEARBY OBSTRUCTION
    # --------------------------------------------------------

    obstructions = find_path_obstructions(
        direction,
        entry,
        tp1,
        structure.supports,
        structure.resistances,
    )

    if obstructions:

        strongest = max(
            obstructions,
            key=lambda zone:
                obstruction_score(
                    direction,
                    entry,
                    tp1,
                    zone,
                ),
        )

        score = obstruction_score(
            direction,
            entry,
            tp1,
            strongest,
        )

        total_distance = abs(
            tp1 - entry
        )

        obstruction_distance = abs(
            strongest.price - entry
        )

        path_fraction = (
            obstruction_distance
            / total_distance
            if total_distance > 0
            else 1.0
        )

        # Major structure very early in the TP path.
        if (
            path_fraction <= 0.30
            and strongest.touches >= 2
        ):
            no_trade.append(
                "Major structural obstruction "
                f"at {strongest.price:.6f} "
                "before TP1"
            )

        elif score >= 10:

            warnings.append(
                "Strong structural level "
                f"at {strongest.price:.6f} "
                "before TP1"
            )

        else:

            warnings.append(
                "Structure lies between entry "
                "and TP1"
            )

    # --------------------------------------------------------
    # NEARBY ENTRY STRUCTURE
    # --------------------------------------------------------

    warnings.extend(
        nearby_structure_warning(
            direction=direction,
            entry=entry,
            atr=atr,
            nearest_support=(
                structure.nearest_support
            ),
            nearest_resistance=(
                structure.nearest_resistance
            ),
        )
    )

    # Remove duplicates while preserving order.
    warnings = list(
        dict.fromkeys(warnings)
    )

    # --------------------------------------------------------
    # LIQUIDITY SWEEP CONFIRMATION
    # --------------------------------------------------------

    if direction == "BUY":

        if structure.bullish_sweep:

            warnings.append(
                "🟢 Bullish liquidity sweep "
                "confirmed"
            )

        if structure.bearish_sweep:

            warnings.append(
                "⚠️ Bearish liquidity sweep "
                "conflicts with BUY"
            )

    else:

        if structure.bearish_sweep:

            warnings.append(
                "🔴 Bearish liquidity sweep "
                "confirmed"
            )

        if structure.bullish_sweep:

            warnings.append(
                "⚠️ Bullish liquidity sweep "
                "conflicts with SELL"
            )

    return (
        len(no_trade) == 0,
        list(dict.fromkeys(warnings)),
        list(dict.fromkeys(no_trade)),
    )