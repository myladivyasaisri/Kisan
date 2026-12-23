"""Nearby agricultural transport driver search, capacity matching, and safe reservation."""

from threading import Lock
from typing import Any, Optional

from data.drivers import DRIVER_DIRECTORY
from models import VehicleAssignment
from services.utils import haversine_km


class DriverService:
    """Thread-safe driver discovery, capacity matching, and availability reservation."""

    _lock = Lock()
    _drivers: list[dict[str, Any]] = [dict(d) for d in DRIVER_DIRECTORY]
    RADIUS_STEPS_KM = [25, 50, 100, 250, 600]

    @classmethod
    def reset_drivers_for_tests(cls) -> None:
        with cls._lock:
            cls._drivers = [dict(d) for d in DRIVER_DIRECTORY]

    @classmethod
    def _to_assignment(
        cls,
        drv: dict[str, Any],
        dist_km: float,
        option_type: str,
        destination_city: str,
        reveal_phone: bool,
        trip_distance_km: Optional[float] = None,
    ) -> VehicleAssignment:
        eta_mins = int(drv["eta_base_mins"]) + (min(45, int(dist_km * 1.1)) if dist_km < 60 else 35)
        cold_slot: Optional[str] = None
        if option_type == "cold_storage":
            cold_slot = f"{destination_city} Cold Chamber (Pre-Cooling Demo Slot)"

        est_cost = (
            round(float(trip_distance_km) * float(drv["transport_rate_per_km"]), 2)
            if trip_distance_km is not None
            else None
        )

        return VehicleAssignment(
            driver_id=str(drv["driver_id"]),
            vehicle_type=str(drv["vehicle_type"]),
            capacity_range=str(drv["capacity_range"]),
            capacity_quintals=float(drv["capacity_quintals"]),
            transport_rate_per_km=float(drv["transport_rate_per_km"]),
            estimated_transport_cost_inr=est_cost,
            driver_name=str(drv["name"]),
            driver_phone_masked=str(drv["phone_masked"]),
            driver_phone_confirmed=str(drv["phone_confirmed"]) if reveal_phone else None,
            vehicle_number=str(drv["vehicle_number"]),
            service_location=f"{drv['service_location']}, {drv['state']}",
            estimated_arrival_mins=eta_mins,
            distance_to_origin_km=round(dist_km, 1),
            availability_status="Available" if drv["available"] else "Reserved",
            carrier_confirmation_mode="SIMULATED_DEMO",
            cold_storage_slot=cold_slot,
        )

    @classmethod
    def find_nearby_drivers(
        cls,
        quantity_quintals: float,
        origin_lat: float = 16.2428,
        origin_lng: float = 80.6400,
        option_type: str = "mandi",
        destination_city: str = "Guntur",
        trip_distance_km: Optional[float] = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Search active & available drivers whose capacity >= quantity_quintals with progressive radius expansion."""
        with cls._lock:
            eligible = [
                (
                    haversine_km(origin_lat, origin_lng, float(d["lat"]), float(d["lng"])),
                    d,
                )
                for d in cls._drivers
                if d["active"] and d["available"] and float(d["capacity_quintals"]) >= quantity_quintals
            ]

        # Sort primarily by distance, then tightest vehicle capacity (avoid recommending huge truck for 10kg!)
        eligible.sort(key=lambda pair: (pair[0] > 80.0, pair[0], float(pair[1]["capacity_quintals"])))

        used_radius = cls.RADIUS_STEPS_KM[-1]
        matched: list[tuple[float, dict[str, Any]]] = []
        for rad in cls.RADIUS_STEPS_KM:
            in_rad = [pair for pair in eligible if pair[0] <= rad]
            used_radius = rad
            if in_rad:
                matched = in_rad
                break

        if not matched:
            matched = eligible[:limit]
            if matched:
                used_radius = max(used_radius, int(round(matched[-1][0])))

        # Re-sort matched inside selected radius by 15km distance bucket + tightest-fit capacity
        matched.sort(key=lambda pair: (int(pair[0] // 15), float(pair[1]["capacity_quintals"]), pair[0]))

        assignments = [
            cls._to_assignment(
                drv=d,
                dist_km=dist,
                option_type=option_type,
                destination_city=destination_city,
                reveal_phone=False,
                trip_distance_km=trip_distance_km,
            )
            for dist, d in matched[:limit]
        ]

        return {
            "drivers": assignments,
            "search_radius_used_km": used_radius,
            "total_found": len(assignments),
        }

    @classmethod
    def match_driver(
        cls,
        quantity_quintals: float,
        origin_lat: float = 16.2428,
        origin_lng: float = 80.6400,
        option_type: str = "mandi",
        destination_city: str = "Guntur",
        reveal_phone: bool = False,
        driver_id: Optional[str] = None,
    ) -> VehicleAssignment:
        """Match a specific driver_id or the best available nearby driver."""
        if driver_id:
            with cls._lock:
                found = next((d for d in cls._drivers if d["driver_id"] == driver_id), None)
            if found:
                dist = haversine_km(origin_lat, origin_lng, float(found["lat"]), float(found["lng"]))
                return cls._to_assignment(found, dist, option_type, destination_city, reveal_phone)

        res = cls.find_nearby_drivers(
            quantity_quintals=quantity_quintals,
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            option_type=option_type,
            destination_city=destination_city,
            limit=1,
        )
        if res["drivers"]:
            best: VehicleAssignment = res["drivers"][0]
            if reveal_phone:
                with cls._lock:
                    found = next((d for d in cls._drivers if d["driver_id"] == best.driver_id), None)
                    if found:
                        best.driver_phone_confirmed = str(found["phone_confirmed"])
            return best

        # Fallback if all regional drivers in exact capacity were reserved
        with cls._lock:
            fallback = max(cls._drivers, key=lambda d: float(d["capacity_quintals"]))
        dist = haversine_km(origin_lat, origin_lng, float(fallback["lat"]), float(fallback["lng"]))
        return cls._to_assignment(fallback, dist, option_type, destination_city, reveal_phone)

    @classmethod
    def reserve_driver(
        cls,
        driver_id: str,
        quantity_quintals: float,
        origin_lat: float,
        origin_lng: float,
        option_type: str = "mandi",
        destination_city: str = "Guntur",
    ) -> tuple[Optional[VehicleAssignment], Optional[str]]:
        """Atomically verify active, available & sufficient capacity, then mark reserved."""
        with cls._lock:
            drv = next((d for d in cls._drivers if d["driver_id"] == driver_id), None)
            if drv is None:
                return None, f"Driver {driver_id} not found."
            if not drv["active"]:
                return None, f"Driver {drv['name']} is currently inactive."
            if not drv["available"]:
                return None, f"Driver {drv['name']} is no longer available. Please select another driver."
            if float(drv["capacity_quintals"]) < quantity_quintals:
                return None, (
                    f"Vehicle {drv['vehicle_type']} capacity ({drv['capacity_quintals']}q) "
                    f"is insufficient for {quantity_quintals}q."
                )
            drv["available"] = False
            dist = haversine_km(origin_lat, origin_lng, float(drv["lat"]), float(drv["lng"]))
            assignment = cls._to_assignment(
                drv=drv,
                dist_km=dist,
                option_type=option_type,
                destination_city=destination_city,
                reveal_phone=True,
            )
            assignment.availability_status = "Reserved for Your Booking"
            return assignment, None
