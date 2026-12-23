"""Road routing and distance calculation via OSRM with transparent straight-line fallback."""

import logging
from typing import Any

import httpx

from config import get_settings
from mock_data import ROAD_DISTANCE_MATRIX
from services.utils import TTLCache, haversine_km

logger = logging.getLogger("kisanroute.routing")

_route_cache = TTLCache(ttl_seconds=3600)


class RoutingService:
    """Calculates real road distance, travel time, and polyline geometry via OSRM."""

    OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

    @classmethod
    def get_route(
        cls,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        origin_name: str = "",
        market_id: str = "",
        offline_mode: bool = False,
    ) -> dict[str, Any]:
        straight_km = haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)
        cache_key = f"route:{round(origin_lat,3)},{round(origin_lng,3)}->{round(dest_lat,3)},{round(dest_lng,3)}"
        cached = _route_cache.get(cache_key)
        if cached is not None:
            return {**cached, "distance_source": "CACHED"}

        settings = get_settings()
        if (
            not offline_mode
            and settings.enable_live_routing
            and settings.routing_provider == "osrm"
            and straight_km > 0.1
        ):
            try:
                coords_str = f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
                with httpx.Client(timeout=settings.request_timeout_seconds) as client:
                    resp = client.get(
                        f"{cls.OSRM_URL}/{coords_str}",
                        params={"overview": "full", "geometries": "geojson", "steps": "false"},
                    )
                    resp.raise_for_status()
                    payload = resp.json()

                routes = payload.get("routes", [])
                if routes:
                    best = routes[0]
                    dist_km = round(max(0.5, float(best["distance"]) / 1000.0), 1)
                    dur_hrs = round(max(0.15, float(best["duration"]) / 3600.0), 2)
                    # Convert OSRM GeoJSON [lng, lat] -> Leaflet [lat, lng]
                    raw_coords = (best.get("geometry") or {}).get("coordinates") or []
                    polyline = [[round(pt[1], 5), round(pt[0], 5)] for pt in raw_coords]
                    result = {
                        "distance_km": dist_km,
                        "straight_line_km": straight_km,
                        "transit_hours": dur_hrs,
                        "road_distance_available": True,
                        "distance_basis": "ROAD_OSRM_LIVE",
                        "distance_source": "LIVE",
                        "geometry": polyline,
                    }
                    _route_cache.set(cache_key, result)
                    return result
            except Exception as exc:
                logger.warning("OSRM routing failed (%s); falling back to road estimate.", exc)

        # If exact legacy matrix entry exists for AP demo hubs, use it; else road tortuosity factor 1.25x straight line
        matrix_entry = ROAD_DISTANCE_MATRIX.get((origin_name, market_id))
        if matrix_entry and straight_km < 60:
            est_km, est_hrs = matrix_entry
            basis = "REGIONAL_ROAD_ESTIMATE"
        else:
            est_km = round(max(1.0, straight_km * 1.25), 1)
            est_hrs = round(max(0.2, est_km / 38.0), 2)
            basis = "STRAIGHT_LINE_ROAD_ESTIMATE"

        return {
            "distance_km": est_km,
            "straight_line_km": straight_km,
            "transit_hours": est_hrs,
            "road_distance_available": False,
            "distance_basis": basis,
            "distance_source": "SIMULATED",
            "geometry": [[round(origin_lat, 5), round(origin_lng, 5)], [round(dest_lat, 5), round(dest_lng, 5)]],
        }

