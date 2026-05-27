"""
Weather Service — wraps the free Open-Meteo API (no API key required).

Provides:
  - get_current_weather(city)  → current conditions
  - get_forecast(city, days)   → multi-day forecast

Geocoding is handled by the Open-Meteo Geocoding API so the caller only
needs to pass a plain city name.
"""

from __future__ import annotations

import requests

_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
_WEATHER_URL   = "https://api.open-meteo.com/v1/forecast"
_TIMEOUT       = 10  # seconds


# WMO weather-interpretation codes → human-readable description.
# https://open-meteo.com/en/docs#weathervariables
WMO_CODES: dict[int, str] = {
    0:  "Clear sky",
    1:  "Mainly clear",  2: "Partly cloudy",  3: "Overcast",
    45: "Fog",           48: "Icy fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Light rain",    63: "Moderate rain",    65: "Heavy rain",
    71: "Light snow",    73: "Moderate snow",    75: "Heavy snow",
    77: "Snow grains",
    80: "Light showers", 81: "Moderate showers", 82: "Violent showers",
    85: "Light snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm",  96: "Thunderstorm with hail", 99: "Heavy hail",
}


def _geocode(city: str) -> dict:
    """
    Resolve *city* to latitude / longitude using Open-Meteo Geocoding.

    Returns a dict with ``latitude``, ``longitude``, ``name``, and
    ``country``, or raises :class:`ValueError` on failure.
    """
    response = requests.get(
        _GEOCODING_URL,
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    results = response.json().get("results")

    if not results:
        raise ValueError(f"City not found: '{city}'")

    top = results[0]
    return {
        "latitude":  top["latitude"],
        "longitude": top["longitude"],
        "name":      top.get("name", city),
        "country":   top.get("country", ""),
    }


def _wmo_description(code: int) -> str:
    return WMO_CODES.get(code, f"Weather code {code}")


def get_current_weather(city: str) -> dict:
    """
    Fetch current weather conditions for *city*.

    Args:
        city: Plain city name, e.g. ``"Mumbai"`` or ``"New York"``.

    Returns:
        Dict with ``city``, ``country``, ``temperature_c``,
        ``temperature_f``, ``condition``, ``humidity_pct``,
        ``wind_speed_kmh``, and ``wind_direction``.
    """
    try:
        geo = _geocode(city)
        response = requests.get(
            _WEATHER_URL,
            params={
                "latitude":             geo["latitude"],
                "longitude":            geo["longitude"],
                "current":              "temperature_2m,relative_humidity_2m,"
                                        "wind_speed_10m,wind_direction_10m,"
                                        "weather_code",
                "wind_speed_unit":      "kmh",
                "timezone":             "auto",
            },
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        data    = response.json()
        current = data["current"]

        temp_c = current["temperature_2m"]
        temp_f = round(temp_c * 9 / 5 + 32, 1)

        return {
            "city":             geo["name"],
            "country":          geo["country"],
            "temperature_c":    temp_c,
            "temperature_f":    temp_f,
            "condition":        _wmo_description(current["weather_code"]),
            "humidity_pct":     current["relative_humidity_2m"],
            "wind_speed_kmh":   current["wind_speed_10m"],
            "wind_direction":   f"{current['wind_direction_10m']}°",
        }
    except ValueError as exc:
        return {"error": str(exc)}
    except requests.RequestException as exc:
        return {"error": f"Weather API unavailable: {exc}"}


def get_forecast(city: str, days: int = 5) -> dict:
    """
    Fetch a multi-day weather forecast for *city*.

    Args:
        city: Plain city name.
        days: Number of forecast days (1–7).  Defaults to 5.

    Returns:
        Dict with ``city``, ``country``, and a ``forecast`` list where each
        entry contains ``date``, ``condition``, ``max_c``, ``min_c``,
        ``max_f``, ``min_f``, and ``precipitation_mm``.
    """
    days = max(1, min(days, 7))

    try:
        geo = _geocode(city)
        response = requests.get(
            _WEATHER_URL,
            params={
                "latitude":         geo["latitude"],
                "longitude":        geo["longitude"],
                "daily":            "weather_code,temperature_2m_max,"
                                    "temperature_2m_min,precipitation_sum",
                "forecast_days":    days,
                "timezone":         "auto",
            },
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        daily = response.json()["daily"]

        forecast = [
            {
                "date":              daily["time"][i],
                "condition":         _wmo_description(daily["weather_code"][i]),
                "max_c":             daily["temperature_2m_max"][i],
                "min_c":             daily["temperature_2m_min"][i],
                "max_f":             round(daily["temperature_2m_max"][i] * 9 / 5 + 32, 1),
                "min_f":             round(daily["temperature_2m_min"][i] * 9 / 5 + 32, 1),
                "precipitation_mm":  daily["precipitation_sum"][i],
            }
            for i in range(len(daily["time"]))
        ]

        return {
            "city":     geo["name"],
            "country":  geo["country"],
            "forecast": forecast,
        }
    except ValueError as exc:
        return {"error": str(exc)}
    except requests.RequestException as exc:
        return {"error": f"Weather API unavailable: {exc}"}
