"""Stateful conversational agricultural assistant orchestrating KisanRoute AI backend tools."""

import logging
import re
import uuid
from typing import Callable, Optional

from agent_tools import (
    _parse_crop_from_text,
    _parse_harvest_hours,
    _parse_quantity_from_text,
    _try_gemini_extract_harvest,
    assign_vehicle_for_quantity,
    extract_spoken_location_name,
    run_agentic_pipeline,
)
from data.india_mandis import INDIA_LOCATION_GAZETTEER
from mock_data import CITY_ALIASES, CITY_TELUGU_NAMES, CROP_PROFILES
from models import (
    AnalyzeRouteRequest,
    AnalyzeRouteResponse,
    BookDispatchRequest,
    BookingRecord,
    ChatRequest,
    ChatResponse,
    ConversationState,
    OriginLocation,
    VoiceIntentRequest,
    VoiceIntentResponse,
)
from services import GeocodingService

logger = logging.getLogger("kisanroute.chat")

_SESSION_STORE: dict[str, ConversationState] = {}

BOOKING_REQUEST_PHRASES = (
    "book transport", "arrange transport", "book vehicle", "send truck", "dispatch",
    "yes book", "book it", "can you arrange transport",
    "రవాణా ఏర్పాటు", "రవాణా బుక్", "వాహనం బుక్", "ఏర్పాటు చేయగలవా",
    "ఏర్పాటు చేయండి", "రవాణా కావాలి", "బుక్ చేయండి", "బుక్ చెయ్యి",
    "गाड़ी बुक", "परिवहन", "ट्रक भेजो", "गाड़ी भेजो", "बुक करो", "बुक कीजिए",
)
AFFIRMATIVE_WORDS = (
    "yes", "yeah", "yep", "ok", "okay", "sure", "confirm", "go ahead", "please do", "do it",
    "అవును", "సరే", "ఓకే", "నిర్ధారించు", "చేయండి", "చెయ్యి",
    "हाँ", "हां", "जी हाँ", "ठीक है", "बुक करें", "पक्का",
)
NEGATIVE_WORDS = (
    "no", "nope", "cancel", "stop", "don't", "do not", "not now",
    "వద్దు", "కాదు", "రద్దు", "ఆపండి",
    "नहीं", "रद्द", "मत करो", "रहने दो",
)


def detect_spoken_language(text: str, current_lang: str = "en") -> str:
    """Detect Telugu, Hindi, or English from Unicode script or Romanized markers."""
    if any("\u0c00" <= ch <= "\u0c7f" for ch in text):
        return "te"
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"

    lower = text.lower()
    tenglish_markers = (
        "nundi", "chesanu", "ekkada", "ammithe", "ekkuva", "labham",
        "vasthundi", "kavali", "kaavali", "nenu", "naa", "naaku", "pantanu",
        "cheppandi", "avunu", "avnu", "vaddu", "vaddhu", "avasaram", "ledhu",
        "ledu", "cheyyandi", "cheyyi", "cheyyoddu", "vahanam", "ippudu",
    )
    if any(re.search(rf"\b{tok}\b", lower) for tok in tenglish_markers):
        return "te"

    hinglish_markers = (
        "maine", "humne", "bechna", "bechu", "kahan", "kitna", "mandi",
        "tamatar", "pyaz", "mirch", "kela", "kisan", "gaadi", "haan", "nahi",
    )
    if any(re.search(rf"\b{tok}\b", lower) for tok in hinglish_markers):
        return "hi"

    # Explicit English words -> switch cleanly to English if user spoke English
    english_markers = ("harvest", "harvested", "grown", "tomato", "quintal", "where", "sell", "what about", "arrange", "transport")
    if any(re.search(rf"\b{tok}\b", lower) for tok in english_markers):
        return "en"

    return current_lang


def _format_qty(qty_q: float, lang: str) -> str:
    if qty_q < 1.0:
        kg = round(qty_q * 100.0)
        if lang == "te":
            return f"{kg} కిలోల"
        if lang == "hi":
            return f"{kg} किलो"
        return f"{kg} kg"
    q_str = str(int(qty_q)) if float(qty_q).is_integer() else f"{qty_q:g}"
    if lang == "te":
        return f"{q_str} క్వింటాళ్ల"
    if lang == "hi":
        return f"{q_str} क्विंटल"
    return f"{q_str} quintals"


def _crop_label(crop: str, lang: str) -> str:
    profile = CROP_PROFILES.get(crop, {})
    if lang == "te":
        return str(profile.get("name_te", crop))
    if lang == "hi":
        return str(profile.get("name_hi", crop))
    return crop


def _extract_location_phrase(text: str) -> Optional[str]:
    return extract_spoken_location_name(text)


def _is_booking_request(lower: str) -> bool:
    return any(p in lower for p in BOOKING_REQUEST_PHRASES)


def _is_affirmative(lower: str) -> bool:
    cleaned = lower.strip().rstrip(".,?!")
    return cleaned in AFFIRMATIVE_WORDS or any(cleaned.startswith(w + " ") for w in AFFIRMATIVE_WORDS)


def _is_negative(lower: str) -> bool:
    cleaned = lower.strip().rstrip(".,?!")
    return cleaned in NEGATIVE_WORDS or any(cleaned.startswith(w + " ") for w in NEGATIVE_WORDS)


def _find_mentioned_market_option(text: str, analysis: Optional[AnalyzeRouteResponse]):
    if not analysis:
        return None
    lower = text.lower()
    if any(kw in lower for kw in ("cold storage", "కోల్డ్ స్టోరేజ్", "कोल्ड स्टोरेज")):
        for opt in analysis.options:
            if opt.option_type == "cold_storage":
                return opt
    for opt in analysis.options:
        if opt.city.lower() in lower or opt.name.lower() in lower:
            return opt
    for alias, canonical in CITY_ALIASES.items():
        if alias in lower:
            for opt in analysis.options:
                if opt.city.lower() == canonical.lower():
                    return opt
    return None


def _format_recommendation_reply(analysis: AnalyzeRouteResponse, lang: str) -> str:
    best = analysis.options[0]
    rec = analysis.recommendation
    qty_str = _format_qty(analysis.entities.quantity_quintals, lang)
    crop_str = _crop_label(analysis.entities.crop, lang)
    origin_str = CITY_TELUGU_NAMES.get(analysis.origin.name, analysis.origin.name) if lang == "te" else analysis.origin.name
    other_costs = best.handling_cost_inr + best.spoilage_loss_inr + best.other_costs_inr
    best_name = best.name_te if lang == "te" else best.name
    price_date = best.price_date or ("నేడు" if lang == "te" else ("आज" if lang == "hi" else "Latest"))

    if lang == "te":
        source_note = (
            "లైవ్ AGMARKNET ధరల" if best.price_source == "LIVE"
            else ("రైతు తెలిపిన ధర" if best.price_source == "FARMER_PROVIDED" else "సూచన మార్కెట్ ధరల")
        )
        return (
            f"మీరు {origin_str}లో {qty_str} {crop_str} పండించారని అర్థమైంది. "
            f"మీకు దగ్గరలో ఉన్న మార్కెట్ల ధరలు మరియు రవాణా ఖర్చులను పరిశీలించాను.\n\n"
            f"అందుబాటులో ఉన్న తాజా ధరల ప్రకారం, {best_name} ({best.distance_km} కి.మీ) లో అమ్మితే "
            f"రవాణా ఖర్చులు తీసివేసిన తర్వాత మీకు ఎక్కువ లాభం వచ్చే అవకాశం ఉంది.\n\n"
            f"• అంచనా అమ్మకపు మొత్తం: ₹{best.gross_revenue_inr:,.0f}\n"
            f"• రవాణా ఖర్చు: ₹{best.transport_cost_inr:,.0f}\n"
            f"• ఇతర ఖర్చులు: ₹{other_costs:,.0f}\n"
            f"• మీకు మిగిలే అంచనా లాభం: ₹{best.net_profit_inr:,.0f}\n\n"
            f"తదుపరి మంచి మార్కెట్తో పోలిస్తే మీకు సుమారు ₹{rec.net_profit_advantage_inr:,.0f} ఎక్కువ రావచ్చు. "
            f"ఈ ధరలు {price_date} నాటి {source_note}పై ఆధారపడి ఉన్నాయి.\n\n"
            f"ఈ మార్కెట్కు మీ పంటను తీసుకెళ్లడానికి రవాణా ఏర్పాటు చేయాలా?"
        )

    if lang == "hi":
        source_note = (
            "लाइव AGMARKNET दरों" if best.price_source == "LIVE" else "क्षेत्रीय आधारभूत मंडी दरों"
        )
        return (
            f"मैं समझ गया हूँ कि आपने {origin_str} में {qty_str} {crop_str} उगाया है। "
            f"मैंने आस-पास की मंडियों के दाम और परिवहन खर्च की जाँच की है।\n\n"
            f"उपलब्ध जानकारी के अनुसार, {best_name} ({best.distance_km} किमी) में बेचने पर "
            f"आपको सबसे अधिक अनुमानित शुद्ध लाभ मिल सकता है।\n\n"
            f"• अनुमानित बिक्री राशि: ₹{best.gross_revenue_inr:,.0f}\n"
            f"• अनुमानित परिवहन खर्च: ₹{best.transport_cost_inr:,.0f}\n"
            f"• अन्य खर्च: ₹{other_costs:,.0f}\n"
            f"• आपका अनुमानित शुद्ध लाभ: ₹{best.net_profit_inr:,.0f}\n\n"
            f"अगली सबसे अच्छी मंडी की तुलना में आपको लगभग ₹{rec.net_profit_advantage_inr:,.0f} अधिक मिल सकते हैं। "
            f"यह कीमत {price_date} ({source_note}) पर आधारित है।\n\n"
            f"क्या आप इस मंडी के लिए नजदीकी ट्रांसपोर्ट ड्राइवर बुक करना चाहेंगे?"
        )

    source_note = (
        "live AGMARKNET data" if best.price_source == "LIVE"
        else ("your provided price" if best.price_source == "FARMER_PROVIDED" else "baseline regional market prices")
    )
    return (
        f"I understand that you have harvested {qty_str} of {crop_str} in {origin_str}. "
        f"I checked nearby markets, available prices, weather risk, and transportation costs.\n\n"
        f"Based on the available information, {best_name} ({best.distance_km} km away) may give you the highest estimated profit.\n\n"
        f"• Estimated selling amount: ₹{best.gross_revenue_inr:,.0f}\n"
        f"• Estimated transport cost: ₹{best.transport_cost_inr:,.0f}\n"
        f"• Other known expenses: ₹{other_costs:,.0f}\n"
        f"• Your estimated net profit: ₹{best.net_profit_inr:,.0f}\n\n"
        f"Compared to {rec.second_best_name}, this may earn you about ₹{rec.net_profit_advantage_inr:,.0f} more. "
        f"The market price used is dated {price_date} ({source_note}).\n\n"
        f"Would you like me to connect you with a nearby transport driver for this market?"
    )


def handle_chat_turn(
    req: ChatRequest,
    booking_creator: Callable[[BookDispatchRequest], tuple[BookingRecord, bool]],
) -> ChatResponse:
    """Process one conversational turn with automatic language detection, memory, and driver matching."""
    session_id = req.session_id or f"SES-{uuid.uuid4().hex[:8].upper()}"
    state = req.state or _SESSION_STORE.get(session_id) or ConversationState(session_id=session_id, language=req.language)
    state.session_id = session_id

    msg = req.message.strip()
    lower = msg.lower()

    detected_lang = detect_spoken_language(msg, req.language) if req.auto_detect_language else req.language
    lang = detected_lang
    state.language = lang  # type: ignore[assignment]

    # Explicit location candidate selection
    if req.selected_location is not None:
        state.origin = req.selected_location
        state.pending_location_query = None
        state.pending_location_candidates = []
    elif state.pending_location_candidates:
        for cand in state.pending_location_candidates:
            if cand.district.lower() in lower or cand.state.lower() in lower or cand.name.lower() in lower:
                state.origin = cand
                state.pending_location_query = None
                state.pending_location_candidates = []
                break

    # 1. Final booking confirmation turn
    if state.awaiting_booking_confirmation and state.last_analysis:
        if _is_negative(lower):
            state.awaiting_booking_confirmation = False
            reply = (
                "సరే, రవాణా బుకింగ్ చేయలేదు. మీకు ఇంకా ఏదైనా మార్కెట్ వివరాలు కావాలంటే అడగండి."
                if lang == "te"
                else (
                    "ठीक है, मैंने गाड़ी बुक नहीं की है। यदि आप कोई और मंडी देखना चाहते हैं तो बताएं।"
                    if lang == "hi"
                    else "Okay, I have not booked transport. Let me know if you want to compare another market."
                )
            )
            _SESSION_STORE[session_id] = state
            return ChatResponse(
                session_id=session_id,
                reply_text=reply,
                reply_language=lang,  # type: ignore[arg-type]
                detected_language=detected_lang,  # type: ignore[arg-type]
                intent="general_reply",
                state=state,
                tts_text=reply,
            )

        if _is_affirmative(lower) or _is_booking_request(lower):
            an = state.last_analysis
            opt = next(
                (o for o in an.options if o.option_id == (state.selected_option_id or an.recommendation.recommended_option_id)),
                an.options[0],
            )
            book_req = BookDispatchRequest(
                analysis_id=an.analysis_id,
                option_id=opt.option_id,
                option_name=opt.name,
                option_type=opt.option_type,
                crop=an.entities.crop,
                quantity_quintals=an.entities.quantity_quintals,
                origin_city=an.entities.origin_city,
                origin_lat=an.origin.latitude,
                origin_lng=an.origin.longitude,
                destination_city=opt.city,
                distance_km=opt.distance_km,
                estimated_transport_cost_inr=opt.transport_cost_inr,
                estimated_payout_inr=opt.net_profit_inr,
                farmer_name="Farmer",
                farmer_phone="Not provided",
                offline_queued=req.offline_mode,
            )
            booking, _dup = booking_creator(book_req)
            state.awaiting_booking_confirmation = False
            dest_label = opt.name_te if lang == "te" else opt.name
            phone_show = booking.vehicle.driver_phone_confirmed or booking.vehicle.driver_phone_masked

            if lang == "te":
                reply = (
                    f"మీ బుకింగ్ నిర్ధారించబడింది! బుకింగ్ ఐడీ: {booking.booking_id}. "
                    f"డ్రైవర్ {booking.vehicle.driver_name} ({booking.vehicle.vehicle_type}, {booking.vehicle.vehicle_number}) — "
                    f"ఫోన్: {phone_show}. (గమనిక: ఇది డెమో డిస్పాచ్ పాస్ — లైవ్ SMS ప్రొవైడర్ కనెక్ట్ కాలేదు)."
                )
            elif lang == "hi":
                reply = (
                    f"आपकी बुकिंग कन्फर्म हो गई है! बुकिंग आईडी: {booking.booking_id}। "
                    f"ड्राइवर {booking.vehicle.driver_name} ({booking.vehicle.vehicle_type}, {booking.vehicle.vehicle_number}) — "
                    f"फ़ोन: {phone_show}। (नोट: यह डेमो बुकिंग पास है; लाइव SMS प्रदाता जुड़ा नहीं है)।"
                )
            else:
                reply = (
                    f"Your transport booking is confirmed! Booking ID: {booking.booking_id} for {dest_label}. "
                    f"Driver: {booking.vehicle.driver_name} ({booking.vehicle.vehicle_type}, {booking.vehicle.vehicle_number}) — "
                    f"Mobile: {phone_show}. (Note: Demo booking pass; live SMS delivery only occurs when SMS/Telegram provider is configured)."
                )
            _SESSION_STORE[session_id] = state
            return ChatResponse(
                session_id=session_id,
                reply_text=reply,
                reply_language=lang,  # type: ignore[arg-type]
                detected_language=detected_lang,  # type: ignore[arg-type]
                intent="booking_created",
                state=state,
                driver_card=booking.vehicle,
                booking=booking,
                tts_text=reply,
            )

    # 2. Request to arrange transport -> show matched Driver Card & ask confirmation
    if state.last_analysis and (
        _is_booking_request(lower) or (not _parse_crop_from_text(lower) and _is_affirmative(lower))
    ):
        an = state.last_analysis
        opt = next(
            (o for o in an.options if o.option_id == (state.selected_option_id or an.recommendation.recommended_option_id)),
            an.options[0],
        )
        driver = assign_vehicle_for_quantity(
            an.entities.quantity_quintals,
            option_type=opt.option_type,
            destination_city=opt.city,
            origin_lat=an.origin.latitude,
            origin_lng=an.origin.longitude,
            reveal_phone=False,
        )
        state.awaiting_booking_confirmation = True
        state.selected_option_id = opt.option_id
        dest_label = opt.name_te if lang == "te" else opt.name

        if lang == "te":
            reply = (
                f"{dest_label} కు రవాణా కోసం {driver.driver_name} ({driver.vehicle_type}, {driver.vehicle_number}) "
                f"అందుబాటులో ఉన్నారు. అంచనా రవాణా ఖర్చు ₹{opt.transport_cost_inr:,.0f}. బుకింగ్ నిర్ధారించాలా?"
            )
            q_replies = ["అవును, నిర్ధారించు", "వద్దు"]
        elif lang == "hi":
            reply = (
                f"{dest_label} के लिए ड्राइवर {driver.driver_name} ({driver.vehicle_type}, {driver.vehicle_number}) "
                f"उपलब्ध हैं। अनुमानित परिवहन खर्च ₹{opt.transport_cost_inr:,.0f} है। क्या बुकिंग कन्फर्म करें?"
            )
            q_replies = ["हाँ, कन्फर्म करें", "नहीं"]
        else:
            reply = (
                f"I found a nearby driver for {dest_label}: {driver.driver_name} driving a {driver.vehicle_type} "
                f"({driver.vehicle_number}). Estimated transport cost is ₹{opt.transport_cost_inr:,.0f}. "
                f"Would you like to confirm this booking?"
            )
            q_replies = ["Yes, confirm booking", "Cancel"]

        _SESSION_STORE[session_id] = state
        return ChatResponse(
            session_id=session_id,
            reply_text=reply,
            reply_language=lang,  # type: ignore[arg-type]
            detected_language=detected_lang,  # type: ignore[arg-type]
            intent="booking_confirm_prompt",
            state=state,
            analysis=an,
            driver_card=driver,
            quick_replies=q_replies,
            tts_text=reply,
        )

    # 3. Follow-up market comparison ("What about Guntur?")
    if (
        state.last_analysis
        and _parse_crop_from_text(lower) is None
        and _parse_quantity_from_text(lower)[0] is None
    ):
        mentioned_opt = _find_mentioned_market_option(msg, state.last_analysis)
        if mentioned_opt is not None:
            best = state.last_analysis.options[0]
            state.selected_option_id = mentioned_opt.option_id
            diff = round(best.net_profit_inr - mentioned_opt.net_profit_inr, 0)
            m_name = mentioned_opt.name_te if lang == "te" else mentioned_opt.name
            b_name = best.name_te if lang == "te" else best.name
            if mentioned_opt.option_id == best.option_id:
                reply = (
                    f"{m_name} ఇప్పటికే మీకు ఉత్తమ ఎంపిక! అంచనా నికర లాభం ₹{best.net_profit_inr:,.0f}."
                    if lang == "te"
                    else (
                        f"{m_name} पहले से ही सबसे अच्छा विकल्प है! अनुमानित शुद्ध लाभ ₹{best.net_profit_inr:,.0f} है।"
                        if lang == "hi"
                        else f"{m_name} is already the top option, giving an estimated net profit of ₹{best.net_profit_inr:,.0f}."
                    )
                )
            else:
                reply = (
                    f"{m_name} ({mentioned_opt.distance_km} కి.మీ) లో అంచనా నికర లాభం ₹{mentioned_opt.net_profit_inr:,.0f} వస్తుంది. "
                    f"కానీ {b_name} లో మీకు సుమారు ₹{diff:,.0f} ఎక్కువ లాభం వచ్చే అవకాశం ఉంది."
                    if lang == "te"
                    else (
                        f"{m_name} ({mentioned_opt.distance_km} किमी) में अनुमानित शुद्ध लाभ ₹{mentioned_opt.net_profit_inr:,.0f} है, "
                        f"जबकि {b_name} में लगभग ₹{diff:,.0f} अधिक मिल सकते हैं।"
                        if lang == "hi"
                        else f"At {m_name} ({mentioned_opt.distance_km} km away), the estimated net profit is ₹{mentioned_opt.net_profit_inr:,.0f} "
                        f"after ₹{mentioned_opt.transport_cost_inr:,.0f} transport. However, {b_name} may earn you about ₹{diff:,.0f} more."
                    )
                )
            _SESSION_STORE[session_id] = state
            return ChatResponse(
                session_id=session_id,
                reply_text=reply,
                reply_language=lang,  # type: ignore[arg-type]
                detected_language=detected_lang,  # type: ignore[arg-type]
                intent="market_comparison",
                state=state,
                analysis=state.last_analysis,
                tts_text=reply,
            )

    # 4. Extract new or updated harvest entities
    new_crop = _parse_crop_from_text(lower)
    new_qty, _ = _parse_quantity_from_text(lower)
    new_loc_phrase = _extract_location_phrase(msg) if req.selected_location is None else None

    gemini_data = _try_gemini_extract_harvest(msg, offline_mode=req.offline_mode)
    if gemini_data:
        if new_crop is None and gemini_data.get("crop") in CROP_PROFILES:
            new_crop = gemini_data["crop"]
        if new_qty is None and gemini_data.get("quantity_quintals"):
            try:
                new_qty = max(0.01, round(float(gemini_data["quantity_quintals"]), 2))
            except (TypeError, ValueError):
                pass
        if new_loc_phrase is None and gemini_data.get("origin_name"):
            new_loc_phrase = str(gemini_data["origin_name"])

    if new_crop:
        state.crop = new_crop
    if new_qty:
        state.quantity_quintals = new_qty
    if any(kw in lower for kw in ("cold storage", "కోల్డ్ స్టోరేజ్", "कोल्ड स्टोरेज")):
        state.storage_required = True
    hrs, hrs_assumed = _parse_harvest_hours(lower)
    if not hrs_assumed:
        state.harvest_hours_ago = hrs

    if new_loc_phrase:
        geo = GeocodingService.search_location(new_loc_phrase, limit=5, offline_mode=req.offline_mode)
        results = geo.get("results", [])
        if not results:
            reply = (
                f"'{new_loc_phrase}' ప్రాంతాన్ని కనుగొనలేకపోయాను. దయచేసి ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉందో చెప్పగలరా?"
                if lang == "te"
                else (
                    f"'{new_loc_phrase}' नहीं मिला। कृपया बताएं कि यह गाँव किस मंडल या जिले में है।"
                    if lang == "hi"
                    else f"I couldn't find '{new_loc_phrase}'. Which mandal or district is this village in?"
                )
            )
            state.pending_location_query = new_loc_phrase
            _SESSION_STORE[session_id] = state
            return ChatResponse(
                session_id=session_id,
                reply_text=reply,
                reply_language=lang,  # type: ignore[arg-type]
                detected_language=detected_lang,  # type: ignore[arg-type]
                intent="clarify_location",
                state=state,
                tts_text=reply,
            )

        if geo.get("ambiguous") and len(results) > 1:
            cands = [
                OriginLocation(
                    name=r["name"],
                    latitude=r["latitude"],
                    longitude=r["longitude"],
                    district=r.get("district", ""),
                    state=r.get("state", ""),
                    country="India",
                    source=r.get("source", "LIVE"),
                )
                for r in results[:4]
            ]
            state.pending_location_candidates = cands
            reply = (
                f"'{new_loc_phrase}' పేరుతో ఒకటి కంటే ఎక్కువ గ్రామాలు ఉన్నాయి. ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉంది?"
                if lang == "te"
                else (
                    f"'{new_loc_phrase}' नाम के एक से अधिक स्थान हैं। यह गाँव किस मंडल या जिले में है?"
                    if lang == "hi"
                    else f"I found multiple places named '{new_loc_phrase}'. Which mandal or district is this village in?"
                )
            )
            _SESSION_STORE[session_id] = state
            return ChatResponse(
                session_id=session_id,
                reply_text=reply,
                reply_language=lang,  # type: ignore[arg-type]
                detected_language=detected_lang,  # type: ignore[arg-type]
                intent="clarify_location",
                state=state,
                location_candidates=cands,
                tts_text=reply,
            )

        top = results[0]
        state.origin = OriginLocation(
            name=top["name"],
            latitude=top["latitude"],
            longitude=top["longitude"],
            district=top.get("district", ""),
            state=top.get("state", ""),
            country="India",
            source=top.get("source", "LIVE"),
        )

    # 5. Ask ONE simple question at a time for missing essentials
    if not state.crop:
        reply = (
            "నమస్కారం! మీరు ఏ పంట కోశారు, ఎన్ని క్వింటాళ్లు మరియు ఏ గ్రామం నుండి?"
            if lang == "te"
            else (
                "नमस्ते! आपने कौन सी फसल काटी है, कितने क्विंटल है, और किस गाँव या शहर से हैं?"
                if lang == "hi"
                else "Namaste! Which crop have you harvested, how many quintals, and from which village or town?"
            )
        )
        _SESSION_STORE[session_id] = state
        return ChatResponse(
            session_id=session_id,
            reply_text=reply,
            reply_language=lang,  # type: ignore[arg-type]
            detected_language=detected_lang,  # type: ignore[arg-type]
            intent="clarify_missing",
            state=state,
            tts_text=reply,
        )

    crop_disp = _crop_label(state.crop, lang)
    if not state.quantity_quintals:
        reply = (
            f"మీరు {crop_disp} పండించారని అర్థమైంది. ఎన్ని క్వింటాళ్ల {crop_disp} కోశారు?"
            if lang == "te"
            else (
                f"अच्छा, आपने {crop_disp} उगाया है। आपने कितने क्विंटल {crop_disp} काटा है?"
                if lang == "hi"
                else f"Okay, you harvested {crop_disp}. How many quintals of {crop_disp} have you harvested?"
            )
        )
        _SESSION_STORE[session_id] = state
        return ChatResponse(
            session_id=session_id,
            reply_text=reply,
            reply_language=lang,  # type: ignore[arg-type]
            detected_language=detected_lang,  # type: ignore[arg-type]
            intent="clarify_missing",
            state=state,
            tts_text=reply,
        )

    qty_disp = _format_qty(state.quantity_quintals, lang)
    if not state.origin:
        reply = (
            f"సరే, {qty_disp} {crop_disp}. మీ పొలం ఏ గ్రామం లేదా పట్టణంలో ఉంది?"
            if lang == "te"
            else (
                f"ठीक है, {qty_disp} {crop_disp}। यह किस गाँव या शहर से है?"
                if lang == "hi"
                else f"Okay, you have harvested {qty_disp} of {crop_disp}. Which village or town are they from?"
            )
        )
        _SESSION_STORE[session_id] = state
        return ChatResponse(
            session_id=session_id,
            reply_text=reply,
            reply_language=lang,  # type: ignore[arg-type]
            detected_language=detected_lang,  # type: ignore[arg-type]
            intent="clarify_missing",
            state=state,
            tts_text=reply,
        )

    # 6. Full Pan-India optimization + nearby driver match
    analysis = run_agentic_pipeline(
        offline_mode=req.offline_mode,
        request=AnalyzeRouteRequest(
            transcript=msg,
            confirmed=True,
            origin=state.origin,
            crop=state.crop,
            quantity_quintals=state.quantity_quintals,
            harvest_hours_ago=state.harvest_hours_ago,
            storage_required=state.storage_required,
            urgency="emergency" if "high heat" in lower or "అత్యవసరం" in lower else "normal",
            language=lang,  # type: ignore[arg-type]
            max_radius_km=250,
            offline_mode=req.offline_mode,
        ),
    )
    state.last_analysis = analysis
    state.selected_option_id = analysis.recommendation.recommended_option_id
    state.awaiting_booking_confirmation = False

    reply_text = _format_recommendation_reply(analysis, lang)
    _SESSION_STORE[session_id] = state
    return ChatResponse(
        session_id=session_id,
        reply_text=reply_text,
        reply_language=lang,  # type: ignore[arg-type]
        detected_language=detected_lang,  # type: ignore[arg-type]
        intent="recommendation",
        state=state,
        analysis=analysis,
        driver_card=analysis.suggested_vehicle,
        quick_replies=(
            ["రవాణా ఏర్పాటు చేయగలవా?", "ఇతర మార్కెట్లు చూపించు"]
            if lang == "te"
            else (
                ["हाँ, गाड़ी बुक करो", "अन्य मंडियां दिखाओ"]
                if lang == "hi"
                else ["Arrange transport", "Compare other markets"]
            )
        ),
        tts_text=reply_text,
    )


def _normalize_intent_text(text: str) -> str:
    """Normalize transcript whitespace, punctuation, and smart apostrophes."""
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("’", "").replace("‘", "").replace("'", "")
    cleaned = re.sub(r"[.,!?;:\"()\-]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


_NEGATIVE_MULTIWORD = (
    "అవసరం లేదు",
    "అవసరం లే",
    "వాహనం వద్దు",
    "బుక్ చేయొద్దు",
    "బుక్ చేయవద్దు",
    "నాకు అవసరం లేదు",
    "నాకు వాహనం అవసరం లేదు",
    "ఇప్పుడు వద్దు",
    "వద్దనుకుంటున్నాను",
    "avasaram ledhu",
    "avasaram ledu",
    "avasaram le",
    "naaku avasaram ledhu",
    "naaku avasaram ledu",
    "naaku transport avasaram ledhu",
    "naaku transport avasaram ledu",
    "naaku vehicle avasaram ledhu",
    "transport avasaram ledhu",
    "transport avasaram ledu",
    "vehicle avasaram ledhu",
    "vehicle avasaram ledu",
    "vahanam vaddu",
    "book cheyyoddu",
    "book cheyoddu",
    "book cheyavaddu",
    "book cheyyavaddu",
    "ippudu vaddu",
    "transport vaddu",
    "vehicle vaddu",
    "no thanks",
    "no thank you",
    "not required",
    "not needed",
    "don't need",
    "dont need",
    "do not need",
    "i don't need transport",
    "i dont need transport",
    "i do not need transport",
    "don't book",
    "dont book",
    "do not book",
    "maybe later",
    "no transport",
    "जरूरत नहीं",
    "नहीं चाहिए",
    "बुक मत करो",
    "मत करो",
    "nahi chahiye",
    "zaroorat nahi",
    "mat karo",
)

_NEGATIVE_TOKENS = (
    "no",
    "nope",
    "nah",
    "cancel",
    "skip",
    "stop",
    "finish",
    "వద్దు",
    "వద్దండి",
    "కాదు",
    "ఆపండి",
    "ఆపు",
    "ముగించు",
    "vaddu",
    "vaddhu",
    "voddu",
    "oddu",
    "kadu",
    "kaadu",
    "नहीं",
    "नही",
    "रद्द",
    "nahi",
    "nahin",
)

_ALTERNATIVE_PHRASES = (
    "another vehicle",
    "another driver",
    "other vehicle",
    "next vehicle",
    "show another",
    "different vehicle",
    "another option",
    "వేరే వాహనం",
    "ఇంకో వాహనం",
    "మరో వాహనం",
    "వేరే డ్రైవర్",
    "మరో ఎంపిక",
    "vere vahanam",
    "inko vahanam",
    "maro vahanam",
    "vere vehicle",
    "another one",
    "दूसरा वाहन",
    "दूसरी गाड़ी",
    "दूसरा ड्राइवर",
    "दूसरा विकल्प",
)

_POSITIVE_MULTIWORD = (
    "that's correct",
    "thats correct",
    "book it",
    "book vehicle",
    "book this vehicle",
    "confirm booking",
    "i need a vehicle",
    "need a vehicle",
    "need transport",
    "yes book",
    "yes confirm",
    "yes proceed",
    "arrange transport",
    "book cheyyi",
    "book cheyi",
    "book cheyyandi",
    "book cheyandi",
    "vehicle kavali",
    "vehicle kaavali",
    "naaku vehicle kavali",
    "naaku transport kavali",
    "avasaram undhi",
    "avasaram undi",
    "confirm cheyyandi",
    "confirm cheyandi",
    "confirm cheyyi",
    "confirm cheyi",
    "avunu confirm",
    "బుక్ చేయి",
    "బుక్ చెయ్యి",
    "బుక్ చేయండి",
    "వాహనం కావాలి",
    "కన్ఫర్మ్ చేయండి",
    "సరే బుక్ చేయండి",
    "సరే కన్ఫర్మ్",
    "అవును బుక్ చేయండి",
    "అవును కన్ఫర్మ్ చేయండి",
    "अच्छा ठीक है",
    "सही है",
    "बुक करो",
    "बुक कीजिए",
    "गाड़ी चाहिए",
    "हाँ बुक",
)

_POSITIVE_TOKENS = (
    "yes",
    "yeah",
    "yep",
    "correct",
    "right",
    "ok",
    "okay",
    "sure",
    "confirm",
    "proceed",
    "arrange",
    "అవును",
    "సరైనది",
    "సరే",
    "కావాలి",
    "కన్ఫర్మ్",
    "నిర్ధారించు",
    "ఓకే",
    "avunu",
    "avnu",
    "avuna",
    "sari",
    "sare",
    "sarey",
    "kavali",
    "kaavali",
    "हाँ",
    "हां",
    "हाँजी",
    "haan",
    "ha",
)


def _has_phrase_or_token(norm: str, phrases: tuple[str, ...], tokens: tuple[str, ...]) -> bool:
    if any(p in norm for p in phrases):
        return True
    words = norm.split()
    return any(t in words for t in tokens)


def classify_transport_intent(transcript: str, language: str = "en") -> str:
    """
    Context-aware intent classification for transport / vehicle confirmation turns.
    Returns one of: 'YES', 'NO', 'ALTERNATIVE', 'UNCLEAR'.
    Negative intention strictly overrides any positive words in the same sentence.
    """
    norm = _normalize_intent_text(transcript)
    if not norm:
        return "UNCLEAR"

    # 1. Negative priority ALWAYS wins (e.g., "వాహనం వద్దు", "బుక్ చేయొద్దు", "transport avasaram ledhu")
    if _has_phrase_or_token(norm, _NEGATIVE_MULTIWORD, _NEGATIVE_TOKENS):
        return "NO"

    # 2. Alternative vehicle / option request
    if any(p in norm for p in _ALTERNATIVE_PHRASES):
        return "ALTERNATIVE"

    # 3. Clear positive confirmation / request
    if _has_phrase_or_token(norm, _POSITIVE_MULTIWORD, _POSITIVE_TOKENS):
        return "YES"

    return "UNCLEAR"


classifyTransportIntent = classify_transport_intent


def _answer_market_followup(
    analysis: AnalyzeRouteResponse,
    transcript: str,
    lang: str,
) -> tuple[str, Optional[str]]:
    """Build a natural 1-2 sentence phone-call comparison about an asked market without forgetting context."""
    asked_city = _extract_location_phrase(transcript)
    best = analysis.options[0]

    if asked_city:
        matched = next(
            (
                opt
                for opt in analysis.options
                if asked_city.lower() in opt.city.lower() or asked_city.lower() in opt.name.lower()
            ),
            None,
        )
        if matched:
            diff = round(best.net_profit_inr - matched.net_profit_inr)
            city_te = CITY_TELUGU_NAMES.get(matched.city, matched.name_te)
            if lang == "te":
                if matched.option_id == best.option_id:
                    return (
                        f"{matched.name_te}లో క్వింటాల్ ధర ₹{matched.rate_per_quintal:,.0f}, "
                        f"రవాణా తర్వాత నికర లాభం సుమారు ₹{matched.net_profit_inr:,.0f} వస్తుంది — ఇదే అత్యధిక లాభం.",
                        matched.option_id,
                    )
                return (
                    f"{city_te} ({matched.name_te})లో క్వింటాల్ ధర ₹{matched.rate_per_quintal:,.0f}, "
                    f"రవాణా ఖర్చు ₹{matched.transport_cost_inr:,.0f} తీసివేస్తే నికర లాభం ₹{matched.net_profit_inr:,.0f}. "
                    f"{best.name_te} కంటే ఇది ₹{abs(diff):,.0f} తక్కువ.",
                    matched.option_id,
                )
            if lang == "hi":
                return (
                    f"{matched.name} में भाव ₹{matched.rate_per_quintal:,.0f}/क्विंटल और खर्च के बाद शुद्ध लाभ ₹{matched.net_profit_inr:,.0f} है।",
                    matched.option_id,
                )
            return (
                f"In {matched.name}, the rate is ₹{matched.rate_per_quintal:,.0f}/quintal and after ₹{matched.transport_cost_inr:,.0f} transport "
                f"your estimated net profit is ₹{matched.net_profit_inr:,.0f} (about ₹{abs(diff):,.0f} lower than {best.name}).",
                matched.option_id,
            )

        # Evaluate dynamic city outside initial local hub list while preserving crop & quantity
        try:
            alt_analysis = run_agentic_pipeline(
                query=f"{analysis.entities.quantity_quintals} quintals {analysis.entities.crop} in {asked_city}",
                offline_mode=True,
                request=AnalyzeRouteRequest(
                    crop=analysis.entities.crop,
                    quantity_quintals=analysis.entities.quantity_quintals,
                    origin=OriginLocation(name=asked_city),
                    language=lang,  # type: ignore[arg-type]
                    offline_mode=True,
                ),
            )
            alt_best = alt_analysis.options[0]
            if lang == "te":
                return (
                    f"{asked_city} దగ్గర {alt_best.name_te}లో అంచనా నికర లాభం ₹{alt_best.net_profit_inr:,.0f} రూపాయలు, "
                    f"కానీ {best.name_te}లో ₹{best.net_profit_inr:,.0f} వస్తోంది.",
                    None,
                )
            return (
                f"Near {asked_city}, {alt_best.name} gives about ₹{alt_best.net_profit_inr:,.0f} net profit, "
                f"compared to ₹{best.net_profit_inr:,.0f} at {best.name}.",
                None,
            )
        except Exception:
            pass

    # General price/reason fallback comparison
    if lang == "te":
        return (
            f"{best.name_te}లో మీకు ₹{best.net_profit_inr:,.0f} నికర లాభం వస్తోంది; రెండో మంచి మార్కెట్ కంటే ఇది ₹{analysis.recommendation.net_profit_advantage_inr:,.0f} ఎక్కువ.",
            best.option_id,
        )
    return (
        f"{best.name} gives ₹{best.net_profit_inr:,.0f} estimated net profit, which is ₹{analysis.recommendation.net_profit_advantage_inr:,.0f} higher than the next option.",
        best.option_id,
    )


def classify_voice_intent(
    req: VoiceIntentRequest,
    analysis_loader: Optional[Callable[[str], Optional[AnalyzeRouteResponse]]] = None,
) -> VoiceIntentResponse:
    """Classify farmer's spoken voice response or mid-call market follow-up without accidental bookings."""
    raw = req.transcript.strip()
    norm = _normalize_intent_text(raw)
    detected = detect_spoken_language(raw, req.language)

    repeat_phrases = (
        "repeat", "say again", "pardon", "once more",
        "మళ్ళీ చెప్పు", "మళ్ళీ", "మరోసారి", "mallicheppu", "malli cheppu",
        "फिर से", "दोबारा",
    )
    if any(p in norm for p in repeat_phrases):
        return VoiceIntentResponse(intent="repeat", detected_language=detected, confidence=0.92)  # type: ignore[arg-type]

    edit_phrases = (
        "edit", "change", "wrong", "incorrect", "not correct", "correction",
        "మార్చు", "తప్పు", "సరికాదు", "మళ్ళీ రికార్డ్", "marchu",
        "बदलो", "गलत", "सही नहीं",
    )
    if any(p in norm for p in edit_phrases):
        return VoiceIntentResponse(intent="edit", detected_language=detected, confidence=0.92)  # type: ignore[arg-type]

    transport_intent = classify_transport_intent(raw, req.language)
    if transport_intent == "NO":
        return VoiceIntentResponse(intent="decline", detected_language=detected, confidence=0.96)  # type: ignore[arg-type]
    if transport_intent == "ALTERNATIVE":
        return VoiceIntentResponse(intent="next_option", detected_language=detected, confidence=0.94)  # type: ignore[arg-type]

    # Mid-call market comparison / interruption question (e.g. "ఒక్క నిమిషం, విజయవాడ మార్కెట్ గురించి చెప్పండి")
    query_markers = (
        "గురించి", "చెప్పండి", "చూస్తే", "కాకుండా", "మార్కెట్", "ధర", "ఎంత",
        "what about", "compare", "price", "rate", "tell me about", "market",
        "के बारे में", "भाव", "मंडी",
    )
    asked_city = _extract_location_phrase(raw)
    if req.analysis_id and analysis_loader and (asked_city or any(m in norm for m in query_markers)):
        # Don't swallow short plain confirmations like "అవును, బుక్ చేయండి"
        if not _has_phrase_or_token(norm, _POSITIVE_MULTIWORD, _POSITIVE_TOKENS) or asked_city:
            loaded = analysis_loader(req.analysis_id)
            if loaded is not None:
                reply_text, target_opt_id = _answer_market_followup(loaded, raw, detected)
                return VoiceIntentResponse(
                    intent="market_query",
                    detected_language=detected,  # type: ignore[arg-type]
                    spoken_reply=reply_text,
                    target_option_id=target_opt_id,
                    confidence=0.9,
                )

    if transport_intent == "YES":
        return VoiceIntentResponse(intent="confirm", detected_language=detected, confidence=0.95)  # type: ignore[arg-type]

    # If in transcript_confirm stage and user spoke a fresh crop/quantity/location, treat as edit/correction
    if req.stage == "transcript_confirm" and (
        _parse_crop_from_text(norm) is not None or _parse_quantity_from_text(norm)[0] is not None
    ):
        return VoiceIntentResponse(
            intent="edit",
            detected_language=detected,  # type: ignore[arg-type]
            corrected_text=raw,
            confidence=0.85,
        )

    return VoiceIntentResponse(intent="unclear", detected_language=detected, confidence=0.4)  # type: ignore[arg-type]
