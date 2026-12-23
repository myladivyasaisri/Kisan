"""FastAPI entrypoint for KisanRoute AI — Pan-India Post-Harvest Logistics & Profit Agent."""

import logging
import random
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from agent_tools import (
    assign_vehicle_for_quantity,
    extract_harvest_details,
    run_agentic_pipeline,
)
from conversation_agent import classify_voice_intent, handle_chat_turn
from config import get_settings
from data.india_mandis import INDIA_MANDI_DIRECTORY
from mock_data import CROP_PROFILES, DEMO_PRESETS
from models import (
    AnalyzeRouteRequest,
    AnalyzeRouteResponse,
    AuthVerifyResponse,
    BookDispatchRequest,
    BookDispatchResponse,
    BookingRecord,
    ChatRequest,
    ChatResponse,
    CropMarketEntry,
    ExtractHarvestRequest,
    ExtractHarvestResponse,
    HealthResponse,
    MarketPricesResponse,
    MobileLookupRequest,
    MobileLookupResponse,
    NotificationStatus,
    OfflineSyncRequest,
    OfflineSyncResponse,
    SendOtpRequest,
    SendOtpResponse,
    TtsRequest,
    TtsResponse,
    VerifyOtpRequest,
    VoiceIntentRequest,
    VoiceIntentResponse,
)
from services import (
    AuthService,
    DriverService,
    GeocodingService,
    LocationService,
    MandiPriceService,
    MarketDiscoveryService,
    OpenEndedCropExtractor,
    TelegramService,
    TtsService,
    WeatherService,
    utc_now_iso,
)
from storage import get_booking_store

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("kisanroute.api")

app = FastAPI(
    title="KisanRoute AI API",
    description="Autonomous Pan-India Post-Harvest Logistics, Dynamic Mandi Discovery & Net-Profit Optimization Agent",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _generate_booking_id() -> str:
    year = datetime.now(timezone.utc).year
    digits = random.randint(1000, 9999)
    return f"KR-{year}-{digits}"


def _build_and_save_booking(req: BookDispatchRequest) -> tuple[BookingRecord, bool]:
    store = get_booking_store()
    idempotency_key = req.idempotency_key or f"{req.analysis_id}:{req.option_id}:{req.quantity_quintals}"

    existing = store.find_by_idempotency_key(idempotency_key)
    if existing is not None:
        return existing, True

    booking_id = _generate_booking_id()
    orig_lat = req.origin_lat
    orig_lng = req.origin_lng
    if orig_lat is None or orig_lng is None:
        loc = LocationService.resolve_origin(origin_name=req.origin_city, offline_mode=True)
        orig_lat = float(loc["latitude"])
        orig_lng = float(loc["longitude"])

    if req.driver_id and not req.offline_queued:
        reserved_vehicle, err_msg = DriverService.reserve_driver(
            driver_id=req.driver_id,
            quantity_quintals=req.quantity_quintals,
            origin_lat=orig_lat,
            origin_lng=orig_lng,
            option_type=req.option_type,
            destination_city=req.destination_city,
        )
        if err_msg or reserved_vehicle is None:
            raise HTTPException(status_code=409, detail=err_msg or "Selected driver is unavailable.")
        vehicle = reserved_vehicle
    else:
        vehicle = assign_vehicle_for_quantity(
            req.quantity_quintals,
            option_type=req.option_type,
            destination_city=req.destination_city,
            origin_lat=orig_lat,
            origin_lng=orig_lng,
            reveal_phone=not req.offline_queued,
        )
    qr_reference = (
        f"KISANROUTE|{booking_id}|{req.crop}|{req.quantity_quintals}Q|"
        f"{req.origin_city}->{req.destination_city}|NET:{int(round(req.estimated_payout_inr))}"
    )

    status = "OFFLINE_QUEUED" if req.offline_queued else "SIMULATED_CONFIRMED"
    dispatch_mode = "SIMULATED_DEMO"

    draft_record = BookingRecord(
        booking_id=booking_id,
        analysis_id=req.analysis_id,
        idempotency_key=idempotency_key,
        qr_reference=qr_reference,
        status=status,
        dispatch_mode=dispatch_mode,
        crop=req.crop,
        quantity_quintals=req.quantity_quintals,
        origin_city=req.origin_city,
        destination_option_id=req.option_id,
        destination_name=req.option_name,
        destination_city=req.destination_city,
        option_type=req.option_type,
        distance_km=req.distance_km,
        estimated_transport_cost_inr=req.estimated_transport_cost_inr,
        estimated_payout_inr=req.estimated_payout_inr,
        farmer_name=req.farmer_name,
        farmer_phone=req.farmer_phone,
        vehicle=vehicle,
        notifications=NotificationStatus(
            telegram_status="SIMULATED_PREVIEW",
            telegram_message="Pending notification",
            sms_preview_text="",
        ),
        storage_backend=store.backend_name,  # type: ignore[arg-type]
        created_at=utc_now_iso(),
        synced_at=None if req.offline_queued else utc_now_iso(),
    )

    notif = TelegramService.send_dispatch_pass(draft_record)
    draft_record.notifications = notif
    if notif.telegram_status == "LIVE_SENT" and not req.offline_queued:
        draft_record.status = "TELEGRAM_NOTIFIED_DEMO"
        draft_record.dispatch_mode = "LIVE_TELEGRAM_NOTIFIED"

    saved_record, duplicate_prevented = store.save_booking(draft_record)
    return saved_record, duplicate_prevented


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health and external integration readiness without leaking secrets."""
    store = get_booking_store()
    return HealthResponse(
        status="ok",
        app_env=settings.app_env,
        gemini_configured=settings.has_gemini,
        openweather_configured=settings.has_openweather,
        data_gov_configured=settings.has_data_gov,
        telegram_configured=settings.has_telegram,
        geocoding_provider=settings.geocoding_provider,
        routing_provider=settings.routing_provider,
        storage_backend=store.backend_name,  # type: ignore[arg-type]
    )


@app.get("/api/presets")
def get_demo_presets() -> dict[str, list[dict[str, str]]]:
    """Return demo scenarios including Pan-India examples."""
    return {"presets": DEMO_PRESETS}


# --- Farmer Voice Registration & OTP Authentication ---


@app.post("/api/auth/lookup-mobile", response_model=MobileLookupResponse)
def lookup_farmer_mobile(request: MobileLookupRequest) -> MobileLookupResponse:
    """Normalize spoken mobile digits in Telugu/English/Hindi and detect existing accounts."""
    return AuthService.lookup_mobile(request, get_booking_store())


@app.post("/api/auth/send-otp", response_model=SendOtpResponse)
def send_farmer_otp(request: SendOtpRequest) -> SendOtpResponse:
    """Send 4-digit OTP via SMS gateway (or explicit DEV_DEMO_OTP in development)."""
    return AuthService.send_otp(request)


@app.post("/api/auth/verify-otp", response_model=AuthVerifyResponse)
def verify_farmer_otp(request: VerifyOtpRequest) -> AuthVerifyResponse:
    """Verify spoken OTP, persist/update farmer profile, and issue signed session token."""
    return AuthService.verify_otp_and_login(request, get_booking_store())


# --- Location & Market Discovery Endpoints (Pan-India) ---


@app.get("/api/location/search")
def search_location(
    q: str = Query(..., min_length=2, max_length=150),
    limit: int = Query(default=6, ge=1, le=10),
    offline_mode: bool = Query(default=False),
) -> dict:
    """Forward geocode any Indian village, town, district, state, or PIN code."""
    return GeocodingService.search_location(query=q, limit=limit, offline_mode=offline_mode)


@app.get("/api/location/reverse")
def reverse_location(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    offline_mode: bool = Query(default=False),
) -> dict:
    """Reverse geocode GPS coordinates to village, town, district, and state."""
    return GeocodingService.reverse_geocode(lat=lat, lon=lon, offline_mode=offline_mode)


@app.get("/api/location/nearby-markets")
@app.get("/api/markets/nearby")
def get_nearby_markets(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    crop: str = Query(default="Tomato"),
    radius_km: int = Query(default=250, ge=25, le=1000),
) -> dict:
    """Dynamically discover nearby markets trading any requested crop across India."""
    crop_normalized = OpenEndedCropExtractor.normalize_crop_token(crop) if crop.strip() else "Tomato"
    return MarketDiscoveryService.discover_nearby_markets(
        lat=lat,
        lon=lon,
        crop=crop_normalized,
        max_radius_km=radius_km,
    )


@app.get("/api/markets/prices")
def get_specific_market_prices(
    market_id: Optional[str] = Query(default=None),
    crop: str = Query(default="Tomato"),
    state: Optional[str] = Query(default=None),
    offline_mode: bool = Query(default=False),
) -> dict:
    """Retrieve market price details for any specific market or open-ended crop."""
    crop_normalized = OpenEndedCropExtractor.normalize_crop_token(crop) if crop.strip() else "Tomato"
    live_records = MandiPriceService.fetch_live_agmarknet_records(
        crop=crop_normalized,
        state=state,
        offline_mode=offline_mode,
    )
    matches = [
        m for m in INDIA_MANDI_DIRECTORY
        if (market_id is None or m["market_id"] == market_id)
        and (crop_normalized in m["crops_traded"] or crop_normalized not in CROP_PROFILES)
    ]
    results = []
    for mkt in matches[:15]:
        price_info = MandiPriceService.get_market_price(dict(mkt), crop_normalized, live_records)
        results.append({
            "market_id": mkt["market_id"],
            "name": mkt["name"],
            "city": mkt["city"],
            "district": mkt["district"],
            "state": mkt["state"],
            "crop": crop_normalized,
            **price_info,
        })
    return {"crop": crop_normalized, "markets": results, "generated_at": utc_now_iso()}


@app.get("/api/drivers/nearby")
def get_nearby_driver(
    lat: float = 16.2428,
    lon: float = 80.6400,
    quantity_quintals: float = 25.0,
    option_type: str = "mandi",
    destination_city: str = "Guntur",
    trip_distance_km: Optional[float] = None,
    limit: int = 5,
) -> dict:
    """Search active & available nearby transport drivers matching crop weight and progressive radius."""
    result = DriverService.find_nearby_drivers(
        quantity_quintals=quantity_quintals,
        origin_lat=lat,
        origin_lng=lon,
        option_type=option_type,
        destination_city=destination_city,
        trip_distance_km=trip_distance_km,
        limit=limit,
    )
    drivers_list = [d.model_dump() for d in result["drivers"]]
    return {
        "driver": drivers_list[0] if drivers_list else None,
        "drivers": drivers_list,
        "search_radius_used_km": result["search_radius_used_km"],
        "total_found": result["total_found"],
        "carrier_mode": "SIMULATED_DEMO",
    }


@app.post("/api/tts", response_model=TtsResponse)
def synthesize_speech(request: TtsRequest) -> TtsResponse:
    """Server-side Telugu, Hindi, and English Text-to-Speech fallback."""
    res = TtsService.synthesize(
        text=request.text,
        language=request.language,
        offline_mode=request.offline_mode,
    )
    return TtsResponse(**res)


@app.get("/api/weather")
def get_weather_at_coords(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    city: str = Query(default="Selected Location"),
    offline_mode: bool = Query(default=False),
) -> dict:
    """Fetch current weather for any Indian coordinates."""
    return WeatherService.get_weather(city=city, lat=lat, lon=lon, offline_mode=offline_mode)


@app.get("/api/market-prices", response_model=MarketPricesResponse)
def get_market_prices(offline_mode: bool = Query(default=False)) -> MarketPricesResponse:
    """Return crop-wise market price comparison table (only crops with verified/curated rates)."""
    entries: list[CropMarketEntry] = []
    for crop_name, profile in CROP_PROFILES.items():
        if not profile.get("rates_by_hub"):
            continue
        hub_rates = MandiPriceService.get_hub_rates(crop_name, offline_mode=offline_mode)
        sources = {info["data_source"] for info in hub_rates.values()}
        source = "LIVE" if "LIVE" in sources else ("CACHED" if "CACHED" in sources else "SIMULATED")
        entries.append(
            CropMarketEntry(
                crop=crop_name,
                crop_te=profile["name_te"],
                tenali_rate=hub_rates["tenali_mandi"]["rate_per_quintal"],
                vijayawada_rate=hub_rates["vijayawada_mandi"]["rate_per_quintal"],
                guntur_rate=hub_rates["guntur_yard"]["rate_per_quintal"],
                cold_storage_projected_rate=hub_rates["guntur_cold_storage"]["rate_per_quintal"],
                data_source=source,  # type: ignore[arg-type]
                last_updated=hub_rates["tenali_mandi"]["last_updated"],
            )
        )
    return MarketPricesResponse(
        region="Reference Benchmark Corridor (India Directory)",
        crops=entries,
        generated_at=utc_now_iso(),
    )


# --- Harvest Extraction & Multi-Step Agent Optimization ---


@app.post("/api/chat", response_model=ChatResponse)
def chat_with_assistant(request: ChatRequest) -> ChatResponse:
    """Conversational farmer assistant endpoint with session memory and dynamic backend tools."""
    return handle_chat_turn(request, booking_creator=_build_and_save_booking)


@app.post("/api/voice-intent", response_model=VoiceIntentResponse)
def parse_voice_intent(request: VoiceIntentRequest) -> VoiceIntentResponse:
    """Classify farmer voice confirmation, transport yes/no, or contextual market question."""
    return classify_voice_intent(
        request,
        analysis_loader=lambda aid: get_booking_store().get_analysis(aid),
    )


@app.post("/api/extract-harvest", response_model=ExtractHarvestResponse)
def extract_harvest(request: ExtractHarvestRequest) -> ExtractHarvestResponse:
    """Extract structured crop & quantity from farmer voice/text for repeat-back confirmation."""
    return extract_harvest_details(
        transcript=request.transcript,
        origin=request.origin,
        language=request.language,
        offline_mode=request.offline_mode,
    )


@app.post("/api/analyze-route", response_model=AnalyzeRouteResponse)
@app.post("/api/analyze-harvest", response_model=AnalyzeRouteResponse)
def analyze_route(request: AnalyzeRouteRequest) -> AnalyzeRouteResponse:
    """Execute the Pan-India post-harvest logistics optimization pipeline and persist analysis."""
    active_query = request.transcript or request.query or ""
    if not active_query and not (request.crop and request.quantity_quintals):
        raise HTTPException(
            status_code=422,
            detail="Please provide a harvest description (query/transcript) or confirmed crop and quantity.",
        )

    logger.info(
        "Analyzing route query=%r crop=%s qty=%s origin=%s offline=%s",
        active_query,
        request.crop,
        request.quantity_quintals,
        request.origin.name if request.origin else None,
        request.offline_mode,
    )
    try:
        result = run_agentic_pipeline(
            query=active_query,
            harvest_hours_ago_override=request.harvest_hours_ago_override,
            offline_mode=request.offline_mode,
            request=request,
        )
        get_booking_store().save_analysis(result)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Route analysis failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Agent pipeline failed: {exc}") from exc


@app.get("/api/market-results/{analysis_id}", response_model=AnalyzeRouteResponse)
def get_market_results(analysis_id: str) -> AnalyzeRouteResponse:
    """Retrieve a previously computed market profit analysis by ID."""
    found = get_booking_store().get_analysis(analysis_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found.")
    return found


@app.post("/api/book-dispatch", response_model=BookDispatchResponse)
@app.post("/api/bookings", response_model=BookDispatchResponse)
def book_dispatch(request: BookDispatchRequest) -> BookDispatchResponse:
    """Confirm and create a transport or cold-storage dispatch pass with duplicate protection."""
    record, duplicate_prevented = _build_and_save_booking(request)
    if duplicate_prevented:
        msg = f"Duplicate booking prevented — existing pass {record.booking_id} returned."
    elif record.notifications.telegram_status == "LIVE_SENT":
        msg = f"Dispatch pass {record.booking_id} saved and sent via Telegram (carrier slot is demo-simulated)."
    else:
        msg = f"Simulated demo dispatch pass {record.booking_id} created (no live carrier API connected)."
    return BookDispatchResponse(booking=record, duplicate_prevented=duplicate_prevented, message=msg)


@app.get("/api/bookings", response_model=list[BookingRecord])
def list_bookings(limit: int = Query(default=20, ge=1, le=100)) -> list[BookingRecord]:
    """Return recent dispatch bookings from MongoDB or local JSON fallback."""
    return get_booking_store().list_bookings(limit=limit)


@app.get("/api/bookings/{booking_id}", response_model=BookingRecord)
def get_booking(booking_id: str) -> BookingRecord:
    """Retrieve a single booking record by booking ID."""
    rec = get_booking_store().get_booking_by_id(booking_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found.")
    return rec


@app.post("/api/bookings/sync", response_model=OfflineSyncResponse)
def sync_offline_bookings(request: OfflineSyncRequest) -> OfflineSyncResponse:
    """Synchronize offline-queued booking drafts once connectivity is restored."""
    results: list[BookDispatchResponse] = []
    synced = 0
    duplicates = 0
    for item in request.bookings:
        clean_item = item.model_copy(update={"offline_queued": False})
        record, dup = _build_and_save_booking(clean_item)
        if dup:
            duplicates += 1
            msg = f"Already synced as {record.booking_id}."
        else:
            synced += 1
            msg = f"Synced offline draft as {record.booking_id}."
        results.append(BookDispatchResponse(booking=record, duplicate_prevented=dup, message=msg))

    return OfflineSyncResponse(synced_count=synced, duplicate_count=duplicates, results=results)
