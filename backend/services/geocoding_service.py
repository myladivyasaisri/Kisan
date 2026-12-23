"""
Universal All-India Location Parser & Pluggable Geocoding Architecture
Covers all 28 States & 8 Union Territories via GoI LGD, OpenStreetMap Nominatim, Photon, and Indic transliteration.
"""

from abc import ABC, abstractmethod
import csv
from difflib import SequenceMatcher
import json
import logging
from pathlib import Path
import re
import time
from threading import Lock
from typing import Any, Optional
import unicodedata

from config import get_settings
from data.india_mandis import INDIA_LOCATION_GAZETTEER
from services.utils import TTLCache, haversine_km, http_get_with_retry, utc_now_iso

logger = logging.getLogger("kisanroute.geocoding")

_search_cache = TTLCache(ttl_seconds=3600)
_reverse_cache = TTLCache(ttl_seconds=3600)
_lgd_cache = TTLCache(ttl_seconds=86400)
_rate_lock = Lock()
_last_nominatim_call = 0.0

# Complete Official 28 States & 8 Union Territories of India (English, Telugu, Hindi + LGD State Code)
INDIAN_STATES_AND_UTS: dict[str, str] = {
    # 28 States
    "andhra pradesh": "Andhra Pradesh", "ap": "Andhra Pradesh", "ఆంధ్రప్రదేశ్": "Andhra Pradesh", "ఆంధ్ర ప్రదేశ్": "Andhra Pradesh", "आंध्र प्रदेश": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh", "అరుణాచల్ ప్రదేశ్": "Arunachal Pradesh", "अरुणाचल प्रदेश": "Arunachal Pradesh",
    "assam": "Assam", "అస్సాం": "Assam", "असम": "Assam",
    "bihar": "Bihar", "బీహార్": "Bihar", "बिहार": "Bihar",
    "chhattisgarh": "Chhattisgarh", "ఛత్తీస్‌గఢ్": "Chhattisgarh", "छत्तीसगढ़": "Chhattisgarh",
    "goa": "Goa", "గోవా": "Goa", "गोवा": "Goa",
    "gujarat": "Gujarat", "గుజరాత్": "Gujarat", "गुजरात": "Gujarat",
    "haryana": "Haryana", "హర్యానా": "Haryana", "हरियाणा": "Haryana",
    "himachal pradesh": "Himachal Pradesh", "హిమాచల్ ప్రదేశ్": "Himachal Pradesh", "हिमाचल प्रदेश": "Himachal Pradesh",
    "jharkhand": "Jharkhand", "జార్ఖండ్": "Jharkhand", "झारखंड": "Jharkhand",
    "karnataka": "Karnataka", "కర్ణాటక": "Karnataka", "कर्नाटक": "Karnataka",
    "kerala": "Kerala", "కేరళ": "Kerala", "केरल": "Kerala",
    "madhya pradesh": "Madhya Pradesh", "mp": "Madhya Pradesh", "మధ్యప్రదేశ్": "Madhya Pradesh", "मध्य प्रदेश": "Madhya Pradesh",
    "maharashtra": "Maharashtra", "మహారాష్ట్ర": "Maharashtra", "महाराष्ट्र": "Maharashtra",
    "manipur": "Manipur", "మణిపూర్": "Manipur", "मणिपुर": "Manipur",
    "meghalaya": "Meghalaya", "మేఘాలయ": "Meghalaya", "मेघालय": "Meghalaya",
    "mizoram": "Mizoram", "మిజోరం": "Mizoram", "मिजोरम": "Mizoram",
    "nagaland": "Nagaland", "నాగాలాండ్": "Nagaland", "नागालैंड": "Nagaland",
    "odisha": "Odisha", "orissa": "Odisha", "ఒడిశా": "Odisha", "ओडिशा": "Odisha",
    "punjab": "Punjab", "పంజాబ్": "Punjab", "पंजाब": "Punjab",
    "rajasthan": "Rajasthan", "రాజస్థాన్": "Rajasthan", "राजस्थान": "Rajasthan",
    "sikkim": "Sikkim", "సిక్కిం": "Sikkim", "सिक्किम": "Sikkim",
    "tamil nadu": "Tamil Nadu", "tamilnadu": "Tamil Nadu", "tn": "Tamil Nadu", "తమిళనాడు": "Tamil Nadu", "तमिलनाडु": "Tamil Nadu",
    "telangana": "Telangana", "ts": "Telangana", "తెలంగాణ": "Telangana", "तेलंगाना": "Telangana",
    "tripura": "Tripura", "త్రిపుర": "Tripura", "त्रिपुरा": "Tripura",
    "uttar pradesh": "Uttar Pradesh", "up": "Uttar Pradesh", "ఉత్తరప్రదేశ్": "Uttar Pradesh", "उत्तर प्रदेश": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand", "ఉత్తరాఖండ్": "Uttarakhand", "उत्तराखंड": "Uttarakhand",
    "west bengal": "West Bengal", "wb": "West Bengal", "పశ్చిమ బెంగాల్": "West Bengal", "पश्चिम बंगाल": "West Bengal",
    # 8 Union Territories
    "andaman and nicobar islands": "Andaman and Nicobar Islands", "andaman": "Andaman and Nicobar Islands", "అండమాన్ నికోబార్": "Andaman and Nicobar Islands",
    "chandigarh": "Chandigarh", "చండీగఢ్": "Chandigarh", "चंडीगढ़": "Chandigarh",
    "dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu", "daman": "Dadra and Nagar Haveli and Daman and Diu", "dadra": "Dadra and Nagar Haveli and Daman and Diu",
    "delhi": "Delhi", "new delhi": "Delhi", "న్యూఢిల్లీ": "Delhi", "ఢిల్లీ": "Delhi", "दिल्ली": "Delhi", "नई दिल्ली": "Delhi",
    "jammu and kashmir": "Jammu and Kashmir", "kashmir": "Jammu and Kashmir", "జమ్మూ కాశ్మీర్": "Jammu and Kashmir", "जम्मू और कश्मीर": "Jammu and Kashmir",
    "ladakh": "Ladakh", "లడఖ్": "Ladakh", "लद्दाख": "Ladakh",
    "lakshadweep": "Lakshadweep", "లక్షద్వీప్": "Lakshadweep", "लक्षद्वीप": "Lakshadweep",
    "puducherry": "Puducherry", "pondicherry": "Puducherry", "పుదుచ్చేరి": "Puducherry", "పుదుచ్చెరి": "Puducherry", "पुदुचेरी": "Puducherry",
}

_TELUGU_VOWELS = {
    "అ": "a", "ఆ": "aa", "ఇ": "i", "ఈ": "ee", "ఉ": "u", "ఊ": "oo", "ఋ": "ru",
    "ఎ": "e", "ఏ": "e", "ఐ": "ai", "ఒ": "o", "ఓ": "o", "ఔ": "au",
}
_TELUGU_MATRAS = {
    "ా": "a", "ి": "i", "ీ": "ee", "ు": "u", "ూ": "oo", "ృ": "ru",
    "ె": "e", "ే": "e", "ై": "ai", "ొ": "o", "ో": "o", "ౌ": "au",
    "ం": "m", "ః": "h", "్": "",
}
_TELUGU_CONSONANTS = {
    "క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "ng",
    "చ": "ch", "ఛ": "chh", "జ": "j", "ఝ": "jh", "ఞ": "ny",
    "ట": "t", "ఠ": "th", "డ": "d", "ఢ": "dh", "ణ": "n",
    "త": "t", "థ": "th", "ద": "d", "ధ": "dh", "న": "n",
    "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh", "మ": "m",
    "య": "y", "ర": "r", "ల": "l", "వ": "v", "శ": "sh",
    "ష": "sh", "స": "s", "హ": "h", "ళ": "l", "క్ష": "ksh", "ఱ": "r",
}
_ANUSVARA_N_FOLLOWERS = set("కఖగఘఙచఛజఝఞటఠడఢణతథదధనరలవశషసహ")
_HINDI_MAP = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "्": "", "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "च": "ch", "छ": "chh",
    "ज": "j", "झ": "jh", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th",
    "द": "d", "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y",
    "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ड़": "d",
}
_REGIONAL_SPELLING_HINTS = {
    "మంగళగిరి": "Mangalagiri",
    "అమరావతి": "Amaravati",
    "కొచ్చి": "Kochi",
    "జైపూర్": "Jaipur",
    "కోల్కతా": "Kolkata",
    "గౌహతి": "Guwahati",
    "గువాహటి": "Guwahati",
    "లక్నో": "Lucknow",
    "లఖనౌ": "Lucknow",
    "ఒంగోలు": "Ongole",
    "కర్నూలు": "Kurnool",
    "బాపట్ల": "Bapatla",
    "నరసరావుపేట": "Narasaraopet",
    "రాజమండ్రి": "Rajahmundry",
    "మచిలీపట్నం": "Machilipatnam",
    "అనంతపురం": "Anantapur",
    "కడప": "Kadapa",
    "శ్రీకాకుళం": "Srikakulam",
    "విజయనగరం": "Vizianagaram",
    "తాడేపల్లిగూడెం": "Tadepalligudem",
    "ఏలూరు": "Eluru",
    "తిరుపతి": "Tirupati",
    "నెల్లూరు": "Nellore",
    "చీరాల": "Chirala",
    "వరంగల్": "Warangal",
    "కరీంనగర్": "Karimnagar",
    "నిజామాబాద్": "Nizamabad",
    "మహబూబ్ నగర్": "Mahabubnagar",
    "నల్గొండ": "Nalgonda",
    "హైదరాబాద్": "Hyderabad",
    "ఖమ్మం": "Khammam",
    "కోయంబత్తూరు": "Coimbatore",
    "మధురై": "Madurai",
    "చెన్నై": "Chennai",
    "బెంగళూరు": "Bengaluru",
    "మైసూరు": "Mysuru",
    "కోల్హాపూర్": "Kolhapur",
    "నాగపూర్": "Nagpur",
    "పుణె": "Pune",
    "ముంబై": "Mumbai",
    "నాసిక్": "Nashik",
    "గుంటూరు": "Guntur",
    "విజయవాడ": "Vijayawada",
    "తెనాలి": "Tenali",
    "मंगलगिरि": "Mangalagiri",
    "अमरावती": "Amaravati",
    "जयपुर": "Jaipur",
    "कोलकाता": "Kolkata",
    "कोच्चि": "Kochi",
    "गुवाहाटी": "Guwahati",
    "लखनऊ": "Lucknow",
    "हैदराबाद": "Hyderabad",
    "चेन्नई": "Chennai",
    "बेंगलुरु": "Bengaluru",
    "नासिक": "Nashik",
    "नागपुर": "Nagpur",
    "पुणे": "Pune",
    "मुंबई": "Mumbai",
    "कोयंबटूर": "Coimbatore",
    "वारंगल": "Warangal",
    "गुंटूर": "Guntur",
    "तेनाली": "Tenali",
    "विजयवाड़ा": "Vijayawada",
    "ओंगोल": "Ongole",
    "कुरनूल": "Kurnool",
}

_LOC_FILLER_PREFIX_RE = re.compile(
    r"^(?:నేను|నాకు|మా|మన|nenu|naaku|nen|nenu\s+|location|place|area|i\s+am|i\s+live|live|living|calling|speaking|from|in|at|near|of|मैं|हम|मेरा|मैंने|हमने)\s+",
    re.IGNORECASE,
)
_LOC_FILLER_SUFFIX_RE = re.compile(
    r"\s+(?:లో|నుండి|నుంచి|దగ్గర|వద్ద|ఉన్నాను|ఉంటున్నాను|మాట్లాడుతున్నాను|lo|nundi|nunchi|nunchee|daggara|degara|unnanu|unnaanu|untunnanu|matladutunnanu|speaking|calling|harvest|harvested|में|से|के पास)\b.*$",
    re.IGNORECASE,
)


def transliterate_indic_place(text: str) -> str:
    """Convert any Telugu or Hindi place name into a clean searchable Latin string (with anusvara & ZWJ handling)."""
    cleaned = unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "").strip()
    lower = cleaned.lower()
    if lower in _REGIONAL_SPELLING_HINTS:
        return _REGIONAL_SPELLING_HINTS[lower]

    has_te = any("\u0c00" <= ch <= "\u0c7f" for ch in cleaned)
    has_hi = any("\u0900" <= ch <= "\u097f" for ch in cleaned)
    if not (has_te or has_hi):
        return cleaned

    chars = list(cleaned)
    out: list[str] = []
    cmap = _TELUGU_CONSONANTS if has_te else _HINDI_MAP
    vmap = _TELUGU_VOWELS if has_te else _HINDI_MAP
    mmap = _TELUGU_MATRAS if has_te else _HINDI_MAP

    i = 0
    while i < len(chars):
        ch = chars[i]
        if ch in cmap and has_te:
            out.append(cmap[ch])
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            if nxt in mmap:
                if nxt == "ం":
                    after = chars[i + 2] if i + 2 < len(chars) else ""
                    out.append("a")
                    out.append("n" if after in _ANUSVARA_N_FOLLOWERS else "m")
                elif nxt != "్":
                    out.append(mmap[nxt])
                i += 2
                continue
            if i + 1 < len(chars) and chars[i + 1] not in (" ", ",", "."):
                out.append("a")
        elif ch in mmap and has_hi:
            out.append(mmap[ch])
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            if ch not in ("ा", "ि", "ी", "ु", "ू", "े", "ै", "ो", "ौ", "ं", "ँ", "्", "अ", "आ", "इ", "ई", "उ", "ऊ", "ए", "ऐ", "ओ", "औ"):
                if nxt not in ("ा", "ि", "ी", "ु", "ू", "े", "ै", "ो", "ौ", "्") and i + 1 < len(chars) and nxt not in (" ", ","):
                    out.append("a")
        elif ch in vmap:
            out.append(vmap[ch])
        else:
            out.append(ch)
        i += 1
    res = re.sub(r"\s+", " ", "".join(out)).strip()
    return res


def _build_transliteration_variants(cleaned: str) -> list[str]:
    """Generate clean spelling & transliteration variants for any Indian place name."""
    norm_cleaned = unicodedata.normalize("NFC", cleaned).replace("\u200c", "").replace("\u200d", "").strip()
    variants: list[str] = [norm_cleaned]
    latin = transliterate_indic_place(norm_cleaned)
    if latin and latin.lower() != norm_cleaned.lower():
        variants.append(latin)
        if latin.lower().endswith("u") and len(latin) > 4:
            variants.append(latin[:-1])
        if latin.lower().endswith("ooru") and len(latin) > 6:
            variants.append(latin[:-4] + "uru")
            variants.append(latin[:-4] + "oor")
        if "oo" in latin.lower():
            variants.append(re.sub(r"oo", "u", latin, flags=re.IGNORECASE))
    if "," in norm_cleaned:
        first_part, rest = [p.strip() for p in norm_cleaned.split(",", 1)]
        if first_part:
            t_first = transliterate_indic_place(first_part)
            t_rest = transliterate_indic_place(rest)
            combo = f"{t_first}, {t_rest}".strip(", ")
            for cand in (combo, first_part, t_first):
                if cand and cand.lower() not in {v.lower() for v in variants}:
                    variants.append(cand)
    return list(dict.fromkeys(v for v in variants if v))


def parse_location_hierarchy_text(raw_text: str) -> dict[str, str]:
    """Separate a spoken phrase into smallest locality/village/town vs mandal/district/state qualifiers."""
    text = unicodedata.normalize("NFC", raw_text).replace("\u200c", "").replace("\u200d", "").strip()
    detected_state = ""
    detected_district = ""
    detected_mandal = ""

    lower = text.lower()
    for state_key, state_canon in sorted(INDIAN_STATES_AND_UTS.items(), key=lambda x: len(x[0]), reverse=True):
        if len(state_key) <= 3:
            if re.search(rf"\b{re.escape(state_key)}\b", lower):
                detected_state = state_canon
                break
        elif state_key in lower:
            detected_state = state_canon
            break

    dist_m = re.search(r"([A-Za-z\u0c00-\u0c7f\u0900-\u097f\s]{2,28}?)\s+(?:district|dist\.?|జిల్లా|जिला)\b", text, re.IGNORECASE)
    if dist_m:
        detected_district = _LOC_FILLER_PREFIX_RE.sub("", dist_m.group(1)).strip(" ,.-")

    mandal_m = re.search(r"([A-Za-z\u0c00-\u0c7f\u0900-\u097f\s]{2,28}?)\s+(?:mandal|mandalam|taluk|tehsil|sub-?district|block|మండలం|తాలూకా|मंडल|तहसील)\b", text, re.IGNORECASE)
    if mandal_m:
        detected_mandal = _LOC_FILLER_PREFIX_RE.sub("", mandal_m.group(1)).strip(" ,.-")

    focused = re.sub(r"^(?:nenu|nen|naaku|నేను|నాకు|मैं|मैंने)\s+", "", text, flags=re.IGNORECASE).strip()
    if detected_state:
        state_alts = "|".join(re.escape(k) for k, v in INDIAN_STATES_AND_UTS.items() if v == detected_state)
        focused = re.sub(
            rf"^(?:{re.escape(detected_state)}|{state_alts})\s*(?:లో|లోపల|lo|mein|में|in|,)?\s*",
            "",
            focused,
            flags=re.IGNORECASE,
        ).strip()
    focused = _LOC_FILLER_PREFIX_RE.sub("", focused).strip()
    focused = _LOC_FILLER_SUFFIX_RE.sub("", focused).strip(" ,.!?")

    primary_locality = focused
    if "," in focused:
        parts = [p.strip() for p in focused.split(",") if p.strip()]
        if parts:
            primary_locality = parts[0]

    if not primary_locality:
        primary_locality = detected_district or detected_mandal or detected_state or text

    return {
        "primary_locality": primary_locality,
        "mandal": detected_mandal,
        "district": detected_district,
        "state": detected_state,
    }


def _respect_nominatim_rate_limit() -> None:
    """Enforce >= 1.05s between public Nominatim requests per OSM usage policy."""
    global _last_nominatim_call
    with _rate_lock:
        now = time.monotonic()
        elapsed = now - _last_nominatim_call
        if elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        _last_nominatim_call = time.monotonic()


def _normalize_nominatim_item(item: dict[str, Any], original_query: str) -> dict[str, Any]:
    addr = item.get("address", {}) or {}
    village_or_locality = str(
        addr.get("village")
        or addr.get("hamlet")
        or addr.get("suburb")
        or addr.get("neighbourhood")
        or addr.get("locality")
        or ""
    )
    gram_panchayat = str(
        addr.get("gram_panchayat")
        or addr.get("village")
        or addr.get("hamlet")
        or ""
    )
    town_or_city = str(addr.get("town") or addr.get("city") or addr.get("municipality") or "")
    mandal_or_taluk = str(addr.get("subdistrict") or addr.get("county") or "")
    primary_name = (
        village_or_locality
        or town_or_city
        or mandal_or_taluk
        or item.get("name")
        or original_query
    )
    district = str(addr.get("state_district") or addr.get("county") or addr.get("city") or "").replace(" District", "").strip()
    state = str(addr.get("state") or "")
    postcode = str(addr.get("postcode") or "")
    place_type = str(item.get("type") or item.get("addresstype") or "place")
    return {
        "original_query": original_query,
        "original_spoken_location": original_query,
        "normalized_location": str(primary_name),
        "name": str(primary_name),
        "village_or_locality": village_or_locality,
        "gram_panchayat": gram_panchayat,
        "town_or_city": town_or_city,
        "mandal_or_taluk": mandal_or_taluk,
        "sub_district": mandal_or_taluk,
        "display_name": str(item.get("display_name") or f"{primary_name}, {district}, {state}".strip(", ")),
        "latitude": round(float(item["lat"]), 6),
        "longitude": round(float(item["lon"]), 6),
        "district": district,
        "state": state,
        "postcode": postcode,
        "country": "India",
        "place_type": place_type,
        "confidence": min(0.98, round(0.75 + float(item.get("importance") or 0.15) * 0.2, 2)),
        "provider": "nominatim",
        "geocoding_provider": "nominatim",
        "resolution_status": "RESOLVED",
        "geocoding_status": "RESOLVED",
        "resolved_at": utc_now_iso(),
        "source": "LIVE",
        "attribution": "© OpenStreetMap contributors (Nominatim)",
    }


def _normalize_photon_feature(feat: dict[str, Any], original_query: str) -> Optional[dict[str, Any]]:
    props = feat.get("properties", {}) or {}
    coords = (feat.get("geometry") or {}).get("coordinates") or []
    if len(coords) < 2:
        return None
    lon, lat = float(coords[0]), float(coords[1])
    cc = str(props.get("countrycode") or "").upper()
    if cc and cc != "IN":
        return None
    if not (6.0 <= lat <= 37.8 and 67.5 <= lon <= 97.6):
        return None
    name = str(props.get("name") or props.get("city") or props.get("county") or original_query)
    osm_val = str(props.get("osm_value") or "place")
    district = str(props.get("county") or props.get("district") or "").replace(" District", "").strip()
    state = str(props.get("state") or "")
    sub_dist = str(props.get("county") or "")
    is_village_like = osm_val in ("village", "hamlet", "suburb", "locality", "quarter")
    return {
        "original_query": original_query,
        "original_spoken_location": original_query,
        "normalized_location": name,
        "name": name,
        "village_or_locality": name if is_village_like else "",
        "gram_panchayat": name if osm_val in ("village", "hamlet") else "",
        "town_or_city": str(props.get("city") or (name if osm_val in ("town", "city") else "")),
        "mandal_or_taluk": sub_dist,
        "sub_district": sub_dist,
        "display_name": ", ".join([p for p in [name, district, state, "India"] if p]),
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "district": district,
        "state": state,
        "postcode": str(props.get("postcode") or ""),
        "country": "India",
        "place_type": osm_val,
        "confidence": 0.84,
        "provider": "photon",
        "geocoding_provider": "photon",
        "resolution_status": "RESOLVED",
        "geocoding_status": "RESOLVED",
        "resolved_at": utc_now_iso(),
        "source": "LIVE",
        "attribution": "© OpenStreetMap contributors / Photon",
    }


def _is_ambiguous_result_set(results: list[dict[str, Any]], query: str) -> bool:
    """Detect if the same village/town name matches >=2 genuinely distinct Indian regions (>15km apart)."""
    if len(results) < 2 or "," in query:
        return False
    top_name = str(results[0].get("name", "")).lower()
    lat0 = float(results[0].get("latitude", 0.0))
    lon0 = float(results[0].get("longitude", 0.0))
    matching = [
        r for r in results[:5]
        if str(r.get("name", "")).lower() == top_name and (r.get("district") or r.get("state"))
    ]
    distinct_regions = {
        (
            str(r.get("mandal_or_taluk", "")).lower(),
            str(r.get("district", "")).lower(),
            str(r.get("state", "")).lower(),
        )
        for r in matching
        if r.get("district")
    }
    if len(distinct_regions) < 2:
        return False
    return any(
        haversine_km(lat0, lon0, float(r.get("latitude", lat0)), float(r.get("longitude", lon0))) > 15.0
        for r in matching[1:]
    )


_SETTLEMENT_REJECT_TYPES = {
    "state", "country", "continent", "courthouse", "bank", "police", "school",
    "hospital", "restaurant", "hotel", "commercial", "station", "secondary", "residential",
}


def _filter_state_only_noise(
    results: list[dict[str, Any]],
    expected_locality: str,
) -> list[dict[str, Any]]:
    """Never substitute a bare state centroid or unrelated POI when the farmer asked for a specific village."""
    loc_low = expected_locality.strip().lower()
    if not loc_low or loc_low in INDIAN_STATES_AND_UTS:
        return results
    latin_loc_low = transliterate_indic_place(expected_locality).strip().lower()
    targets = {t for t in (loc_low, latin_loc_low) if t}

    specific = []
    for r in results:
        r_name_low = str(r.get("name", "")).strip().lower()
        p_type = str(r.get("place_type", "")).lower()
        if p_type in _SETTLEMENT_REJECT_TYPES:
            continue
        if r_name_low in INDIAN_STATES_AND_UTS and loc_low not in r_name_low:
            continue
        candidate_fields = {
            r_name_low,
            str(r.get("village_or_locality", "")).strip().lower(),
            str(r.get("town_or_city", "")).strip().lower(),
        }
        has_match = any(
            (tgt in cf or cf in tgt or SequenceMatcher(None, tgt, cf).ratio() >= 0.55)
            for tgt in targets
            for cf in candidate_fields
            if cf
        )
        if has_match:
            specific.append(r)
    return specific


# ===================== Pluggable Geocoding Provider Abstraction =====================


class BaseGeocodingProvider(ABC):
    """Abstract interface allowing seamless switching or stacking of All-India geocoding providers."""

    provider_id: str = "base"

    @abstractmethod
    def search(
        self,
        variants: list[str],
        original_query: str,
        primary_locality: str,
        limit: int,
        timeout: float,
    ) -> list[dict[str, Any]]:
        """Execute forward geocoding and return normalized Indian place records."""


class LgdDirectoryProvider(BaseGeocodingProvider):
    """
    Official Government of India Local Government Directory (LGD) adapter.
    Supports live data.gov.in LGD dataset (when DATA_GOV_API_KEY + LGD_RESOURCE_ID are configured)
    or an administrator-provided local LGD JSON/CSV export via LGD_DATA_PATH.
    """

    provider_id = "lgd_india"

    @classmethod
    def _load_local_lgd_records(cls, path_str: str) -> list[dict[str, Any]]:
        cached = _lgd_cache.get(f"local:{path_str}")
        if cached is not None:
            return cached
        p = Path(path_str)
        if not p.exists():
            return []
        rows: list[dict[str, Any]] = []
        try:
            if p.suffix.lower() == ".json":
                raw = json.loads(p.read_text(encoding="utf-8"))
                rows = raw if isinstance(raw, list) else raw.get("records", [])
            elif p.suffix.lower() == ".csv":
                with p.open("r", encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
        except Exception as exc:
            logger.warning("Failed to read LGD_DATA_PATH=%s: %s", path_str, exc)
            return []
        _lgd_cache.set(f"local:{path_str}", rows)
        return rows

    def search(
        self,
        variants: list[str],
        original_query: str,
        primary_locality: str,
        limit: int,
        timeout: float,
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        target_low = transliterate_indic_place(primary_locality).lower()

        # 1. Local LGD JSON/CSV export when supplied (must include lat/lng or enrich with OSM)
        if settings.lgd_data_path.strip():
            rows = self._load_local_lgd_records(settings.lgd_data_path.strip())
            matches: list[dict[str, Any]] = []
            for row in rows:
                vname = str(row.get("village_name") or row.get("localbody_name") or row.get("name") or "").strip()
                if not vname:
                    continue
                if vname.lower() == target_low or (len(target_low) >= 4 and target_low in vname.lower()):
                    lat = float(row.get("latitude") or row.get("lat") or 0.0)
                    lng = float(row.get("longitude") or row.get("lng") or 0.0)
                    if lat == 0.0 and lng == 0.0:
                        continue
                    gp = str(row.get("gram_panchayat") or vname)
                    sub_d = str(row.get("sub_district_name") or row.get("mandal") or row.get("block_name") or "")
                    dist = str(row.get("district_name") or row.get("district") or "")
                    st = str(row.get("state_name") or row.get("state") or "")
                    matches.append({
                        "original_query": original_query,
                        "original_spoken_location": original_query,
                        "normalized_location": vname,
                        "name": vname,
                        "village_or_locality": vname,
                        "gram_panchayat": gp,
                        "town_or_city": "",
                        "mandal_or_taluk": sub_d,
                        "sub_district": sub_d,
                        "display_name": f"{vname}, {sub_d}, {dist}, {st}, India".replace(", ,", ","),
                        "latitude": lat,
                        "longitude": lng,
                        "district": dist,
                        "state": st,
                        "postcode": str(row.get("pincode") or ""),
                        "country": "India",
                        "place_type": "gram_panchayat",
                        "confidence": 0.96,
                        "provider": "lgd_india",
                        "geocoding_provider": "lgd_india",
                        "resolution_status": "RESOLVED",
                        "geocoding_status": "RESOLVED",
                        "resolved_at": utc_now_iso(),
                        "source": "LIVE",
                        "attribution": "Local Government Directory (LGD), Govt. of India",
                    })
                    if len(matches) >= limit:
                        break
            if matches:
                return matches

        # 2. Live data.gov.in LGD resource API when configured
        if settings.has_data_gov and settings.lgd_resource_id.strip():
            try:
                data = http_get_with_retry(
                    f"https://api.data.gov.in/resource/{settings.lgd_resource_id.strip()}",
                    params={
                        "api-key": settings.data_gov_api_key,
                        "format": "json",
                        "limit": limit,
                        "filters[village_name]": primary_locality,
                    },
                    timeout=timeout,
                    retries=0,
                )
                recs = (data or {}).get("records", []) if isinstance(data, dict) else []
                out: list[dict[str, Any]] = []
                for rec in recs:
                    lat = float(rec.get("latitude") or 0.0)
                    lng = float(rec.get("longitude") or 0.0)
                    if lat == 0.0 and lng == 0.0:
                        continue
                    vname = str(rec.get("village_name") or primary_locality)
                    sub_d = str(rec.get("sub_district_name") or "")
                    dist = str(rec.get("district_name") or "")
                    st = str(rec.get("state_name") or "")
                    out.append({
                        "original_query": original_query,
                        "original_spoken_location": original_query,
                        "normalized_location": vname,
                        "name": vname,
                        "village_or_locality": vname,
                        "gram_panchayat": str(rec.get("localbody_name") or vname),
                        "town_or_city": "",
                        "mandal_or_taluk": sub_d,
                        "sub_district": sub_d,
                        "display_name": f"{vname}, {sub_d}, {dist}, {st}, India",
                        "latitude": lat,
                        "longitude": lng,
                        "district": dist,
                        "state": st,
                        "postcode": "",
                        "country": "India",
                        "place_type": "village",
                        "confidence": 0.95,
                        "provider": "lgd_india",
                        "geocoding_provider": "lgd_india",
                        "resolution_status": "RESOLVED",
                        "geocoding_status": "RESOLVED",
                        "resolved_at": utc_now_iso(),
                        "source": "LIVE",
                        "attribution": "data.gov.in / Local Government Directory (LGD)",
                    })
                return out
            except Exception as exc:
                logger.warning("LGD API query failed for %r: %s", primary_locality, exc)

        return []


class NominatimGeocodingProvider(BaseGeocodingProvider):
    """OpenStreetMap Nominatim provider restricted to India (`countrycodes=in`)."""

    provider_id = "nominatim"

    def search(
        self,
        variants: list[str],
        original_query: str,
        primary_locality: str,
        limit: int,
        timeout: float,
    ) -> list[dict[str, Any]]:
        for term in variants:
            try:
                raw_hits = GeocodingService._query_nominatim(term, original_query, limit, timeout)
                filtered = _filter_state_only_noise(raw_hits, primary_locality)
                if filtered:
                    return filtered
            except Exception as exc:
                logger.warning("Nominatim search failed for %r (%s); trying next provider.", term, exc)
        return []


class PhotonGeocodingProvider(BaseGeocodingProvider):
    """Photon OSM geocoder filtered strictly to Indian coordinates & countrycode=IN."""

    provider_id = "photon"

    def search(
        self,
        variants: list[str],
        original_query: str,
        primary_locality: str,
        limit: int,
        timeout: float,
    ) -> list[dict[str, Any]]:
        photon_variants = sorted(variants, key=lambda v: 0 if v.isascii() else 1)
        for term in photon_variants:
            try:
                raw_hits = GeocodingService._query_photon(term, original_query, limit, timeout)
                filtered = _filter_state_only_noise(raw_hits, primary_locality)
                if filtered:
                    return filtered
            except Exception as exc:
                logger.warning("Photon search failed for %r (%s).", term, exc)
        return []


class GeocodingProviderRegistry:
    """Registry deciding provider execution order based on settings without rewriting callers."""

    PROVIDERS: dict[str, BaseGeocodingProvider] = {
        "lgd_india": LgdDirectoryProvider(),
        "nominatim": NominatimGeocodingProvider(),
        "photon": PhotonGeocodingProvider(),
    }

    @classmethod
    def get_chain(cls, mode: str) -> list[BaseGeocodingProvider]:
        m = (mode or "auto").strip().lower()
        if m == "photon":
            return [cls.PROVIDERS["photon"], cls.PROVIDERS["nominatim"]]
        if m == "lgd":
            return [cls.PROVIDERS["lgd_india"], cls.PROVIDERS["nominatim"], cls.PROVIDERS["photon"]]
        if m == "nominatim":
            return [cls.PROVIDERS["nominatim"], cls.PROVIDERS["photon"]]
        return [cls.PROVIDERS["lgd_india"], cls.PROVIDERS["nominatim"], cls.PROVIDERS["photon"]]


class GeocodingService:
    """All-India forward and reverse geocoding across all 28 States & 8 Union Territories."""

    NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
    NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
    PHOTON_SEARCH_URL = "https://photon.komoot.io/api/"
    HEADERS = {"User-Agent": "KisanRouteAI/2.0 (PostHarvestLogistics; contact=kisanroute@example.org)"}

    @classmethod
    def _query_nominatim(cls, search_term: str, original_query: str, limit: int, timeout: float) -> list[dict[str, Any]]:
        _respect_nominatim_rate_limit()
        raw = http_get_with_retry(
            cls.NOMINATIM_SEARCH_URL,
            params={
                "q": search_term,
                "format": "jsonv2",
                "addressdetails": 1,
                "countrycodes": "in",
                "accept-language": "en,te,hi",
                "limit": limit,
            },
            timeout=timeout,
            retries=0,
            headers=cls.HEADERS,
        )
        if isinstance(raw, list) and raw:
            return [_normalize_nominatim_item(item, original_query) for item in raw]
        return []

    @classmethod
    def _query_photon(cls, search_term: str, original_query: str, limit: int, timeout: float) -> list[dict[str, Any]]:
        raw = http_get_with_retry(
            cls.PHOTON_SEARCH_URL,
            params={"q": f"{search_term}, India", "limit": limit, "lang": "en"},
            timeout=timeout,
            retries=0,
            headers=cls.HEADERS,
        )
        if isinstance(raw, dict):
            features = raw.get("features") or []
            out: list[dict[str, Any]] = []
            for feat in features:
                norm = _normalize_photon_feature(feat, original_query)
                if norm:
                    out.append(norm)
            return out
        return []

    @classmethod
    def search_location(
        cls,
        query: str,
        limit: int = 6,
        offline_mode: bool = False,
    ) -> dict[str, Any]:
        cleaned = unicodedata.normalize("NFC", query).replace("\u200c", "").replace("\u200d", "").strip()
        if not cleaned:
            return {"results": [], "ambiguous": False, "source": "SIMULATED", "note": "Empty query."}

        hierarchy = parse_location_hierarchy_text(cleaned)
        primary_locality = hierarchy["primary_locality"]
        qualifier_parts = [p for p in (hierarchy["mandal"], hierarchy["district"], hierarchy["state"]) if p]
        contextual_query = (
            f"{primary_locality}, {', '.join(qualifier_parts)}"
            if qualifier_parts and primary_locality.lower() != hierarchy["state"].lower()
            else cleaned
        )

        search_variants = _build_transliteration_variants(contextual_query)
        for v in _build_transliteration_variants(primary_locality):
            if v.lower() not in {x.lower() for x in search_variants}:
                search_variants.append(v)

        cache_key = f"geo_search:{cleaned.lower()}:{limit}"
        cached = _search_cache.get(cache_key)
        if cached is not None:
            return {
                "results": [{**r, "source": "CACHED", "provider": "cache", "geocoding_provider": r.get("geocoding_provider", "cache")} for r in cached],
                "ambiguous": _is_ambiguous_result_set(cached, contextual_query),
                "source": "CACHED",
                "note": "Loaded from geocoding cache.",
            }

        settings = get_settings()
        if not offline_mode:
            for provider in GeocodingProviderRegistry.get_chain(settings.geocoding_provider):
                normalized = provider.search(
                    variants=search_variants,
                    original_query=cleaned,
                    primary_locality=primary_locality,
                    limit=limit,
                    timeout=settings.request_timeout_seconds,
                )
                if normalized:
                    _search_cache.set(cache_key, normalized)
                    return {
                        "results": normalized,
                        "ambiguous": _is_ambiguous_result_set(normalized, contextual_query),
                        "source": "LIVE",
                        "note": f"Resolved dynamically via {provider.provider_id} (All-India).",
                    }

        # Offline fallback against Pan-India reference hubs (ONLY matching the requested locality)
        latin_primary = transliterate_indic_place(primary_locality)
        candidates_lower = {primary_locality.lower(), latin_primary.lower()}
        scored_matches: list[tuple[int, dict[str, Any]]] = []
        for entry in INDIA_LOCATION_GAZETTEER:
            name_l = str(entry["name"]).lower()
            dist_l = str(entry["district"]).lower()
            state_l = str(entry["state"]).lower()

            score = 0
            for q_low in candidates_lower:
                if name_l == q_low:
                    score = max(score, 100)
                elif len(q_low) >= 4 and (q_low in name_l or name_l in q_low):
                    score = max(score, 82)
                elif q_low == dist_l:
                    score = max(score, 65)
                elif SequenceMatcher(None, q_low, name_l).ratio() >= 0.84:
                    score = max(score, 74)

            if score == 0 and primary_locality.lower() in INDIAN_STATES_AND_UTS and state_l == primary_locality.lower():
                score = 45

            if score > 0 and hierarchy["state"] and hierarchy["state"].lower() == state_l:
                score += 8

            if score > 0:
                scored_matches.append(
                    (
                        score,
                        {
                            "original_query": cleaned,
                            "original_spoken_location": cleaned,
                            "normalized_location": str(entry["name"]),
                            "name": str(entry["name"]),
                            "village_or_locality": "",
                            "gram_panchayat": "",
                            "town_or_city": str(entry["name"]),
                            "mandal_or_taluk": str(entry["district"]),
                            "sub_district": str(entry["district"]),
                            "display_name": f"{entry['name']}, {entry['district']}, {entry['state']}, India",
                            "latitude": float(entry["lat"]),
                            "longitude": float(entry["lng"]),
                            "district": str(entry["district"]),
                            "state": str(entry["state"]),
                            "postcode": "",
                            "country": "India",
                            "place_type": "city",
                            "confidence": round(min(0.99, score / 100.0), 2),
                            "provider": "offline_gazetteer",
                            "geocoding_provider": "offline_gazetteer",
                            "resolution_status": "RESOLVED",
                            "geocoding_status": "RESOLVED",
                            "resolved_at": utc_now_iso(),
                            "source": "SIMULATED",
                            "attribution": "Offline Pan-India Reference Gazetteer",
                        },
                    )
                )

        scored_matches.sort(key=lambda pair: pair[0], reverse=True)
        matches = [item for _, item in scored_matches]

        return {
            "results": matches[:limit],
            "ambiguous": _is_ambiguous_result_set(matches[:limit], contextual_query),
            "source": "SIMULATED" if matches else "UNAVAILABLE",
            "note": (
                "Offline/fallback Pan-India reference match."
                if matches
                else f"Location '{primary_locality}' could not be geocoded offline; please check spelling or provide mandal/district."
            ),
        }

    @classmethod
    def reverse_geocode(
        cls,
        lat: float,
        lon: float,
        offline_mode: bool = False,
    ) -> dict[str, Any]:
        cache_key = f"geo_rev:{round(lat, 3)}:{round(lon, 3)}"
        cached = _reverse_cache.get(cache_key)
        if cached is not None:
            return {**cached, "source": "CACHED", "provider": "cache", "geocoding_provider": cached.get("geocoding_provider", "cache")}

        settings = get_settings()
        if not offline_mode and settings.geocoding_provider in ("nominatim", "auto"):
            try:
                _respect_nominatim_rate_limit()
                raw = http_get_with_retry(
                    cls.NOMINATIM_REVERSE_URL,
                    params={
                        "lat": lat,
                        "lon": lon,
                        "format": "jsonv2",
                        "addressdetails": 1,
                    },
                    timeout=settings.request_timeout_seconds,
                    retries=0,
                    headers=cls.HEADERS,
                )
                if isinstance(raw, dict) and raw.get("lat"):
                    normalized = _normalize_nominatim_item(raw, f"{lat},{lon}")
                    _reverse_cache.set(cache_key, normalized)
                    return normalized
            except Exception as exc:
                logger.warning("Nominatim reverse failed (%s); finding nearest Indian hub.", exc)

        nearest = min(
            INDIA_LOCATION_GAZETTEER,
            key=lambda e: haversine_km(lat, lon, float(e["lat"]), float(e["lng"])),
        )
        dist_km = haversine_km(lat, lon, float(nearest["lat"]), float(nearest["lng"]))
        return {
            "original_query": f"{lat},{lon}",
            "original_spoken_location": f"{lat},{lon}",
            "normalized_location": str(nearest["name"]),
            "name": f"Near {nearest['name']}" if dist_km > 8 else str(nearest["name"]),
            "village_or_locality": "",
            "gram_panchayat": "",
            "town_or_city": str(nearest["name"]),
            "mandal_or_taluk": str(nearest["district"]),
            "sub_district": str(nearest["district"]),
            "display_name": f"Near {nearest['name']}, {nearest['district']}, {nearest['state']} (~{dist_km:.0f} km)",
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "district": str(nearest["district"]),
            "state": str(nearest["state"]),
            "postcode": "",
            "country": "India",
            "place_type": "city",
            "confidence": 0.65,
            "provider": "offline_gazetteer",
            "geocoding_provider": "offline_gazetteer",
            "resolution_status": "RESOLVED",
            "geocoding_status": "RESOLVED",
            "resolved_at": utc_now_iso(),
            "source": "SIMULATED",
            "attribution": "Offline Pan-India Reference Gazetteer",
        }
