from __future__ import annotations

from datetime import datetime, timezone

from config import AUTO_SIGNAL_INTERVAL, SESSION_OVERLAPS, SESSIONS


def _time_to_minutes(value: str) -> int:
    """Convert HH:MM into minutes after midnight."""
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def _is_time_in_range(current: int, start: str, end: str) -> bool:
    """
    Check whether a minute-of-day falls inside a session.

    Supports normal ranges such as 08:00 -> 16:00 and
    overnight ranges such as 21:00 -> 05:00.
    """
    start_minutes = _time_to_minutes(start)
    end_minutes = _time_to_minutes(end)

    if start_minutes <= end_minutes:
        return start_minutes <= current < end_minutes

    # Overnight session.
    return current >= start_minutes or current < end_minutes


def get_current_session() -> tuple[str, bool]:
    """
    Return (session_name, is_active) based on the current UTC time.

    Overlap sessions are checked first so that a London/New York
    overlap takes precedence over the individual sessions.
    """
    now = datetime.now(timezone.utc)
    current_minutes = now.hour * 60 + now.minute

    # SESSION_OVERLAPS is a dictionary:
    # {
    #     "LONDON_NEWYORK": {"start": "13:00", "end": "16:00"}
    # }
    for name, times in SESSION_OVERLAPS.items():
        if _is_time_in_range(
            current_minutes,
            times["start"],
            times["end"],
        ):
            return name, True

    # Regular sessions.
    for name, times in SESSIONS.items():
        if _is_time_in_range(
            current_minutes,
            times["start"],
            times["end"],
        ):
            return name, True

    return "Off-Hours", False


def is_good_session() -> bool:
    """Return True if the current UTC time is inside an active session."""
    _, active = get_current_session()
    return active


def is_weekend() -> bool:
    """
    Return True when the Forex market is considered closed for the weekend.

    Approximate schedule:
      Friday 21:00 UTC -> Sunday 21:00 UTC
    """
    now = datetime.now(timezone.utc)
    day = now.weekday()
    hour = now.hour

    FRIDAY_CLOSE_HOUR = 21
    SUNDAY_OPEN_HOUR = 21

    if day == 4 and hour >= FRIDAY_CLOSE_HOUR:
        return True

    if day == 5:
        return True

    if day == 6 and hour < SUNDAY_OPEN_HOUR:
        return True

    return False


def minutes_to_next_scan() -> int:
    """Return approximate minutes until the next automatic scan."""
    now = datetime.now(timezone.utc)
    minutes = now.minute % AUTO_SIGNAL_INTERVAL
    return AUTO_SIGNAL_INTERVAL - minutes