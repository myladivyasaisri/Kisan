"""All-India dynamic location normalization and UniversalLocationResolver."""

from typing import Optional

from services.geocoding_service import GeocodingService
from services.utils import utc_now_iso


class LocationService:
    """Resolves any spoken Indian village, gram panchayat, mandal, town, city, district, or UT."""

    @classmethod
    def resolve_origin(
        cls,
        origin_name: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        district: str = "",
        state: str = "",
        offline_mode: bool = False,
    ) -> dict[str, object]:
        # 1. Pre-confirmed valid coordinates from user session are preserved directly without overwriting
        if latitude is not None and longitude is not None and (latitude != 0.0 or longitude != 0.0):
            if origin_name:
                return {
                    "name": origin_name,
                    "original_name": origin_name,
                    "original_spoken_location": origin_name,
                    "normalized_location": origin_name,
                    "town_or_city": origin_name,
                    "latitude": float(latitude),
                    "longitude": float(longitude),
                    "district": district,
                    "state": state,
                    "country": "India",
                    "provider": "user_confirmed",
                    "geocoding_provider": "user_confirmed",
                    "resolution_status": "RESOLVED",
                    "geocoding_status": "RESOLVED",
                    "resolved_at": utc_now_iso(),
                    "source": "USER_CONFIRMED",
                }
            rev = GeocodingService.reverse_geocode(latitude, longitude, offline_mode=offline_mode)
            return {
                **rev,
                "name": origin_name or rev["name"],
                "district": district or rev["district"],
                "state": state or rev["state"],
                "resolution_status": "RESOLVED",
                "geocoding_status": "RESOLVED",
            }

        # 2. Forward geocode dynamically across all 28 states & 8 UTs via LGD / Nominatim / Photon / cache
        if origin_name and origin_name.strip():
            clean_query = origin_name.strip()
            search_query = clean_query
            if district and district.lower() not in clean_query.lower():
                search_query = f"{search_query}, {district}"
            if state and state.lower() not in search_query.lower():
                search_query = f"{search_query}, {state}"

            search = GeocodingService.search_location(search_query, limit=5, offline_mode=offline_mode)
            results = search.get("results") or []
            if results:
                top = results[0]
                is_ambig = bool(search.get("ambiguous")) and not district and not state
                status_val = "AMBIGUOUS" if is_ambig else "RESOLVED"
                prov = str(top.get("geocoding_provider") or top.get("provider") or "nominatim")
                sub_d = str(top.get("sub_district") or top.get("mandal_or_taluk") or "")
                return {
                    "name": top["name"],
                    "original_name": clean_query,
                    "original_spoken_location": top.get("original_spoken_location") or clean_query,
                    "normalized_location": top.get("normalized_location") or top["name"],
                    "village_or_locality": top.get("village_or_locality", ""),
                    "gram_panchayat": top.get("gram_panchayat", ""),
                    "town_or_city": top.get("town_or_city", top["name"]),
                    "mandal_or_taluk": top.get("mandal_or_taluk", ""),
                    "sub_district": sub_d,
                    "latitude": float(top["latitude"]),
                    "longitude": float(top["longitude"]),
                    "district": top.get("district", ""),
                    "state": top.get("state", ""),
                    "postcode": top.get("postcode", ""),
                    "country": "India",
                    "place_type": top.get("place_type", "place"),
                    "confidence": float(top.get("confidence", 0.85)),
                    "provider": prov,
                    "geocoding_provider": prov,
                    "resolution_status": status_val,
                    "geocoding_status": status_val,
                    "ambiguous": is_ambig,
                    "candidates": results[:3] if is_ambig else [],
                    "resolved_at": top.get("resolved_at") or utc_now_iso(),
                    "source": top.get("source", "LIVE"),
                    "attribution": str(top.get("attribution") or ""),
                }

            return {
                "name": clean_query,
                "original_name": clean_query,
                "original_spoken_location": clean_query,
                "normalized_location": clean_query,
                "latitude": 0.0,
                "longitude": 0.0,
                "district": district,
                "state": state,
                "country": "India",
                "confidence": 0.0,
                "provider": "unavailable",
                "geocoding_provider": "unavailable",
                "resolution_status": "UNRESOLVED",
                "geocoding_status": "UNRESOLVED",
                "ambiguous": False,
                "candidates": [],
                "resolved_at": utc_now_iso(),
                "source": "UNAVAILABLE",
            }

        # 3. No location spoken or supplied yet
        return {
            "name": "Unspecified Location",
            "original_name": None,
            "original_spoken_location": None,
            "normalized_location": "",
            "latitude": 0.0,
            "longitude": 0.0,
            "district": "",
            "state": "",
            "country": "India",
            "confidence": 0.0,
            "provider": "none",
            "geocoding_provider": "none",
            "resolution_status": "UNRESOLVED",
            "geocoding_status": "UNRESOLVED",
            "ambiguous": False,
            "candidates": [],
            "resolved_at": utc_now_iso(),
            "source": "UNAVAILABLE",
        }


UniversalLocationResolver = LocationService
