"""Pydantic request, response, and domain schemas for KisanRoute AI."""

from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


DataSourceType = Literal["LIVE", "CACHED", "SIMULATED", "FARMER_PROVIDED", "UNAVAILABLE"]
RiskLevelType = Literal["Low", "Medium", "High"]
StepStatusType = Literal["completed", "fallback", "warning", "error"]
OptionType = Literal["mandi", "cold_storage"]


class OriginLocation(BaseModel):
    """Confirmed or dynamically resolved farmer origin anywhere in India."""

    name: str = Field(..., min_length=1)
    original_name: Optional[str] = None
    original_spoken_location: Optional[str] = None
    normalized_location: str = ""
    village_or_locality: str = ""
    gram_panchayat: str = ""
    town_or_city: str = ""
    mandal_or_taluk: str = ""
    sub_district: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    district: str = ""
    state: str = ""
    postcode: str = ""
    country: str = "India"
    place_type: str = ""
    confidence: float = 0.9
    provider: str = "resolved"
    geocoding_provider: str = "resolved"
    resolution_status: Literal["RESOLVED", "AMBIGUOUS", "UNRESOLVED"] = "RESOLVED"
    geocoding_status: Literal["RESOLVED", "AMBIGUOUS", "UNRESOLVED"] = "RESOLVED"
    ambiguous: bool = False
    candidates: list[dict] = Field(default_factory=list)
    resolved_at: Optional[str] = None
    source: str = "USER_CONFIRMED"
    attribution: str = ""


class ExtractHarvestRequest(BaseModel):
    """Pre-analysis voice/text extraction payload before farmer confirms."""

    transcript: str = Field(..., min_length=2, max_length=1200)
    origin: Optional[OriginLocation] = None
    language: Literal["en", "te", "hi"] = "en"
    offline_mode: bool = False


class ExtractHarvestResponse(BaseModel):
    """Structured harvest extraction returned for repeat-back & farmer confirmation."""

    transcript: str
    crop: Optional[str] = None
    crop_name: Optional[str] = None
    crop_name_original: Optional[str] = None
    normalized_crop_name: Optional[str] = None
    crop_english: Optional[str] = None
    crop_telugu: Optional[str] = None
    crop_hindi: Optional[str] = None
    crop_category: Optional[str] = None
    crop_variety: Optional[str] = None
    crop_te: Optional[str] = None
    quantity: Optional[float] = None
    quantity_unit: Optional[str] = None
    quantity_quintals: Optional[float] = None
    quantity_display: str = ""
    origin: OriginLocation
    harvest_hours_ago: Optional[float] = None
    freshness: Literal["fresh", "good", "aging", "urgent"] = "fresh"
    variety: Optional[str] = None
    grade: Optional[str] = None
    storage_required: bool = False
    urgency: Literal["normal", "high", "emergency"] = "normal"
    language_detected: Literal["Telugu", "Tenglish", "English", "Hindi", "Mixed"] = "English"
    needs_clarification: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    confirmation_sentence_en: str
    confirmation_sentence_te: str
    extraction_confidence: float = Field(..., ge=0.0, le=1.0)
    extraction_status: Literal["EXTRACTED", "PARTIAL", "MISSING"] = "EXTRACTED"
    extractor_source: Literal["GEMINI_STRUCTURED", "RULE_BASED_FALLBACK"] = "RULE_BASED_FALLBACK"


class AnalyzeRouteRequest(BaseModel):
    """Input payload supporting both legacy query mode and confirmed 5-step Pan-India mode."""

    query: Optional[str] = Field(default=None, max_length=1200)
    transcript: Optional[str] = Field(default=None, max_length=1200)
    confirmed: bool = True
    origin: Optional[OriginLocation] = None
    crop: Optional[str] = None
    quantity_quintals: Optional[float] = Field(default=None, gt=0)
    harvest_hours_ago: Optional[float] = Field(default=None, ge=0.0, le=336.0)
    harvest_hours_ago_override: Optional[float] = Field(default=None, ge=0.0, le=336.0)
    freshness: Optional[str] = "fresh"
    variety: Optional[str] = None
    grade: Optional[str] = None
    storage_required: bool = False
    urgency: Literal["normal", "high", "emergency"] = "normal"
    language: Literal["en", "te", "hi"] = "en"
    language_preference: Literal["en", "te", "hi"] = "en"
    max_radius_km: int = Field(default=250, ge=25, le=1000)
    farmer_price_overrides: dict[str, float] = Field(default_factory=dict)
    offline_mode: bool = False

    @model_validator(mode="after")
    def validate_query_or_structured(self) -> "AnalyzeRouteRequest":
        text = (self.transcript or self.query or "").strip()
        if text and len(text) < 3:
            raise ValueError("Query or transcript must be at least 3 characters.")
        if not text and not (self.crop and self.quantity_quintals):
            raise ValueError("Provide a harvest query/transcript or confirmed crop and quantity.")
        return self


class ExtractedEntities(BaseModel):
    """Structured entities used during analysis."""

    crop: str
    crop_name: Optional[str] = None
    crop_name_original: Optional[str] = None
    normalized_crop_name: Optional[str] = None
    crop_category: str = ""
    crop_variety: Optional[str] = None
    crop_te: str
    crop_hi: str = ""
    quantity_quintals: float = Field(..., gt=0)
    origin_city: str
    origin_city_te: str
    origin_district: str = ""
    origin_state: str = ""
    latitude: float = 16.2428
    longitude: float = 80.6400
    harvest_hours_ago: float = Field(..., ge=0)
    freshness: str = "fresh"
    variety: Optional[str] = None
    grade: Optional[str] = None
    storage_required: bool = False
    intent: Literal["sell_best_mandi", "cold_storage", "emergency_spoilage"] = "sell_best_mandi"
    emergency_heat: bool = False
    language_detected: Literal["Telugu", "Tenglish", "English", "Hindi", "Mixed"] = "English"
    extraction_confidence: float = Field(..., ge=0.0, le=1.0)
    missing_or_uncertain_data: list[str] = Field(default_factory=list)


class WeatherSpoilageInfo(BaseModel):
    """Weather observations and calculated crop spoilage risk."""

    city: str
    temperature_c: float
    humidity_pct: float
    rain_probability_pct: float = 15.0
    weather_condition: str
    heat_index_note: str
    advisory_en: str = ""
    advisory_te: str = ""
    shelf_life_total_hours: float
    shelf_life_remaining_hours: float
    safe_transit_window_hours: float
    spoilage_risk_pct: float = Field(..., ge=0.0, le=100.0)
    spoilage_risk_level: RiskLevelType
    data_source: DataSourceType
    last_updated: str


class Coordinates(BaseModel):
    lat: float
    lng: float


class RouteOption(BaseModel):
    """Evaluated Mandi or Cold Storage destination with exact profit math and routing geometry."""

    option_id: str
    name: str
    name_te: str
    option_type: OptionType
    city: str
    district: str = ""
    state: str = ""
    distance_km: float
    straight_line_km: float = 0.0
    road_distance_available: bool = False
    distance_basis: str = "REGIONAL_ROAD_ESTIMATE"
    transit_hours: float
    rate_per_quintal: float
    price_date: Optional[str] = None
    variety: Optional[str] = None
    price_status_label: str = "Simulated Baseline"
    gross_revenue_inr: float
    transport_rate_per_km: float
    transport_cost_inr: float
    handling_cost_inr: float = 0.0
    cold_storage_cost_inr: float = 0.0
    other_costs_inr: float = 0.0
    storage_holding_days: int = 0
    spoilage_loss_pct: float
    spoilage_loss_inr: float
    net_profit_inr: float
    profit_per_quintal_inr: float
    rank: int
    is_recommended: bool = False
    reason_tag: str
    reason_tag_te: str
    price_source: DataSourceType
    distance_source: DataSourceType
    last_updated: str
    coordinates: Coordinates
    route_geometry: list[list[float]] = Field(default_factory=list)


class RecommendationSummary(BaseModel):
    """Decision engine explanation, advantage metrics, and confidence."""

    recommended_option_id: str
    recommended_name: str
    recommended_name_te: str
    recommended_type: OptionType
    net_profit_inr: float
    profit_per_quintal_inr: float
    second_best_name: str
    second_best_net_profit_inr: float
    net_profit_advantage_inr: float
    spoilage_avoided_inr: float
    spoilage_avoided_pct: float
    confidence_score: int = Field(..., ge=0, le=100)
    confidence_label: Literal["High", "Moderate", "Low"]
    explanation_en: str
    explanation_te: str
    explanation_hi: str = ""
    spoken_summary_en: str = ""
    spoken_summary_te: str = ""
    spoken_summary_hi: str = ""
    spoken_full_en: str = ""
    spoken_full_te: str = ""
    spoken_full_hi: str = ""
    assumptions_en: list[str] = Field(default_factory=list)
    assumptions_te: list[str] = Field(default_factory=list)
    missing_or_uncertain_data: list[str] = Field(default_factory=list)
    awaiting_farmer_approval: bool = True


class ToolTraceStep(BaseModel):
    """Single logged execution step in the multi-step agent workflow."""

    step_number: int
    tool_name: str
    title: str
    title_te: str
    status: StepStatusType
    data_source: DataSourceType
    timestamp: str
    duration_ms: int
    input_summary: str
    output_summary: str
    error_detail: Optional[str] = None


class FarmerProgressStep(BaseModel):
    """Simple farmer-facing progress step."""

    step: int
    label_en: str
    label_te: str
    status: Literal["completed", "warning"] = "completed"


class VehicleAssignment(BaseModel):
    """Assigned transport vehicle or cold storage logistics detail."""

    driver_id: str = "DRV-DEMO"
    vehicle_type: str
    capacity_range: str
    capacity_quintals: float = 35.0
    transport_rate_per_km: float
    estimated_transport_cost_inr: Optional[float] = None
    driver_name: str
    driver_phone_masked: str
    driver_phone_confirmed: Optional[str] = None
    vehicle_number: str
    service_location: str = ""
    estimated_arrival_mins: int
    distance_to_origin_km: Optional[float] = None
    availability_status: str = "Available"
    carrier_confirmation_mode: Literal["SIMULATED_DEMO", "LIVE_DISPATCH"] = "SIMULATED_DEMO"
    cold_storage_slot: Optional[str] = None


class AnalyzeRouteResponse(BaseModel):
    """Complete output of /api/analyze-route."""

    analysis_id: str
    orchestrator_mode: Literal["GEMINI_TOOL_CALLING", "DETERMINISTIC_FALLBACK"]
    query: str
    origin: OriginLocation
    search_radius_used_km: int = 50
    radius_progression: list[dict[str, int]] = Field(default_factory=list)
    entities: ExtractedEntities
    weather_spoilage: WeatherSpoilageInfo
    options: list[RouteOption]
    unavailable_price_markets: list[RouteOption] = Field(default_factory=list)
    recommendation: RecommendationSummary
    suggested_vehicle: VehicleAssignment
    farmer_progress_steps: list[FarmerProgressStep] = Field(default_factory=list)
    agent_trace: list[ToolTraceStep]
    generated_at: str


class BookDispatchRequest(BaseModel):
    """Request to confirm and dispatch transport / cold storage booking."""

    analysis_id: str = Field(..., min_length=4)
    driver_id: Optional[str] = None
    option_id: str = Field(..., min_length=2)
    option_name: str
    option_type: OptionType
    crop: str
    quantity_quintals: float = Field(..., gt=0)
    origin_city: str
    origin_lat: Optional[float] = None
    origin_lng: Optional[float] = None
    destination_city: str
    distance_km: float = Field(..., ge=0)
    estimated_transport_cost_inr: float = 0.0
    estimated_payout_inr: float
    farmer_name: str = Field(default="Farmer", min_length=1, max_length=80)
    farmer_phone: str = Field(default="Not provided", max_length=30)
    idempotency_key: Optional[str] = None
    offline_queued: bool = False


class NotificationStatus(BaseModel):
    """Telegram and SMS delivery status."""

    telegram_status: Literal["LIVE_SENT", "SIMULATED_PREVIEW", "FAILED_FALLBACK"]
    telegram_message: str
    sms_status: Literal["LIVE_SENT", "NOT_CONFIGURED_PREVIEW"] = "NOT_CONFIGURED_PREVIEW"
    sms_status_message: str = "SMS provider is not configured; driver details are shown directly on screen."
    sms_preview_text: str


class TtsRequest(BaseModel):
    """Server-side speech synthesis request."""

    text: str = Field(..., min_length=1, max_length=1800)
    language: Literal["en", "te", "hi"] = "te"
    offline_mode: bool = False


class TtsResponse(BaseModel):
    """Playable MP3 audio or honest unavailable response."""

    audio_available: bool
    audio_base64: Optional[str] = None
    mime_type: Optional[str] = None
    provider: str = "none"
    voice: Optional[str] = None
    reason: Optional[str] = None


class VoiceIntentRequest(BaseModel):
    """Classify farmer's spoken confirmation/decision response in context."""

    transcript: str = Field(..., min_length=1, max_length=600)
    stage: Literal["registration_confirm", "transcript_confirm", "transport_decision", "booking_confirm"]
    language: Literal["en", "te", "hi"] = "en"
    analysis_id: Optional[str] = None
    offline_mode: bool = False


class VoiceIntentResponse(BaseModel):
    """Classified voice intent without accidental triggers."""

    intent: Literal["confirm", "decline", "edit", "next_option", "repeat", "market_query", "unclear"]
    detected_language: Literal["en", "te", "hi"]
    corrected_text: Optional[str] = None
    spoken_reply: Optional[str] = None
    target_option_id: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class BookingRecord(BaseModel):
    """Persisted dispatch booking record."""

    booking_id: str
    analysis_id: str
    idempotency_key: str
    qr_reference: str
    status: Literal["SIMULATED_CONFIRMED", "TELEGRAM_NOTIFIED_DEMO", "OFFLINE_QUEUED"]
    dispatch_mode: Literal["SIMULATED_DEMO", "LIVE_TELEGRAM_NOTIFIED"]
    crop: str
    quantity_quintals: float
    origin_city: str
    destination_option_id: str
    destination_name: str
    destination_city: str
    option_type: OptionType
    distance_km: float
    estimated_transport_cost_inr: float = 0.0
    estimated_payout_inr: float
    farmer_name: str
    farmer_phone: str
    vehicle: VehicleAssignment
    notifications: NotificationStatus
    storage_backend: Literal["MONGODB", "IN_MEMORY_JSON"]
    created_at: str
    synced_at: Optional[str] = None


class BookDispatchResponse(BaseModel):
    """Response returned by /api/book-dispatch."""

    booking: BookingRecord
    duplicate_prevented: bool = False
    message: str


class OfflineSyncRequest(BaseModel):
    """Batch of locally queued offline bookings to synchronize."""

    bookings: list[BookDispatchRequest]


class OfflineSyncResponse(BaseModel):
    """Result of syncing offline queued bookings."""

    synced_count: int
    duplicate_count: int
    results: list[BookDispatchResponse]


class CropMarketEntry(BaseModel):
    """Crop-wise market price comparison entry across AP mandis."""

    crop: str
    crop_te: str
    tenali_rate: float
    vijayawada_rate: float
    guntur_rate: float
    cold_storage_projected_rate: float
    unit: str = "₹ / Quintal"
    data_source: DataSourceType
    last_updated: str


class MarketPricesResponse(BaseModel):
    """Response for /api/market-prices."""

    region: str
    crops: list[CropMarketEntry]
    generated_at: str


class HealthResponse(BaseModel):
    """System configuration and connectivity status (no secrets exposed)."""

    status: str
    app_env: str
    gemini_configured: bool
    openweather_configured: bool
    data_gov_configured: bool
    telegram_configured: bool
    geocoding_provider: str
    routing_provider: str
    storage_backend: Literal["MONGODB", "IN_MEMORY_JSON"]
    version: str = "2.0.0"


class ConversationState(BaseModel):
    """Session memory preserved across conversational turns."""

    session_id: str = ""
    language: Literal["en", "te", "hi"] = "en"
    crop: Optional[str] = None
    quantity_quintals: Optional[float] = None
    origin: Optional[OriginLocation] = None
    harvest_hours_ago: float = 4.0
    storage_required: bool = False
    pending_location_query: Optional[str] = None
    pending_location_candidates: list[OriginLocation] = Field(default_factory=list)
    awaiting_booking_confirmation: bool = False
    selected_option_id: Optional[str] = None
    last_analysis: Optional[AnalyzeRouteResponse] = None


class ChatRequest(BaseModel):
    """Conversational turn from the farmer."""

    message: str = Field(..., min_length=1, max_length=1200)
    language: Literal["en", "te", "hi"] = "en"
    auto_detect_language: bool = True
    session_id: Optional[str] = None
    state: Optional[ConversationState] = None
    selected_location: Optional[OriginLocation] = None
    offline_mode: bool = False


class ChatResponse(BaseModel):
    """Conversational assistant response grounded in real backend tool results."""

    session_id: str
    reply_text: str
    reply_language: Literal["en", "te", "hi"]
    detected_language: Literal["en", "te", "hi"] = "en"
    intent: Literal[
        "clarify_missing",
        "clarify_location",
        "recommendation",
        "market_comparison",
        "booking_confirm_prompt",
        "booking_created",
        "general_reply",
    ]
    state: ConversationState
    analysis: Optional[AnalyzeRouteResponse] = None
    driver_card: Optional[VehicleAssignment] = None
    booking: Optional[BookingRecord] = None
    location_candidates: list[OriginLocation] = Field(default_factory=list)
    quick_replies: list[str] = Field(default_factory=list)
    tts_text: str = ""


# --- Farmer Voice Registration & OTP Authentication Models ---


class FarmerProfile(BaseModel):
    """Persisted farmer account (raw mobile masked for public views; never exposes raw OTP)."""

    farmer_id: str
    name: str
    address: str
    district: str = ""
    state: str = ""
    pincode: str = ""
    mobile_masked: str
    language_preference: Literal["en", "te", "hi"] = "te"
    created_at: str
    updated_at: str


class MobileLookupRequest(BaseModel):
    """Normalize spoken Indian mobile digits and detect returning farmers."""

    mobile_spoken: str = Field(..., min_length=3, max_length=300)
    language: Literal["en", "te", "hi"] = "te"


class MobileLookupResponse(BaseModel):
    """Normalized phone validation & readback scripts without storing full PII in client logs."""

    valid: bool
    normalized_mobile: str = ""
    mobile_masked: str = ""
    spoken_readback_en: str = ""
    spoken_readback_te: str = ""
    spoken_readback_hi: str = ""
    existing_farmer: bool = False
    existing_farmer_name: Optional[str] = None
    reason: Optional[str] = None


class SendOtpRequest(BaseModel):
    """Request OTP delivery for registration or returning-farmer login."""

    mobile: str = Field(..., min_length=10, max_length=30)
    language: Literal["en", "te", "hi"] = "te"


class SendOtpResponse(BaseModel):
    """Honest OTP delivery status (LIVE_SMS vs explicit DEV_DEMO_OTP)."""

    sent: bool
    mobile_masked: str
    delivery_mode: Literal["LIVE_SMS", "DEV_DEMO_OTP", "UNAVAILABLE"]
    message_en: str
    message_te: str
    message_hi: str
    demo_otp: Optional[str] = None


class VerifyOtpRequest(BaseModel):
    """Verify spoken OTP and complete registration or returning-farmer authentication."""

    mobile: str = Field(..., min_length=10, max_length=30)
    otp_spoken: str = Field(..., min_length=2, max_length=120)
    name: Optional[str] = None
    address: Optional[str] = None
    district: str = ""
    state: str = ""
    pincode: str = ""
    language: Literal["en", "te", "hi"] = "te"


class AuthVerifyResponse(BaseModel):
    """Authenticated farmer session payload returned after valid OTP verification."""

    authenticated: bool
    is_new_farmer: bool
    token: str
    auth_mode: Literal["LIVE_SMS_OTP", "DEV_DEMO_OTP"]
    farmer: FarmerProfile
