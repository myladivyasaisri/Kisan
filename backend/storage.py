"""Storage layer for bookings and analyses: MongoDB with automatic JSON/in-memory fallback."""

import json
import logging
from pathlib import Path
from threading import Lock
from typing import Optional

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import get_settings
from models import AnalyzeRouteResponse, BookingRecord, FarmerProfile

logger = logging.getLogger("kisanroute.storage")


class BookingStore:
    """Thread-safe booking repository backed by MongoDB or local JSON + memory."""

    def __init__(self, fallback_path: Optional[Path] = None) -> None:
        self._lock = Lock()
        self._settings = get_settings()
        self._fallback_path = fallback_path or (Path(__file__).resolve().parent / "data" / "bookings.json")
        self._farmers_path = self._fallback_path.parent / "farmers.json"
        self._memory_bookings: list[dict] = []
        self._memory_farmers: dict[str, dict] = {}
        self._analyses: dict[str, dict] = {}
        self._client: Optional[MongoClient] = None
        self._collection = None
        self._analyses_collection = None
        self._farmers_collection = None
        self._backend_name: str = "IN_MEMORY_JSON"
        self._init_backend()

    def _init_backend(self) -> None:
        if self._settings.has_mongodb:
            try:
                client = MongoClient(
                    self._settings.mongodb_uri,
                    serverSelectionTimeoutMS=2000,
                    connectTimeoutMS=2000,
                )
                client.admin.command("ping")
                db = client[self._settings.mongodb_db_name]
                self._client = client
                self._collection = db["bookings"]
                self._analyses_collection = db["analyses"]
                self._farmers_collection = db["farmers"]
                self._collection.create_index("booking_id", unique=True)
                self._collection.create_index("idempotency_key", unique=True)
                self._farmers_collection.create_index("mobile_hash", unique=True)
                self._backend_name = "MONGODB"
                logger.info("Connected to MongoDB storage backend.")
                return
            except PyMongoError as exc:
                logger.warning("MongoDB unavailable (%s). Falling back to local JSON/in-memory store.", exc)

        self._backend_name = "IN_MEMORY_JSON"
        self._load_json_fallback()

    def _load_json_fallback(self) -> None:
        try:
            if self._fallback_path.exists():
                raw = json.loads(self._fallback_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._memory_bookings = raw
        except Exception as exc:
            logger.warning("Could not read fallback bookings file (%s); starting empty.", exc)
            self._memory_bookings = []
        try:
            if self._farmers_path.exists():
                raw_f = json.loads(self._farmers_path.read_text(encoding="utf-8"))
                if isinstance(raw_f, dict):
                    self._memory_farmers = raw_f
        except Exception as exc:
            logger.warning("Could not read fallback farmers file (%s); starting empty.", exc)
            self._memory_farmers = {}

    def _save_json_fallback(self) -> None:
        try:
            self._fallback_path.parent.mkdir(parents=True, exist_ok=True)
            self._fallback_path.write_text(
                json.dumps(self._memory_bookings, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning("Failed persisting fallback bookings to disk: %s", exc)

    @property
    def backend_name(self) -> str:
        return self._backend_name

    def find_by_idempotency_key(self, idempotency_key: str) -> Optional[BookingRecord]:
        with self._lock:
            if self._collection is not None:
                try:
                    doc = self._collection.find_one({"idempotency_key": idempotency_key}, {"_id": 0})
                    return BookingRecord(**doc) if doc else None
                except PyMongoError as exc:
                    logger.error("MongoDB read error: %s", exc)
            for item in self._memory_bookings:
                if item.get("idempotency_key") == idempotency_key:
                    return BookingRecord(**item)
            return None

    def save_booking(self, record: BookingRecord) -> tuple[BookingRecord, bool]:
        """Save booking if idempotency_key is new; returns (record, duplicate_prevented)."""
        existing = self.find_by_idempotency_key(record.idempotency_key)
        if existing is not None:
            return existing, True

        payload = record.model_dump()
        with self._lock:
            if self._collection is not None:
                try:
                    self._collection.insert_one(dict(payload))
                    return record, False
                except PyMongoError as exc:
                    logger.warning("MongoDB write failed (%s); storing in fallback.", exc)

            # Fallback storage
            for item in self._memory_bookings:
                if item.get("idempotency_key") == record.idempotency_key:
                    return BookingRecord(**item), True
            self._memory_bookings.insert(0, payload)
            self._save_json_fallback()
            return record, False

    def list_bookings(self, limit: int = 25) -> list[BookingRecord]:
        with self._lock:
            if self._collection is not None:
                try:
                    docs = list(
                        self._collection.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
                    )
                    return [BookingRecord(**d) for d in docs]
                except PyMongoError as exc:
                    logger.warning("MongoDB list failed (%s); using fallback.", exc)
            return [BookingRecord(**item) for item in self._memory_bookings[:limit]]

    def get_booking_by_id(self, booking_id: str) -> Optional[BookingRecord]:
        with self._lock:
            if self._collection is not None:
                try:
                    doc = self._collection.find_one({"booking_id": booking_id}, {"_id": 0})
                    if doc:
                        return BookingRecord(**doc)
                except PyMongoError as exc:
                    logger.warning("MongoDB lookup failed (%s); checking fallback.", exc)
            for item in self._memory_bookings:
                if item.get("booking_id") == booking_id:
                    return BookingRecord(**item)
            return None

    def save_analysis(self, analysis: AnalyzeRouteResponse) -> None:
        payload = analysis.model_dump()
        with self._lock:
            self._analyses[analysis.analysis_id] = payload
            if self._analyses_collection is not None:
                try:
                    self._analyses_collection.replace_one(
                        {"analysis_id": analysis.analysis_id},
                        dict(payload),
                        upsert=True,
                    )
                except PyMongoError as exc:
                    logger.warning("MongoDB analysis save failed (%s); kept in memory.", exc)

    def get_analysis(self, analysis_id: str) -> Optional[AnalyzeRouteResponse]:
        with self._lock:
            if analysis_id in self._analyses:
                return AnalyzeRouteResponse(**self._analyses[analysis_id])
            if self._analyses_collection is not None:
                try:
                    doc = self._analyses_collection.find_one({"analysis_id": analysis_id}, {"_id": 0})
                    if doc:
                        return AnalyzeRouteResponse(**doc)
                except PyMongoError as exc:
                    logger.warning("MongoDB analysis fetch failed: %s", exc)
            return None

    def get_farmer_by_mobile_hash(self, mobile_hash: str) -> Optional[FarmerProfile]:
        with self._lock:
            if self._farmers_collection is not None:
                try:
                    doc = self._farmers_collection.find_one({"mobile_hash": mobile_hash}, {"_id": 0, "mobile_hash": 0})
                    if doc:
                        return FarmerProfile(**doc)
                except PyMongoError as exc:
                    logger.warning("MongoDB farmer read failed: %s", exc)
            raw = self._memory_farmers.get(mobile_hash)
            if raw:
                clean = {k: v for k, v in raw.items() if k != "mobile_hash"}
                return FarmerProfile(**clean)
            return None

    def save_farmer(self, mobile_hash: str, profile: FarmerProfile) -> FarmerProfile:
        payload = {"mobile_hash": mobile_hash, **profile.model_dump()}
        with self._lock:
            if self._farmers_collection is not None:
                try:
                    self._farmers_collection.replace_one(
                        {"mobile_hash": mobile_hash},
                        dict(payload),
                        upsert=True,
                    )
                    return profile
                except PyMongoError as exc:
                    logger.warning("MongoDB farmer save failed (%s); using fallback.", exc)
            self._memory_farmers[mobile_hash] = payload
            try:
                self._farmers_path.parent.mkdir(parents=True, exist_ok=True)
                self._farmers_path.write_text(
                    json.dumps(self._memory_farmers, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            except Exception as exc:
                logger.warning("Failed persisting fallback farmers file: %s", exc)
            return profile


_store_instance: Optional[BookingStore] = None


def get_booking_store() -> BookingStore:
    """Singleton accessor for BookingStore."""
    global _store_instance
    if _store_instance is None:
        _store_instance = BookingStore()
    return _store_instance

