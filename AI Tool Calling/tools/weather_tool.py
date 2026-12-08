"""Simulated weather tool for the Section 7 tool-calling lab.

This lab keeps weather local and deterministic so students can run the project
without API keys. In a production version, this file could call a real weather
API after Section 8 adds validation and permission controls.
"""

from __future__ import annotations

from typing import Any

_KNOWN_WEATHER = {
    "austin": {"condition": "sunny", "temperature_c": 34, "humidity": 42},
    "chicago": {"condition": "partly cloudy", "temperature_c": 24, "humidity": 61},
    "dallas": {"condition": "hot and dry", "temperature_c": 36, "humidity": 38},
    "houston": {"condition": "humid with scattered clouds", "temperature_c": 32, "humidity": 74},
    "london": {"condition": "light rain", "temperature_c": 17, "humidity": 80},
    "mumbai": {"condition": "warm and humid", "temperature_c": 30, "humidity": 78},
    "new york": {"condition": "clear", "temperature_c": 26, "humidity": 55},
    "san francisco": {"condition": "cool and breezy", "temperature_c": 18, "humidity": 67},
}


def _fallback_weather(location: str) -> dict[str, Any]:
    seed = sum(ord(character) for character in location.lower())
    conditions = ["sunny", "cloudy", "windy", "light rain", "clear", "humid"]
    return {
        "condition": conditions[seed % len(conditions)],
        "temperature_c": 15 + (seed % 22),
        "humidity": 35 + (seed % 45),
    }


def get_weather(location: str) -> dict[str, Any]:
    """Return simulated weather data for a requested location."""
    if not isinstance(location, str):
        raise ValueError("Location must be a string.")

    normalized_location = location.strip().lower()
    if not normalized_location:
        raise ValueError("Location is required.")

    weather = _KNOWN_WEATHER.get(normalized_location, _fallback_weather(normalized_location))
    temperature_c = weather["temperature_c"]
    temperature_f = round((temperature_c * 9 / 5) + 32, 1)

    return {
        "location": location.strip(),
        "condition": weather["condition"],
        "temperature_c": temperature_c,
        "temperature_f": temperature_f,
        "humidity": weather["humidity"],
        "note": "This is simulated lab weather, not live weather data.",
    }