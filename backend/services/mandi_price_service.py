"""AGMARKNET / data.gov.in mandi price service with commodity normalization and honest fallback."""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from config import get_settings
from data.india_mandis import INDIA_MANDI_DIRECTORY
from mock_data import CROP_PROFILES, HUB_DEFINITIONS, get_crop_profile
from services.utils import TTLCache, http_get_with_retry, utc_now_iso

logger = logging.getLogger("kisanroute.prices")

_price_cache = TTLCache(ttl_seconds=900)

AGMARKNET_COMMODITY_MAP: dict[str, list[str]] = {
    "Tomato": ["Tomato"],
    "Red Chilli": ["Chillies Red", "Dry Chillies", "Green Chilli"],
    "Banana": ["Banana", "Banana - Green"],
    "Leafy Veg": ["Spinach", "Coriander(Leaves)", "Amaranthus", "Methi(Leaves)"],
    "Paddy": ["Paddy(Dhan)(Common)", "Paddy(Dhan)(Basmati)", "Rice"],
    "Turmeric": ["Turmeric"],
    "Onion": ["Onion"],
    "Potato": ["Potato"],
}
for _c_name, _c_prof in CROP_PROFILES.items():
    if _c_name not in AGMARKNET_COMMODITY_MAP and _c_prof.get("agmarknet"):
        AGMARKNET_COMMODITY_MAP[_c_name] = list(_c_prof["agmarknet"])


class MandiPriceService:
    """Retrieves and normalizes mandi prices from AGMARKNET / data.gov.in or directory baselines."""

    API_BASE = "https://api.data.gov.in/resource"

    @classmethod
    def fetch_live_agmarknet_records(
        cls,
        crop: str,
        state: Optional[str] = None,
        offline_mode: bool = False,
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        if offline_mode or not settings.has_data_gov:
            return []

        commodities = AGMARKNET_COMMODITY_MAP.get(crop, [crop])
        cache_key = f"agmarknet:{commodities[0]}:{state or 'all'}"
        cached = _price_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            params: dict[str, Any] = {
                "api-key": settings.data_gov_api_key,
                "format": "json",
                "limit": 100,
                "filters[commodity]": commodities[0],
            }
            if state:
                params["filters[state]"] = state

            url = f"{cls.API_BASE}/{settings.data_gov_resource_id}"
            data = http_get_with_retry(
                url,
                params=params,
                timeout=settings.request_timeout_seconds,
                retries=1,
            )
            if isinstance(data, dict):
                records = data.get("records", []) or []
                if records:
                    _price_cache.set(cache_key, records)
                return records
        except Exception as exc:
            logger.warning("AGMARKNET fetch failed for %s (%s): %s", crop, state, exc)

        return []

    @classmethod
    def get_market_price(
        cls,
        market: dict[str, Any],
        crop: str,
        live_records: list[dict[str, Any]],
        farmer_price_overrides: Optional[dict[str, float]] = None,
    ) -> dict[str, Any]:
        market_id = str(market["market_id"])
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        now_iso = utc_now_iso()

        # 1. Farmer-provided override takes explicit precedence and is clearly labeled
        if farmer_price_overrides and market_id in farmer_price_overrides:
            override_val = float(farmer_price_overrides[market_id])
            return {
                "modal_price": override_val,
                "min_price": override_val,
                "max_price": override_val,
                "variety": "Farmer Reported",
                "price_date": today_str,
                "price_source": "FARMER_PROVIDED",
                "price_status_label": "Farmer-Provided Price",
                "last_updated": now_iso,
            }

        # 2. Match against live AGMARKNET records if available
        ag_name = str(market.get("agmarknet_market", market.get("city", ""))).lower()
        for rec in live_records:
            rec_market = str(rec.get("market", "")).lower()
            if ag_name and (ag_name in rec_market or rec_market in ag_name):
                try:
                    modal = float(rec.get("modal_price") or 0)
                    if modal > 0:
                        return {
                            "modal_price": modal,
                            "min_price": float(rec.get("min_price") or modal),
                            "max_price": float(rec.get("max_price") or modal),
                            "variety": str(rec.get("variety") or "Standard"),
                            "price_date": str(rec.get("arrival_date") or today_str),
                            "price_source": "LIVE",
                            "price_status_label": "Live AGMARKNET Official",
                            "last_updated": now_iso,
                        }
                except (TypeError, ValueError):
                    continue

        # 3. Curated baseline estimate for cataloged crops (never presented as LIVE)
        baseline_rates = market.get("baseline_rates", {}) or {}
        if crop in baseline_rates:
            val = float(baseline_rates[crop])
            return {
                "modal_price": val,
                "min_price": round(val * 0.92, 0),
                "max_price": round(val * 1.08, 0),
                "variety": "FAQ / Regional Grade",
                "price_date": today_str,
                "price_source": "SIMULATED",
                "price_status_label": "Simulated Baseline (Verify Locally)",
                "last_updated": now_iso,
            }

        profile = get_crop_profile(crop)
        default_rate = profile.get("baseline_default_rate")
        if default_rate is not None:
            factor = 1.05 if market.get("option_type") == "cold_storage" else (
                1.02 if len(str(market_id)) % 2 == 0 else 0.97
            )
            val = round(float(default_rate) * factor, 0)
            return {
                "modal_price": val,
                "min_price": round(val * 0.92, 0),
                "max_price": round(val * 1.08, 0),
                "variety": "Regional Standard",
                "price_date": today_str,
                "price_source": "SIMULATED",
                "price_status_label": "Estimated Regional Baseline",
                "last_updated": now_iso,
            }

        return {
            "modal_price": None,
            "min_price": None,
            "max_price": None,
            "variety": None,
            "price_date": None,
            "price_source": "UNAVAILABLE",
            "price_status_label": "Price Unavailable",
            "last_updated": now_iso,
        }

    @classmethod
    def get_hub_rates(cls, crop: str, offline_mode: bool = False) -> dict[str, dict[str, Any]]:
        """Backward-compatible helper for /api/market-prices."""
        profile = CROP_PROFILES.get(crop, CROP_PROFILES["Tomato"])
        base_rates = profile.get("rates_by_hub", {}) or {}
        live_records = cls.fetch_live_agmarknet_records(crop, state="Andhra Pradesh", offline_mode=offline_mode)
        now_iso = utc_now_iso()

        hub_map: dict[str, dict[str, Any]] = {}
        dir_by_id = {m["market_id"]: m for m in INDIA_MANDI_DIRECTORY}
        for hub in HUB_DEFINITIONS:
            hid = str(hub["option_id"])
            fallback_rate = base_rates.get(hid)
            fallback_map = {crop: fallback_rate} if fallback_rate is not None else {}
            entry = dir_by_id.get(hid, {"market_id": hid, "agmarknet_market": hub["agmarknet_market"], "baseline_rates": fallback_map})
            price_info = cls.get_market_price(dict(entry), crop, live_records)
            resolved_rate = price_info["modal_price"] if price_info["modal_price"] is not None else fallback_rate
            if resolved_rate is None:
                hub_map[hid] = {
                    "rate_per_quintal": 0.0,
                    "data_source": "UNAVAILABLE",
                    "last_updated": now_iso,
                }
            else:
                hub_map[hid] = {
                    "rate_per_quintal": float(resolved_rate),
                    "data_source": "LIVE" if price_info["price_source"] == "LIVE" else "SIMULATED",
                    "last_updated": now_iso,
                }
        return hub_map

