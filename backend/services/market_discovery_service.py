"""Dynamic Pan-India agricultural market discovery with progressive radius expansion."""

from typing import Any, Optional

from config import get_settings
from data.india_mandis import INDIA_MANDI_DIRECTORY
from services.utils import haversine_km


class MarketDiscoveryService:
    """Discovers nearby markets trading the farmer's crop across all of India."""

    RADIUS_STEPS_KM = [25, 50, 100, 250]

    @classmethod
    def discover_nearby_markets(
        cls,
        lat: float,
        lon: float,
        crop: str,
        max_radius_km: Optional[int] = None,
        min_results: int = 4,
        max_results: int = 6,
    ) -> dict[str, Any]:
        settings = get_settings()
        limit_radius = max_radius_km or settings.max_discovery_radius_km

        # Filter to markets trading this crop, supplementing with nearby general APMC hubs
        # within limit_radius when fewer than min_results regional mandis explicitly list the crop
        explicit_within_radius: list[tuple[float, dict[str, Any]]] = []
        explicit_all: list[tuple[float, dict[str, Any]]] = []
        general_nearby: list[tuple[float, dict[str, Any]]] = []
        seen_ids: set[str] = set()

        for entry in INDIA_MANDI_DIRECTORY:
            dist = haversine_km(lat, lon, float(entry["lat"]), float(entry["lng"]))
            item = dict(entry)
            if crop in entry["crops_traded"]:
                explicit_all.append((dist, item))
                if dist <= limit_radius:
                    explicit_within_radius.append((dist, item))
            elif dist <= limit_radius:
                general_nearby.append((dist, item))

        eligible_all: list[tuple[float, dict[str, Any]]] = list(explicit_all)
        seen_ids = {str(it["market_id"]) for _, it in explicit_all}
        if len(explicit_within_radius) < min_results and general_nearby:
            for dist, item in general_nearby:
                mid = str(item["market_id"])
                if mid not in seen_ids:
                    eligible_all.append((dist, item))
                    seen_ids.add(mid)
        if not eligible_all:
            for entry in INDIA_MANDI_DIRECTORY:
                dist = haversine_km(lat, lon, float(entry["lat"]), float(entry["lng"]))
                eligible_all.append((dist, dict(entry)))

        eligible_all.sort(key=lambda pair: pair[0])

        steps = [r for r in cls.RADIUS_STEPS_KM if r <= limit_radius]
        if limit_radius not in steps:
            steps.append(limit_radius)

        used_radius = steps[-1] if steps else limit_radius
        matched: list[dict[str, Any]] = []
        progression: list[dict[str, Any]] = []

        for radius in steps:
            in_radius = [
                {**item, "straight_line_km": dist}
                for dist, item in eligible_all
                if dist <= radius
            ]
            progression.append({"radius_km": radius, "found": len(in_radius)})
            used_radius = radius
            matched = in_radius
            if len(in_radius) >= min_results:
                break

        # If rural/remote location has fewer than min_results within max_radius_km,
        # expand to nearest eligible Pan-India hubs so farmer always sees closest real options
        expanded_beyond_max = False
        if not matched and eligible_all:
            matched = [
                {**item, "straight_line_km": dist}
                for dist, item in eligible_all[:max_results]
            ]
            used_radius = int(round(eligible_all[min(len(eligible_all), max_results) - 1][0]))
            expanded_beyond_max = True

        # Ensure at least 1 cold storage hub is included if one is reasonably near (<= 150 km)
        selected = matched[:max_results]
        has_cold = any(m["option_type"] == "cold_storage" for m in selected)
        if not has_cold:
            nearby_cold = [
                {**item, "straight_line_km": dist}
                for dist, item in eligible_all
                if item["option_type"] == "cold_storage" and dist <= max(150, used_radius)
            ]
            if nearby_cold:
                if len(selected) >= max_results:
                    selected[-1] = nearby_cold[0]
                else:
                    selected.append(nearby_cold[0])

        return {
            "markets": selected,
            "search_radius_used_km": used_radius,
            "radius_progression": progression,
            "expanded_beyond_max": expanded_beyond_max,
            "total_eligible_found": len(matched),
        }
