"""Comprehensive unit and API handler tests for KisanRoute AI Pan-India backend."""

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main
from agent_tools import (
    assign_vehicle_for_quantity,
    check_spoilage_risk,
    extract_farmer_entities,
    extract_harvest_details,
    run_agentic_pipeline,
)
from mock_data import DEMO_PRESETS
from models import (
    AnalyzeRouteRequest,
    BookDispatchRequest,
    BookingRecord,
    ChatRequest,
    ExtractHarvestRequest,
    MobileLookupRequest,
    NotificationStatus,
    OfflineSyncRequest,
    OriginLocation,
    SendOtpRequest,
    TtsRequest,
    VerifyOtpRequest,
    VoiceIntentRequest,
)
from services import DriverService, GeocodingService, MarketDiscoveryService
from storage import BookingStore


def test_entity_extraction_tenglish_tomato():
    ent = extract_farmer_entities("Tenali nundi 50 quintals Tomato harvest chesanu")
    assert ent.crop == "Tomato"
    assert ent.quantity_quintals == 50.0
    assert ent.origin_city == "Tenali"
    assert ent.language_detected == "Tenglish"
    assert ent.harvest_hours_ago == 4.0
    assert ent.extraction_confidence > 0.7


def test_entity_extraction_kilograms_converts_accurately():
    for sample in (
        "Tenali nundi 20kg tomato harvest chesanu",
        "20 kg tomato in Tenali",
        "20 kilos tomato from Tenali",
        "తెనాలి నుండి 20 కేజీలు టమాటా",
    ):
        ent = extract_farmer_entities(sample)
        assert ent.quantity_quintals == 0.2, f"Expected 0.2q for {sample!r}, got {ent.quantity_quintals}"
        assert ent.crop == "Tomato"
        assert ent.origin_city == "Tenali"


def test_pre_confirmation_harvest_extraction_does_not_invent_missing_fields():
    origin = OriginLocation(name="Nashik", latitude=19.9975, longitude=73.7898, district="Nashik", state="Maharashtra")
    res = extract_harvest_details("I harvested my crop today", origin=origin, language="en", offline_mode=True)
    assert res.needs_clarification is True
    assert "crop" in res.missing_fields
    assert "quantity_quintals" in res.missing_fields

    complete = extract_harvest_details("I harvested 60 quintals of Onion", origin=origin, language="en", offline_mode=True)
    assert complete.needs_clarification is False
    assert complete.crop == "Onion"
    assert complete.quantity_quintals == 60.0
    assert "Nashik" in complete.confirmation_sentence_en
    assert "ఉల్లిపాయ" in complete.confirmation_sentence_te


def test_entity_extraction_emergency_heat():
    ent = extract_farmer_entities("High Heat Emergency: 40 quintals Leafy Veg in Tenali")
    assert ent.crop == "Leafy Veg"
    assert ent.quantity_quintals == 40.0
    assert ent.origin_city == "Tenali"
    assert ent.emergency_heat is True
    assert ent.intent == "emergency_spoilage"


def test_spoilage_risk_increases_under_high_heat():
    normal = check_spoilage_risk("Leafy Veg", "Tenali", harvest_hours_ago=4.0, offline_mode=True, emergency_heat=False)
    heat = check_spoilage_risk("Leafy Veg", "Tenali", harvest_hours_ago=4.0, offline_mode=True, emergency_heat=True)
    assert heat.temperature_c > normal.temperature_c
    assert heat.spoilage_risk_pct > normal.spoilage_risk_pct
    assert heat.spoilage_risk_level == "High"
    assert heat.shelf_life_remaining_hours < normal.shelf_life_remaining_hours


def test_vehicle_assignment_tiers():
    DriverService.reset_drivers_for_tests()
    assert "Tata Ace" in assign_vehicle_for_quantity(12).vehicle_type
    assert "Bolero" in assign_vehicle_for_quantity(30).vehicle_type
    assert assign_vehicle_for_quantity(50).capacity_quintals >= 50.0
    assert "Eicher" in assign_vehicle_for_quantity(80).vehicle_type
    cs_vehicle = assign_vehicle_for_quantity(80, option_type="cold_storage", destination_city="Guntur")
    assert cs_vehicle.cold_storage_slot is not None


def test_pan_india_location_and_market_discovery():
    for city, state, crop in [
        ("Bapatla", "Andhra Pradesh", "Paddy"),
        ("Ongole", "Andhra Pradesh", "Red Chilli"),
        ("Khammam", "Telangana", "Red Chilli"),
        ("Mysuru", "Karnataka", "Banana"),
        ("Nashik", "Maharashtra", "Onion"),
    ]:
        geo = GeocodingService.search_location(city, offline_mode=True)
        assert len(geo["results"]) >= 1
        loc = geo["results"][0]
        assert state.lower() in loc["state"].lower()

        disc = MarketDiscoveryService.discover_nearby_markets(
            lat=loc["latitude"],
            lon=loc["longitude"],
            crop=crop,
            max_radius_km=250,
        )
        assert len(disc["markets"]) >= 1
        assert all(crop in m["crops_traded"] for m in disc["markets"])

    # Reverse geocode test (near Nashik)
    rev = GeocodingService.reverse_geocode(lat=19.9975, lon=73.7898, offline_mode=True)
    assert rev["state"] == "Maharashtra"

    # Full confirmed pipeline for Nashik Onion
    nashik_origin = OriginLocation(
        name="Nashik", latitude=19.9975, longitude=73.7898, district="Nashik", state="Maharashtra"
    )
    res = run_agentic_pipeline(
        offline_mode=True,
        request=AnalyzeRouteRequest(
            transcript="60 quintals Onion",
            confirmed=True,
            origin=nashik_origin,
            crop="Onion",
            quantity_quintals=60.0,
            harvest_hours_ago=5.0,
            language="en",
            offline_mode=True,
        ),
    )
    assert res.origin.state == "Maharashtra"
    assert len(res.options) >= 2
    assert any("Nashik" in o.name or "Lasalgaon" in o.name or "Pimpalgaon" in o.name for o in res.options)


def test_net_profit_formula_and_all_four_presets():
    res1 = run_agentic_pipeline(DEMO_PRESETS[0]["query"], offline_mode=True)
    assert res1.recommendation.recommended_option_id == "vijayawada_mandi"
    assert len(res1.agent_trace) == 4
    assert res1.recommendation.net_profit_advantage_inr > 0
    for opt in res1.options:
        expected = round(
            opt.gross_revenue_inr
            - opt.transport_cost_inr
            - opt.handling_cost_inr
            - opt.spoilage_loss_inr
            - opt.other_costs_inr,
            2,
        )
        assert abs(opt.net_profit_inr - expected) < 0.05

    res2 = run_agentic_pipeline(DEMO_PRESETS[1]["query"], offline_mode=True)
    assert res2.recommendation.recommended_option_id == "guntur_cold_storage"
    assert "Eicher" in res2.suggested_vehicle.vehicle_type

    res3 = run_agentic_pipeline(DEMO_PRESETS[2]["query"], offline_mode=True)
    assert res3.recommendation.recommended_option_id == "vijayawada_mandi"

    res4 = run_agentic_pipeline(DEMO_PRESETS[3]["query"], offline_mode=True)
    assert res4.weather_spoilage.spoilage_risk_level == "High"
    assert res4.recommendation.recommended_option_id == "guntur_cold_storage"
    assert res4.recommendation.spoilage_avoided_inr > 5000


def test_booking_store_duplicate_prevention(tmp_path: Path):
    store = BookingStore(fallback_path=tmp_path / "bookings.json")
    vehicle = assign_vehicle_for_quantity(50)
    rec = BookingRecord(
        booking_id="KR-2026-1111",
        analysis_id="AN-TEST01",
        idempotency_key="AN-TEST01:vijayawada_mandi:50.0",
        qr_reference="KISANROUTE|KR-2026-1111|Tomato|50Q|vijayawada_mandi",
        status="SIMULATED_CONFIRMED",
        dispatch_mode="SIMULATED_DEMO",
        crop="Tomato",
        quantity_quintals=50.0,
        origin_city="Tenali",
        destination_option_id="vijayawada_mandi",
        destination_name="Vijayawada Nunna / Gollapudi Mandi",
        destination_city="Vijayawada",
        option_type="mandi",
        distance_km=32.0,
        estimated_payout_inr=100950.0,
        farmer_name="Test Farmer",
        farmer_phone="+91-98XXX-X0000",
        vehicle=vehicle,
        notifications=NotificationStatus(
            telegram_status="SIMULATED_PREVIEW",
            telegram_message="preview",
            sms_preview_text="sms",
        ),
        storage_backend="IN_MEMORY_JSON",
        created_at="2026-12-11T05:00:00Z",
    )

    saved1, dup1 = store.save_booking(rec)
    assert dup1 is False
    assert saved1.booking_id == "KR-2026-1111"

    rec2 = rec.model_copy(update={"booking_id": "KR-2026-2222"})
    saved2, dup2 = store.save_booking(rec2)
    assert dup2 is True
    assert saved2.booking_id == "KR-2026-1111"


def test_pydantic_validation_rejects_bad_inputs():
    with pytest.raises(ValidationError):
        AnalyzeRouteRequest(query="hi")
    with pytest.raises(ValidationError):
        BookDispatchRequest(
            analysis_id="AN-1234",
            option_id="vijayawada_mandi",
            option_name="Vijayawada Mandi",
            option_type="mandi",
            crop="Tomato",
            quantity_quintals=-5,
            origin_city="Tenali",
            destination_city="Vijayawada",
            distance_km=32.0,
            estimated_payout_inr=50000.0,
        )


def test_fastapi_endpoints_end_to_end(tmp_path: Path, monkeypatch):
    isolated_store = BookingStore(fallback_path=tmp_path / "api_bookings.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: isolated_store)

    health = main.health_check()
    assert health.status == "ok"
    assert health.storage_backend == "IN_MEMORY_JSON"

    presets = main.get_demo_presets()
    assert len(presets["presets"]) >= 4

    search_res = main.search_location(q="Khammam", limit=3, offline_mode=True)
    assert len(search_res["results"]) >= 1

    extract_res = main.extract_harvest(
        ExtractHarvestRequest(transcript="45 quintals Red Chilli in Khammam", language="en", offline_mode=True)
    )
    assert extract_res.crop == "Red Chilli"
    assert extract_res.quantity_quintals == 45.0

    prices = main.get_market_prices(offline_mode=True)
    assert len(prices.crops) >= 4

    analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="Tenali nundi 50 quintals Tomato harvest chesanu",
            offline_mode=True,
        )
    )
    best = analysis.options[0]

    book_req = BookDispatchRequest(
        analysis_id=analysis.analysis_id,
        option_id=best.option_id,
        option_name=best.name,
        option_type=best.option_type,
        crop=analysis.entities.crop,
        quantity_quintals=analysis.entities.quantity_quintals,
        origin_city=analysis.entities.origin_city,
        destination_city=best.city,
        distance_km=best.distance_km,
        estimated_transport_cost_inr=best.transport_cost_inr,
        estimated_payout_inr=best.net_profit_inr,
        farmer_name="Suresh Reddy",
        farmer_phone="+91-98XXX-X7777",
    )

    book1 = main.book_dispatch(book_req)
    assert book1.duplicate_prevented is False
    assert book1.booking.booking_id.startswith("KR-")
    assert book1.booking.dispatch_mode == "SIMULATED_DEMO"

    fetched = main.get_booking(book1.booking.booking_id)
    assert fetched.booking_id == book1.booking.booking_id

    book2 = main.book_dispatch(book_req)
    assert book2.duplicate_prevented is True
    assert book2.booking.booking_id == book1.booking.booking_id

    history = main.list_bookings(limit=10)
    assert len(history) == 1

    offline_draft = book_req.model_copy(
        update={
            "analysis_id": "AN-OFFLINE1",
            "idempotency_key": "AN-OFFLINE1:vijayawada_mandi:50",
            "offline_queued": True,
        }
    )
    sync_res = main.sync_offline_bookings(OfflineSyncRequest(bookings=[offline_draft]))
    assert sync_res.synced_count == 1
    assert sync_res.duplicate_count == 0
    assert len(main.list_bookings(limit=10)) == 2


def test_conversational_telugu_and_english_multi_turn_flows(tmp_path: Path, monkeypatch):
    isolated_store = BookingStore(fallback_path=tmp_path / "chat_bookings.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: isolated_store)

    # Example A: Full Telugu sentence -> dynamic recommendation -> transport request -> confirm
    r1 = main.chat_with_assistant(
        ChatRequest(
            message="నేను తెనాలిలో 20 క్వింటాళ్ల టమోటాలు పండించాను. ఎక్కడ అమ్మితే ఎక్కువ లాభం వస్తుంది?",
            language="te",
            offline_mode=True,
        )
    )
    assert r1.reply_language == "te"
    assert r1.intent == "recommendation"
    assert r1.analysis is not None
    assert r1.analysis.entities.crop == "Tomato"
    assert r1.analysis.entities.quantity_quintals == 20.0
    assert r1.analysis.origin.name == "Tenali"
    assert "₹" in r1.reply_text

    r2 = main.chat_with_assistant(
        ChatRequest(
            message="రవాణా ఏర్పాటు చేయగలవా?",
            language="te",
            session_id=r1.session_id,
            state=r1.state,
            offline_mode=True,
        )
    )
    assert r2.intent == "booking_confirm_prompt"
    assert r2.state.awaiting_booking_confirmation is True

    r3 = main.chat_with_assistant(
        ChatRequest(
            message="అవును",
            language="te",
            session_id=r2.session_id,
            state=r2.state,
            offline_mode=True,
        )
    )
    assert r3.intent == "booking_created"
    assert r3.booking is not None
    assert r3.booking.booking_id.startswith("KR-")

    # Example B: English single-question clarification + conversation memory + market follow-up + cancel booking
    e1 = main.chat_with_assistant(
        ChatRequest(message="I have grown tomatoes.", language="en", offline_mode=True)
    )
    assert e1.intent == "clarify_missing"
    assert e1.state.crop == "Tomato"
    assert "quintals" in e1.reply_text.lower()

    e2 = main.chat_with_assistant(
        ChatRequest(
            message="20 quintals.",
            language="en",
            session_id=e1.session_id,
            state=e1.state,
            offline_mode=True,
        )
    )
    assert e2.intent == "clarify_missing"
    assert e2.state.quantity_quintals == 20.0
    assert "village" in e2.reply_text.lower() or "town" in e2.reply_text.lower()

    e3 = main.chat_with_assistant(
        ChatRequest(
            message="Tenali",
            language="en",
            session_id=e2.session_id,
            state=e2.state,
            offline_mode=True,
        )
    )
    assert e3.intent == "recommendation"
    assert e3.analysis is not None
    assert e3.analysis.origin.name == "Tenali"

    e4 = main.chat_with_assistant(
        ChatRequest(
            message="What about Guntur?",
            language="en",
            session_id=e3.session_id,
            state=e3.state,
            offline_mode=True,
        )
    )
    assert e4.intent == "market_comparison"
    assert "guntur" in e4.reply_text.lower()

    e5 = main.chat_with_assistant(
        ChatRequest(
            message="Book transport",
            language="en",
            session_id=e4.session_id,
            state=e4.state,
            offline_mode=True,
        )
    )
    assert e5.intent == "booking_confirm_prompt"

    e6 = main.chat_with_assistant(
        ChatRequest(
            message="No",
            language="en",
            session_id=e5.session_id,
            state=e5.state,
            offline_mode=True,
        )
    )
    assert e6.intent == "general_reply"
    assert e6.booking is None

    # Pan-India conversational query
    nashik = main.chat_with_assistant(
        ChatRequest(message="I harvested 60 quintals of onions in Nashik.", language="en", offline_mode=True)
    )
    assert nashik.intent == "recommendation"
    assert nashik.analysis is not None
    assert nashik.analysis.origin.state == "Maharashtra"
    assert nashik.driver_card is not None
    assert nashik.driver_card.driver_phone_confirmed is None

    # Hindi conversational flow + driver phone revealed only after confirmed booking
    hi1 = main.chat_with_assistant(
        ChatRequest(message="मैंने नासिक में 60 क्विंटल प्याज उगाया है।", language="en", auto_detect_language=True, offline_mode=True)
    )
    assert hi1.detected_language == "hi"
    assert hi1.reply_language == "hi"
    assert hi1.intent == "recommendation"
    assert hi1.driver_card is not None

    hi2 = main.chat_with_assistant(
        ChatRequest(message="गाड़ी बुक करो", language="hi", session_id=hi1.session_id, state=hi1.state, offline_mode=True)
    )
    assert hi2.intent == "booking_confirm_prompt"
    assert hi2.driver_card is not None
    assert hi2.driver_card.driver_phone_confirmed is None

    hi3 = main.chat_with_assistant(
        ChatRequest(message="हाँ", language="hi", session_id=hi2.session_id, state=hi2.state, offline_mode=False)
    )
    assert hi3.intent == "booking_created"
    assert hi3.booking is not None
    assert hi3.booking.vehicle.vehicle_number == "MH-15-GL-8420"
    assert hi3.booking.vehicle.driver_phone_confirmed is not None

    drv = main.get_nearby_driver(lat=19.9975, lon=73.7898, quantity_quintals=50.0)
    assert drv["driver"]["vehicle_type"] == "Mahindra Bolero Pickup"
    assert drv["driver"]["driver_phone_confirmed"] is None


def test_two_page_journey_driver_capacity_reservation_and_tts_fallback(tmp_path: Path, monkeypatch):
    DriverService.reset_drivers_for_tests()
    isolated_store = BookingStore(fallback_path=tmp_path / "journey_bookings.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: isolated_store)

    # Test A & B: Telugu Guntur 20q Red Chilli -> /api/analyze-harvest -> /api/market-results/{id}
    analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="నేను గుంటూరులో 20 క్వింటాళ్ల మిర్చి పండించాను.",
            language="te",
            offline_mode=True,
        )
    )
    assert analysis.entities.crop == "Red Chilli"
    assert analysis.entities.quantity_quintals == 20.0
    assert analysis.origin.name == "Guntur"
    assert "₹" in analysis.recommendation.spoken_summary_te

    fetched = main.get_market_results(analysis.analysis_id)
    assert fetched.analysis_id == analysis.analysis_id

    # Test C: Nearby drivers for Guntur 20q must exclude inactive (DRV-AP-06) & small (<20q) vehicles
    nearby = main.get_nearby_driver(
        lat=analysis.origin.latitude,
        lon=analysis.origin.longitude,
        quantity_quintals=20.0,
        destination_city=analysis.options[0].city,
        trip_distance_km=analysis.options[0].distance_km,
        limit=6,
    )
    driver_ids = [d["driver_id"] for d in nearby["drivers"]]
    assert "DRV-AP-06" not in driver_ids  # inactive
    assert "DRV-AP-05" not in driver_ids  # 10q < 20q
    assert "DRV-AP-01" not in driver_ids  # 15q < 20q
    assert all(d["capacity_quintals"] >= 20.0 for d in nearby["drivers"])
    assert all(d["driver_phone_confirmed"] is None for d in nearby["drivers"])

    # Test E: Reserve specific driver -> creates booking, reveals phone, marks driver unavailable
    chosen = nearby["drivers"][0]
    best_opt = analysis.options[0]
    booking_res = main.book_dispatch(
        BookDispatchRequest(
            analysis_id=analysis.analysis_id,
            driver_id=chosen["driver_id"],
            option_id=best_opt.option_id,
            option_name=best_opt.name,
            option_type=best_opt.option_type,
            crop=analysis.entities.crop,
            quantity_quintals=20.0,
            origin_city=analysis.origin.name,
            origin_lat=analysis.origin.latitude,
            origin_lng=analysis.origin.longitude,
            destination_city=best_opt.city,
            distance_km=best_opt.distance_km,
            estimated_transport_cost_inr=chosen["estimated_transport_cost_inr"] or best_opt.transport_cost_inr,
            estimated_payout_inr=best_opt.net_profit_inr,
            idempotency_key=f"{analysis.analysis_id}:{chosen['driver_id']}",
        )
    )
    assert booking_res.booking.booking_id.startswith("KR-")
    assert booking_res.booking.vehicle.driver_phone_confirmed is not None
    assert booking_res.booking.notifications.sms_status == "NOT_CONFIGURED_PREVIEW"

    # Reserved driver must no longer show up as available
    nearby_after = main.get_nearby_driver(
        lat=analysis.origin.latitude,
        lon=analysis.origin.longitude,
        quantity_quintals=20.0,
        limit=6,
    )
    assert chosen["driver_id"] not in [d["driver_id"] for d in nearby_after["drivers"]]

    # Test F: Offline TTS fallback returns honest audio_available=False (never switches to English)
    tts_off = main.synthesize_speech(TtsRequest(text="నమస్కారం", language="te", offline_mode=True))
    assert tts_off.audio_available is False
    DriverService.reset_drivers_for_tests()


def test_voice_intent_classification_and_spoken_full_profit_scripts(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "get_booking_store", lambda: BookingStore(fallback_path=tmp_path / "b.json"))
    DriverService.reset_drivers_for_tests()

    # 1. Analyze harvest in Telugu and verify spoken_full_* profit scripts contain calculated ₹ values
    analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="నేను గుంటూరులో 20 క్వింటాళ్ల మిర్చి పండించాను",
            language="te",
            offline_mode=True,
        )
    )
    rec = analysis.recommendation
    assert rec.spoken_full_te
    assert rec.spoken_full_en
    assert rec.spoken_full_hi
    assert "₹" in rec.spoken_full_te
    assert "₹" in rec.spoken_full_en
    assert str(int(round(rec.net_profit_inr))) in rec.spoken_full_en.replace(",", "")

    # 2. Telugu voice intent classification
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="అవును, సరైనది.", stage="transcript_confirm", language="te", offline_mode=True)
    ).intent == "confirm"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="బుక్ చేయి", stage="booking_confirm", language="te", offline_mode=True)
    ).intent == "confirm"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="వద్దు", stage="transport_decision", language="te", offline_mode=True)
    ).intent == "decline"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="వేరే వాహనం చూపించు", stage="booking_confirm", language="te", offline_mode=True)
    ).intent == "next_option"

    # 3. English & Hindi intent classification + unclear background speech safety
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="Yes, that's correct", stage="transcript_confirm", language="en", offline_mode=True)
    ).intent == "confirm"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="Book it", stage="booking_confirm", language="en", offline_mode=True)
    ).intent == "confirm"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="No", stage="transport_decision", language="en", offline_mode=True)
    ).intent == "decline"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="Show another vehicle", stage="booking_confirm", language="en", offline_mode=True)
    ).intent == "next_option"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="Repeat", stage="transcript_confirm", language="en", offline_mode=True)
    ).intent == "repeat"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="हाँ", stage="booking_confirm", language="hi", offline_mode=True)
    ).intent == "confirm"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="नहीं", stage="transport_decision", language="hi", offline_mode=True)
    ).intent == "decline"
    assert main.parse_voice_intent(
        VoiceIntentRequest(transcript="hello weather nice", stage="booking_confirm", language="en", offline_mode=True)
    ).intent == "unclear"

    # 4. Double booking / unavailable driver protection (409 conflict with different idempotency_key)
    nearby = main.get_nearby_driver(
        lat=analysis.origin.latitude,
        lon=analysis.origin.longitude,
        quantity_quintals=20.0,
        limit=4,
    )
    chosen = nearby["drivers"][0]
    best_opt = next(o for o in analysis.options if o.option_id == rec.recommended_option_id)
    req_base = dict(
        analysis_id=analysis.analysis_id,
        option_id=best_opt.option_id,
        option_name=best_opt.name,
        option_type=best_opt.option_type,
        driver_id=chosen["driver_id"],
        crop=analysis.entities.crop,
        quantity_quintals=20.0,
        origin_city=analysis.origin.name,
        origin_lat=analysis.origin.latitude,
        origin_lng=analysis.origin.longitude,
        destination_city=best_opt.city,
        distance_km=best_opt.distance_km,
        estimated_transport_cost_inr=chosen["estimated_transport_cost_inr"] or best_opt.transport_cost_inr,
        estimated_payout_inr=best_opt.net_profit_inr,
    )
    main.book_dispatch(BookDispatchRequest(**req_base, idempotency_key=f"{analysis.analysis_id}:{chosen['driver_id']}:1"))
    with pytest.raises(HTTPException) as exc_info:
        main.book_dispatch(BookDispatchRequest(**req_base, idempotency_key=f"{analysis.analysis_id}:{chosen['driver_id']}:2"))
    assert exc_info.value.status_code == 409
    DriverService.reset_drivers_for_tests()


def test_transport_intent_negative_priority_and_pan_india_extract():
    from conversation_agent import classify_transport_intent

    # Negative Telugu variations MUST return NO (even when containing 'వాహనం'/'బుక్')
    for phrase in (
        "అవసరం లేదు",
        "వద్దు",
        "వాహనం వద్దు",
        "బుక్ చేయొద్దు",
        "నాకు అవసరం లేదు",
        "ఇప్పుడు వద్దు",
        "అవసరం లే",
        "వద్దనుకుంటున్నాను",
        "నాకు వాహనం అవసరం లేదు",
    ):
        assert classify_transport_intent(phrase, "te") == "NO", f"Failed Telugu NO for {phrase!r}"
        assert main.parse_voice_intent(
            VoiceIntentRequest(transcript=phrase, stage="transport_decision", language="te", offline_mode=True)
        ).intent == "decline"

    # Negative Tenglish variations MUST return NO
    for phrase in (
        "Avasaram ledhu",
        "Vaddu",
        "Naaku transport avasaram ledhu",
        "Book cheyyoddu",
        "Ippudu vaddu",
        "Transport vaddu",
    ):
        assert classify_transport_intent(phrase, "te") == "NO", f"Failed Tenglish NO for {phrase!r}"

    # Negative English & Hindi variations MUST return NO
    for phrase in ("No", "No, thanks.", "Not required", "I don't need transport", "Don't book", "Cancel", "Skip"):
        assert classify_transport_intent(phrase, "en") == "NO", f"Failed English NO for {phrase!r}"
    assert classify_transport_intent("जरूरत नहीं", "hi") == "NO"

    # Positive variations MUST return YES
    for phrase in ("అవును", "కావాలి", "బుక్ చేయండి", "అవును, బుక్ చేయండి", "అవును, కన్ఫర్మ్ చేయండి"):
        assert classify_transport_intent(phrase, "te") == "YES", f"Failed Telugu YES for {phrase!r}"
    for phrase in ("Avunu", "Book cheyyandi", "Naaku vehicle kavali", "Avunu confirm cheyyandi"):
        assert classify_transport_intent(phrase, "te") == "YES", f"Failed Tenglish YES for {phrase!r}"
    for phrase in ("Yes", "Yes, book it", "I need a vehicle", "Confirm booking"):
        assert classify_transport_intent(phrase, "en") == "YES", f"Failed English YES for {phrase!r}"

    # Extract harvest without location flags missing 'location'; with Guntur works cleanly
    no_loc = extract_harvest_details("నేను 20 క్వింటాళ్ల మిర్చి పండించాను", origin=None, language="te", offline_mode=True)
    assert no_loc.needs_clarification is True
    assert "location" in no_loc.missing_fields

    with_loc = extract_harvest_details(
        "నేను 20 క్వింటాళ్ల మిర్చి పండించాను. గుంటూరులో ఉన్నాను.",
        origin=None,
        language="te",
        offline_mode=True,
    )
    assert with_loc.needs_clarification is False
    assert with_loc.crop == "Red Chilli"
    assert with_loc.quantity_quintals == 20.0
    assert with_loc.origin.name == "Guntur"
    assert "గుంటూరు" in with_loc.confirmation_sentence_te


def test_midcall_market_interruption_comparison_and_tts_cache(tmp_path, monkeypatch):
    store = BookingStore(fallback_path=tmp_path / "m.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: store)

    analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="నేను 20 క్వింటాళ్ల మిర్చి పండించాను. గుంటూరులో ఉన్నాను.",
            language="te",
            offline_mode=True,
        )
    )
    follow = main.parse_voice_intent(
        VoiceIntentRequest(
            transcript="ఒక్క నిమిషం, విజయవాడ మార్కెట్ గురించి చెప్పండి",
            stage="transport_decision",
            language="te",
            analysis_id=analysis.analysis_id,
            offline_mode=True,
        )
    )
    assert follow.intent == "market_query"
    assert follow.detected_language == "te"
    assert follow.spoken_reply is not None and "₹" in follow.spoken_reply


def test_multi_crop_and_regional_dynamic_extraction(tmp_path, monkeypatch):
    store = BookingStore(fallback_path=tmp_path / "crops.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: store)

    cases = [
        ("20 quintals Red Chilli in Guntur", "Red Chilli", 20.0),
        ("నేను 10 క్వింటాళ్ల టమోటాలు పండించాను. తెనాలిలో ఉన్నాను.", "Tomato", 10.0),
        ("Naaku 15 quintals paddy undi in Vijayawada", "Paddy", 15.0),
        ("నేను 20 క్వింటాళ్ల వేరుశనగ పండించాను. గుంటూరులో ఉన్నాను.", "Groundnut", 20.0),
        ("నాకు 5 టన్నుల అరటిపండ్లు ఉన్నాయి. విజయవాడలో ఉన్నాను.", "Banana", 50.0),
        ("10 quintals Onion in Nashik", "Onion", 10.0),
        ("30 quintals Cotton in Khammam", "Cotton", 30.0),
        ("12 quintals Dragon Fruit in Tenali", "Dragon Fruit", 12.0),
    ]
    for query, exp_crop, exp_qty in cases:
        ext = extract_harvest_details(query, origin=None, language="te", offline_mode=True)
        assert ext.crop == exp_crop, f"Expected crop {exp_crop}, got {ext.crop} for {query!r}"
        assert ext.quantity_quintals == exp_qty, f"Expected {exp_qty}q, got {ext.quantity_quintals}"

    # Verify Telugu unlisted regional crop extraction preserves crop name & handles unavailable price safely
    regional_te = extract_harvest_details(
        "8 క్వింటాళ్ల గోంగూర పండించాను. తెనాలిలో ఉన్నాను.",
        origin=None,
        language="te",
        offline_mode=True,
    )
    assert regional_te.crop == "గోంగూర"
    assert regional_te.crop != "Red Chilli"
    assert regional_te.crop != "Tomato"

    regional_analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="12 quintals Dragon Fruit in Tenali",
            language="en",
            offline_mode=True,
        )
    )
    assert regional_analysis.entities.crop == "Dragon Fruit"
    assert regional_analysis.options[0].price_source == "UNAVAILABLE"
    assert "unavailable" in regional_analysis.recommendation.explanation_en.lower()

    # Verify Groundnut uses its own baseline price (not Chilli price)
    g_analysis = main.analyze_route(
        AnalyzeRouteRequest(
            query="20 quintals Groundnut in Guntur",
            language="te",
            offline_mode=True,
        )
    )
    assert g_analysis.entities.crop == "Groundnut"
    assert g_analysis.options[0].rate_per_quintal < 9000.0  # distinct from ~12,000+ chilli rates


def test_farmer_voice_registration_and_returning_login(tmp_path, monkeypatch):
    from services.auth_service import AuthService, normalize_indian_mobile, normalize_spoken_digits

    AuthService.reset_otps_for_tests()
    store = BookingStore(fallback_path=tmp_path / "b.json")
    monkeypatch.setattr(main, "get_booking_store", lambda: store)

    # Spoken digits in Telugu, English, and Hindi
    assert normalize_indian_mobile("తొమ్మిది ఎనిమిది నాలుగు ఎనిమిది సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు") == "9848012345"
    assert normalize_indian_mobile("nine eight four eight zero one two three four five") == "9848012345"
    assert normalize_indian_mobile("नौ आठ चार आठ शून्य एक दो तीन चार पांच") == "9848012345"
    assert normalize_spoken_digits("double nine zero two") == "9902"

    # Lookup new farmer
    lk = main.lookup_farmer_mobile(MobileLookupRequest(mobile_spoken="9848012345", language="te"))
    assert lk.valid is True
    assert lk.existing_farmer is False
    assert "1 2 3 4 5" in lk.spoken_readback_te

    # Send OTP in development demo mode
    otp_res = main.send_farmer_otp(SendOtpRequest(mobile="9848012345", language="te"))
    assert otp_res.sent is True
    assert otp_res.delivery_mode == "DEV_DEMO_OTP"
    assert otp_res.demo_otp is not None and len(otp_res.demo_otp) == 4

    # Verify OTP with spoken digits + persist new farmer account
    auth_res = main.verify_farmer_otp(
        VerifyOtpRequest(
            mobile="9848012345",
            otp_spoken=" ".join(list(otp_res.demo_otp)),
            name="లోకేష్",
            address="తెనాలి, గుంటూరు",
            language="te",
        )
    )
    assert auth_res.authenticated is True
    assert auth_res.is_new_farmer is True
    assert auth_res.farmer.name == "లోకేష్"
    assert "9848012345" not in auth_res.farmer.mobile_masked

    # Persisted file must NOT store raw OTPs
    farmers_text = (tmp_path / "farmers.json").read_text(encoding="utf-8")
    assert otp_res.demo_otp not in farmers_text

    # Returning farmer lookup recognizes existing farmer & updates without duplicate account
    lk2 = main.lookup_farmer_mobile(MobileLookupRequest(mobile_spoken="9848012345", language="te"))
    assert lk2.existing_farmer is True
    assert lk2.existing_farmer_name == "లోకేష్"

    otp_res2 = main.send_farmer_otp(SendOtpRequest(mobile="9848012345", language="te"))
    auth_res2 = main.verify_farmer_otp(
        VerifyOtpRequest(
            mobile="9848012345",
            otp_spoken=otp_res2.demo_otp,
            language="te",
        )
    )
    assert auth_res2.is_new_farmer is False
    assert auth_res2.farmer.farmer_id == auth_res.farmer.farmer_id
    AuthService.reset_otps_for_tests()


def test_all_india_dynamic_locations_and_transliteration(monkeypatch):
    from agent_tools import extract_spoken_location_name
    from services import geocoding_service
    from services.location_service import LocationService
    from services.routing_service import RoutingService

    geocoding_service._search_cache.clear()
    monkeypatch.setattr(GeocodingService, "_query_nominatim", classmethod(lambda cls, *a, **kw: []))
    monkeypatch.setattr(GeocodingService, "_query_photon", classmethod(lambda cls, *a, **kw: []))

    # 1. Multilingual / regional place extraction across India (no Tenali/Guntur default)
    utterances = [
        ("నేను ఒంగోలులో ఉన్నాను.", "Ongole"),
        ("Nenu Bapatla lo unnaanu.", "Bapatla"),
        ("Narasaraopet.", "Narasaraopet"),
        ("Warangal lo unnaanu.", "Warangal"),
        ("నేను కర్నూలులో ఉంటున్నాను.", "Kurnool"),
        ("I am from Coimbatore.", "Coimbatore"),
        ("20 quintals Onion in Nashik", "Nashik"),
        ("15 quintals Tomato in Mysuru", "Mysuru"),
        ("నేను కరీంనగర్లో 18 క్వింటాళ్ల వరి పండించాను", "Karimnagar"),
        ("నేను తెనాలిలో 20 క్వింటాళ్ల మిర్చి పండించాను", "Tenali"),
    ]
    for text, expected_city in utterances:
        spoken = extract_spoken_location_name(text)
        assert spoken, f"Failed to extract location from: {text}"
        origin = LocationService.resolve_origin(origin_name=spoken, offline_mode=True)
        assert origin["resolution_status"] == "RESOLVED"
        assert (
            expected_city.lower() in origin["name"].lower()
            or expected_city.lower() in origin["district"].lower()
        )
        assert origin["latitude"] != 0.0 and origin["longitude"] != 0.0

    # 2. Rural village NOT in offline gazetteer resolves dynamically via live Nominatim/Photon
    def fake_photon(cls, search_term, original_query, limit, timeout):
        if "pamarru" in search_term.lower():
            return [
                {
                    "original_query": original_query,
                    "name": "Pamarru",
                    "village_or_locality": "Pamarru",
                    "town_or_city": "",
                    "mandal_or_taluk": "Pamarru",
                    "display_name": "Pamarru, Krishna, Andhra Pradesh, India",
                    "latitude": 16.3235,
                    "longitude": 80.9612,
                    "district": "Krishna",
                    "state": "Andhra Pradesh",
                    "postcode": "521157",
                    "country": "India",
                    "place_type": "village",
                    "confidence": 0.88,
                    "provider": "photon",
                    "resolution_status": "RESOLVED",
                    "resolved_at": "2026-12-11T00:00:00Z",
                    "source": "LIVE",
                }
            ]
        return []

    geocoding_service._search_cache.clear()
    monkeypatch.setattr(GeocodingService, "_query_photon", classmethod(fake_photon))
    pamarru_res = extract_harvest_details(
        "Pamarru nundi 15 quintals paddy harvest chesanu",
        language="te",
        offline_mode=False,
    )
    assert pamarru_res.origin is not None
    assert pamarru_res.origin.name == "Pamarru"
    assert pamarru_res.origin.district == "Krishna"
    assert pamarru_res.origin.provider == "photon"
    assert "location" not in pamarru_res.missing_fields

    # 3. Distance & nearby driver search vary dynamically by actual origin (not Tenali/Guntur)
    ongole_origin = LocationService.resolve_origin(origin_name="Ongole", offline_mode=True)
    coimbatore_origin = LocationService.resolve_origin(origin_name="Coimbatore", offline_mode=True)
    r_ongole = RoutingService.get_route(
        float(ongole_origin["latitude"]),
        float(ongole_origin["longitude"]),
        float(coimbatore_origin["latitude"]),
        float(coimbatore_origin["longitude"]),
        offline_mode=True,
    )
    assert r_ongole["distance_km"] > 500.0
    drv = DriverService.find_nearby_drivers(
        quantity_quintals=12.0,
        origin_lat=float(coimbatore_origin["latitude"]),
        origin_lng=float(coimbatore_origin["longitude"]),
        limit=3,
    )
    assert drv["total_found"] >= 1
    assert drv["drivers"][0].distance_to_origin_km > 0


def test_ambiguous_and_unresolved_locations_handled_gracefully(monkeypatch, tmp_path):
    from services import geocoding_service
    from services.location_service import LocationService

    geocoding_service._search_cache.clear()
    monkeypatch.setattr(GeocodingService, "_query_nominatim", classmethod(lambda cls, *a, **kw: []))

    # Ambiguous multi-district Indian village
    def fake_ambiguous_photon(cls, search_term, original_query, limit, timeout):
        if "rampur" in search_term.lower():
            return [
                {
                    "original_query": original_query,
                    "name": "Rampur",
                    "village_or_locality": "Rampur",
                    "town_or_city": "",
                    "mandal_or_taluk": "Rampur",
                    "display_name": "Rampur, Rampur, Uttar Pradesh, India",
                    "latitude": 28.8152,
                    "longitude": 79.025,
                    "district": "Rampur",
                    "state": "Uttar Pradesh",
                    "postcode": "",
                    "country": "India",
                    "place_type": "town",
                    "confidence": 0.85,
                    "provider": "photon",
                    "resolution_status": "RESOLVED",
                    "resolved_at": "2026-12-11T00:00:00Z",
                    "source": "LIVE",
                },
                {
                    "original_query": original_query,
                    "name": "Rampur",
                    "village_or_locality": "Rampur",
                    "town_or_city": "",
                    "mandal_or_taluk": "",
                    "display_name": "Rampur, Gaya, Bihar, India",
                    "latitude": 24.7914,
                    "longitude": 85.0002,
                    "district": "Gaya",
                    "state": "Bihar",
                    "postcode": "",
                    "country": "India",
                    "place_type": "village",
                    "confidence": 0.82,
                    "provider": "photon",
                    "resolution_status": "RESOLVED",
                    "resolved_at": "2026-12-11T00:00:00Z",
                    "source": "LIVE",
                },
            ]
        return []

    monkeypatch.setattr(GeocodingService, "_query_photon", classmethod(fake_ambiguous_photon))
    amb_res = extract_harvest_details("20 quintals Tomato in Rampur", language="te", offline_mode=False)
    assert amb_res.origin is not None
    assert amb_res.origin.ambiguous is True
    assert "location_ambiguous" in amb_res.missing_fields
    assert "మండలం లేదా జిల్లా" in amb_res.confirmation_sentence_te

    # Unresolvable location must NOT silently fall back to Tenali/Guntur
    unknown = LocationService.resolve_origin(origin_name="ZyxNonexistentVillage99", offline_mode=True)
    assert unknown["resolution_status"] == "UNRESOLVED"
    assert unknown["latitude"] == 0.0 and unknown["longitude"] == 0.0

    monkeypatch.setattr(main, "get_booking_store", lambda: BookingStore(fallback_path=tmp_path / "bookings.json"))
    with pytest.raises(HTTPException) as exc_info:
        main.analyze_route(
            AnalyzeRouteRequest(
                query="20 quintals Tomato in ZyxNonexistentVillage99",
                language="en",
                offline_mode=True,
            )
        )
    assert exc_info.value.status_code == 422


def test_mandatory_pan_india_small_villages_vs_state_not_replaced(monkeypatch):
    from agent_tools import extract_spoken_location_name
    from services import geocoding_service
    from services.location_service import UniversalLocationResolver

    geocoding_service._search_cache.clear()
    monkeypatch.setattr(GeocodingService, "_query_nominatim", classmethod(lambda cls, *a, **kw: []))

    # Mock live village fixtures across AP, Telangana, TN, Karnataka, Maharashtra + previously unlisted village
    village_fixtures = {
        "pedakakani": ("Pedakakani", "Pedakakani", "Guntur", "Andhra Pradesh", 16.3422, 80.5028),
        "bonakal": ("Bonakal", "Bonakal", "Khammam", "Telangana", 16.8470, 80.2419),
        "pollachi": ("Pollachi", "Pollachi", "Coimbatore", "Tamil Nadu", 10.6589, 77.0082),
        "nanjangud": ("Nanjangud", "Nanjangud", "Mysuru", "Karnataka", 12.1195, 76.6800),
        "lasalgaon": ("Lasalgaon", "Niphad", "Nashik", "Maharashtra", 20.1450, 74.2386),
        "chiruvuru": ("Chiruvuru", "Tadikonda", "Guntur", "Andhra Pradesh", 16.4105, 80.4712),
    }

    def fake_village_photon(cls, search_term, original_query, limit, timeout):
        low = search_term.lower()
        for key, (name, mandal, dist, state, lat, lng) in village_fixtures.items():
            if key in low:
                return [
                    {
                        "original_query": original_query,
                        "original_spoken_location": original_query,
                        "normalized_location": name,
                        "name": name,
                        "village_or_locality": name,
                        "gram_panchayat": name,
                        "town_or_city": "",
                        "mandal_or_taluk": mandal,
                        "display_name": f"{name}, {mandal}, {dist}, {state}, India",
                        "latitude": lat,
                        "longitude": lng,
                        "district": dist,
                        "state": state,
                        "postcode": "",
                        "country": "India",
                        "place_type": "village",
                        "confidence": 0.89,
                        "provider": "photon",
                        "resolution_status": "RESOLVED",
                        "resolved_at": "2026-12-12T00:00:00Z",
                        "source": "LIVE",
                    }
                ]
        # Simulate coarse state-only match that MUST be rejected when searching an unknown small village
        if "andhra pradesh" in low and "unknownsmallgramam" in low:
            return [
                {
                    "original_query": original_query,
                    "name": "Andhra Pradesh",
                    "village_or_locality": "",
                    "town_or_city": "",
                    "mandal_or_taluk": "",
                    "latitude": 15.9129,
                    "longitude": 79.7400,
                    "district": "",
                    "state": "Andhra Pradesh",
                    "country": "India",
                    "place_type": "state",
                    "confidence": 0.4,
                    "provider": "photon",
                    "resolution_status": "RESOLVED",
                    "source": "LIVE",
                }
            ]
        return []

    monkeypatch.setattr(GeocodingService, "_query_photon", classmethod(fake_village_photon))

    # Critical sentence: "Nenu Andhra Pradesh lo Pedakakani nunchi matladutunnanu"
    # Must resolve Pedakakani (the village), NOT replace it with Andhra Pradesh state!
    spoken_ap = extract_spoken_location_name("Nenu Andhra Pradesh lo Pedakakani nunchi matladutunnanu")
    assert spoken_ap and "Pedakakani" in spoken_ap
    ap_origin = UniversalLocationResolver.resolve_origin(origin_name=spoken_ap, offline_mode=False)
    assert ap_origin["resolution_status"] == "RESOLVED"
    assert ap_origin["name"] == "Pedakakani"
    assert ap_origin["village_or_locality"] == "Pedakakani"
    assert ap_origin["gram_panchayat"] == "Pedakakani"
    assert ap_origin["district"] == "Guntur"
    assert ap_origin["state"] == "Andhra Pradesh"

    # Small villages across Telangana, TN, Karnataka, Maharashtra, plus previously unlisted village
    for sentence, expected_village, expected_state in [
        ("తెలంగాణలో బోనకల్ నుండి మాట్లాడుతున్నాను", "Bonakal", "Telangana"),
        ("I harvested 20 quintals coconut in Pollachi", "Pollachi", "Tamil Nadu"),
        ("15 quintals banana in Nanjangud village", "Nanjangud", "Karnataka"),
        ("30 quintals onion in Lasalgaon", "Lasalgaon", "Maharashtra"),
        ("Nenu Andhra Pradesh lo Chiruvuru nunchi matladutunnanu", "Chiruvuru", "Andhra Pradesh"),
        ("I live in Hyderabad", "Hyderabad", "Telangana"),
    ]:
        extracted_loc = extract_spoken_location_name(sentence)
        assert extracted_loc, f"Failed location extraction for {sentence}"
        resolved = UniversalLocationResolver.resolve_origin(origin_name=extracted_loc, offline_mode=False)
        assert resolved["resolution_status"] == "RESOLVED"
        assert resolved["name"] == expected_village
        assert resolved["state"] == expected_state

    # Anti-state-substitution guard: unknown village + state qualifier must NOT resolve as bare state!
    bad_spoken = extract_spoken_location_name("Nenu Andhra Pradesh lo UnknownSmallGramam nunchi matladutunnanu")
    assert bad_spoken and "unknownsmallgramam" in bad_spoken.lower()
    bad_resolved = UniversalLocationResolver.resolve_origin(origin_name=bad_spoken, offline_mode=False)
    assert bad_resolved["resolution_status"] == "UNRESOLVED"


def test_mandatory_open_ended_crops_and_no_price_fabrication():
    # All 12 mandatory crops + additional user examples (Carrot plural, Sweet lime, Cabbage Telugu, Green chilli, unlisted crop)
    crop_cases = [
        ("Nenu 50 quintals carrots pandinchanu", "Carrot", 50.0),
        ("20 quintals Tomato in Ongole", "Tomato", 20.0),
        ("25 quintals Onion in Nashik", "Onion", 25.0),
        ("30 quintals Potato harvested", "Potato", 30.0),
        ("నేను 30 క్వింటాళ్ల క్యాబేజీ పండించాను.", "Cabbage", 30.0),
        ("18 quintals Cauliflower in Coimbatore", "Cauliflower", 18.0),
        ("40 quintals Mango in Vijayawada", "Mango", 40.0),
        ("25 quintals Banana in Tenali", "Banana", 25.0),
        ("35 quintals Groundnut in Kurnool", "Groundnut", 35.0),
        ("15 quintals Turmeric in Warangal", "Turmeric", 15.0),
        ("60 quintals Paddy in Bapatla", "Paddy", 60.0),
        ("Nenu 20 quintals of sweet lime pandinchanu", "Sweet Lime", 20.0),
        ("20 quintals of Dragon Fruit in Ongole", "Dragon Fruit", 20.0),
    ]
    for sentence, expected_crop, expected_qty in crop_cases:
        res = extract_harvest_details(sentence, offline_mode=True)
        assert res.crop == expected_crop, f"Expected {expected_crop} for {sentence}, got {res.crop}"
        assert res.normalized_crop_name == expected_crop
        assert res.quantity_quintals == expected_qty
        assert res.extraction_status in ("EXTRACTED", "PARTIAL")

    # Verify unlisted crop Dragon Fruit retains its own name & never substitutes Chilli/Tomato prices!
    nearby = main.get_nearby_markets(lat=15.5057, lon=80.0499, crop="Dragon Fruit", radius_km=250)
    assert nearby["total_eligible_found"] >= 1
    analysis = run_agentic_pipeline(
        request=AnalyzeRouteRequest(
            transcript="20 quintals Dragon Fruit in Ongole",
            crop="Dragon Fruit",
            quantity_quintals=20.0,
            origin=OriginLocation(name="Ongole", latitude=15.5057, longitude=80.0499, district="Prakasam", state="Andhra Pradesh"),
            confirmed=True,
            language="en",
            offline_mode=True,
        )
    )
    assert analysis.entities.crop == "Dragon Fruit"
    assert all(opt.price_source == "UNAVAILABLE" for opt in analysis.options)
    assert analysis.recommendation.net_profit_inr == 0.0


def test_complete_multilingual_telugu_crops_and_spoken_units():
    from mock_data import CROP_PROFILES

    # Verify dictionary schema across all 8 categories
    required_keys = {
        "crop_english",
        "crop_telugu",
        "crop_hindi",
        "crop_tenglish_aliases",
        "crop_local_aliases",
        "crop_category",
        "crop_normalized_name",
    }
    for crop_key, prof in CROP_PROFILES.items():
        assert required_keys.issubset(prof.keys()), f"Missing multilingual schema keys on {crop_key}"

    # Verify Section 2 & Section 4 multilingual test utterances with spoken numbers, units, and languages
    spoken_cases = [
        ("నాకు రెండు టన్నుల క్యారెట్ పంట ఉంది.", "Carrot", "క్యారెట్ / గాజర", 2.0, "tons", 20.0, "Telugu"),
        ("I have two tonnes of carrots.", "Carrot", "క్యారెట్ / గాజర", 2.0, "tons", 20.0, "English"),
        ("मेरे पास दो टन गाजर है।", "Carrot", "క్యారెట్ / గాజర", 2.0, "tons", 20.0, "Hindi"),
        ("Naaku rendu tonnes carrot pant undhi.", "Carrot", "క్యారెట్ / గాజర", 2.0, "tons", 20.0, "Tenglish"),
        ("నాకు 500 కేజీల tomato ఉంది.", "Tomato", "టమాటా", 500.0, "kg", 5.0, "Mixed"),
        ("నాకు 500 కేజీల క్యారెట్ ఉంది.", "Carrot", "క్యారెట్ / గాజర", 500.0, "kg", 5.0, "Telugu"),
        ("నాకు ఒక టన్ను ఉల్లిపాయలు ఉన్నాయి.", "Onion", "ఉల్లిపాయ", 1.0, "tons", 10.0, "Telugu"),
        ("నాకు 2 టన్నుల బంగాళాదుంపలు ఉన్నాయి.", "Potato", "బంగాళాదుంప", 2.0, "tons", 20.0, "Telugu"),
        ("నా దగ్గర 300 కేజీల వంకాయ ఉంది.", "Brinjal", "వంకాయ", 300.0, "kg", 3.0, "Telugu"),
        ("Naaku 500 kgs carrot undhi.", "Carrot", "క్యారెట్ / గాజర", 500.0, "kg", 5.0, "Tenglish"),
        ("Naaku rendu tonnes mirchi undhi.", "Red Chilli", "ఎండుమిర్చి", 2.0, "tons", 20.0, "Tenglish"),
        ("I have 5 tonnes of paddy.", "Paddy", "వరి", 5.0, "tons", 50.0, "English"),
        ("मेरे पास 500 किलो गाजर है।", "Carrot", "క్యారెట్ / గాజర", 500.0, "kg", 5.0, "Hindi"),
    ]
    for sentence, exp_crop, exp_te, exp_raw_qty, exp_unit, exp_qtl, exp_lang in spoken_cases:
        res = extract_harvest_details(sentence, offline_mode=True)
        assert res.crop == exp_crop, f"{sentence} -> crop {res.crop} != {exp_crop}"
        assert res.crop_telugu == exp_te, f"{sentence} -> te {res.crop_telugu} != {exp_te}"
        assert res.quantity == exp_raw_qty, f"{sentence} -> qty {res.quantity} != {exp_raw_qty}"
        assert res.quantity_unit == exp_unit, f"{sentence} -> unit {res.quantity_unit} != {exp_unit}"
        assert res.quantity_quintals == exp_qtl, f"{sentence} -> qtl {res.quantity_quintals} != {exp_qtl}"
        assert res.language_detected == exp_lang, f"{sentence} -> lang {res.language_detected} != {exp_lang}"
        assert res.crop_name_original, f"Must preserve original spoken crop name for {sentence}"

    # Verify Telugu crop recognition across all 8 agricultural categories
    telugu_category_samples = [
        ("నాకు 10 క్వింటాళ్ల బీరకాయ ఉంది", "Ridge Gourd", "బీరకాయ"),
        ("నాకు 15 క్వింటాళ్ల పాలకూర ఉంది", "Spinach", "పాలకూర"),
        ("నాకు 10 క్వింటాళ్ల సీతాఫలం ఉంది", "Custard Apple", "సీతాఫలం"),
        ("నాకు 20 క్వింటాళ్ల కొర్రలు ఉన్నాయి", "Foxtail Millet", "కొర్రలు"),
        ("నాకు 12 క్వింటాళ్ల ఉలవలు ఉన్నాయి", "Horse Gram", "ఉలవలు"),
        ("నాకు 18 క్వింటాళ్ల ఆవాలు ఉన్నాయి", "Mustard", "ఆవాలు"),
        ("నాకు 8 క్వింటాళ్ల జీడిపప్పు ఉంది", "Cashew", "జీడిపప్పు / జీడి"),
        ("నాకు 10 క్వింటాళ్ల జీలకర్ర ఉంది", "Cumin", "జీలకర్ర"),
        ("నాకు 5 క్వింటాళ్ల మల్లె ఉంది", "Jasmine", "మల్లె"),
        ("నాకు 50 క్వింటాళ్ల పొద్దుతిరుగుడు ఉంది", "Sunflower", "పొద్దుతిరుగుడు"),
        ("నాకు 10 క్వింటాళ్ల ఆపిల్ ఉంది", "Apple", "ఆపిల్"),
        ("నాకు 20 క్వింటాళ్ల కందులు ఉన్నాయి", "Red Gram", "కందులు"),
    ]
    for sentence, exp_crop, exp_te in telugu_category_samples:
        res = extract_harvest_details(sentence, offline_mode=True)
        assert res.crop == exp_crop, f"{sentence} -> got {res.crop}"
        assert res.crop_telugu == exp_te

    # Unlisted crop (not in dictionary) still accepted cleanly with zero fake pricing
    avocado = extract_harvest_details("12 quintals Avocado harvested in Ongole", offline_mode=True)
    assert avocado.crop == "Avocado"
    assert avocado.crop_name_original == "Avocado"
    av_analysis = run_agentic_pipeline(
        request=AnalyzeRouteRequest(
            transcript="12 quintals Avocado in Ongole",
            crop="Avocado",
            quantity_quintals=12.0,
            origin=OriginLocation(name="Ongole", latitude=15.5057, longitude=80.0499, district="Prakasam", state="Andhra Pradesh"),
            confirmed=True,
            language="te",
            offline_mode=True,
        )
    )
    assert av_analysis.entities.crop == "Avocado"
    assert all(opt.price_source == "UNAVAILABLE" for opt in av_analysis.options)


def test_india_wide_28_states_8_uts_lgd_and_end_to_end_locations(monkeypatch, tmp_path):
    import json
    from agent_tools import extract_spoken_location_name
    from config import get_settings
    from services import geocoding_service
    from services.geocoding_service import INDIAN_STATES_AND_UTS, transliterate_indic_place
    from services.location_service import UniversalLocationResolver

    # 1. Verify all 28 Indian States & 8 Union Territories are represented
    canonical_regions = set(INDIAN_STATES_AND_UTS.values())
    assert len(canonical_regions) == 36

    # 2. Verify Anusvara & ZWJ Telugu/Hindi transliteration cleanly
    assert "mangalagiri" in transliterate_indic_place("మంగళగిరి").lower()
    assert "kolkata" in transliterate_indic_place("కోల్‌కతా").lower()
    assert "amaravati" in transliterate_indic_place("అమరావతి").lower()

    # 3. Verify Section 3 Telugu / Tenglish / English location phrase extraction
    table_examples = [
        ("గుంటూరు", "Guntur"),
        ("విజయవాడ", "Vijayawada"),
        ("తెనాలి", "Tenali"),
        ("మంగళగిరి", "Mangalagiri"),
        ("అమరావతి", "Amaravati"),
        ("బెంగళూరు", "Bengaluru"),
        ("చెన్నై", "Chennai"),
        ("హైదరాబాద్", "Hyderabad"),
        ("తిరుపతి", "Tirupati"),
        ("Naaku location Guntur", "Guntur"),
        ("Nenu Tenali nunchi", "Tenali"),
        ("लखनऊ में 20 क्विंटल आम", "Lucknow"),
        ("जयपुर से 30 क्विंटल प्याज", "Jaipur"),
    ]
    for spoken, expected_canon in table_examples:
        extracted = extract_spoken_location_name(spoken)
        assert extracted, f"No location extracted from {spoken!r}"
        resolved = UniversalLocationResolver.resolve_origin(origin_name=extracted, offline_mode=True)
        assert resolved["geocoding_status"] == "RESOLVED"
        assert expected_canon.lower() in resolved["normalized_location"].lower()

    # 4. Verify GoI LGD provider adapter & ALL mandatory Section 4 fields
    lgd_file = tmp_path / "lgd_villages.json"
    lgd_file.write_text(
        json.dumps([
            {
                "village_name": "Kaza",
                "gram_panchayat": "Kaza Gram Panchayat",
                "sub_district_name": "Mangalagiri",
                "district_name": "Guntur",
                "state_name": "Andhra Pradesh",
                "latitude": 16.4042,
                "longitude": 80.5318,
                "pincode": "522503",
            }
        ]),
        encoding="utf-8",
    )
    geocoding_service._search_cache.clear()
    geocoding_service._lgd_cache.clear()
    settings = get_settings()
    monkeypatch.setattr(settings, "lgd_data_path", str(lgd_file))
    lgd_res = UniversalLocationResolver.resolve_origin(origin_name="Kaza", offline_mode=False)
    for req_field in (
        "original_spoken_location",
        "normalized_location",
        "village_or_locality",
        "gram_panchayat",
        "mandal_or_taluk",
        "sub_district",
        "district",
        "state",
        "country",
        "latitude",
        "longitude",
        "place_type",
        "geocoding_provider",
        "confidence",
        "geocoding_status",
    ):
        assert req_field in lgd_res, f"Missing schema field {req_field}"
    assert lgd_res["geocoding_provider"] == "lgd_india"
    assert lgd_res["gram_panchayat"] == "Kaza Gram Panchayat"
    assert lgd_res["sub_district"] == "Mangalagiri"
    assert lgd_res["geocoding_status"] == "RESOLVED"
    monkeypatch.setattr(settings, "lgd_data_path", "")

    # 5. End-to-end location -> market discovery -> driver search across major & far-Indian regions
    for city_name, crop, expected_state in [
        ("Guwahati", "Ginger", "Assam"),
        ("Kochi", "Banana", "Kerala"),
        ("Lucknow", "Mango", "Uttar Pradesh"),
        ("Jaipur", "Onion", "Rajasthan"),
        ("Kolkata", "Potato", "West Bengal"),
        ("Bengaluru", "Tomato", "Karnataka"),
        ("Chennai", "Tomato", "Tamil Nadu"),
        ("Mumbai", "Onion", "Maharashtra"),
        ("Hyderabad", "Tomato", "Telangana"),
        ("Mangalagiri", "Tomato", "Andhra Pradesh"),
    ]:
        monkeypatch.setattr(main, "get_booking_store", lambda: BookingStore(fallback_path=tmp_path / f"{city_name}.json"))
        analysis = main.analyze_route(
            AnalyzeRouteRequest(
                query=f"25 quintals {crop} in {city_name}",
                language="en",
                offline_mode=True,
            )
        )
        assert analysis.origin.state == expected_state
        assert analysis.options[0].city
        drv = DriverService.find_nearby_drivers(
            quantity_quintals=25.0,
            origin_lat=analysis.origin.latitude,
            origin_lng=analysis.origin.longitude,
            limit=3,
        )
        assert drv["total_found"] >= 1

    # Small village outside major city (Devanahalli near Bengaluru) via Photon mock + unknown/misspelled place
    geocoding_service._search_cache.clear()
    monkeypatch.setattr(GeocodingService, "_query_nominatim", classmethod(lambda cls, *a, **kw: []))
    monkeypatch.setattr(
        GeocodingService,
        "_query_photon",
        classmethod(
            lambda cls, search_term, original_query, limit, timeout: [
                {
                    "original_query": original_query,
                    "original_spoken_location": original_query,
                    "normalized_location": "Devanahalli",
                    "name": "Devanahalli",
                    "village_or_locality": "Devanahalli",
                    "gram_panchayat": "Devanahalli",
                    "town_or_city": "Devanahalli",
                    "mandal_or_taluk": "Devanahalli",
                    "sub_district": "Devanahalli",
                    "display_name": "Devanahalli, Bengaluru Rural, Karnataka, India",
                    "latitude": 13.2466,
                    "longitude": 77.7118,
                    "district": "Bengaluru Rural",
                    "state": "Karnataka",
                    "postcode": "562110",
                    "country": "India",
                    "place_type": "town",
                    "confidence": 0.88,
                    "provider": "photon",
                    "geocoding_provider": "photon",
                    "resolution_status": "RESOLVED",
                    "geocoding_status": "RESOLVED",
                    "resolved_at": "2026-12-12T00:00:00Z",
                    "source": "LIVE",
                }
            ]
            if "devanahalli" in search_term.lower()
            else []
        ),
    )
    deva = UniversalLocationResolver.resolve_origin(origin_name="Devanahalli", offline_mode=False)
    assert deva["geocoding_status"] == "RESOLVED"
    assert deva["district"] == "Bengaluru Rural"
    assert deva["state"] == "Karnataka"

    misspelled = UniversalLocationResolver.resolve_origin(origin_name="QzxInvalidVillage888", offline_mode=False)
    assert misspelled["geocoding_status"] == "UNRESOLVED"
    assert misspelled["latitude"] == 0.0 and misspelled["longitude"] == 0.0
