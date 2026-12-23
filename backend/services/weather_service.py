"""Weather service using OpenWeatherMap with caching and transparent Indian regional fallback."""

import logging
from typing import Any

from config import get_settings
from mock_data import FALLBACK_WEATHER
from services.utils import TTLCache, http_get_with_retry, utc_now_iso

logger = logging.getLogger("kisanroute.weather")

_weather_cache = TTLCache(ttl_seconds=600)


class WeatherService:
    """Fetches weather and rain probability for any Indian coordinate."""

    API_URL = "https://api.openweathermap.org/data/2.5/weather"

    @classmethod
    def get_weather(
        cls,
        city: str,
        lat: float = 20.5937,
        lon: float = 78.9629,
        offline_mode: bool = False,
        emergency_heat: bool = False,
    ) -> dict[str, Any]:
        if emergency_heat:
            return {
                "city": city,
                "latitude": lat,
                "longitude": lon,
                "temperature_c": 39.5,
                "humidity_pct": 74.0,
                "rain_probability_pct": 10.0,
                "weather_condition": "Heatwave Alert (Demo Emergency Scenario)",
                "data_source": "SIMULATED",
                "last_updated": utc_now_iso(),
            }

        settings = get_settings()
        cache_key = f"weather:{round(lat, 2)}:{round(lon, 2)}"
        cached = _weather_cache.get(cache_key)

        if not offline_mode and settings.has_openweather:
            try:
                data = http_get_with_retry(
                    cls.API_URL,
                    params={
                        "lat": lat,
                        "lon": lon,
                        "appid": settings.openweather_api_key,
                        "units": "metric",
                    },
                    timeout=settings.request_timeout_seconds,
                    retries=1,
                )
                if isinstance(data, dict):
                    main = data.get("main", {})
                    weather_list = data.get("weather", [{}])
                    clouds = (data.get("clouds") or {}).get("all", 15)
                    rain_prob = round(min(90.0, max(5.0, float(clouds) * 0.45)), 0)
                    result = {
                        "city": data.get("name") or city,
                        "latitude": lat,
                        "longitude": lon,
                        "temperature_c": round(float(main.get("temp", 32.0)), 1),
                        "humidity_pct": round(float(main.get("humidity", 62.0)), 1),
                        "rain_probability_pct": rain_prob,
                        "weather_condition": str(weather_list[0].get("description", "Clear")).title(),
                        "data_source": "LIVE",
                        "last_updated": utc_now_iso(),
                    }
                    _weather_cache.set(cache_key, result)
                    return result
            except Exception as exc:
                logger.warning("OpenWeatherMap failed for (%s, %s): %s", lat, lon, exc)

        if cached is not None:
            return {**cached, "data_source": "CACHED"}

        # Check exact fallback city or derive realistic latitude-aware baseline
        fb = FALLBACK_WEATHER.get(city)
        if fb:
            temp_c = float(fb["temperature_c"])
            hum_pct = float(fb["humidity_pct"])
            cond = str(fb["weather_condition"])
        else:
            # Southern latitudes warmer than northern plains in default baseline
            temp_c = round(34.0 - max(0.0, (lat - 16.0)) * 0.45, 1)
            hum_pct = 62.0 if lon > 77.5 else 54.0
            cond = "Warm & Clear (Estimated Baseline)"

        return {
            "city": city,
            "latitude": lat,
            "longitude": lon,
            "temperature_c": temp_c,
            "humidity_pct": hum_pct,
            "rain_probability_pct": 15.0,
            "weather_condition": cond,
            "data_source": "SIMULATED",
            "last_updated": utc_now_iso(),
        }

