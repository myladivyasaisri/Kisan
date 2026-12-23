"""Open-Ended Agricultural Crop & Quantity Extractor supporting any produce across India."""

import re
from typing import Any, Optional
import unicodedata

from mock_data import CITY_ALIASES, CROP_PROFILES, get_crop_profile

_SPOKEN_NUMBERS: dict[str, float] = {
    # Telugu script
    "అర": 0.5, "ఒక": 1.0, "ఒకటి": 1.0, "రెండు": 2.0, "రెండూ": 2.0, "మూడు": 3.0,
    "నాలుగు": 4.0, "ఐదు": 5.0, "అయిదు": 5.0, "ఆరు": 6.0, "ఏడు": 7.0, "ఎనిమిది": 8.0,
    "తొమ్మిది": 9.0, "పది": 10.0, "పదిహేను": 15.0, "ఇరవై": 20.0, "ముప్పై": 30.0,
    "నలభై": 40.0, "యాభై": 50.0, "వంద": 100.0,
    # Tenglish
    "ara": 0.5, "oka": 1.0, "okati": 1.0, "rendu": 2.0, "moodu": 3.0, "mudu": 3.0,
    "nalugu": 4.0, "aidu": 5.0, "ayidu": 5.0, "aaru": 6.0, "yedu": 7.0, "enimidi": 8.0,
    "tommidi": 9.0, "padi": 10.0, "padihenu": 15.0, "iravai": 20.0, "muppai": 30.0,
    "nalabhai": 40.0, "yabhai": 50.0, "vanda": 100.0,
    # English
    "half": 0.5, "one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0, "five": 5.0,
    "six": 6.0, "seven": 7.0, "eight": 8.0, "nine": 9.0, "ten": 10.0,
    "fifteen": 15.0, "twenty": 20.0, "thirty": 30.0, "forty": 40.0, "fifty": 50.0, "hundred": 100.0,
    # Hindi
    "आधा": 0.5, "एक": 1.0, "दो": 2.0, "तीन": 3.0, "चार": 4.0, "पाँच": 5.0, "पांच": 5.0,
    "छह": 6.0, "सात": 7.0, "आठ": 8.0, "नौ": 9.0, "दस": 10.0, "पंद्रह": 15.0,
    "बीस": 20.0, "तीस": 30.0, "चालीस": 40.0, "पचास": 50.0, "सौ": 100.0,
}

_NUM_TOKEN_ALT = "|".join(
    sorted((re.escape(k) for k in _SPOKEN_NUMBERS.keys()), key=len, reverse=True)
)
_QTY_VAL_PAT = rf"(\d+(?:\.\d+)?|{_NUM_TOKEN_ALT})"

_NON_CROP_STOPWORDS = {
    "of", "harvest", "harvested", "grew", "grown", "cultivate", "cultivated", "sell", "selling",
    "in", "at", "from", "near", "my", "our", "the", "a", "an", "and", "with", "crop", "crops", "produce",
    "have", "having", "pandinchanu", "pandinchamu", "pandisthunna", "pandistunna", "panta", "pant",
    "pantanu", "chesanu", "chesamu", "vesanu", "kosanu", "techhanu", "techanu", "ammithe", "ammali",
    "kavali", "kavala", "ekkada", "ekkuva", "labham", "vasthundi", "unnaanu", "unnanu", "untunnanu",
    "matladutunnanu", "nundi", "nunchi", "lo", "undi", "undhi", "naaku", "daggara",
    "cold", "storage", "mandi", "market", "farmer", "village", "town", "city", "district", "state",
    "పండించాను", "పండించాము", "కోశాను", "వేశాను", "తెచ్చాను", "అమ్మాలి", "అమ్మితే", "పంట", "పంటను",
    "ఉంది", "ఉన్నాయి", "నాకు", "దగ్గర", "క్వింటాళ్లు", "క్వింటాళ్ల", "క్వింటాల్", "టన్నులు", "టన్నుల", "టన్ను",
    "కేజీలు", "కేజీల", "కేజీ", "కిలోలు", "కిలోల", "కిలో",
    "में", "से", "उगाया", "उगाई", "काटा", "काटी", "बेचना", "फसल", "पास", "मेरे", "क्विंटल", "किलो", "टन", "हैं", "है",
}

_PLURAL_NORMALIZATIONS: dict[str, str] = {
    "carrots": "Carrot",
    "tomatoes": "Tomato",
    "potatoes": "Potato",
    "onions": "Onion",
    "chillies": "Red Chilli",
    "chilies": "Red Chilli",
    "chilli": "Red Chilli",
    "bananas": "Banana",
    "mangoes": "Mango",
    "mangos": "Mango",
    "cabbages": "Cabbage",
    "cauliflowers": "Cauliflower",
    "radishes": "Radish",
    "beets": "Beetroot",
    "beetroots": "Beetroot",
    "guavas": "Guava",
    "pomegranates": "Pomegranate",
    "watermelons": "Watermelon",
    "muskmelons": "Muskmelon",
    "oranges": "Orange",
    "sweet limes": "Sweet Lime",
    "lemons": "Lemon",
    "limes": "Lemon",
    "groundnuts": "Groundnut",
    "peanuts": "Groundnut",
    "soybeans": "Soybean",
    "papayas": "Papaya",
    "cucumbers": "Cucumber",
    "brinjals": "Brinjal",
    "eggplants": "Brinjal",
    "drumsticks": "Drumstick",
    "pumpkins": "Pumpkin",
    "apples": "Apple",
    "pineapples": "Pineapple",
    "strawberries": "Strawberry",
    "dragon fruits": "Dragon Fruit",
    "avocados": "Avocado",
}


def _parse_numeric_or_word(token: str) -> Optional[float]:
    clean = unicodedata.normalize("NFC", token).strip().lower()
    if clean in _SPOKEN_NUMBERS:
        return _SPOKEN_NUMBERS[clean]
    try:
        return float(clean)
    except ValueError:
        return None


class OpenEndedCropExtractor:
    """
    Universal multilingual crop & quantity entity extractor supporting Telugu, English,
    Hindi, Tenglish, and Mixed utterances without restricting input to a closed whitelist.
    """

    @staticmethod
    def parse_quantity(lower: str) -> tuple[Optional[float], Optional[float], Optional[str], bool]:
        """Return (quantity_quintals, raw_quantity, unit, unit_assumed) supporting digits & spoken words."""
        norm = unicodedata.normalize("NFC", lower)

        kg_match = re.search(
            rf"{_QTY_VAL_PAT}\s*(?:k\.?g\.?s?|kilos?|kilograms?|కేజీలు|కేజీల|కేజీ|కిలోలు|కిలోల|కిలోగ్రాములు|కిలో|किलो|किलोग्राम)(?=\s|$|[.,?!])",
            norm,
        )
        ton_match = re.search(
            rf"{_QTY_VAL_PAT}\s*(?:tons?|tonnes?|mt|టన్నులు|టన్నుల|టన్ను|टन)(?=\s|$|[.,?!])",
            norm,
        )
        qty_match = re.search(
            rf"{_QTY_VAL_PAT}\s*(?:quintals?|quintal|qtl|q|క్వింటాళ్ళు|క్వింటాళ్లు|క్వింటాళ్ళ|క్వింటాళ్ల|క్వింటాల్|क्विंटल)(?=\s|$|[.,?!])",
            norm,
        )
        if kg_match:
            raw_q = _parse_numeric_or_word(kg_match.group(1))
            if raw_q is not None:
                return max(0.01, round(raw_q / 100.0, 2)), raw_q, "kg", False
        if ton_match:
            raw_q = _parse_numeric_or_word(ton_match.group(1))
            if raw_q is not None:
                return round(raw_q * 10.0, 2), raw_q, "tons", False
        if qty_match:
            raw_q = _parse_numeric_or_word(qty_match.group(1))
            if raw_q is not None:
                return round(raw_q, 2), raw_q, "quintals", False

        num_match = re.search(r"\b(\d+(?:\.\d+)?)\b", norm)
        if num_match:
            raw_q = float(num_match.group(1))
            return raw_q, raw_q, "quintals", True
        return None, None, None, False

    @classmethod
    def match_catalog_crop_with_original(
        cls, text: str
    ) -> tuple[Optional[str], Optional[str]]:
        """Match longest crop alias with Unicode NFC normalization and return (canonical, spoken_phrase)."""
        norm_text = unicodedata.normalize("NFC", text)
        lower = norm_text.lower()

        pairs: list[tuple[str, str]] = []
        for crop_name, profile in CROP_PROFILES.items():
            for alias in profile["aliases"]:
                pairs.append((unicodedata.normalize("NFC", alias).lower(), crop_name))
        for plural_key, canonical in _PLURAL_NORMALIZATIONS.items():
            pairs.append((plural_key, canonical))
        pairs.sort(key=lambda item: len(item[0]), reverse=True)

        for alias, crop_name in pairs:
            if alias.isascii() and alias.replace(" ", "").replace("-", "").isalpha():
                m = re.search(rf"\b{re.escape(alias)}\b", lower)
                if m:
                    return crop_name, norm_text[m.start():m.end()]
            else:
                idx = lower.find(alias)
                if idx != -1:
                    return crop_name, norm_text[idx:idx + len(alias)]
        return None, None

    @classmethod
    def match_catalog_crop(cls, lower: str) -> Optional[str]:
        canon, _ = cls.match_catalog_crop_with_original(lower)
        return canon

    @classmethod
    def normalize_crop_token(cls, candidate: str) -> str:
        clean = unicodedata.normalize("NFC", re.sub(r"\s+", " ", candidate).strip(" .,-!?"))
        low = clean.lower()
        catalog_hit = cls.match_catalog_crop(low)
        if catalog_hit:
            return catalog_hit
        if low in _PLURAL_NORMALIZATIONS:
            return _PLURAL_NORMALIZATIONS[low]
        if clean.isascii():
            if low.endswith("ies") and len(low) > 4:
                clean = clean[:-3] + "y"
            elif low.endswith("s") and not low.endswith(("ss", "us", "is", "peas", "beans", "lentils")) and len(low) > 4:
                clean = clean[:-1]
            return clean.title()
        return clean

    @classmethod
    def extract(
        cls,
        transcript: str,
        gemini_data: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        norm_transcript = unicodedata.normalize("NFC", transcript.strip())
        lower = norm_transcript.lower()
        qty_q, raw_qty, qty_unit, unit_assumed = cls.parse_quantity(lower)
        if qty_q is None and gemini_data and gemini_data.get("quantity_quintals"):
            try:
                qty_q = max(0.01, round(float(gemini_data["quantity_quintals"]), 2))
                raw_qty = float(gemini_data.get("quantity") or qty_q)
                qty_unit = str(gemini_data.get("quantity_unit") or "quintals")
            except (TypeError, ValueError):
                qty_q = None

        matched, matched_original = cls.match_catalog_crop_with_original(norm_transcript)
        crop_original: Optional[str] = None
        crop_norm: Optional[str] = None
        crop_variety: Optional[str] = gemini_data.get("variety") or gemini_data.get("crop_variety") if gemini_data else None
        source_tag = "CATALOG"

        if matched:
            crop_norm = matched
            crop_original = matched_original or matched
        elif gemini_data:
            g_crop = str(
                gemini_data.get("crop_normalized_name")
                or gemini_data.get("normalized_crop_name")
                or gemini_data.get("crop_name")
                or gemini_data.get("crop")
                or ""
            ).strip()
            if g_crop and g_crop.lower() not in ("null", "none", "unknown", "crop", "unspecified"):
                crop_norm = cls.normalize_crop_token(g_crop)
                crop_original = str(
                    gemini_data.get("crop_original_name")
                    or gemini_data.get("crop_name_original")
                    or g_crop
                ).strip()
                source_tag = "GEMINI"

        if crop_norm is None:
            # Open-ended multilingual syntactic extraction for ANY uncataloged crop
            patterns = (
                rf"(?:\d+(?:\.\d+)?|{_NUM_TOKEN_ALT})\s*(?:quintals?|quintal|qtl|tons?|tonnes?|kg|kilos?|kilograms?|క్వింటాళ్ళు|క్వింటాళ్ల|క్వింటాల్|టన్నులు|టన్నుల|టన్ను|కిలోలు|కేజీలు|కేజీల|కేజీ|क्विंटल|किलो|टन)\s+(?:of\s+)?([^\d,.;!?]+?)(?=\s+(?:harvested|harvest|grew|grown|pandinchanu|pandinchamu|chesanu|vesanu|kosanu|techanu|ammithe|ammali|in|at|from|near|lo|nundi|nunchi|daggara|undi|undhi|పంట|పండించాను|కోశాను|వేశాను|ఉంది|ఉన్నాయి|లో|నుండి|నుంచి|उगाया|उगाई|काटी|में|से|है|हैं)\b|$|[.,!?])",
                r"(?:selling|sell|harvested|harvest|grew|grown|cultivated|have|having)\s+(?:of\s+)?([A-Za-z][A-Za-z\s]{2,32}?)(?=\s+(?:pandinchanu|in|at|from|near|lo|nundi|nunchi|crop|harvest|today)\b|$|[.,!?])",
            )
            for pat in patterns:
                m = re.search(pat, norm_transcript, re.IGNORECASE)
                if m:
                    candidate_raw = m.group(1).strip()
                    tokens = [
                        tok for tok in re.split(r"\s+", candidate_raw)
                        if tok.lower().strip(".,!?") not in _NON_CROP_STOPWORDS
                        and tok.lower().strip(".,!?") not in CITY_ALIASES
                    ]
                    candidate = " ".join(tokens[:3]).strip(" .,-!?")
                    if candidate and len(candidate) >= 2 and candidate.lower() not in _NON_CROP_STOPWORDS:
                        crop_original = candidate
                        crop_norm = cls.normalize_crop_token(candidate)
                        source_tag = "DYNAMIC_OPEN_ENDED"
                        break

        prof = get_crop_profile(crop_norm, crop_original or "") if crop_norm else None
        crop_category = (
            str(prof.get("crop_category") or prof.get("category"))
            if prof and (prof.get("crop_category") or prof.get("category"))
            else ("Horticultural Produce" if crop_norm else None)
        )
        extraction_status = "EXTRACTED" if crop_norm and qty_q else ("PARTIAL" if crop_norm or qty_q else "MISSING")

        return {
            "crop_original_name": crop_original,
            "crop_normalized_name": crop_norm,
            "crop_telugu": str(prof.get("name_te")) if prof else None,
            "crop_hindi": str(prof.get("name_hi")) if prof else None,
            "crop_category": crop_category,
            "crop_variety": crop_variety,
            "quantity": raw_qty,
            "quantity_unit": qty_unit,
            "quantity_quintals": qty_q,
            "unit_assumed": unit_assumed,
            "confidence": 0.94 if crop_norm and source_tag == "CATALOG" else (0.88 if crop_norm else 0.40),
            "extraction_status": extraction_status,
            "source_tag": source_tag,
        }
