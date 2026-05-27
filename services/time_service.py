"""
Time Service — provides current time and time-difference tools.

All public functions in this module are registered as Gemini function-calling
tools by the assistant agent.  Return types are plain dicts so the LLM can
easily serialise and reason about the results.
"""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


# Mapping of friendly city names to IANA timezone identifiers.
CITY_TIMEZONES: dict[str, str] = {
    "new york":    "America/New_York",
    "los angeles": "America/Los_Angeles",
    "london":      "Europe/London",
    "paris":       "Europe/Paris",
    "berlin":      "Europe/Berlin",
    "dubai":       "Asia/Dubai",
    "mumbai":      "Asia/Kolkata",
    "delhi":       "Asia/Kolkata",
    "kolkata":     "Asia/Kolkata",
    "singapore":   "Asia/Singapore",
    "tokyo":       "Asia/Tokyo",
    "sydney":      "Australia/Sydney",
    "auckland":    "Pacific/Auckland",
    "shanghai":    "Asia/Shanghai",
    "beijing":     "Asia/Shanghai",
    "hong kong":   "Asia/Hong_Kong",
    "seoul":       "Asia/Seoul",
    "jakarta":     "Asia/Jakarta",
    "bangkok":     "Asia/Bangkok",
    "moscow":      "Europe/Moscow",
    "utc":         "UTC",
}


def _resolve_timezone(location: str) -> ZoneInfo:
    """
    Resolve a user-supplied location string to a :class:`ZoneInfo` object.

    Accepts either a friendly city name (case-insensitive) or a raw IANA
    timezone identifier such as ``"America/Chicago"``.

    Raises :class:`ValueError` if the location cannot be resolved.
    """
    key = location.strip().lower()
    iana = CITY_TIMEZONES.get(key, location.strip())
    try:
        return ZoneInfo(iana)
    except (ZoneInfoNotFoundError, KeyError) as exc:
        raise ValueError(f"Unknown timezone or city: '{location}'") from exc


def get_current_time(location: str) -> dict:
    """
    Return the current local time for *location*.

    Args:
        location: A city name (e.g. ``"Tokyo"``) or IANA timezone identifier
                  (e.g. ``"Asia/Tokyo"``).

    Returns:
        A dict with keys ``location``, ``time``, ``date``, ``timezone``,
        ``utc_offset``, and ``day_of_week``.
    """
    try:
        tz = _resolve_timezone(location)
        now = datetime.now(tz)
        utc_offset = now.strftime("%z")
        formatted_offset = f"UTC{utc_offset[:3]}:{utc_offset[3:]}" if utc_offset else "UTC"

        return {
            "location":    location.title(),
            "time":        now.strftime("%I:%M:%S %p"),
            "date":        now.strftime("%A, %B %d, %Y"),
            "timezone":    str(tz),
            "utc_offset":  formatted_offset,
            "day_of_week": now.strftime("%A"),
        }
    except ValueError as exc:
        return {"error": str(exc)}


def get_time_difference(location_a: str, location_b: str) -> dict:
    """
    Calculate the time difference (in hours) between two locations.

    Args:
        location_a: First city name or IANA timezone.
        location_b: Second city name or IANA timezone.

    Returns:
        A dict containing the current times in both locations and the
        difference expressed as a human-readable string.
    """
    try:
        tz_a = _resolve_timezone(location_a)
        tz_b = _resolve_timezone(location_b)

        now_utc = datetime.now(timezone.utc)
        now_a = now_utc.astimezone(tz_a)
        now_b = now_utc.astimezone(tz_b)

        offset_a = now_a.utcoffset().total_seconds() / 3600
        offset_b = now_b.utcoffset().total_seconds() / 3600
        diff_hours = offset_b - offset_a

        if diff_hours == 0:
            diff_text = "same time"
        elif diff_hours > 0:
            diff_text = f"{location_b.title()} is {abs(diff_hours):.1f} hours ahead of {location_a.title()}"
        else:
            diff_text = f"{location_b.title()} is {abs(diff_hours):.1f} hours behind {location_a.title()}"

        return {
            location_a.title(): now_a.strftime("%I:%M %p (%Z)"),
            location_b.title(): now_b.strftime("%I:%M %p (%Z)"),
            "difference":       diff_text,
        }
    except ValueError as exc:
        return {"error": str(exc)}
