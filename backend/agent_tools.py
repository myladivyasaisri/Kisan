"""Multi-step Pan-India post-harvest logistics agent and Gemini structured tool orchestrator."""

import json
import logging
import re
import time
import uuid
from typing import Any, Optional

from config import get_settings
from data.india_mandis import INDIA_LOCATION_GAZETTEER
from mock_data import (
    CITY_ALIASES,
    CITY_TELUGU_NAMES,
    CROP_PROFILES,
    SIMULATED_VEHICLE_TIERS,
    get_crop_profile,
)
from models import (
    AnalyzeRouteRequest,
    AnalyzeRouteResponse,
    Coordinates,
    ExtractedEntities,
    ExtractHarvestResponse,
    FarmerProgressStep,
    OriginLocation,
    RecommendationSummary,
    RouteOption,
    ToolTraceStep,
    VehicleAssignment,
    WeatherSpoilageInfo,
)
from services import (
    DriverService,
    LocationService,
    MandiPriceService,
    MarketDiscoveryService,
    OpenEndedCropExtractor,
    RoutingService,
    WeatherService,
    utc_now_iso,
)
from services.geocoding_service import INDIAN_STATES_AND_UTS, parse_location_hierarchy_text

logger = logging.getLogger("kisanroute.agent")


def _detect_language(text: str) -> str:
    has_te = any("\u0c00" <= ch <= "\u0c7f" for ch in text)
    has_hi = any("\u0900" <= ch <= "\u097f" for ch in text)
    has_ascii_word = bool(re.search(r"[A-Za-z]{2,}", text))
    if has_te and has_ascii_word:
        return "Mixed"
    if has_hi and has_ascii_word:
        return "Mixed"
    if has_te:
        return "Telugu"
    if has_hi:
        return "Hindi"
    tenglish_markers = (
        "nundi", "nunchi", "naaku", "undhi", "undi", "pandinchanu", "chesanu", "rendu",
        "oka", "ekkada", "ammithe", "ekkuva", "labham", "vasthundi", "kavali", "nenu",
        "naa", "pantanu", "pant", "cheppandi", "matladutunnanu",
    )
    lower = text.lower()
    if any(tok in lower for tok in tenglish_markers):
        return "Tenglish"
    return "English"


def _format_quantity_display(qty_q: Optional[float], lang: str = "en") -> str:
    if qty_q is None:
        return ""
    if qty_q < 1.0:
        kg = round(qty_q * 100.0)
        if lang == "te":
            return f"{kg} కిలోలు ({qty_q:g} క్విం.)"
        if lang == "hi":
            return f"{kg} किलो ({qty_q:g} क्विंटल)"
        return f"{kg} kg ({qty_q:g} quintals)"
    if lang == "te":
        return f"{qty_q:g} క్వింటాళ్ళు"
    if lang == "hi":
        return f"{qty_q:g} क्विंटल"
    return f"{qty_q:g} quintals"


_NON_LOC_WORDS = {
    "ఎక్కడ", "పంట", "మార్కెట్", "కోల్డ్", "ఇక్కడ", "నమస్కారం", "నేను", "నాకు", "అవును", "కాదు", "మాట్లాడుతున్నాను",
    "కहाँ", "मंडी", "फसल", "यहाँ", "मैं", "नहीं", "हाँ", "मैंने",
    "english", "telugu", "hindi", "cold storage", "market", "mandi", "village", "town", "city",
    "yes", "no", "ok", "today", "yesterday", "morning", "my", "our", "harvest", "crop", "transport",
    "location", "place", "area", "locality", "naaku", "nenu", "matladutunnanu", "unnanu", "unnaanu", "untunnanu",
    "speaking", "calling", "live", "living",
}


def _clean_loc_candidate(raw: str) -> str:
    cand = re.sub(
        r"^(?:నేను|నాకు|మా|మన|nenu|naaku|nen|location|place|area|i\s+am|i\s+live|live|living|calling|speaking|from|in|at|near|of|मैं|हम|मेरा|मैंने|हमने)\s+",
        "",
        raw.strip(),
        flags=re.IGNORECASE,
    )
    cand = re.sub(r"\s+", " ", cand).strip(" .,-!?")
    return cand


def extract_spoken_location_name(text: str) -> Optional[str]:
    """
    Universal Indian place-name extractor supporting villages, gram panchayats, mandals,
    towns, cities, districts, and state qualifiers in Telugu, Tenglish, Hindi, and English.
    Never discards a small village just because a state name appeared earlier in the sentence.
    """
    import unicodedata as _ud
    cleaned_raw = _ud.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "").strip()
    if not cleaned_raw:
        return None
    lower = cleaned_raw.lower()

    # Detect any state qualifier mentioned anywhere so village/locality takes precedence
    hierarchy = parse_location_hierarchy_text(cleaned_raw)
    state_hint = hierarchy.get("state", "")
    collected_spans: list[str] = []

    # 1. All Telugu postposition spans ("ఆంధ్రప్రదేశ్ లో పెదకాకాని నుండి" -> collects BOTH spans!)
    for m in re.finditer(
        r"([\u0c00-\u0c7fA-Za-z][^\d.,!?]{1,42}?)\s*(?:లో|నుండి|నుంచి|దగ్గర|వద్ద|గ్రామం|పట్టణం|మండలం)(?=\s|$|[.,?!])",
        cleaned_raw,
    ):
        cand = _clean_loc_candidate(m.group(1))
        tokens = cand.split()
        cand_last = " ".join(tokens[-2:]) if len(tokens) > 2 else cand
        if cand_last and cand_last.lower() not in _NON_LOC_WORDS and cand_last.lower() not in _NON_CROP_STOPWORDS:
            collected_spans.append(CITY_ALIASES.get(cand_last.lower(), cand_last))

    # 2. All Tenglish postposition spans ("Andhra Pradesh lo Pamarru nunchi matladutunnanu")
    for m in re.finditer(
        r"\b([A-Za-z][A-Za-z\s,]{1,42}?)\s+(?:lo|nundi|nunchi|nunchee|daggara|degara|gramam|ooru|mandalam)\b",
        cleaned_raw,
        re.IGNORECASE,
    ):
        cand = _clean_loc_candidate(m.group(1))
        tokens = [
            t for t in cand.split()
            if t.lower() not in _NON_LOC_WORDS and t.lower() not in _NON_CROP_STOPWORDS
        ]
        if tokens:
            # Preserve 2-word state/village names cleanly
            place = " ".join(tokens[-2:] if len(tokens) <= 3 else tokens[-2:]).strip(" .,-")
            if place and len(place) >= 2:
                collected_spans.append(CITY_ALIASES.get(place.lower(), place.title()))

    # 3. All Hindi postposition spans
    for m in re.finditer(
        r"([\u0900-\u097fA-Za-z][^\d.,!?]{1,42}?)\s*(?:में|से|के पास|गाँव)(?=\s|$|[.,?!])",
        cleaned_raw,
    ):
        cand = _clean_loc_candidate(m.group(1))
        if cand and cand.lower() not in _NON_LOC_WORDS:
            collected_spans.append(CITY_ALIASES.get(cand.lower(), cand))

    # 4. English / location cue phrases anywhere ("Naaku location Guntur", "at Chiluvuru village", "in Jaipur")
    for m in re.finditer(
        r"\b(?:in|from|at|near|location|place|area|locality|gram\s+panchayat|nagar\s+panchayat|village|town|city|district|mandal|taluk|tehsil|sub-?district)\s+(?:is\s+|of\s+)?([A-Za-z][A-Za-z0-9\s,]{1,45}?)(?=\s+(?:and|with|where|which|i|is|unna|lo|nundi|nunchi|matladutunnanu|harvest|harvested|crop)\b|[.?!]|$)",
        cleaned_raw,
        re.IGNORECASE,
    ):
        cand = _clean_loc_candidate(m.group(1))
        if cand and cand.lower() not in _NON_LOC_WORDS and cand.lower() not in _NON_CROP_STOPWORDS:
            collected_spans.append(CITY_ALIASES.get(cand.lower(), cand))

    # Prefer the most specific non-state locality span, qualified by state_hint if present!
    non_state_spans = [
        sp for sp in collected_spans
        if sp.lower() not in INDIAN_STATES_AND_UTS
    ]
    if non_state_spans:
        primary = non_state_spans[-1]
        # Strip trailing/leading state name if inside primary
        if state_hint and state_hint.lower() not in primary.lower():
            return f"{primary}, {state_hint}"
        return primary
    if collected_spans:
        return collected_spans[-1]

    # 5. Match any multi-lingual alias or offline gazetteer hub anywhere in the sentence
    for alias, canonical in CITY_ALIASES.items():
        if alias.isascii() and alias.replace(" ", "").isalpha():
            if re.search(rf"\b{re.escape(alias)}\b", lower):
                return canonical
        elif alias in lower:
            return canonical

    for entry in INDIA_LOCATION_GAZETTEER:
        city_name = str(entry["name"])
        if re.search(rf"\b{re.escape(city_name.lower())}\b", lower):
            return city_name

    # 6. Short standalone utterance like "Pedakakani", "ఒంగోలు", "Narasaraopet."
    words = [w.strip(".,?!") for w in cleaned_raw.split() if w.strip(".,?!")]
    if 1 <= len(words) <= 4 and _parse_crop_from_text(lower) is None and _parse_quantity_from_text(lower)[0] is None:
        if lower.rstrip(".,?!") not in _NON_LOC_WORDS and not any(w.isdigit() for w in words):
            return cleaned_raw.rstrip(".,?!")

    return None


def _parse_crop_from_text(lower: str) -> Optional[str]:
    """Match cataloged or plural agricultural crops cleanly using OpenEndedCropExtractor."""
    return OpenEndedCropExtractor.match_catalog_crop(lower)


_NON_CROP_STOPWORDS = {
    "harvest", "harvested", "grown", "crop", "crops", "quintal", "quintals", "qtl", "kg", "kilos",
    "kilograms", "ton", "tons", "tonnes", "in", "at", "from", "near", "my", "the", "a", "an",
    "of", "and", "to", "sell", "please", "pandinchanu", "pandinchamu", "chesanu", "unnanu", "unnaanu",
    "untunnanu", "matladutunnanu", "nundi", "nunchi", "lo", "undi", "undhi", "kavali", "today", "yesterday", "morning",
    "నేను", "నాకు", "నా", "పంట", "పండించాను", "కోశాను", "ఉన్నాను", "నుండి", "నుంచి", "దగ్గర", "లో",
    "క్వింటాళ్లు", "క్వింటాళ్ల", "క్వింటాల్", "టన్నులు", "కేజీలు", "కిలోలు", "ఉంది", "ఉన్నాయి",
    "मैंने", "मेरी", "फसल", "क्विंटल", "किलो", "में", "से", "उगाई", "है", "हैं",
}


def _extract_dynamic_crop_from_text(
    transcript: str,
    gemini_data: Optional[dict[str, Any]] = None,
) -> tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """
    Extract (normalized_crop, original_crop, variety, source_tag) via OpenEndedCropExtractor.
    """
    res = OpenEndedCropExtractor.extract(transcript, gemini_data=gemini_data)
    return (
        res["crop_normalized_name"],
        res["crop_original_name"],
        res["crop_variety"],
        res["source_tag"] if res["crop_normalized_name"] else None,
    )


def _parse_quantity_from_text(lower: str) -> tuple[Optional[float], bool]:
    """Return (quantity_quintals, unit_assumed)."""
    qty_q, _, _, assumed = OpenEndedCropExtractor.parse_quantity(lower)
    return qty_q, assumed


def _parse_harvest_hours(lower: str, override: Optional[float] = None) -> tuple[float, bool]:
    if override is not None:
        return round(override, 1), False
    hr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|hr)\s*(?:ago|back|munupu)?", lower)
    if hr_match:
        return float(hr_match.group(1)), False
    if "yesterday" in lower or "ninna" in lower or "నిన్న" in lower:
        return 18.0, False
    if "morning" in lower or "udayam" in lower or "ఉదయం" in lower:
        return 6.0, False
    return 4.0, True


def _try_gemini_extract_harvest(
    transcript: str,
    offline_mode: bool = False,
) -> Optional[dict[str, Any]]:
    settings = get_settings()
    if offline_mode or not settings.has_gemini:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = (
            "Extract structured agricultural harvest details from the farmer's Telugu/Tenglish/English/Hindi/Mixed statement. "
            "Return ONLY valid JSON with keys: "
            "crop_normalized_name (normalized English agricultural crop name such as Carrot, Cabbage, Cauliflower, Tomato, Sweet Lime, Red Chilli, Green Chilli, Paddy, Rice, Banana, Groundnut, Cotton, Mango, Guava, Beetroot, Radish, Brinjal, Okra, Pumpkin, Ridge Gourd, Snake Gourd, Capsicum, Spinach, Amaranthus, Turmeric, Coriander, Cumin, Cardamom, Tamarind, Rose, Jasmine, Marigold, Foxtail Millet, Dragon Fruit — ANY valid crop spoken; null ONLY if no crop was stated or unclear), "
            "crop_original_name (exact crop phrase spoken by the farmer in Telugu/Hindi/English/Tenglish, or null), "
            "crop_category ('Vegetable'|'Fruit'|'Grain & Cereal'|'Pulse'|'Oilseed'|'Commercial'|'Spice'|'Flowers & Horticulture'|'Horticultural Produce'|null), "
            "crop_variety (string or null), grade (string or null), "
            "quantity (number or null; convert spoken number words like ఒక/oka=1, రెండు/rendu/two/दो=2), "
            "quantity_unit ('quintals'|'kg'|'tons'|null), "
            "quantity_quintals (number or null; convert kg/కేజీలు/किलो by /100, tons/tonnes/టన్ను/టన్నులు/टन by *10), "
            "origin_name (exact spoken village, gram panchayat, hamlet, mandal, town, or city WITH state/district context if spoken — preserve ANY small village name; NEVER replace a village with only its state name or default to Guntur/Vijayawada/Tenali), "
            "harvest_hours_ago (number or null), freshness ('fresh'|'good'|'aging'|'urgent'), "
            "storage_required (boolean), urgency ('normal'|'high'|'emergency'). "
            "NEVER guess or substitute an unclear crop with Chilli or Tomato.\n\n"
            f"Statement: {transcript}"
        )
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        raw_text = (resp.text or "").strip()
        if raw_text:
            return json.loads(raw_text)
    except Exception as exc:
        logger.warning("Gemini harvest extraction failed (%s); using rule-based parser.", exc)
    return None


def extract_harvest_details(
    transcript: str,
    origin: Optional[OriginLocation] = None,
    language: str = "en",
    offline_mode: bool = False,
) -> ExtractHarvestResponse:
    """Step 1 (Pre-Confirmation): Parse spoken/typed harvest details without inventing missing essentials."""
    lower = transcript.lower()
    lang_detected = _detect_language(transcript)
    gemini_data = _try_gemini_extract_harvest(transcript, offline_mode=offline_mode)
    extractor_source = "GEMINI_STRUCTURED" if gemini_data else "RULE_BASED_FALLBACK"

    # Open-ended Crop & Quantity extraction (never invent if missing)
    crop_ext = OpenEndedCropExtractor.extract(transcript, gemini_data=gemini_data)
    crop = crop_ext["crop_normalized_name"]
    crop_original = crop_ext["crop_original_name"]
    crop_category = crop_ext["crop_category"]
    crop_variety = crop_ext["crop_variety"]
    qty_q = crop_ext["quantity_quintals"]
    raw_qty = crop_ext["quantity"]
    qty_unit = crop_ext["quantity_unit"]
    unit_assumed = crop_ext["unit_assumed"]

    # Origin resolution: prefer pre-confirmed OriginLocation with valid coords, else dynamically resolve spoken location across India
    resolved_origin = origin
    detected_city: Optional[str] = None
    if resolved_origin is None:
        detected_city = extract_spoken_location_name(transcript)
        if detected_city is None and gemini_data and gemini_data.get("origin_name"):
            detected_city = str(gemini_data["origin_name"]).strip()
        loc_info = LocationService.resolve_origin(origin_name=detected_city, offline_mode=offline_mode)
        resolved_origin = OriginLocation(**loc_info)
    elif resolved_origin.latitude == 0.0 and resolved_origin.longitude == 0.0:
        detected_city = resolved_origin.name
        loc_info = LocationService.resolve_origin(
            origin_name=resolved_origin.name,
            district=resolved_origin.district,
            state=resolved_origin.state,
            offline_mode=offline_mode,
        )
        resolved_origin = OriginLocation(**loc_info)
    else:
        detected_city = resolved_origin.name

    harvest_hours, hours_assumed = _parse_harvest_hours(lower)
    if hours_assumed and gemini_data and gemini_data.get("harvest_hours_ago") is not None:
        try:
            harvest_hours = float(gemini_data["harvest_hours_ago"])
            hours_assumed = False
        except (TypeError, ValueError):
            pass

    emergency_heat = any(
        kw in lower for kw in ("high heat", "heatwave", "emergency", "very hot", "enda", "ఉష్ణోగ్రత", "అత్యవసరం")
    )
    storage_req = any(
        kw in lower for kw in ("cold storage", "cold", "storage", "store", "కోల్డ్ స్టోరేజ్")
    ) or bool(gemini_data and gemini_data.get("storage_required"))

    urgency = "emergency" if emergency_heat else ("high" if storage_req or harvest_hours >= 18 else "normal")
    freshness = "urgent" if harvest_hours >= 24 else ("aging" if harvest_hours >= 12 else "fresh")

    missing_fields: list[str] = []
    confidence = 0.94
    if crop is None:
        missing_fields.append("crop")
        confidence -= 0.28
    if qty_q is None:
        missing_fields.append("quantity_quintals")
        confidence -= 0.28
    if origin is None and detected_city is None:
        missing_fields.append("location")
        confidence -= 0.20
    elif resolved_origin.resolution_status == "AMBIGUOUS":
        missing_fields.append("location_ambiguous")
        confidence -= 0.15
    elif resolved_origin.resolution_status == "UNRESOLVED" and detected_city is not None:
        missing_fields.append("location_unresolved")
        confidence -= 0.15
    if unit_assumed:
        confidence -= 0.06
    if hours_assumed:
        confidence -= 0.05

    crop_prof = get_crop_profile(crop, crop_original or "") if crop else None
    crop_te = str(crop_prof["name_te"]) if crop_prof else None
    qty_en = _format_quantity_display(qty_q, "en") if qty_q is not None else "an unspecified quantity"
    qty_te = _format_quantity_display(qty_q, "te") if qty_q is not None else "పేర్కొనని పరిమాణం"
    crop_en_label = crop or "an unspecified crop"
    crop_te_label = crop_te or "పేర్కొనని పంట"

    loc_parts_en = [resolved_origin.name]
    if resolved_origin.district and resolved_origin.district.lower() != resolved_origin.name.lower():
        loc_parts_en.append(f"{resolved_origin.district} district")
    if resolved_origin.state and resolved_origin.state not in resolved_origin.name:
        loc_parts_en.append(resolved_origin.state)
    loc_label = ", ".join(loc_parts_en)

    loc_te_base = CITY_TELUGU_NAMES.get(resolved_origin.name, resolved_origin.name)
    loc_te_parts = [loc_te_base]
    if resolved_origin.district and resolved_origin.district.lower() != resolved_origin.name.lower():
        loc_te_parts.append(f"{resolved_origin.district} జిల్లా")
    if resolved_origin.state:
        loc_te_parts.append(resolved_origin.state)
    loc_te_label = ", ".join(loc_te_parts)

    if "location_ambiguous" in missing_fields:
        confirmation_en = f"I found multiple places named {resolved_origin.name}. Which mandal or district is this village in?"
        confirmation_te = f"{resolved_origin.name} పేరుతో ఒకటికంటే ఎక్కువ గ్రామాలు ఉన్నాయి. ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉంది?"
    elif "location_unresolved" in missing_fields:
        confirmation_en = f"I heard '{resolved_origin.name}'. Could you please share the mandal or district for this village?"
        confirmation_te = f"మీరు చెప్పిన '{resolved_origin.name}' గ్రామం ఏ మండలం లేదా జిల్లాలో ఉందో చెప్పగలరా?"
    elif missing_fields:
        confirmation_en = f"I heard: '{transcript}'. Please share the missing details ({', '.join(missing_fields)})."
        confirmation_te = f"మీరు చెప్పినది: '{transcript}'. దయచేసి లోపించిన వివరాలను చెప్పండి."
    else:
        confirmation_en = f"You want to sell {qty_en} of {crop_en_label} in {loc_label}. Is that correct?"
        confirmation_te = f"మీరు {qty_te} {crop_te_label} పంటను {loc_te_label}లో విక్రయించాలనుకుంటున్నారు. సరియేనా?"

    extraction_status = "EXTRACTED" if not missing_fields else ("MISSING" if crop is None and qty_q is None else "PARTIAL")

    return ExtractHarvestResponse(
        transcript=transcript,
        crop=crop,
        crop_name=crop,
        crop_name_original=crop_original,
        normalized_crop_name=crop,
        crop_english=crop,
        crop_telugu=str(crop_prof["name_te"]) if crop_prof else crop_ext.get("crop_telugu"),
        crop_hindi=str(crop_prof.get("name_hi", "")) if crop_prof else crop_ext.get("crop_hindi"),
        crop_category=crop_category,
        crop_variety=crop_variety,
        crop_te=crop_te,
        quantity=raw_qty,
        quantity_unit=qty_unit,
        quantity_quintals=qty_q,
        quantity_display=_format_quantity_display(qty_q, language),
        origin=resolved_origin,
        harvest_hours_ago=harvest_hours,
        freshness=freshness,  # type: ignore[arg-type]
        variety=crop_variety or (gemini_data.get("variety") if gemini_data else None),
        grade=gemini_data.get("grade") if gemini_data else None,
        storage_required=storage_req,
        urgency=urgency,  # type: ignore[arg-type]
        language_detected=lang_detected,  # type: ignore[arg-type]
        needs_clarification=len(missing_fields) > 0,
        missing_fields=missing_fields,
        confirmation_sentence_en=confirmation_en,
        confirmation_sentence_te=confirmation_te,
        extraction_confidence=round(max(0.30, min(0.99, confidence)), 2),
        extraction_status=extraction_status,  # type: ignore[arg-type]
        extractor_source=extractor_source,  # type: ignore[arg-type]
    )


def extract_farmer_entities(
    query: str,
    harvest_hours_ago_override: Optional[float] = None,
    origin: Optional[OriginLocation] = None,
    offline_mode: bool = False,
) -> ExtractedEntities:
    """Backward-compatible structured extraction helper for direct query pipelines."""
    lower = query.lower()
    missing_or_uncertain: list[str] = []
    confidence = 0.94

    matched_crop, crop_original, crop_variety, _ = _extract_dynamic_crop_from_text(query)
    if matched_crop is None:
        matched_crop = "Tomato"
        crop_original = matched_crop
        missing_or_uncertain.append("Crop not explicitly recognized; defaulted to Tomato.")
        confidence -= 0.20

    resolved_origin = origin
    if resolved_origin is None:
        matched_city = extract_spoken_location_name(query)
        if matched_city is None:
            missing_or_uncertain.append("Origin location was not specified.")
            confidence -= 0.25
        loc_info = LocationService.resolve_origin(origin_name=matched_city, offline_mode=offline_mode)
        resolved_origin = OriginLocation(**loc_info)
        if resolved_origin.resolution_status == "UNRESOLVED" and matched_city is not None:
            missing_or_uncertain.append(f"Could not geocode '{matched_city}' to coordinates.")
            confidence -= 0.20
    elif resolved_origin.latitude == 0.0 and resolved_origin.longitude == 0.0:
        loc_info = LocationService.resolve_origin(
            origin_name=resolved_origin.name,
            district=resolved_origin.district,
            state=resolved_origin.state,
            offline_mode=offline_mode,
        )
        resolved_origin = OriginLocation(**loc_info)

    quantity_quintals, unit_assumed = _parse_quantity_from_text(lower)
    if unit_assumed:
        missing_or_uncertain.append("Unit omitted for quantity; assumed quintals.")
        confidence -= 0.06
    if quantity_quintals is None or quantity_quintals <= 0:
        quantity_quintals = 25.0
        missing_or_uncertain.append("Harvest quantity not specified; assumed 25 quintals.")
        confidence -= 0.15

    harvest_hours_ago, hours_assumed = _parse_harvest_hours(lower, override=harvest_hours_ago_override)
    if hours_assumed:
        missing_or_uncertain.append("Exact harvest time not mentioned; assumed 4 hours ago.")
        confidence -= 0.05

    emergency_heat = any(
        kw in lower for kw in ("high heat", "heatwave", "emergency", "very hot", "enda", "ఉష్ణోగ్రత", "అత్యవసరం")
    )
    storage_req = any(kw in lower for kw in ("cold storage", "cold", "storage", "store", "కోల్డ్ స్టోరేజ్"))
    intent = "emergency_spoilage" if emergency_heat else ("cold_storage" if storage_req else "sell_best_mandi")

    profile = get_crop_profile(matched_crop, crop_original or matched_crop)
    return ExtractedEntities(
        crop=matched_crop,
        crop_name=matched_crop,
        crop_name_original=crop_original or matched_crop,
        normalized_crop_name=matched_crop,
        crop_category=str(profile.get("crop_category") or profile.get("category") or ""),
        crop_variety=crop_variety,
        crop_te=str(profile["name_te"]),
        crop_hi=str(profile.get("name_hi") or ""),
        quantity_quintals=round(quantity_quintals, 2),
        origin_city=resolved_origin.name,
        origin_city_te=CITY_TELUGU_NAMES.get(resolved_origin.name, resolved_origin.name),
        origin_district=resolved_origin.district,
        origin_state=resolved_origin.state,
        latitude=resolved_origin.latitude,
        longitude=resolved_origin.longitude,
        harvest_hours_ago=round(harvest_hours_ago, 1),
        storage_required=storage_req,
        intent=intent,  # type: ignore[arg-type]
        emergency_heat=emergency_heat,
        language_detected=_detect_language(query),  # type: ignore[arg-type]
        extraction_confidence=round(max(0.35, min(0.99, confidence)), 2),
        missing_or_uncertain_data=missing_or_uncertain,
    )


def check_spoilage_risk(
    crop: str,
    origin_city: str,
    harvest_hours_ago: float,
    latitude: float = 16.2428,
    longitude: float = 80.6400,
    offline_mode: bool = False,
    emergency_heat: bool = False,
) -> WeatherSpoilageInfo:
    """Step 3: Fetch weather for origin coordinates and compute crop-specific spoilage risk."""
    weather = WeatherService.get_weather(
        origin_city,
        lat=latitude,
        lon=longitude,
        offline_mode=offline_mode,
        emergency_heat=emergency_heat,
    )
    temp_c = float(weather["temperature_c"])
    humidity_pct = float(weather["humidity_pct"])
    rain_prob = float(weather.get("rain_probability_pct", 15.0))

    profile = get_crop_profile(crop)
    base_life = float(profile["base_shelf_life_hours"])
    heat_sens = float(profile["heat_sensitivity"])
    hum_sens = float(profile["humidity_sensitivity"])

    heat_factor = 1.0 + max(0.0, temp_c - 25.0) * 0.04 * heat_sens
    humidity_factor = 1.0 + max(0.0, humidity_pct - 60.0) * 0.01 * hum_sens

    effective_total_hours = max(4.0, base_life / (heat_factor * humidity_factor))
    remaining_hours = max(1.0, effective_total_hours - harvest_hours_ago)
    safe_transit_window = round(min(remaining_hours, remaining_hours * 0.55), 1)

    exposure_ratio = (harvest_hours_ago + 1.5) / effective_total_hours
    spoilage_risk_pct = round(min(92.0, max(2.5, exposure_ratio * 100.0)), 1)

    if spoilage_risk_pct >= 45.0 or (temp_c >= 38.0 and remaining_hours <= 12.0):
        risk_level = "High"
        adv_en = f"High heat ({temp_c}°C) puts your {crop} at high spoilage risk. Prefer nearby sale or pre-cooled cold storage immediately."
        adv_te = f"అధిక ఉష్ణోగ్రత ({temp_c}°C) వల్ల మీ {profile['name_te']} త్వరగా చెడిపోయే అవకాశం ఉంది. దగ్గరలో అమ్మడం లేదా కోల్డ్ స్టోరేజ్ ఉత్తమం."
    elif spoilage_risk_pct >= 14.0 or temp_c >= 33.5:
        risk_level = "Medium"
        adv_en = f"Your {crop} is fresh, but warm weather ({temp_c}°C) can reduce quality during long travel. Selling sooner is recommended."
        adv_te = f"మీ {profile['name_te']} తాజాగా ఉంది, కానీ ఎండ ({temp_c}°C) వల్ల దూర ప్రయాణంలో నాణ్యత తగ్గవచ్చు. త్వరగా అమ్మడం మంచిది."
    else:
        risk_level = "Low"
        adv_en = f"Weather ({temp_c}°C) is favorable for transporting your {crop} with minimal spoilage."
        adv_te = f"ప్రస్తుత వాతావరణం ({temp_c}°C) మీ {profile['name_te']} రవాణాకు అనుకూలంగా ఉంది."

    return WeatherSpoilageInfo(
        city=str(weather["city"]),
        temperature_c=temp_c,
        humidity_pct=humidity_pct,
        rain_probability_pct=rain_prob,
        weather_condition=str(weather["weather_condition"]),
        heat_index_note=adv_en,
        advisory_en=adv_en,
        advisory_te=adv_te,
        shelf_life_total_hours=round(effective_total_hours, 1),
        shelf_life_remaining_hours=round(remaining_hours, 1),
        safe_transit_window_hours=safe_transit_window,
        spoilage_risk_pct=spoilage_risk_pct,
        spoilage_risk_level=risk_level,  # type: ignore[arg-type]
        data_source=weather["data_source"],
        last_updated=str(weather["last_updated"]),
    )


def assign_vehicle_for_quantity(
    quantity_quintals: float,
    option_type: str = "mandi",
    destination_city: str = "Guntur",
    origin_lat: float = 16.2428,
    origin_lng: float = 80.6400,
    reveal_phone: bool = False,
) -> VehicleAssignment:
    """Match nearby available driver and vehicle tier by load weight."""
    return DriverService.match_driver(
        quantity_quintals=quantity_quintals,
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        option_type=option_type,
        destination_city=destination_city,
        reveal_phone=reveal_phone,
    )


def fetch_mandi_and_transport_data(
    crop: str,
    origin_city: str,
    quantity_quintals: float,
    latitude: float = 16.2428,
    longitude: float = 80.6400,
    origin_state: str = "",
    max_radius_km: int = 250,
    farmer_price_overrides: Optional[dict[str, float]] = None,
    offline_mode: bool = False,
) -> dict[str, Any]:
    """Step 2 & 4: Discover nearby crop-eligible markets across India, fetch prices, and compute OSRM routes."""
    discovery = MarketDiscoveryService.discover_nearby_markets(
        lat=latitude,
        lon=longitude,
        crop=crop,
        max_radius_km=max_radius_km,
    )
    live_records = MandiPriceService.fetch_live_agmarknet_records(
        crop=crop,
        state=origin_state or None,
        offline_mode=offline_mode,
    )
    vehicle = assign_vehicle_for_quantity(quantity_quintals)

    hubs_payload: list[dict[str, Any]] = []
    for mkt in discovery["markets"]:
        route = RoutingService.get_route(
            origin_lat=latitude,
            origin_lng=longitude,
            dest_lat=float(mkt["lat"]),
            dest_lng=float(mkt["lng"]),
            origin_name=origin_city,
            market_id=str(mkt["market_id"]),
            offline_mode=offline_mode,
        )
        price_info = MandiPriceService.get_market_price(
            mkt,
            crop=crop,
            live_records=live_records,
            farmer_price_overrides=farmer_price_overrides,
        )
        hubs_payload.append(
            {
                "option_id": mkt["market_id"],
                "name": mkt["name"],
                "name_te": mkt["name_te"],
                "option_type": mkt["option_type"],
                "city": mkt["city"],
                "district": mkt.get("district", ""),
                "state": mkt.get("state", ""),
                "coordinates": {"lat": mkt["lat"], "lng": mkt["lng"]},
                "distance_km": route["distance_km"],
                "straight_line_km": route["straight_line_km"],
                "road_distance_available": route["road_distance_available"],
                "distance_basis": route["distance_basis"],
                "transit_hours": route["transit_hours"],
                "distance_source": route["distance_source"],
                "route_geometry": route["geometry"],
                "rate_per_quintal": price_info["modal_price"],
                "price_date": price_info["price_date"],
                "variety": price_info["variety"],
                "price_source": price_info["price_source"],
                "price_status_label": price_info["price_status_label"],
                "last_updated": price_info["last_updated"],
            }
        )

    return {
        "crop": crop,
        "origin_city": origin_city,
        "search_radius_used_km": discovery["search_radius_used_km"],
        "radius_progression": discovery["radius_progression"],
        "transport_rate_per_km": vehicle.transport_rate_per_km,
        "vehicle_type": vehicle.vehicle_type,
        "hubs": hubs_payload,
    }


def optimize_net_profit(
    crop: str,
    quantity_quintals: float,
    origin_city: str,
    harvest_hours_ago: float,
    spoilage_info: WeatherSpoilageInfo,
    market_data: dict[str, Any],
    missing_or_uncertain: Optional[list[str]] = None,
) -> tuple[list[RouteOption], list[RouteOption], RecommendationSummary]:
    """Step 5: Compute Net Estimated Profit = Gross - Transport - Handling - Spoilage - Other Costs."""
    profile = get_crop_profile(crop)
    transport_rate_per_km = float(market_data["transport_rate_per_km"])
    effective_shelf_life = max(4.0, spoilage_info.shelf_life_total_hours)

    cs_fee_per_q = float(profile["cold_storage_fee_per_quintal"])
    if crop == "Tomato":
        cs_fee_per_q = 165.0

    evaluated: list[RouteOption] = []
    unavailable: list[RouteOption] = []

    for hub in market_data["hubs"]:
        option_id = str(hub["option_id"])
        option_type = str(hub["option_type"])
        distance_km = float(hub["distance_km"])
        transit_hours = float(hub["transit_hours"])
        rate_per_q = hub["rate_per_quintal"]
        coords = hub["coordinates"]

        transport_cost = round(max(120.0, distance_km * transport_rate_per_km), 2) if distance_km > 0 else 0.0
        # Keep exact Distance * Rate when >= 120 so formula matches cleanly; only floor micro-trips < 3km with < 1q
        if quantity_quintals >= 1.0:
            transport_cost = round(distance_km * transport_rate_per_km, 2)

        handling_cost = round(max(40.0, 35.0 * quantity_quintals), 2)

        if rate_per_q is None:
            unavailable.append(
                RouteOption(
                    option_id=option_id,
                    name=str(hub["name"]),
                    name_te=str(hub["name_te"]),
                    option_type=option_type,  # type: ignore[arg-type]
                    city=str(hub["city"]),
                    district=str(hub.get("district", "")),
                    state=str(hub.get("state", "")),
                    distance_km=distance_km,
                    straight_line_km=float(hub.get("straight_line_km", distance_km)),
                    road_distance_available=bool(hub.get("road_distance_available", False)),
                    distance_basis=str(hub.get("distance_basis", "STRAIGHT_LINE_ROAD_ESTIMATE")),
                    transit_hours=transit_hours,
                    rate_per_quintal=0.0,
                    price_date=hub.get("price_date"),
                    variety=hub.get("variety"),
                    price_status_label="Price Unavailable",
                    gross_revenue_inr=0.0,
                    transport_rate_per_km=transport_rate_per_km,
                    transport_cost_inr=transport_cost,
                    handling_cost_inr=handling_cost,
                    cold_storage_cost_inr=0.0,
                    other_costs_inr=0.0,
                    storage_holding_days=0,
                    spoilage_loss_pct=0.0,
                    spoilage_loss_inr=0.0,
                    net_profit_inr=0.0,
                    profit_per_quintal_inr=0.0,
                    rank=99,
                    is_recommended=False,
                    reason_tag="Price Unavailable",
                    reason_tag_te="ధర అందుబాటులో లేదు",
                    price_source="UNAVAILABLE",
                    distance_source=hub["distance_source"],
                    last_updated=str(hub["last_updated"]),
                    coordinates=Coordinates(lat=float(coords["lat"]), lng=float(coords["lng"])),
                    route_geometry=hub.get("route_geometry", []),
                )
            )
            continue

        rate_val = float(rate_per_q)
        gross_revenue = round(rate_val * quantity_quintals, 2)

        if option_type == "cold_storage":
            cold_storage_cost = round(cs_fee_per_q * quantity_quintals, 2)
            holding_days = int(profile["cold_storage_holding_days"])
            spoilage_pct = round(
                min(12.0, float(profile["cold_storage_spoilage_pct"]) + (transit_hours * 0.6)),
                1,
            )
            reason_tag = f"Cold-Chain Hold ({holding_days}d)"
            reason_tag_te = f"కోల్డ్ స్టోరేజ్ ({holding_days} రోజులు)"
        else:
            cold_storage_cost = 0.0
            holding_days = 0
            ambient_hours = harvest_hours_ago + transit_hours + 1.5
            raw_loss_pct = (ambient_hours / effective_shelf_life) * 22.0
            if spoilage_info.spoilage_risk_level == "High":
                raw_loss_pct = max(raw_loss_pct, 18.0 + transit_hours * 11.5)
            spoilage_pct = round(min(36.0, max(1.5, raw_loss_pct)), 1)
            reason_tag = "Direct Mandi Sale"
            reason_tag_te = "నేరుగా మండి అమ్మకం"

        spoilage_loss_inr = round(gross_revenue * (spoilage_pct / 100.0), 2)
        other_costs = cold_storage_cost
        net_profit = round(gross_revenue - transport_cost - handling_cost - spoilage_loss_inr - other_costs, 2)
        profit_per_q = round(net_profit / quantity_quintals, 2)

        evaluated.append(
            RouteOption(
                option_id=option_id,
                name=str(hub["name"]),
                name_te=str(hub["name_te"]),
                option_type=option_type,  # type: ignore[arg-type]
                city=str(hub["city"]),
                district=str(hub.get("district", "")),
                state=str(hub.get("state", "")),
                distance_km=distance_km,
                straight_line_km=float(hub.get("straight_line_km", distance_km)),
                road_distance_available=bool(hub.get("road_distance_available", False)),
                distance_basis=str(hub.get("distance_basis", "REGIONAL_ROAD_ESTIMATE")),
                transit_hours=transit_hours,
                rate_per_quintal=rate_val,
                price_date=hub.get("price_date"),
                variety=hub.get("variety"),
                price_status_label=str(hub.get("price_status_label", "Simulated Baseline")),
                gross_revenue_inr=gross_revenue,
                transport_rate_per_km=transport_rate_per_km,
                transport_cost_inr=transport_cost,
                handling_cost_inr=handling_cost,
                cold_storage_cost_inr=cold_storage_cost,
                other_costs_inr=other_costs,
                storage_holding_days=holding_days,
                spoilage_loss_pct=spoilage_pct,
                spoilage_loss_inr=spoilage_loss_inr,
                net_profit_inr=net_profit,
                profit_per_quintal_inr=profit_per_q,
                rank=1,
                is_recommended=False,
                reason_tag=reason_tag,
                reason_tag_te=reason_tag_te,
                price_source=hub["price_source"],
                distance_source=hub["distance_source"],
                last_updated=str(hub["last_updated"]),
                coordinates=Coordinates(lat=float(coords["lat"]), lng=float(coords["lng"])),
                route_geometry=hub.get("route_geometry", []),
            )
        )

    if not evaluated and unavailable:
        unavailable.sort(key=lambda item: item.distance_km)
        best = unavailable[0]
        best.rank = 1
        best.is_recommended = True
        crop_te = str(profile["name_te"])
        qty_en = _format_quantity_display(quantity_quintals, "en")
        qty_te = _format_quantity_display(quantity_quintals, "te")
        msg_en = (
            f"Verified live or baseline mandi prices for your {qty_en} of {crop} are currently unavailable. "
            f"The nearest agricultural market is {best.name} ({best.distance_km} km, estimated transport ₹{best.transport_cost_inr:,.0f}). "
            f"Please enter or state an expected local rate per quintal to compute net profit."
        )
        msg_te = (
            f"మీ {qty_te} {crop_te} పంటకు ప్రస్తుతం ధృవీకరించిన మార్కెట్ ధర అందుబాటులో లేదు. "
            f"దగ్గరలోని {best.name_te} ({best.distance_km} కి.మీ) కు అంచనా రవాణా ఖర్చు ₹{best.transport_cost_inr:,.0f}."
        )
        msg_hi = (
            f"आपकी {crop} फसल का सत्यापित मंडी भाव अभी उपलब्ध नहीं है। "
            f"नजदीकी मंडी {best.name} ({best.distance_km} किमी) का अनुमानित परिवहन खर्च ₹{best.transport_cost_inr:,.0f} है।"
        )
        summary = RecommendationSummary(
            recommended_option_id=best.option_id,
            recommended_name=best.name,
            recommended_name_te=best.name_te,
            recommended_type=best.option_type,
            net_profit_inr=0.0,
            profit_per_quintal_inr=0.0,
            second_best_name=unavailable[1].name if len(unavailable) > 1 else best.name,
            second_best_net_profit_inr=0.0,
            net_profit_advantage_inr=0.0,
            spoilage_avoided_inr=0.0,
            spoilage_avoided_pct=0.0,
            confidence_score=45,
            confidence_label="Low",
            explanation_en=msg_en,
            explanation_te=msg_te,
            explanation_hi=msg_hi,
            spoken_summary_en=msg_en,
            spoken_summary_te=msg_te,
            spoken_summary_hi=msg_hi,
            spoken_full_en=msg_en,
            spoken_full_te=msg_te,
            spoken_full_hi=msg_hi,
            assumptions_en=["Unlisted regional crop — live/baseline market rate unavailable."],
            assumptions_te=["ఈ ప్రాంతీయ పంట ధర ప్రస్తుతం అందుబాటులో లేదు."],
            missing_or_uncertain_data=[f"Market price unavailable for regional crop: {crop}"],
            awaiting_farmer_approval=True,
        )
        return unavailable, unavailable, summary

    evaluated.sort(key=lambda item: item.net_profit_inr, reverse=True)
    for idx, item in enumerate(evaluated, start=1):
        item.rank = idx
        item.is_recommended = idx == 1

    best = evaluated[0]
    second = evaluated[1] if len(evaluated) > 1 else evaluated[0]
    worst_spoilage = max(evaluated, key=lambda o: o.spoilage_loss_inr)
    spoilage_avoided_inr = round(max(0.0, worst_spoilage.spoilage_loss_inr - best.spoilage_loss_inr), 2)
    spoilage_avoided_pct = round(max(0.0, worst_spoilage.spoilage_loss_pct - best.spoilage_loss_pct), 1)
    advantage = round(best.net_profit_inr - second.net_profit_inr, 2)

    missing_list = list(missing_or_uncertain or [])
    if any(opt.price_source == "SIMULATED" for opt in evaluated):
        missing_list.append("Mandi prices use regional baseline estimates (no live AGMARKNET key configured).")
    if spoilage_info.data_source == "SIMULATED":
        missing_list.append("Weather uses regional baseline data (no live OpenWeatherMap key configured).")
    if any(not opt.road_distance_available for opt in evaluated):
        missing_list.append("Road distance uses straight-line road estimate (live OSRM unavailable/offline).")

    conf_score = 92 - (len(missing_list) * 5)
    conf_score = max(55, min(96, conf_score))
    conf_label = "High" if conf_score >= 80 else ("Moderate" if conf_score >= 65 else "Low")

    crop_te = profile["name_te"]
    qty_en = _format_quantity_display(quantity_quintals, "en")
    qty_te = _format_quantity_display(quantity_quintals, "te")

    if best.option_type == "cold_storage":
        expl_en = (
            f"Based on available prices and spoilage risk, storing {qty_en} of {crop} at {best.name} "
            f"may give the highest estimated net profit of ₹{best.net_profit_inr:,.0f} "
            f"(₹{advantage:,.0f} more than {second.name})."
        )
        expl_te = (
            f"అందుబాటులో ఉన్న ధరలు మరియు పంట చెడిపోయే ప్రమాదాన్ని బట్టి, మీ {qty_te} {crop_te} ను "
            f"{best.name_te} లో నిల్వ చేస్తే దాదాపు ₹{best.net_profit_inr:,.0f} గరిష్ట నికర లాభం వచ్చే అవకాశం ఉంది "
            f"({second.name_te} కంటే ₹{advantage:,.0f} ఎక్కువ)."
        )
    else:
        expl_en = (
            f"Based on available market prices and estimated transport costs, selling your {qty_en} of {crop} "
            f"at {best.name} ({best.distance_km} km) may give you the highest estimated net profit of "
            f"₹{best.net_profit_inr:,.0f} (₹{advantage:,.0f} more than {second.name})."
        )
        expl_te = (
            f"అందుబాటులో ఉన్న మార్కెట్ ధరలు మరియు రవాణా ఖర్చులను బట్టి, మీ {qty_te} {crop_te} ను "
            f"{best.name_te} ({best.distance_km} కి.మీ) లో అమ్మితే దాదాపు ₹{best.net_profit_inr:,.0f} "
            f"నికర లాభం వచ్చే అవకాశం ఉంది ({second.name_te} కంటే ₹{advantage:,.0f} ఎక్కువ)."
        )

    assumptions_en = [
        f"Transport estimated at ₹{transport_rate_per_km:g}/km ({market_data['vehicle_type']}); confirm final carrier quote before dispatch.",
        f"Loading/unloading handling estimated at ₹{best.handling_cost_inr:,.0f}.",
        "Profit figures are estimates based on modal/baseline mandi rates and are not guaranteed.",
    ]
    assumptions_te = [
        f"రవాణా ఖర్చు కి.మీకు ₹{transport_rate_per_km:g} ({market_data['vehicle_type']}) అంచనా; బుకింగ్ ముందు నిర్ధారించుకోండి.",
        f"లోడింగ్ మరియు అన్‌లోడింగ్ ఖర్చు దాదాపు ₹{best.handling_cost_inr:,.0f} గా లెక్కించబడింది.",
        "ఇవి అందుబాటులో ఉన్న ధరల ఆధారంగా అంచనా వేసిన లాభాలు మాత్రమే.",
    ]

    crop_hi = str(profile.get("name_hi", crop))
    qty_hi = _format_quantity_display(quantity_quintals, "hi")
    expl_hi = (
        f"उपलब्ध बाजार भाव और परिवहन खर्च के आधार पर, {best.name} ({best.distance_km} किमी) "
        f"में बेचने पर आपको लगभग ₹{best.net_profit_inr:,.0f} शुद्ध लाभ मिलने की संभावना है "
        f"({second.name} की तुलना में ₹{advantage:,.0f} अधिक)।"
    )
    spoken_en = (
        f"{best.name} looks like the best option for your crop. "
        f"After transportation and other expenses, you may earn about ₹{best.net_profit_inr:,.0f}."
    )
    spoken_te = (
        f"మీ పంటకు {best.name_te} మంచి ఎంపికగా కనిపిస్తోంది. "
        f"రవాణా ఖర్చులు తీసివేసిన తర్వాత మీకు సుమారు ₹{best.net_profit_inr:,.0f} మిగిలే అవకాశం ఉంది."
    )
    spoken_hi = (
        f"आपकी {crop_hi} की फसल के लिए {best.name} सबसे अच्छा विकल्प है। "
        f"परिवहन खर्च के बाद आपको लगभग ₹{best.net_profit_inr:,.0f} मिलने की संभावना है।"
    )
    other_cost_total = round(best.handling_cost_inr + best.spoilage_loss_inr + best.other_costs_inr)
    spoken_full_en = (
        f"The market with the highest estimated net profit for your {qty_en} of {crop} is {best.name}. "
        f"The market rate is ₹{best.rate_per_quintal:,.0f} per quintal. "
        f"Expected gross revenue is ₹{best.gross_revenue_inr:,.0f}. "
        f"Estimated transport cost is ₹{best.transport_cost_inr:,.0f}, and other expenses are ₹{other_cost_total:,.0f}. "
        f"Your estimated net profit is ₹{best.net_profit_inr:,.0f}, which is ₹{advantage:,.0f} more than {second.name}."
    )
    spoken_full_te = (
        f"మీ {qty_te} {crop_te} పంటకు అత్యధిక అంచనా నికర లాభం వచ్చే మార్కెట్ {best.name_te}. "
        f"అక్కడ క్వింటాల్ ధర ₹{best.rate_per_quintal:,.0f} రూపాయలు. "
        f"మొత్తం అంచనా ఆదాయం ₹{best.gross_revenue_inr:,.0f} రూపాయలు. "
        f"రవాణా ఖర్చు ₹{best.transport_cost_inr:,.0f} రూపాయలు. "
        f"ఇతర ఖర్చులు ₹{other_cost_total:,.0f} రూపాయలు. "
        f"మీకు వచ్చే అంచనా నికర లాభం ₹{best.net_profit_inr:,.0f} రూపాయలు. "
        f"ఇది {second.name_te} కంటే ₹{advantage:,.0f} రూపాయలు ఎక్కువ లాభం ఇస్తుంది."
    )
    spoken_full_hi = (
        f"आपकी {qty_hi} {crop_hi} के लिए सबसे अधिक अनुमानित शुद्ध लाभ देने वाली मंडी {best.name} है। "
        f"यहाँ भाव ₹{best.rate_per_quintal:,.0f} प्रति क्विंटल है। "
        f"अनुमानित कुल आय ₹{best.gross_revenue_inr:,.0f} रुपये। "
        f"परिवहन खर्च ₹{best.transport_cost_inr:,.0f} रुपये। "
        f"अन्य खर्च ₹{other_cost_total:,.0f} रुपये। "
        f"आपका अनुमानित शुद्ध लाभ ₹{best.net_profit_inr:,.0f} रुपये है, जो {second.name} से ₹{advantage:,.0f} अधिक है।"
    )

    summary = RecommendationSummary(
        recommended_option_id=best.option_id,
        recommended_name=best.name,
        recommended_name_te=best.name_te,
        recommended_type=best.option_type,
        net_profit_inr=best.net_profit_inr,
        profit_per_quintal_inr=best.profit_per_quintal_inr,
        second_best_name=second.name,
        second_best_net_profit_inr=second.net_profit_inr,
        net_profit_advantage_inr=advantage,
        spoilage_avoided_inr=spoilage_avoided_inr,
        spoilage_avoided_pct=spoilage_avoided_pct,
        confidence_score=conf_score,
        confidence_label=conf_label,  # type: ignore[arg-type]
        explanation_en=expl_en,
        explanation_te=expl_te,
        explanation_hi=expl_hi,
        spoken_summary_en=spoken_en,
        spoken_summary_te=spoken_te,
        spoken_summary_hi=spoken_hi,
        spoken_full_en=spoken_full_en,
        spoken_full_te=spoken_full_te,
        spoken_full_hi=spoken_full_hi,
        assumptions_en=assumptions_en,
        assumptions_te=assumptions_te,
        missing_or_uncertain_data=missing_list,
        awaiting_farmer_approval=True,
    )
    return evaluated, unavailable, summary


def _try_gemini_tool_orchestration(
    entities: ExtractedEntities,
    origin: OriginLocation,
    max_radius_km: int,
    farmer_price_overrides: dict[str, float],
    offline_mode: bool,
) -> Optional[dict[str, Any]]:
    """Run Gemini structured tool calling across India when GEMINI_API_KEY is configured."""
    settings = get_settings()
    if offline_mode or not settings.has_gemini:
        return None

    try:
        from google import genai
        from google.genai import types
    except Exception as exc:
        logger.warning("google-genai SDK import failed (%s); falling back.", exc)
        return None

    client = genai.Client(api_key=settings.gemini_api_key)

    tool_declarations = types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="discover_nearby_markets_tool",
                description="Step 2: Discover nearby crop-eligible mandis & cold storage hubs across India and get road routes & prices.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "crop": types.Schema(type=types.Type.STRING),
                        "latitude": types.Schema(type=types.Type.NUMBER),
                        "longitude": types.Schema(type=types.Type.NUMBER),
                    },
                    required=["crop", "latitude", "longitude"],
                ),
            ),
            types.FunctionDeclaration(
                name="check_spoilage_risk_tool",
                description="Step 3: Fetch weather at origin coordinates and compute crop spoilage risk.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "crop": types.Schema(type=types.Type.STRING),
                        "origin_city": types.Schema(type=types.Type.STRING),
                        "harvest_hours_ago": types.Schema(type=types.Type.NUMBER),
                    },
                    required=["crop", "origin_city", "harvest_hours_ago"],
                ),
            ),
            types.FunctionDeclaration(
                name="optimize_net_profit_tool",
                description="Step 5: Compute exact net estimated profit for all eligible markets and rank them.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "crop": types.Schema(type=types.Type.STRING),
                        "quantity_quintals": types.Schema(type=types.Type.NUMBER),
                    },
                    required=["crop", "quantity_quintals"],
                ),
            ),
        ]
    )

    state: dict[str, Any] = {}
    trace: list[ToolTraceStep] = [
        ToolTraceStep(
            step_number=1,
            tool_name="extract_harvest_details",
            title="Confirmed Harvest Details",
            title_te="నిర్ధారించిన పంట వివరాలు",
            status="completed",
            data_source="LIVE",
            timestamp=utc_now_iso(),
            duration_ms=2,
            input_summary=f"Origin: {origin.name}, {origin.state}",
            output_summary=f"{entities.crop} | {_format_quantity_display(entities.quantity_quintals)} | {entities.harvest_hours_ago}h ago",
        )
    ]

    system_prompt = (
        "You are KisanRoute AI, an autonomous post-harvest logistics optimizer for Indian farmers. "
        "Execute the 3 remaining tools in order: 1) discover_nearby_markets_tool, 2) check_spoilage_risk_tool, "
        "3) optimize_net_profit_tool. Never invent numbers. After all tools succeed, respond with JSON containing "
        "'explanation_en' and 'explanation_te' in simple, farmer-friendly wording emphasizing 'estimated profit'."
    )

    contents: list[Any] = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=(
                        f"Confirmed harvest: crop={entities.crop}, quantity_quintals={entities.quantity_quintals}, "
                        f"origin={origin.name} ({origin.latitude}, {origin.longitude}), "
                        f"harvest_hours_ago={entities.harvest_hours_ago}"
                    )
                )
            ],
        )
    ]

    try:
        for _turn in range(6):
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[tool_declarations],
                    temperature=0.1,
                ),
            )

            candidate = resp.candidates[0] if resp.candidates else None
            if not candidate or not candidate.content:
                break

            contents.append(candidate.content)
            function_calls = [p.function_call for p in candidate.content.parts if p.function_call]

            if not function_calls:
                state["gemini_final_text"] = "".join(p.text or "" for p in candidate.content.parts).strip()
                break

            response_parts: list[types.Part] = []
            for fc in function_calls:
                t0 = time.perf_counter()
                name = fc.name

                if name == "discover_nearby_markets_tool":
                    mkt = fetch_mandi_and_transport_data(
                        crop=entities.crop,
                        origin_city=origin.name,
                        quantity_quintals=entities.quantity_quintals,
                        latitude=origin.latitude,
                        longitude=origin.longitude,
                        origin_state=origin.state,
                        max_radius_km=max_radius_km,
                        farmer_price_overrides=farmer_price_overrides,
                        offline_mode=offline_mode,
                    )
                    state["market_data"] = mkt
                    out_payload = {
                        "search_radius_used_km": mkt["search_radius_used_km"],
                        "markets_count": len(mkt["hubs"]),
                        "vehicle_type": mkt["vehicle_type"],
                    }
                    src = mkt["hubs"][0]["price_source"] if mkt["hubs"] else "SIMULATED"
                    trace.append(
                        ToolTraceStep(
                            step_number=len(trace) + 1,
                            tool_name="discover_nearby_markets_and_routes",
                            title="Dynamic Market Discovery & OSRM Routing",
                            title_te="దగ్గరలోని మార్కెట్లు & రహదారి దూరం",
                            status="completed" if src == "LIVE" else "fallback",
                            data_source=src,
                            timestamp=utc_now_iso(),
                            duration_ms=max(2, int((time.perf_counter() - t0) * 1000)),
                            input_summary=f"Radius <= {max_radius_km}km around ({origin.latitude:.3f}, {origin.longitude:.3f})",
                            output_summary=f"Found {len(mkt['hubs'])} {entities.crop} markets within {mkt['search_radius_used_km']} km",
                        )
                    )
                elif name == "check_spoilage_risk_tool":
                    sp = check_spoilage_risk(
                        crop=entities.crop,
                        origin_city=origin.name,
                        harvest_hours_ago=entities.harvest_hours_ago,
                        latitude=origin.latitude,
                        longitude=origin.longitude,
                        offline_mode=offline_mode,
                        emergency_heat=entities.emergency_heat,
                    )
                    state["spoilage"] = sp
                    out_payload = sp.model_dump()
                    trace.append(
                        ToolTraceStep(
                            step_number=len(trace) + 1,
                            tool_name="check_spoilage_risk",
                            title="Weather & Spoilage Risk Check",
                            title_te="వాతావరణ & పంట నష్టం అంచనా",
                            status="completed" if sp.data_source == "LIVE" else "fallback",
                            data_source=sp.data_source,
                            timestamp=utc_now_iso(),
                            duration_ms=max(2, int((time.perf_counter() - t0) * 1000)),
                            input_summary=f"{origin.name}, {entities.crop}, {entities.harvest_hours_ago}h ago",
                            output_summary=f"{sp.temperature_c}°C, {sp.humidity_pct}% RH | Risk={sp.spoilage_risk_level}",
                        )
                    )
                elif name == "optimize_net_profit_tool":
                    sp = state.get("spoilage") or check_spoilage_risk(
                        entities.crop, origin.name, entities.harvest_hours_ago,
                        origin.latitude, origin.longitude, offline_mode, entities.emergency_heat
                    )
                    mkt = state.get("market_data") or fetch_mandi_and_transport_data(
                        entities.crop, origin.name, entities.quantity_quintals,
                        origin.latitude, origin.longitude, origin.state, max_radius_km,
                        farmer_price_overrides, offline_mode
                    )
                    options, unavail, rec = optimize_net_profit(
                        crop=entities.crop,
                        quantity_quintals=entities.quantity_quintals,
                        origin_city=origin.name,
                        harvest_hours_ago=entities.harvest_hours_ago,
                        spoilage_info=sp,
                        market_data=mkt,
                        missing_or_uncertain=entities.missing_or_uncertain_data,
                    )
                    state["options"] = options
                    state["unavailable"] = unavail
                    state["recommendation"] = rec
                    out_payload = {"recommended": rec.model_dump()}
                    trace.append(
                        ToolTraceStep(
                            step_number=len(trace) + 1,
                            tool_name="optimize_net_profit",
                            title="Dynamic Net-Profit Optimizer",
                            title_te="నికర లాభ గణన & సిఫార్సు",
                            status="completed",
                            data_source="LIVE",
                            timestamp=utc_now_iso(),
                            duration_ms=max(2, int((time.perf_counter() - t0) * 1000)),
                            input_summary=f"Compared {len(options)} priced markets",
                            output_summary=f"#1 {rec.recommended_name} -> Est. Net ₹{rec.net_profit_inr:,.0f}",
                        )
                    )
                else:
                    out_payload = {"error": f"Unknown tool {name}"}

                response_parts.append(
                    types.Part.from_function_response(name=name, response={"result": out_payload})
                )

            contents.append(types.Content(role="user", parts=response_parts))

        if all(k in state for k in ("spoilage", "market_data", "options", "recommendation")):
            final_text = state.get("gemini_final_text", "")
            if final_text:
                json_match = re.search(r"\{.*\}", final_text, re.DOTALL)
                if json_match:
                    try:
                        parsed = json.loads(json_match.group(0))
                        if parsed.get("explanation_en"):
                            state["recommendation"].explanation_en = str(parsed["explanation_en"])
                        if parsed.get("explanation_te"):
                            state["recommendation"].explanation_te = str(parsed["explanation_te"])
                    except Exception:
                        pass
            state["trace"] = trace
            return state
    except Exception as exc:
        logger.warning("Gemini tool orchestration failed (%s); falling back.", exc)

    return None


def run_agentic_pipeline(
    query: str = "",
    harvest_hours_ago_override: Optional[float] = None,
    offline_mode: bool = False,
    request: Optional[AnalyzeRouteRequest] = None,
) -> AnalyzeRouteResponse:
    """Execute the complete Pan-India post-harvest logistics agent pipeline."""
    analysis_id = f"AN-{uuid.uuid4().hex[:8].upper()}"
    active_query = query or (request.transcript if request else None) or (request.query if request else None) or ""
    max_radius = request.max_radius_km if request else 250
    farmer_overrides = request.farmer_price_overrides if request else {}

    t0 = time.perf_counter()
    if request and request.crop and request.quantity_quintals and request.origin:
        # Use confirmed structured inputs directly from Screen 3
        loc_info = LocationService.resolve_origin(
            origin_name=request.origin.name,
            latitude=request.origin.latitude,
            longitude=request.origin.longitude,
            district=request.origin.district,
            state=request.origin.state,
            offline_mode=offline_mode,
        )
        origin = OriginLocation(**loc_info)
        crop_name = OpenEndedCropExtractor.normalize_crop_token(request.crop)
        profile = get_crop_profile(crop_name, request.crop)
        hrs = request.harvest_hours_ago if request.harvest_hours_ago is not None else (harvest_hours_ago_override or 4.0)
        emergency_heat = request.urgency == "emergency" or ("high heat" in active_query.lower())
        entities = ExtractedEntities(
            crop=crop_name,
            crop_name=crop_name,
            crop_name_original=request.crop,
            normalized_crop_name=crop_name,
            crop_category=str(profile.get("crop_category") or profile.get("category") or ""),
            crop_variety=request.variety,
            crop_te=str(profile["name_te"]),
            crop_hi=str(profile.get("name_hi") or ""),
            quantity_quintals=round(float(request.quantity_quintals), 2),
            origin_city=origin.name,
            origin_city_te=CITY_TELUGU_NAMES.get(origin.name, origin.name),
            origin_district=origin.district,
            origin_state=origin.state,
            latitude=origin.latitude,
            longitude=origin.longitude,
            harvest_hours_ago=round(float(hrs), 1),
            freshness=request.freshness or "fresh",
            variety=request.variety,
            grade=request.grade,
            storage_required=request.storage_required,
            intent="emergency_spoilage" if emergency_heat else ("cold_storage" if request.storage_required else "sell_best_mandi"),
            emergency_heat=emergency_heat,
            language_detected="Telugu" if request.language == "te" else _detect_language(active_query),  # type: ignore[arg-type]
            extraction_confidence=0.98,
            missing_or_uncertain_data=[],
        )
    else:
        entities = extract_farmer_entities(
            active_query,
            harvest_hours_ago_override=harvest_hours_ago_override,
            origin=request.origin if request else None,
            offline_mode=offline_mode,
        )
        loc_full = LocationService.resolve_origin(
            origin_name=entities.origin_city,
            latitude=entities.latitude if entities.latitude != 0.0 else None,
            longitude=entities.longitude if entities.longitude != 0.0 else None,
            district=entities.origin_district,
            state=entities.origin_state,
            offline_mode=offline_mode,
        )
        origin = OriginLocation(**loc_full)

    if origin.latitude == 0.0 and origin.longitude == 0.0:
        raise ValueError(
            f"Location '{origin.name}' could not be resolved to coordinates in India. Please provide the village/town with district and state."
        )

    gemini_result = _try_gemini_tool_orchestration(
        entities=entities,
        origin=origin,
        max_radius_km=max_radius,
        farmer_price_overrides=farmer_overrides,
        offline_mode=offline_mode,
    )

    if gemini_result is not None:
        spoilage: WeatherSpoilageInfo = gemini_result["spoilage"]
        market_data: dict[str, Any] = gemini_result["market_data"]
        options: list[RouteOption] = gemini_result["options"]
        unavailable: list[RouteOption] = gemini_result["unavailable"]
        recommendation: RecommendationSummary = gemini_result["recommendation"]
        trace: list[ToolTraceStep] = gemini_result["trace"]
        orchestrator_mode = "GEMINI_TOOL_CALLING"
    else:
        orchestrator_mode = "DETERMINISTIC_FALLBACK"
        qty_display = _format_quantity_display(entities.quantity_quintals)
        trace = [
            ToolTraceStep(
                step_number=1,
                tool_name="extract_harvest_details",
                title="Vernacular Harvest Understanding",
                title_te="రైతు పంట వివరాల విశ్లేషణ",
                status="completed",
                data_source="SIMULATED",
                timestamp=utc_now_iso(),
                duration_ms=max(3, int((time.perf_counter() - t0) * 1000)),
                input_summary=f'Origin: {origin.name}, {origin.state} | Query: "{active_query[:45]}"',
                output_summary=f"Crop: {entities.crop} | Qty: {qty_display} | Harvested: {entities.harvest_hours_ago}h ago",
            )
        ]

        t1 = time.perf_counter()
        spoilage = check_spoilage_risk(
            crop=entities.crop,
            origin_city=origin.name,
            harvest_hours_ago=entities.harvest_hours_ago,
            latitude=origin.latitude,
            longitude=origin.longitude,
            offline_mode=offline_mode,
            emergency_heat=entities.emergency_heat,
        )
        trace.append(
            ToolTraceStep(
                step_number=2,
                tool_name="check_spoilage_risk",
                title="Weather & Spoilage Risk Check",
                title_te="వాతావరణ & పంట నష్టం అంచనా",
                status="completed" if spoilage.data_source == "LIVE" else "fallback",
                data_source=spoilage.data_source,
                timestamp=utc_now_iso(),
                duration_ms=max(4, int((time.perf_counter() - t1) * 1000)),
                input_summary=f"Coords ({origin.latitude:.3f}, {origin.longitude:.3f}) | Crop: {entities.crop}",
                output_summary=f"{spoilage.temperature_c}°C, {spoilage.humidity_pct}% RH | Safe Window: {spoilage.safe_transit_window_hours}h | Risk: {spoilage.spoilage_risk_level}",
            )
        )

        t2 = time.perf_counter()
        market_data = fetch_mandi_and_transport_data(
            crop=entities.crop,
            origin_city=origin.name,
            quantity_quintals=entities.quantity_quintals,
            latitude=origin.latitude,
            longitude=origin.longitude,
            origin_state=origin.state,
            max_radius_km=max_radius,
            farmer_price_overrides=farmer_overrides,
            offline_mode=offline_mode,
        )
        price_src = market_data["hubs"][0]["price_source"] if market_data["hubs"] else "SIMULATED"
        dist_src = market_data["hubs"][0]["distance_source"] if market_data["hubs"] else "SIMULATED"
        trace.append(
            ToolTraceStep(
                step_number=3,
                tool_name="discover_markets_and_calculate_routes",
                title="Pan-India Market Discovery & OSRM Routing",
                title_te="దగ్గరలోని మార్కెట్ల అన్వేషణ & రవాణా దూరం",
                status="completed" if (price_src == "LIVE" or dist_src == "LIVE") else "fallback",
                data_source=dist_src if dist_src == "LIVE" else price_src,
                timestamp=utc_now_iso(),
                duration_ms=max(5, int((time.perf_counter() - t2) * 1000)),
                input_summary=f"Searched {entities.crop} markets around {origin.name} (radius {market_data['search_radius_used_km']} km)",
                output_summary=f"Found {len(market_data['hubs'])} eligible markets | Vehicle: {market_data['vehicle_type']} (₹{market_data['transport_rate_per_km']}/km)",
            )
        )

        t3 = time.perf_counter()
        options, unavailable, recommendation = optimize_net_profit(
            crop=entities.crop,
            quantity_quintals=entities.quantity_quintals,
            origin_city=origin.name,
            harvest_hours_ago=entities.harvest_hours_ago,
            spoilage_info=spoilage,
            market_data=market_data,
            missing_or_uncertain=entities.missing_or_uncertain_data,
        )
        trace.append(
            ToolTraceStep(
                step_number=4,
                tool_name="optimize_net_profit",
                title="Net Estimated Profit Comparison",
                title_te="నికర లాభ పోలిక & సిఫార్సు",
                status="completed",
                data_source="SIMULATED" if price_src == "SIMULATED" else "LIVE",
                timestamp=utc_now_iso(),
                duration_ms=max(4, int((time.perf_counter() - t3) * 1000)),
                input_summary=f"Ranked {len(options)} priced markets after transport, handling, spoilage & storage",
                output_summary=f"#1 {recommendation.recommended_name}: Est. Net ₹{recommendation.net_profit_inr:,.0f} (+₹{recommendation.net_profit_advantage_inr:,.0f} vs #2)",
            )
        )

    best_opt = options[0]
    suggested_vehicle = assign_vehicle_for_quantity(
        entities.quantity_quintals,
        option_type=best_opt.option_type,
        destination_city=best_opt.city,
        origin_lat=origin.latitude,
        origin_lng=origin.longitude,
        reveal_phone=False,
    )

    farmer_progress = [
        FarmerProgressStep(step=1, label_en="Understanding your crop.", label_te="మీ పంట వివరాలను పరిశీలిస్తున్నాము."),
        FarmerProgressStep(step=2, label_en="Finding nearby markets.", label_te="దగ్గరలోని మార్కెట్లను వెతుకుతున్నాము."),
        FarmerProgressStep(step=3, label_en="Checking market prices.", label_te="మార్కెట్ ధరలను పరిశీలిస్తున్నాము."),
        FarmerProgressStep(step=4, label_en="Checking weather and transport.", label_te="వాతావరణం మరియు రవాణా ఖర్చులను చూస్తున్నాము."),
        FarmerProgressStep(step=5, label_en="Comparing your possible profit.", label_te="మీకు వచ్చే లాభాన్ని పోల్చుతున్నాము."),
        FarmerProgressStep(step=6, label_en="Preparing your recommendation.", label_te="మీకు మంచి సూచనను సిద్ధం చేస్తున్నాము."),
    ]

    return AnalyzeRouteResponse(
        analysis_id=analysis_id,
        orchestrator_mode=orchestrator_mode,  # type: ignore[arg-type]
        query=active_query,
        origin=origin,
        search_radius_used_km=int(market_data["search_radius_used_km"]),
        radius_progression=market_data["radius_progression"],
        entities=entities,
        weather_spoilage=spoilage,
        options=options,
        unavailable_price_markets=unavailable,
        recommendation=recommendation,
        suggested_vehicle=suggested_vehicle,
        farmer_progress_steps=farmer_progress,
        agent_trace=trace,
        generated_at=utc_now_iso(),
    )
