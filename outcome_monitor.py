import logging
from typing import Any, Dict, Optional, Tuple, TypedDict
import pandas as pd
from data_fetcher import fetch_multiple_pairs
from db import get_open_signals, mark_tp1, mark_tp2, mark_tp3, mark_sl, touch_signal

logger = logging.getLogger(__name__)
PREFERRED_TIMEFRAMES = ('15min','1h','4h')
MAX_SIGNAL_AGE_HOURS = 72

class MarketCandle(TypedDict):
    close: float
    high: float
    low: float
    timeframe: str

def _value(row: Any, key: str, default: Optional[float] = None) -> Optional[float]:
    try:
        if isinstance(row, pd.Series): value = row.get(key, default)
        elif isinstance(row, dict): value = row.get(key, default)
        else: value = getattr(row, key, default)
        if value is None: return default
        v = float(value)
        return default if pd.isna(v) else v
    except (TypeError, ValueError, AttributeError):
        return default

def _get_latest_market_candle(pair: str, data_map: Dict[str, Any]) -> Optional[MarketCandle]:
    pair_data = data_map.get(pair)
    if pair_data is None: return None
    selected_df = None; selected_tf = 'unknown'
    if isinstance(pair_data, dict):
        for tf in PREFERRED_TIMEFRAMES:
            candidate = pair_data.get(tf)
            if isinstance(candidate, pd.DataFrame) and not candidate.empty:
                selected_df, selected_tf = candidate, tf; break
        if selected_df is None:
            for tf, candidate in pair_data.items():
                if isinstance(candidate, pd.DataFrame) and not candidate.empty:
                    selected_df, selected_tf = candidate, str(tf); break
    elif isinstance(pair_data, pd.DataFrame) and not pair_data.empty:
        selected_df, selected_tf = pair_data, 'direct'
    if selected_df is None or not {'close','high','low'}.issubset(selected_df.columns): return None
    row = selected_df.iloc[-1]
    close = _value(row,'close'); high = _value(row,'high',close); low = _value(row,'low',close)
    if close is None: return None
    return {'close': float(close), 'high': float(high if high is not None else close), 'low': float(low if low is not None else close), 'timeframe': str(selected_tf)}

def _levels_hit(signal: Dict[str, Any], candle: MarketCandle) -> Tuple[bool,bool,bool,bool]:
    try:
        direction = str(signal.get('direction','')).upper(); high=float(candle['high']); low=float(candle['low']); tp1=float(signal['tp1']); tp2=float(signal['tp2']); tp3=float(signal['tp3']); sl=float(signal['sl'])
    except (KeyError, TypeError, ValueError): return False,False,False,False
    if direction == 'BUY': return high>=tp1, high>=tp2, high>=tp3, low<=sl
    if direction == 'SELL': return low<=tp1, low<=tp2, low<=tp3, high>=sl
    return False,False,False,False

def _is_ambiguous_candle(signal: Dict[str, Any], candle: MarketCandle) -> bool:
    try:
        direction=str(signal.get('direction','')).upper(); high=float(candle['high']); low=float(candle['low']); tp1=float(signal['tp1']); sl=float(signal['sl'])
    except (KeyError, TypeError, ValueError): return False
    if direction == 'BUY': return low<=sl and high>=tp1
    if direction == 'SELL': return high>=sl and low<=tp1
    return False

async def check_signal(signal: Dict[str, Any], data_map: Dict[str, Any]) -> str:
    signal_id=str(signal.get('signal_id') or signal.get('id') or '')
    pair=str(signal.get('pair') or '')
    if not signal_id or not pair: return 'ERROR'
    candle=_get_latest_market_candle(pair,data_map)
    if candle is None: return 'NO_CHANGE'
    if _is_ambiguous_candle(signal,candle):
        await touch_signal(signal_id); return 'AMBIGUOUS'
    tp1_hit,tp2_hit,tp3_hit,sl_hit=_levels_hit(signal,candle)
    # Conservative order: if a prior TP already exists, progress upward before closure.
    if sl_hit:
        return 'SL' if await mark_sl(signal_id,candle['close']) else 'NO_CHANGE'
    if tp3_hit:
        return 'TP3' if await mark_tp3(signal_id,float(signal['tp3'])) else 'NO_CHANGE'
    if tp2_hit:
        return 'TP2' if await mark_tp2(signal_id,float(signal['tp2'])) else 'NO_CHANGE'
    if tp1_hit:
        return 'TP1' if await mark_tp1(signal_id,float(signal['tp1'])) else 'NO_CHANGE'
    await touch_signal(signal_id); return 'NO_CHANGE'

async def monitor_open_signals() -> Dict[str,int]:
    summary={k:0 for k in ('checked','tp1','tp2','tp3','sl','ambiguous','unchanged','errors')}
    try: signals=await get_open_signals()
    except Exception as exc:
        logger.error('Could not load open signals: %s',exc,exc_info=True); return summary
    if not signals: return summary
    pairs=sorted({str(s.get('pair')) for s in signals if s.get('pair')})
    if not pairs: return summary
    try: data_map=await fetch_multiple_pairs(pairs)
    except Exception as exc:
        logger.error('Outcome market-data fetch failed: %s',exc,exc_info=True); return summary
    for signal in signals:
        summary['checked'] += 1
        try:
            result=await check_signal(signal,data_map)
            if result=='TP1': summary['tp1']+=1
            elif result=='TP2': summary['tp2']+=1
            elif result=='TP3': summary['tp3']+=1
            elif result=='SL': summary['sl']+=1
            elif result=='AMBIGUOUS': summary['ambiguous']+=1
            elif result=='NO_CHANGE': summary['unchanged']+=1
            else: summary['errors']+=1
        except Exception as exc:
            summary['errors']+=1; logger.error('Outcome check failed for %s: %s',signal.get('signal_id',signal.get('id','?')),exc,exc_info=True)
    logger.info('Outcome monitor complete — checked=%d TP1=%d TP2=%d TP3=%d SL=%d ambiguous=%d unchanged=%d errors=%d',summary['checked'],summary['tp1'],summary['tp2'],summary['tp3'],summary['sl'],summary['ambiguous'],summary['unchanged'],summary['errors'])
    return summary