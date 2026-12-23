"""Realistic Andhra Pradesh regional data, crop spoilage curves, and fallback pools."""

from typing import Any, TypedDict

from data.india_crops import EXTRA_INDIA_CROPS


class CropProfile(TypedDict):
    name: str
    name_te: str
    aliases: list[str]
    base_shelf_life_hours: float
    heat_sensitivity: float  # multiplier for >30C temperature degradation
    humidity_sensitivity: float
    cold_storage_fee_per_quintal: float
    cold_storage_holding_days: int
    cold_storage_spoilage_pct: float
    rates_by_hub: dict[str, float]


CITY_COORDINATES: dict[str, dict[str, float]] = {
    "Tenali": {"lat": 16.2428, "lng": 80.6400},
    "Vijayawada": {"lat": 16.5062, "lng": 80.6480},
    "Guntur": {"lat": 16.3067, "lng": 80.4365},
}

CITY_TELUGU_NAMES: dict[str, str] = {
    "Tenali": "తెనాలి",
    "Vijayawada": "విజయవాడ",
    "Guntur": "గుంటూరు",
}

CITY_ALIASES: dict[str, str] = {
    "tenali": "Tenali",
    "తెనాలి": "Tenali",
    "तेनाली": "Tenali",
    "vijayawada": "Vijayawada",
    "bezawada": "Vijayawada",
    "nunna": "Vijayawada",
    "gollapudi": "Vijayawada",
    "విజయవాడ": "Vijayawada",
    "विजयवाड़ा": "Vijayawada",
    "guntur": "Guntur",
    "గుంటూరు": "Guntur",
    "गुंटूर": "Guntur",
    "khammam": "Khammam",
    "ఖమ్మం": "Khammam",
    "खम्मम": "Khammam",
    "nashik": "Nashik",
    "నాసిక్": "Nashik",
    "नासिक": "Nashik",
    "mysuru": "Mysuru",
    "mysore": "Mysuru",
    "మైసూరు": "Mysuru",
    "मैसूर": "Mysuru",
}

# Fallback weather profiles for Andhra Pradesh Krishna-Guntur delta
FALLBACK_WEATHER: dict[str, dict[str, object]] = {
    "Tenali": {
        "temperature_c": 34.2,
        "humidity_pct": 68.0,
        "weather_condition": "Warm & Humid",
    },
    "Vijayawada": {
        "temperature_c": 35.1,
        "humidity_pct": 64.0,
        "weather_condition": "Hot Sunny",
    },
    "Guntur": {
        "temperature_c": 35.6,
        "humidity_pct": 61.0,
        "weather_condition": "Dry Heat",
    },
}

# Realistic road distances (km) and transit durations (hours) across AP hubs
# Keys: (origin_city, destination_option_id)
ROAD_DISTANCE_MATRIX: dict[tuple[str, str], tuple[float, float]] = {
    ("Tenali", "tenali_mandi"): (3.5, 0.25),
    ("Tenali", "vijayawada_mandi"): (32.0, 1.10),
    ("Tenali", "guntur_yard"): (28.0, 0.95),
    ("Tenali", "guntur_cold_storage"): (29.0, 1.00),
    ("Vijayawada", "tenali_mandi"): (32.0, 1.10),
    ("Vijayawada", "vijayawada_mandi"): (6.5, 0.35),
    ("Vijayawada", "guntur_yard"): (36.0, 1.15),
    ("Vijayawada", "guntur_cold_storage"): (38.0, 1.25),
    ("Guntur", "tenali_mandi"): (28.0, 0.95),
    ("Guntur", "vijayawada_mandi"): (36.0, 1.15),
    ("Guntur", "guntur_yard"): (5.0, 0.30),
    ("Guntur", "guntur_cold_storage"): (6.5, 0.35),
}

HUB_DEFINITIONS: list[dict[str, object]] = [
    {
        "option_id": "tenali_mandi",
        "name": "Tenali Local Mandi",
        "name_te": "తెనాలి స్థానిక మార్కెట్ (మండి)",
        "option_type": "mandi",
        "city": "Tenali",
        "coordinates": {"lat": 16.2455, "lng": 80.6468},
        "agmarknet_market": "Tenali",
    },
    {
        "option_id": "vijayawada_mandi",
        "name": "Vijayawada Nunna / Gollapudi Mandi",
        "name_te": "విజయవాడ నున్న / గొల్లపూడి మండి",
        "option_type": "mandi",
        "city": "Vijayawada",
        "coordinates": {"lat": 16.5482, "lng": 80.6845},
        "agmarknet_market": "Vijayawada",
    },
    {
        "option_id": "guntur_yard",
        "name": "Guntur Mirchi / Veg Yard",
        "name_te": "గుంటూరు మిర్చి / కూరగాయల యార్డ్",
        "option_type": "mandi",
        "city": "Guntur",
        "coordinates": {"lat": 16.2912, "lng": 80.4220},
        "agmarknet_market": "Guntur",
    },
    {
        "option_id": "guntur_cold_storage",
        "name": "Guntur Cold Storage Hub",
        "name_te": "గుంటూరు కోల్డ్ స్టోరేజ్ హబ్",
        "option_type": "cold_storage",
        "city": "Guntur",
        "coordinates": {"lat": 16.2745, "lng": 80.4090},
        "agmarknet_market": "Guntur",
    },
]

CROP_PROFILES: dict[str, CropProfile] = {
    "Tomato": {
        "name": "Tomato",
        "name_te": "టమాటా",
        "name_hi": "टमाटर",
        "category": "Vegetable",
        "crop_english": "Tomato",
        "crop_telugu": "టమాటా",
        "crop_hindi": "टमाटर",
        "crop_tenglish_aliases": ["tamata", "tamatar"],
        "crop_local_aliases": ["టమాటా", "టమోటా", "టమోటాలు", "టమాటాలు", "टमाटर"],
        "crop_category": "Vegetable",
        "crop_normalized_name": "Tomato",
        "aliases": ["tomato", "tomatoes", "tamata", "tamatar", "టమాటా", "టమోటా", "టమోటాలు", "టమాటాలు", "टमाटर"],
        "base_shelf_life_hours": 48.0,
        "heat_sensitivity": 1.35,
        "humidity_sensitivity": 1.15,
        "cold_storage_fee_per_quintal": 140.0,
        "cold_storage_holding_days": 7,
        "cold_storage_spoilage_pct": 2.0,
        "rates_by_hub": {
            "tenali_mandi": 1650.0,
            "vijayawada_mandi": 2150.0,
            "guntur_yard": 1950.0,
            "guntur_cold_storage": 2180.0,
        },
    },
    "Red Chilli": {
        "name": "Red Chilli",
        "name_te": "ఎండుమిర్చి",
        "name_hi": "लाल मिर्च",
        "category": "Spice",
        "crop_english": "Red Chilli",
        "crop_telugu": "ఎండుమిర్చి",
        "crop_hindi": "लाल मिर्च",
        "crop_tenglish_aliases": ["chilli", "chillies", "mirchi", "mirapa"],
        "crop_local_aliases": ["ఎండుమిర్చి", "ఎండు మిర్చి", "మిర్చి", "మిరప", "लाल मिर्च", "मिर्च"],
        "crop_category": "Spice",
        "crop_normalized_name": "Red Chilli",
        "aliases": ["red chilli", "chilli", "chillies", "mirchi", "mirapa", "ఎండుమిర్చి", "ఎండు మిర్చి", "మిర్చి", "మిరప", "लाल मिर्च", "मिर्च"],
        "base_shelf_life_hours": 360.0,
        "heat_sensitivity": 0.45,
        "humidity_sensitivity": 1.40,
        "cold_storage_fee_per_quintal": 130.0,
        "cold_storage_holding_days": 21,
        "cold_storage_spoilage_pct": 0.8,
        "rates_by_hub": {
            "tenali_mandi": 11600.0,
            "vijayawada_mandi": 12100.0,
            "guntur_yard": 12250.0,
            "guntur_cold_storage": 13800.0,
        },
    },
    "Banana": {
        "name": "Banana",
        "name_te": "అరటి",
        "name_hi": "केला",
        "category": "Fruit",
        "crop_english": "Banana",
        "crop_telugu": "అరటి",
        "crop_hindi": "केला",
        "crop_tenglish_aliases": ["arati", "aratipandu"],
        "crop_local_aliases": ["అరటి", "అరటికాయ", "అరటిపండ్లు", "అరటి పండ్లు", "केला", "केले"],
        "crop_category": "Fruit",
        "crop_normalized_name": "Banana",
        "aliases": ["banana", "bananas", "arati", "aratipandu", "అరటి", "అరటికాయ", "అరటిపండ్లు", "అరటి పండ్లు", "केला", "केले"],
        "base_shelf_life_hours": 72.0,
        "heat_sensitivity": 1.15,
        "humidity_sensitivity": 1.10,
        "cold_storage_fee_per_quintal": 125.0,
        "cold_storage_holding_days": 10,
        "cold_storage_spoilage_pct": 1.8,
        "rates_by_hub": {
            "tenali_mandi": 2080.0,
            "vijayawada_mandi": 2480.0,
            "guntur_yard": 2320.0,
            "guntur_cold_storage": 2460.0,
        },
    },
    "Leafy Veg": {
        "name": "Leafy Veg",
        "name_te": "ఆకుకూరలు",
        "name_hi": "हरी पत्तेदार सब्जी",
        "category": "Vegetable",
        "crop_english": "Leafy Veg",
        "crop_telugu": "ఆకుకూరలు",
        "crop_hindi": "हरी पत्तेदार सब्जी",
        "crop_tenglish_aliases": ["akukuralu", "leafy veg", "leafy vegetables"],
        "crop_local_aliases": ["ఆకుకూరలు", "हरी सब्जी", "सब्जी"],
        "crop_category": "Vegetable",
        "crop_normalized_name": "Leafy Veg",
        "aliases": [
            "leafy veg",
            "leafy vegetables",
            "leafy",
            "akukuralu",
            "ఆకుకూరలు",
            "हरी सब्जी",
            "सब्जी",
        ],
        "base_shelf_life_hours": 18.0,
        "heat_sensitivity": 1.85,
        "humidity_sensitivity": 1.25,
        "cold_storage_fee_per_quintal": 115.0,
        "cold_storage_holding_days": 4,
        "cold_storage_spoilage_pct": 4.0,
        "rates_by_hub": {
            "tenali_mandi": 1420.0,
            "vijayawada_mandi": 1850.0,
            "guntur_yard": 1720.0,
            "guntur_cold_storage": 1950.0,
        },
    },
    "Paddy": {
        "name": "Paddy",
        "name_te": "వరి",
        "name_hi": "धान",
        "category": "Grain & Cereal",
        "crop_english": "Paddy",
        "crop_telugu": "వరి",
        "crop_hindi": "धान",
        "crop_tenglish_aliases": ["vari", "dhanyam"],
        "crop_local_aliases": ["వరి", "వరి ధాన్యం", "ధాన్యం", "धान"],
        "crop_category": "Grain & Cereal",
        "crop_normalized_name": "Paddy",
        "aliases": ["paddy", "dhanyam", "vari", "వరి", "వరి ధాన్యం", "ధాన్యం", "धान"],
        "base_shelf_life_hours": 720.0,
        "heat_sensitivity": 0.30,
        "humidity_sensitivity": 1.25,
        "cold_storage_fee_per_quintal": 75.0,
        "cold_storage_holding_days": 30,
        "cold_storage_spoilage_pct": 0.5,
        "rates_by_hub": {
            "tenali_mandi": 2240.0,
            "vijayawada_mandi": 2340.0,
            "guntur_yard": 2290.0,
            "guntur_cold_storage": 2420.0,
        },
    },
    "Turmeric": {
        "name": "Turmeric",
        "name_te": "పసుపు",
        "name_hi": "हल्दी",
        "category": "Spice",
        "crop_english": "Turmeric",
        "crop_telugu": "పసుపు",
        "crop_hindi": "हल्दी",
        "crop_tenglish_aliases": ["pasupu"],
        "crop_local_aliases": ["పసుపు", "हल्दी"],
        "crop_category": "Spice",
        "crop_normalized_name": "Turmeric",
        "aliases": ["turmeric", "pasupu", "పసుపు", "हल्दी"],
        "base_shelf_life_hours": 500.0,
        "heat_sensitivity": 0.35,
        "humidity_sensitivity": 1.15,
        "cold_storage_fee_per_quintal": 110.0,
        "cold_storage_holding_days": 25,
        "cold_storage_spoilage_pct": 0.7,
        "rates_by_hub": {
            "tenali_mandi": 12400.0,
            "vijayawada_mandi": 12750.0,
            "guntur_yard": 12900.0,
            "guntur_cold_storage": 13950.0,
        },
    },
    "Onion": {
        "name": "Onion",
        "name_te": "ఉల్లిపాయ",
        "name_hi": "प्याज",
        "category": "Vegetable",
        "crop_english": "Onion",
        "crop_telugu": "ఉల్లిపాయ",
        "crop_hindi": "प्याज",
        "crop_tenglish_aliases": ["ullipaya", "ulli", "pyaz"],
        "crop_local_aliases": ["ఉల్లిపాయ", "ఉల్లిపాయలు", "ఉల్లి", "प्याज"],
        "crop_category": "Vegetable",
        "crop_normalized_name": "Onion",
        "aliases": ["onion", "onions", "ullipaya", "ulli", "pyaz", "ఉల్లిపాయ", "ఉల్లిపాయలు", "ఉల్లి", "प्याज"],
        "base_shelf_life_hours": 240.0,
        "heat_sensitivity": 0.65,
        "humidity_sensitivity": 1.30,
        "cold_storage_fee_per_quintal": 105.0,
        "cold_storage_holding_days": 20,
        "cold_storage_spoilage_pct": 1.0,
        "rates_by_hub": {
            "tenali_mandi": 2250.0,
            "vijayawada_mandi": 2620.0,
            "guntur_yard": 2480.0,
            "guntur_cold_storage": 2700.0,
        },
    },
    "Potato": {
        "name": "Potato",
        "name_te": "బంగాళాదుంప",
        "name_hi": "आलू",
        "category": "Vegetable",
        "crop_english": "Potato",
        "crop_telugu": "బంగాళాదుంప",
        "crop_hindi": "आलू",
        "crop_tenglish_aliases": ["bangaladumpa", "aloo", "alu"],
        "crop_local_aliases": ["బంగాళాదుంప", "బంగాళాదుంపలు", "ఆలూ", "आलू"],
        "crop_category": "Vegetable",
        "crop_normalized_name": "Potato",
        "aliases": ["potato", "potatoes", "aloo", "bangaladumpa", "బంగాళాదుంప", "బంగాళాదుంపలు", "ఆలూ", "आलू"],
        "base_shelf_life_hours": 300.0,
        "heat_sensitivity": 0.75,
        "humidity_sensitivity": 1.20,
        "cold_storage_fee_per_quintal": 95.0,
        "cold_storage_holding_days": 25,
        "cold_storage_spoilage_pct": 0.9,
        "rates_by_hub": {
            "tenali_mandi": 1980.0,
            "vijayawada_mandi": 2100.0,
            "guntur_yard": 2050.0,
            "guntur_cold_storage": 2350.0,
        },
    },
}

CROP_PROFILES.update(EXTRA_INDIA_CROPS)  # type: ignore[arg-type]


def get_crop_profile(crop_name: str, crop_original: str = "") -> dict[str, Any]:
    """Return profile for any crop; synthesize a neutral produce profile for unlisted regional crops."""
    if crop_name in CROP_PROFILES:
        return dict(CROP_PROFILES[crop_name])
    label = crop_original.strip() or crop_name.strip()
    return {
        "name": crop_name,
        "name_te": label,
        "name_hi": label,
        "aliases": [crop_name.lower()],
        "agmarknet": [crop_name],
        "base_shelf_life_hours": 120.0,
        "heat_sensitivity": 0.9,
        "humidity_sensitivity": 1.0,
        "cold_storage_fee_per_quintal": 110.0,
        "cold_storage_holding_days": 10,
        "cold_storage_spoilage_pct": 2.0,
        "baseline_default_rate": None,  # Unlisted regional crop: do NOT fabricate prices
        "rates_by_hub": {},
    }

DEMO_PRESETS: list[dict[str, str]] = [
    {
        "id": "preset_tomato",
        "label": "Tomato (Tenali, AP — 50q)",
        "label_te": "టమాటా (తెనాలి, AP — 50 క్విం.)",
        "query": "Tenali nundi 50 quintals Tomato harvest chesanu",
        "origin_name": "Tenali, Guntur, Andhra Pradesh",
    },
    {
        "id": "preset_chilli",
        "label": "Red Chilli Cold Storage (Guntur, AP — 80q)",
        "label_te": "ఎండు మిర్చి కోల్డ్ స్టోరేజ్ (గుంటూరు, AP — 80 క్విం.)",
        "query": "Guntur nundi 80 quintals Red Chilli cold storage kavali",
        "origin_name": "Guntur, Andhra Pradesh",
    },
    {
        "id": "preset_banana",
        "label": "Banana Best Mandi (Vijayawada, AP — 25q)",
        "label_te": "అరటి బెస్ట్ మండి (విజయవాడ, AP — 25 క్విం.)",
        "query": "Vijayawada nundi 25 quintals Banana best mandi ekkada?",
        "origin_name": "Vijayawada, NTR, Andhra Pradesh",
    },
    {
        "id": "preset_heat",
        "label": "High Heat Emergency (Leafy Veg, Tenali — 40q)",
        "label_te": "అధిక ఉష్ణోగ్రత అత్యవసరం (ఆకుకూరలు, తెనాలి — 40 క్విం.)",
        "query": "High Heat Emergency: 40 quintals Leafy Veg in Tenali",
        "origin_name": "Tenali, Guntur, Andhra Pradesh",
    },
    {
        "id": "preset_khammam",
        "label": "Red Chilli (Khammam, Telangana — 45q)",
        "label_te": "ఎండు మిర్చి (ఖమ్మం, తెలంగాణ — 45 క్విం.)",
        "query": "45 quintals Red Chilli harvested in Khammam, Telangana",
        "origin_name": "Khammam, Telangana",
    },
    {
        "id": "preset_nashik",
        "label": "Onion (Nashik, Maharashtra — 60q)",
        "label_te": "ఉల్లిపాయ (నాసిక్, మహారాష్ట్ర — 60 క్విం.)",
        "query": "60 quintals Onion harvested in Nashik, Maharashtra",
        "origin_name": "Nashik, Maharashtra",
    },
]

# Simulated carrier / cold-storage partner metadata (never presented as live fleet API confirmation)
SIMULATED_VEHICLE_TIERS = [
    {
        "max_quintals": 19.99,
        "vehicle_type": "Tata Ace Gold",
        "capacity_range": "< 20 Quintals",
        "transport_rate_per_km": 28.0,
        "driver_name": "Venkateswara Rao (Demo Carrier)",
        "driver_phone_masked": "+91-94XXX-X1180",
        "vehicle_number": "AP-07-TX-4821",
        "estimated_arrival_mins": 25,
    },
    {
        "max_quintals": 60.0,
        "vehicle_type": "Mahindra Bolero Pickup",
        "capacity_range": "20 - 60 Quintals",
        "transport_rate_per_km": 40.0,
        "driver_name": "Srinivasulu K. (Demo Carrier)",
        "driver_phone_masked": "+91-98XXX-X6342",
        "vehicle_number": "AP-16-TG-7394",
        "estimated_arrival_mins": 35,
    },
    {
        "max_quintals": 9999.0,
        "vehicle_type": "Eicher Pro 2049 Mini Truck",
        "capacity_range": "> 60 Quintals",
        "transport_rate_per_km": 55.0,
        "driver_name": "Nageswara Rao M. (Demo Carrier)",
        "driver_phone_masked": "+91-99XXX-X2055",
        "vehicle_number": "AP-07-TH-9108",
        "estimated_arrival_mins": 45,
    },
]

