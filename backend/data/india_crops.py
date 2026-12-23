"""Comprehensive Multilingual Pan-India Crop Dictionary (reference catalog, never a closed whitelist)."""

from typing import Any, Optional


def _crop(
    name: str,
    name_te: str,
    name_hi: str,
    category: str,
    english_aliases: list[str],
    tenglish_aliases: list[str],
    local_aliases: list[str],
    agmarknet: list[str],
    shelf_hours: float,
    heat_sens: float,
    hum_sens: float,
    cold_fee: float,
    cold_days: int,
    cold_spoil: float,
    base_rate: Optional[float] = None,
) -> dict[str, Any]:
    combined_aliases = list(
        dict.fromkeys(
            [name.lower(), name_te, name_hi]
            + [a for a in english_aliases]
            + [a for a in tenglish_aliases]
            + [a for a in local_aliases]
        )
    )
    rates = (
        {
            "tenali_mandi": round(base_rate * 0.94, 0),
            "vijayawada_mandi": round(base_rate * 1.04, 0),
            "guntur_yard": round(base_rate * 1.00, 0),
            "guntur_cold_storage": round(base_rate * 1.09, 0),
        }
        if base_rate is not None
        else {}
    )
    return {
        "name": name,
        "name_te": name_te,
        "name_hi": name_hi,
        "category": category,
        # Explicit multilingual dictionary schema
        "crop_english": name,
        "crop_telugu": name_te,
        "crop_hindi": name_hi,
        "crop_tenglish_aliases": list(tenglish_aliases),
        "crop_local_aliases": list(local_aliases),
        "crop_category": category,
        "crop_normalized_name": name,
        "aliases": combined_aliases,
        "agmarknet": agmarknet,
        "base_shelf_life_hours": shelf_hours,
        "heat_sensitivity": heat_sens,
        "humidity_sensitivity": hum_sens,
        "cold_storage_fee_per_quintal": cold_fee,
        "cold_storage_holding_days": cold_days,
        "cold_storage_spoilage_pct": cold_spoil,
        "baseline_default_rate": base_rate,
        "rates_by_hub": rates,
    }


EXTRA_INDIA_CROPS: dict[str, dict[str, Any]] = {
    # ===================== Vegetables – కూరగాయలు =====================
    "Carrot": _crop(
        "Carrot", "క్యారెట్ / గాజర", "गाजर", "Vegetable",
        ["carrot", "carrots"], ["gajar", "kyaret", "carrotu"],
        ["క్యారెట్", "క్యారెట్లు", "గాజర", "గాజర్", "गाजर"], ["Carrot"],
        120.0, 1.0, 1.1, 110.0, 14, 1.8, 2850.0,
    ),
    "Green Chilli": _crop(
        "Green Chilli", "పచ్చిమిర్చి", "हरी मिर्च", "Vegetable",
        ["green chilli", "green chillies", "green chili", "green chilies"],
        ["pachi mirchi", "pachimirchi", "hari mirch"],
        ["పచ్చిమిర్చి", "పచ్చి మిర్చి", "పచ్చిమిరప", "हरी मिर्च"], ["Green Chilli"],
        60.0, 1.25, 1.15, 115.0, 7, 2.5, 4200.0,
    ),
    "Beans": _crop(
        "Beans", "చిక్కుడు", "बीन्स / फली", "Vegetable",
        ["beans", "bean", "french beans", "cluster beans"],
        ["chikkudu", "chikkudukaya", "beansu"],
        ["చిక్కుడు", "చిక్కుడుకాయ", "చిక్కుడు కాయలు", "బీన్స్", "बीन्स", "फली"],
        ["French Beans (Frasbean)", "Beans"], 48.0, 1.3, 1.15, 120.0, 6, 2.5, 3100.0,
    ),
    "Beetroot": _crop(
        "Beetroot", "బీట్రూట్", "चुकंदर", "Vegetable",
        ["beetroot", "beetroots", "beet", "beets"], ["beetrootu", "chukandar"],
        ["బీట్రూట్", "బీట్‌రూట్", "చెరకు దుంప", "चुकंदर"], ["Beetroot"],
        144.0, 0.95, 1.05, 105.0, 14, 1.5, 2450.0,
    ),
    "Radish": _crop(
        "Radish", "ముల్లంగి", "मूली", "Vegetable",
        ["radish", "radishes"], ["mullangi", "mooli", "muli"],
        ["ముల్లంగి", "ముల్లంగి గడ్డ", "मूली"], ["Raddish", "Radish"],
        72.0, 1.15, 1.1, 100.0, 8, 2.2, 1650.0,
    ),
    "Brinjal": _crop(
        "Brinjal", "వంకాయ", "बैंगन", "Vegetable",
        ["brinjal", "brinjals", "eggplant", "eggplants", "aubergine"],
        ["vankaya", "vankayalu", "baingan"],
        ["వంకాయ", "వంకాయలు", "बैंगन"], ["Brinjal"],
        72.0, 1.15, 1.1, 110.0, 7, 2.5, 1950.0,
    ),
    "Cabbage": _crop(
        "Cabbage", "క్యాబేజీ", "पत्तागोभी", "Vegetable",
        ["cabbage", "cabbages", "cabage"], ["kyabeji", "kobi", "pattagobhi"],
        ["క్యాబేజీ", "క్యాబేజి", "పత్తాగోభి", "पत्तागोभी", "गोभी"], ["Cabbage"],
        96.0, 1.1, 1.1, 100.0, 10, 2.0, 1450.0,
    ),
    "Cauliflower": _crop(
        "Cauliflower", "కాలీఫ్లవర్ / గోబీ", "फूलगोभी", "Vegetable",
        ["cauliflower", "cauliflowers"], ["kaliflavar", "gobi", "phoolgobhi"],
        ["కాలీఫ్లవర్", "కాలిఫ్లవర్", "గోబీ", "గోబి", "फूलगोभी"], ["Cauliflower"],
        72.0, 1.25, 1.15, 110.0, 8, 2.5, 1850.0,
    ),
    "Okra": _crop(
        "Okra", "బెండకాయ", "भिंडी", "Vegetable",
        ["okra", "ladyfinger", "ladies finger", "lady's finger"],
        ["bendakaya", "bendakayalu", "bhindi"],
        ["బెండకాయ", "బెండకాయలు", "బెండ", "भिंडी"], ["Bhindi(Ladies Finger)"],
        36.0, 1.45, 1.2, 120.0, 5, 3.0, 2650.0,
    ),
    "Cucumber": _crop(
        "Cucumber", "దోసకాయ", "खीरा", "Vegetable",
        ["cucumber", "cucumbers"], ["dosakaya", "keera", "kheera"],
        ["దోసకాయ", "దోసకాయలు", "దోస", "కీరా", "खीरा", "ककड़ी"], ["Cucumbar(Kheera)"],
        60.0, 1.2, 1.1, 100.0, 7, 2.2, 1550.0,
    ),
    "Bottle Gourd": _crop(
        "Bottle Gourd", "సొరకాయ", "लौकी", "Vegetable",
        ["bottle gourd", "bottlegourd", "bottle gourds"], ["sorakaya", "anapakaya", "lauki"],
        ["సొరకాయ", "సొరకాయలు", "ఆనపకాయ", "लौकी", "घीया"], ["Bottle Gourd"],
        96.0, 0.95, 1.0, 95.0, 10, 1.8, 1350.0,
    ),
    "Bitter Gourd": _crop(
        "Bitter Gourd", "కాకరకాయ", "करेला", "Vegetable",
        ["bitter gourd", "bittergourd", "bitter gourds"], ["kakarakaya", "karela"],
        ["కాకరకాయ", "కాకరకాయలు", "కరెలా", "करेला"], ["Bitter Gourd"],
        72.0, 1.15, 1.1, 105.0, 8, 2.0, 2750.0,
    ),
    "Drumstick": _crop(
        "Drumstick", "మునగకాయ", "सहजन", "Vegetable",
        ["drumstick", "drumsticks", "moringa"], ["munagakaya", "mulakkada", "sahjan"],
        ["మునగకాయ", "మునగకాయలు", "మునగ", "सहजन"], ["Drumstick"],
        96.0, 0.9, 1.0, 100.0, 10, 1.8, 3200.0,
    ),
    "Pumpkin": _crop(
        "Pumpkin", "గుమ్మడికాయ", "कद्दू", "Vegetable",
        ["pumpkin", "pumpkins"], ["gummadikaya", "gummadi", "kaddu"],
        ["గుమ్మడికాయ", "గుమ్మడి", "कद्दू"], ["Pumpkin"],
        240.0, 0.7, 1.0, 90.0, 20, 1.2, 1250.0,
    ),
    "Ridge Gourd": _crop(
        "Ridge Gourd", "బీరకాయ", "तोरई", "Vegetable",
        ["ridge gourd", "ridgegourd", "ridge gourds"], ["beerakaya", "turai", "torai"],
        ["బీరకాయ", "బీరకాయలు", "బీర", "तोरई"], ["Ridgeguard(Tori)"],
        60.0, 1.2, 1.1, 105.0, 7, 2.2, 2150.0,
    ),
    "Snake Gourd": _crop(
        "Snake Gourd", "పొట్లకాయ", "चिचिंडा", "Vegetable",
        ["snake gourd", "snakegourd"], ["potlakaya", "chichinda"],
        ["పొట్లకాయ", "పొట్ల", "चिचिंडा"], ["Snakeguard"],
        72.0, 1.15, 1.1, 100.0, 7, 2.2, 1750.0,
    ),
    "Capsicum": _crop(
        "Capsicum", "క్యాప్సికమ్", "शिमला मिर्च", "Vegetable",
        ["capsicum", "bell pepper", "bell peppers"], ["kyapsikam", "shimla mirch"],
        ["క్యాప్సికమ్", "సిమ్లా మిర్చి", "బెంగళూరు మిర్చి", "शिमला मिर्च"], ["Capsicum"],
        96.0, 1.05, 1.1, 120.0, 10, 2.0, 3450.0,
    ),
    "Spinach": _crop(
        "Spinach", "పాలకూర", "पालक", "Vegetable",
        ["spinach"], ["palakura", "palak"],
        ["పాలకూర", "పాలక్", "पालक"], ["Spinach"],
        24.0, 1.8, 1.25, 120.0, 4, 3.8, 1750.0,
    ),
    "Amaranthus": _crop(
        "Amaranthus", "తోటకూర", "चौलाई", "Vegetable",
        ["amaranthus", "amaranth"], ["thotakura", "totakura", "chaulai"],
        ["తోటకూర", "चौलाई"], ["Amaranthus"],
        24.0, 1.8, 1.25, 120.0, 4, 3.8, 1650.0,
    ),
    "Sweet Potato": _crop(
        "Sweet Potato", "చిలగడదుంప", "शकरकंद", "Vegetable",
        ["sweet potato", "sweet potatoes"], ["chilagadadumpa", "genasu", "shakarkand"],
        ["చిలగడదుంప", "చిలకడదుంప", "గెనుసు గడ్డ", "शकरकंद"], ["Sweet Potato"],
        240.0, 0.7, 1.05, 95.0, 20, 1.2, 2250.0,
    ),
    "Green Peas": _crop(
        "Green Peas", "పచ్చి బఠాణీలు", "हरी मटर", "Vegetable",
        ["green peas", "green pea", "peas"], ["batani", "batanilu", "hari matar", "matar"],
        ["పచ్చి బఠాణీలు", "పచ్చి బఠాణి", "బఠానీలు", "हरी मटर"], ["Peas Wet", "Peas(Dry)"],
        48.0, 1.35, 1.15, 125.0, 8, 2.5, 4150.0,
    ),
    "Broccoli": _crop(
        "Broccoli", "బ్రోకలీ", "ब्रोकली", "Vegetable",
        ["broccoli"], ["brokali"], ["బ్రోకలీ", "ब्रोकली"], ["Broccoli"],
        72.0, 1.3, 1.15, 130.0, 10, 2.2, None,
    ),
    "Lettuce": _crop(
        "Lettuce", "లెట్యూస్", "सलाद पत्ता", "Vegetable",
        ["lettuce"], ["letyus", "salad patta"], ["లెట్యూస్", "सलाद पत्ता"], ["Lettuce"],
        36.0, 1.6, 1.2, 130.0, 6, 3.0, None,
    ),
    "Knol-khol": _crop(
        "Knol-khol", "నూల్కోల్", "गांठ गोभी", "Vegetable",
        ["knol-khol", "knolkhol", "kohlrabi", "knol khol"], ["noolkol", "ganth gobhi"],
        ["నూల్కోల్", "నూల్‌కోల్", "गांठ गोभी"], ["Knool Khol"],
        120.0, 0.95, 1.05, 100.0, 12, 1.8, None,
    ),
    "Turnip": _crop(
        "Turnip", "టర్నిప్", "शलजम", "Vegetable",
        ["turnip", "turnips"], ["tarnip", "shaljam", "shalgam"],
        ["టర్నిప్", "शलजम"], ["Turnip"],
        120.0, 0.95, 1.05, 100.0, 12, 1.8, None,
    ),
    "Garlic": _crop(
        "Garlic", "వెల్లుల్లి", "लहसुन", "Spice",
        ["garlic"], ["vellulli", "ellipaya", "lahsun"],
        ["వెల్లుల్లి", "తెల్లగడ్డ", "लहसुन"], ["Garlic"],
        480.0, 0.35, 1.15, 100.0, 30, 0.6, 11400.0,
    ),
    "Ginger": _crop(
        "Ginger", "అల్లం", "अदरक", "Spice",
        ["ginger"], ["allam", "adrak"],
        ["అల్లం", "अदरक"], ["Ginger(Green)", "Ginger(Dry)"],
        360.0, 0.45, 1.1, 100.0, 25, 0.8, 8650.0,
    ),

    # ===================== Fruits – పండ్లు =====================
    "Mango": _crop(
        "Mango", "మామిడి", "आम", "Fruit",
        ["mango", "mangoes", "mangos"], ["mamidi", "mamidikaya", "aam"],
        ["మామిడి", "మామిడికాయలు", "మామిడి పండ్లు", "आम"], ["Mango"],
        96.0, 1.15, 1.1, 130.0, 12, 2.0, 4250.0,
    ),
    "Papaya": _crop(
        "Papaya", "బొప్పాయి", "पपीता", "Fruit",
        ["papaya", "papayas"], ["boppayi", "papita"],
        ["బొప్పాయి", "బొప్పాయికాయ", "पपीता"], ["Papaya"],
        84.0, 1.2, 1.1, 125.0, 10, 2.2, 1850.0,
    ),
    "Guava": _crop(
        "Guava", "జామ", "अमरूद", "Fruit",
        ["guava", "guavas"], ["jama", "jamakaya", "amrood"],
        ["జామ", "జామకాయ", "జామపండు", "अमरूद"], ["Guava"],
        72.0, 1.2, 1.1, 125.0, 10, 2.0, 2950.0,
    ),
    "Grapes": _crop(
        "Grapes", "ద్రాక్ష", "अंगूर", "Fruit",
        ["grape", "grapes"], ["draksha", "angoor"],
        ["ద్రాక్ష", "అంగూరు", "अंगूर"], ["Grapes"],
        72.0, 1.35, 1.15, 145.0, 14, 1.8, 5650.0,
    ),
    "Pomegranate": _crop(
        "Pomegranate", "దానిమ్మ", "अनार", "Fruit",
        ["pomegranate", "pomegranates"], ["danimma", "anar"],
        ["దానిమ్మ", "దానిమ్మకాయలు", "अनार"], ["Pomegranate"],
        240.0, 0.75, 1.0, 130.0, 20, 1.2, 8450.0,
    ),
    "Watermelon": _crop(
        "Watermelon", "పుచ్చకాయ", "तरबूज", "Fruit",
        ["watermelon", "watermelons"], ["puchakaya", "tarbooz"],
        ["పుచ్చకాయ", "పుచ్చ", "तरबूज"], ["Water Melon", "Watermelon"],
        168.0, 0.85, 0.95, 100.0, 12, 1.5, 1350.0,
    ),
    "Muskmelon": _crop(
        "Muskmelon", "కర్బూజ", "खरबूजा", "Fruit",
        ["muskmelon", "muskmelons"], ["kharbuja", "karbuja"],
        ["కర్బూజ", "కర్బూజా", "खरबूजा"], ["Karbuja(Musk Melon)"],
        120.0, 1.0, 1.0, 105.0, 10, 1.8, 1950.0,
    ),
    "Orange": _crop(
        "Orange", "నారింజ", "संतरा", "Fruit",
        ["orange", "oranges"], ["kamala", "narinja", "santra"],
        ["నారింజ", "కమలా", "संतरा"], ["Orange"],
        168.0, 0.85, 1.05, 120.0, 18, 1.2, 3450.0,
    ),
    "Sweet Lime": _crop(
        "Sweet Lime", "బత్తాయి", "मौसंबी", "Fruit",
        ["sweet lime", "sweet limes", "sweetlime"], ["mosambi", "batthayi", "batai"],
        ["బత్తాయి", "బత్తాయి కాయలు", "मौसंबी", "मोसम्बी"], ["Mousambi(Sweet Lime)"],
        192.0, 0.8, 1.0, 120.0, 20, 1.1, 3250.0,
    ),
    "Apple": _crop(
        "Apple", "ఆపిల్", "सेब", "Fruit",
        ["apple", "apples"], ["aapil", "seb"],
        ["ఆపిల్", "యాపిల్", "सेब"], ["Apple"],
        240.0, 0.7, 1.0, 150.0, 25, 1.2, None,
    ),
    "Pineapple": _crop(
        "Pineapple", "అనాస", "अनानास", "Fruit",
        ["pineapple", "pineapples"], ["anasa", "ananas"],
        ["అనాస", "అనాసపండు", "అనానాసు", "अनानास"], ["Pineapple"],
        144.0, 0.9, 1.0, 125.0, 14, 1.5, None,
    ),
    "Jackfruit": _crop(
        "Jackfruit", "పనస", "कटहल", "Fruit",
        ["jackfruit", "jackfruits", "jack fruit"], ["panasa", "panasakaya", "kathal"],
        ["పనస", "పనసకాయ", "పనసపండు", "कटहल"], ["Jack Fruit"],
        120.0, 1.0, 1.05, 110.0, 10, 1.8, None,
    ),
    "Sapota": _crop(
        "Sapota", "సపోటా", "चीकू", "Fruit",
        ["sapota", "chikoo", "chiku"], ["sapota", "chiku"],
        ["సపోటా", "సపోట", "चीकू"], ["Sapota"],
        72.0, 1.25, 1.1, 120.0, 8, 2.2, 2650.0,
    ),
    "Custard Apple": _crop(
        "Custard Apple", "సీతాఫలం", "शरीफा / सीताफल", "Fruit",
        ["custard apple", "custard apples"], ["seethaphalam", "sitaphal", "sharifa"],
        ["సీతాఫలం", "సీతాఫల్", "शरीफा", "सीताफल"], ["Custard Apple (Sharifa)"],
        48.0, 1.4, 1.15, 130.0, 6, 2.5, None,
    ),
    "Lemon": _crop(
        "Lemon", "నిమ్మకాయ", "नींबू", "Fruit",
        ["lemon", "lemons", "lime", "limes"], ["nimmakaya", "nimma", "nimbu"],
        ["నిమ్మకాయ", "నిమ్మకాయలు", "నిమ్మ", "नींबू"], ["Lime"],
        192.0, 0.8, 1.05, 115.0, 20, 1.2, 4150.0,
    ),
    "Strawberry": _crop(
        "Strawberry", "స్ట్రాబెర్రీ", "स्ट्रॉबेरी", "Fruit",
        ["strawberry", "strawberries"], ["straberri"],
        ["స్ట్రాబెర్రీ", "स्ट्रॉबेरी"], ["Strawberry"],
        36.0, 1.65, 1.2, 160.0, 5, 3.0, None,
    ),
    "Litchi": _crop(
        "Litchi", "లిచీ", "लीची", "Fruit",
        ["litchi", "lychee", "lichee"], ["lichi"],
        ["లిచీ", "लीची"], ["Litchi"],
        48.0, 1.5, 1.15, 150.0, 7, 2.5, None,
    ),
    "Coconut": _crop(
        "Coconut", "కొబ్బరి", "नारियल", "Commercial",
        ["coconut", "coconuts"], ["kobbari", "kobbarikaya", "nariyal"],
        ["కొబ్బరి", "కొబ్బరికాయలు", "కొబ్బరికాయ", "नारियल"], ["Coconut"],
        480.0, 0.35, 1.0, 95.0, 20, 0.8, 3150.0,
    ),
    "Dragon Fruit": _crop(
        "Dragon Fruit", "డ్రాగన్ ఫ్రూట్", "ड्रैगन फ्रूट", "Fruit",
        ["dragon fruit", "dragon fruits", "dragonfruit"], ["dragon frut"],
        ["డ్రాగన్ ఫ్రూట్", "ड्रैगन फ्रूट"], ["Dragon Fruit"],
        120.0, 0.95, 1.05, 135.0, 12, 1.8, None,
    ),

    # ===================== Grains and Cereals – ధాన్యాలు =====================
    "Rice": _crop(
        "Rice", "బియ్యం", "चावल", "Grain & Cereal",
        ["rice"], ["biyyam", "chawal"], ["బియ్యం", "चावल"], ["Rice"],
        720.0, 0.25, 1.15, 80.0, 30, 0.4, 3450.0,
    ),
    "Wheat": _crop(
        "Wheat", "గోధుమలు", "गेहूँ", "Grain & Cereal",
        ["wheat"], ["godhuma", "godhumalu", "gehu", "gehun"],
        ["గోధుమలు", "గోధుమ", "गेहूं", "गेहूँ"], ["Wheat"],
        720.0, 0.25, 1.15, 75.0, 30, 0.4, 2420.0,
    ),
    "Maize": _crop(
        "Maize", "మొక్కజొన్న", "मक्का", "Grain & Cereal",
        ["maize", "corn"], ["mokkojonna", "mokkajonna", "makka"],
        ["మొక్కజొన్న", "మొక్కజొన్నలు", "मक्का"], ["Maize"],
        600.0, 0.3, 1.2, 75.0, 30, 0.5, 2180.0,
    ),
    "Ragi": _crop(
        "Ragi", "రాగులు", "रागी", "Grain & Cereal",
        ["ragi", "finger millet"], ["ragulu", "chollu"],
        ["రాగులు", "రాగి", "रागी"], ["Ragi (Finger Millet)"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, 3650.0,
    ),
    "Jowar": _crop(
        "Jowar", "జొన్నలు", "ज्वार", "Grain & Cereal",
        ["jowar", "sorghum"], ["jonna", "jonnalu"],
        ["జొన్నలు", "జొన్న", "ज्वार"], ["Jowar(Sorghum)"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, 3150.0,
    ),
    "Bajra": _crop(
        "Bajra", "సజ్జలు", "बाजरा", "Grain & Cereal",
        ["bajra", "pearl millet"], ["sajja", "sajjalu"],
        ["సజ్జలు", "సజ్జ", "बाजरा"], ["Bajra(Pearl Millet/Cumbu)"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, 2550.0,
    ),
    "Barley": _crop(
        "Barley", "బార్లీ", "जौ", "Grain & Cereal",
        ["barley"], ["barli", "jau"],
        ["బార్లీ", "जौ"], ["Barley (Jau)"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, 2120.0,
    ),
    "Oats": _crop(
        "Oats", "ఓట్స్", "ओट्स / जई", "Grain & Cereal",
        ["oats", "oat"], ["ots", "jai"], ["ఓట్స్", "ओट्स", "जई"], ["Oats"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, None,
    ),
    "Foxtail Millet": _crop(
        "Foxtail Millet", "కొర్రలు", "कंगनी", "Grain & Cereal",
        ["foxtail millet", "foxtail"], ["korralu", "korra", "kangni"],
        ["కొర్రలు", "కొర్ర", "కంగనీ", "कंगनी"], ["Foxtail Millet"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, None,
    ),
    "Little Millet": _crop(
        "Little Millet", "సామలు", "कुटकी", "Grain & Cereal",
        ["little millet"], ["samalu", "sama", "kutki"],
        ["సామలు", "సామ", "कुटकी"], ["Little Millet"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, None,
    ),
    "Kodo Millet": _crop(
        "Kodo Millet", "అరికెలు", "कोदो", "Grain & Cereal",
        ["kodo millet", "kodo"], ["arikelu", "arika"],
        ["అరికెలు", "ఆరికెలు", "कोदो"], ["Kodo Millet"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, None,
    ),
    "Barnyard Millet": _crop(
        "Barnyard Millet", "ఊదలు", "सांवा", "Grain & Cereal",
        ["barnyard millet"], ["oodalu", "udalu", "sanwa"],
        ["ఊదలు", "उदालू", "सांवा"], ["Barnyard Millet"],
        720.0, 0.25, 1.1, 75.0, 30, 0.4, None,
    ),

    # ===================== Pulses – పప్పుధాన్యాలు =====================
    "Red Gram": _crop(
        "Red Gram", "కందులు", "अरहर / तुअर", "Pulse",
        ["red gram", "redgram", "pigeon pea", "pigeonpea", "toor", "tur", "arhar"],
        ["kandulu", "kandi"],
        ["కందులు", "కంది", "కందిపప్పు", "अरहर", "तुअर"], ["Arhar (Tur/Red Gram)(Whole)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, 9650.0,
    ),
    "Green Gram": _crop(
        "Green Gram", "పెసలు", "मूंग", "Pulse",
        ["green gram", "greengram", "moong", "mung"], ["pesalu", "pesara"],
        ["పెసలు", "పెసర", "పెసరపప్పు", "मूंग"], ["Green Gram (Moong)(Whole)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, 8350.0,
    ),
    "Black Gram": _crop(
        "Black Gram", "మినుములు", "उड़द", "Pulse",
        ["black gram", "blackgram", "urad"], ["minumulu", "minumu", "minapa"],
        ["మినుములు", "మినుము", "మినప్పప్పు", "उड़द"], ["Black Gram (Urd Beans)(Whole)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, 8850.0,
    ),
    "Bengal Gram": _crop(
        "Bengal Gram", "శనగలు", "चना", "Pulse",
        ["bengal gram", "bengalgram", "chickpea", "chickpeas", "chana"],
        ["senagalu", "sanagalu", "chana"],
        ["శనగలు", "శనగ", "శెనగలు", "चना"], ["Bengal Gram(Gram)(Whole)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, 5950.0,
    ),
    "Cowpea": _crop(
        "Cowpea", "అలసందలు", "लोबिया", "Pulse",
        ["cowpea", "cowpeas", "black eyed pea"], ["alasandalu", "bobbarlu", "lobiya"],
        ["అలసందలు", "బొబ్బర్లు", "लोबिया"], ["Cowpea(Lobia/Karamani)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, None,
    ),
    "Horse Gram": _crop(
        "Horse Gram", "ఉలవలు", "कुल्थी", "Pulse",
        ["horse gram", "horsegram"], ["ulavalu", "ulava", "kulthi"],
        ["ఉలవలు", "ఉలవ", "कुल्थी"], ["Kulthi(Horse Gram)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, None,
    ),
    "Field Peas": _crop(
        "Field Peas", "బఠాణీలు", "मटर", "Pulse",
        ["field peas", "field pea", "dry peas"], ["batanilu", "batani", "matar"],
        ["బఠాణీలు", "బఠానీలు", "మటర్", "मटर"], ["Peas(Dry)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, None,
    ),
    "Lentils": _crop(
        "Lentils", "మసూర్ పప్పు", "मसूर", "Pulse",
        ["lentil", "lentils", "masoor"], ["masoor", "masur"],
        ["మసూర్ పప్పు", "మసూర్", "मसूर"], ["Lentil (Masur)(Whole)"],
        720.0, 0.25, 1.15, 85.0, 30, 0.4, 6250.0,
    ),

    # ===================== Oilseeds – నూనె గింజలు =====================
    "Groundnut": _crop(
        "Groundnut", "వేరుశనగ", "मूंगफली", "Oilseed",
        ["groundnut", "groundnuts", "peanut", "peanuts"],
        ["verusenaga", "verushanaga", "pallilu", "moongfali"],
        ["వేరుశనగ", "వేరుశెనగ", "పల్లీలు", "मूंगफली"], ["Groundnut"],
        480.0, 0.35, 1.25, 95.0, 25, 0.6, 6350.0,
    ),
    "Sunflower": _crop(
        "Sunflower", "పొద్దుతిరుగుడు", "सूरजमुखी", "Oilseed",
        ["sunflower", "sunflowers"], ["poddu tirugudu", "poddutirugudu", "surajmukhi"],
        ["పొద్దుతిరుగుడు", "సూర్యకాంతి", "सूरजमुखी"], ["Sunflower"],
        600.0, 0.3, 1.15, 80.0, 30, 0.5, 5850.0,
    ),
    "Soybean": _crop(
        "Soybean", "సోయాబీన్", "सोयाबीन", "Oilseed",
        ["soybean", "soybeans", "soyabean", "soyabeans", "soya"],
        ["soyabeen", "soya"],
        ["సోయాబీన్", "సోయా", "सोयाबीन"], ["Soyabean"],
        600.0, 0.3, 1.15, 80.0, 30, 0.5, 4550.0,
    ),
    "Sesame": _crop(
        "Sesame", "నువ్వులు", "तिल", "Oilseed",
        ["sesame", "gingelly"], ["nuvvulu", "til"],
        ["నువ్వులు", "నువ్వు", "तिल"], ["Sesamum(Sesame,Gingelly,Til)"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, 11850.0,
    ),
    "Mustard": _crop(
        "Mustard", "ఆవాలు", "सरसों", "Oilseed",
        ["mustard", "mustard seed"], ["avalu", "sarson"],
        ["ఆవాలు", "सरसों"], ["Mustard"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, 5650.0,
    ),
    "Castor": _crop(
        "Castor", "ఆముదాలు", "अरंडी", "Oilseed",
        ["castor", "castor seed"], ["amudalu", "amudam", "arandi"],
        ["ఆముదాలు", "ఆముదం", "अरंडी"], ["Castor Seed"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, 6150.0,
    ),
    "Safflower": _crop(
        "Safflower", "కుసుమలు", "कुसुम", "Oilseed",
        ["safflower"], ["kusumalu", "kusuma"], ["కుసుమలు", "కుసుమ", "कुसुम"], ["Safflower"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, None,
    ),
    "Linseed": _crop(
        "Linseed", "అవిసెలు", "अलसी", "Oilseed",
        ["linseed", "flaxseed"], ["aviselu", "avise", "alsi"],
        ["అవిసెలు", "అవిసె", "अलसी"], ["Linseed"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, None,
    ),
    "Niger Seed": _crop(
        "Niger Seed", "గుర్రపు నువ్వులు", "रामतिल", "Oilseed",
        ["niger seed", "nigerseed"], ["gurrapu nuvvulu", "ramtil"],
        ["గుర్రపు నువ్వులు", "रामतिल"], ["Niger Seed (Ramtil)"],
        720.0, 0.25, 1.1, 85.0, 30, 0.4, None,
    ),

    # ===================== Commercial & Plantation – వాణిజ్య పంటలు =====================
    "Cotton": _crop(
        "Cotton", "పత్తి", "कपास", "Commercial",
        ["cotton"], ["kapas", "patthi", "patti"],
        ["పత్తి", "కపాస్", "कपास"], ["Cotton"],
        720.0, 0.2, 1.2, 90.0, 30, 0.4, 7150.0,
    ),
    "Sugarcane": _crop(
        "Sugarcane", "చెరకు", "गन्ना", "Commercial",
        ["sugarcane", "sugar cane"], ["cheraku", "ganna"],
        ["చెరకు", "గన్న", "गन्ना"], ["Sugarcane"],
        120.0, 0.85, 0.9, 90.0, 7, 1.5, 345.0,
    ),
    "Tobacco": _crop(
        "Tobacco", "పొగాకు", "तंबाकू", "Commercial",
        ["tobacco"], ["pogaku", "tambaku"],
        ["పొగాకు", "तंबाकू"], ["Tobacco"],
        720.0, 0.25, 1.25, 110.0, 30, 0.5, 16500.0,
    ),
    "Tea": _crop(
        "Tea", "తేయాకు", "चाय", "Commercial",
        ["tea", "tea leaves"], ["teyaku", "chai"],
        ["తేయాకు", "चाय"], ["Tea"],
        360.0, 0.4, 1.1, 100.0, 30, 0.6, None,
    ),
    "Coffee": _crop(
        "Coffee", "కాఫీ", "कॉफी", "Commercial",
        ["coffee", "coffee beans"], ["kafi"],
        ["కాఫీ", "कॉफी"], ["Coffee"],
        720.0, 0.25, 1.1, 100.0, 30, 0.4, None,
    ),
    "Rubber": _crop(
        "Rubber", "రబ్బరు", "रबर", "Commercial",
        ["rubber"], ["rabbaru"], ["రబ్బరు", "रबर"], ["Rubber"],
        720.0, 0.2, 1.0, 95.0, 30, 0.4, None,
    ),
    "Jute": _crop(
        "Jute", "జనపనార", "जूट / पटसन", "Commercial",
        ["jute"], ["janapanara", "goggu"], ["జనపనార", "जूट", "पटसन"], ["Jute"],
        720.0, 0.2, 1.1, 90.0, 30, 0.4, None,
    ),
    "Arecanut": _crop(
        "Arecanut", "వక్కలు", "सुपारी", "Commercial",
        ["arecanut", "areca nut", "betel nut"], ["vakkalu", "supari"],
        ["వక్కలు", "వక్క", "సోపారి", "सुपारी"], ["Arecanut(Betelnut/Supari)"],
        720.0, 0.25, 1.15, 100.0, 30, 0.4, None,
    ),
    "Cashew": _crop(
        "Cashew", "జీడిపప్పు / జీడి", "काजू", "Commercial",
        ["cashew", "cashews", "cashew nut", "cashew nuts"],
        ["jeedipappu", "jeedi", "munta mamidi", "kaju"],
        ["జీడిపప్పు", "జీడి", "జీడిమామిడి", "काजू"], ["Cashewnuts"],
        480.0, 0.35, 1.1, 110.0, 30, 0.5, None,
    ),

    # ===================== Spices – సుగంధ ద్రవ్యాలు =====================
    "Coriander": _crop(
        "Coriander", "ధనియాలు", "धनिया", "Spice",
        ["coriander", "coriander leaves", "cilantro"],
        ["dhaniyalu", "kothimeera", "dhaniya"],
        ["ధనియాలు", "కొత్తిమీర", "धनिया"], ["Coriander(Leaves)", "Coriander seed"],
        48.0, 1.5, 1.2, 130.0, 5, 3.5, 6800.0,
    ),
    "Cumin": _crop(
        "Cumin", "జీలకర్ర", "जीरा", "Spice",
        ["cumin", "cumin seed", "cumin seeds"], ["jeelakarra", "jeera"],
        ["జీలకర్ర", "जीरा"], ["Cummin Seed(Jeera)"],
        720.0, 0.25, 1.1, 100.0, 30, 0.4, None,
    ),
    "Black Pepper": _crop(
        "Black Pepper", "మిరియాలు", "काली मिर्च", "Spice",
        ["black pepper", "peppercorn"], ["miriyalu", "kali mirch"],
        ["మిరియాలు", "నల్ల మిరియాలు", "काली मिर्च"], ["Black pepper"],
        720.0, 0.25, 1.1, 110.0, 30, 0.4, None,
    ),
    "Cardamom": _crop(
        "Cardamom", "యాలకులు", "इलायची", "Spice",
        ["cardamom", "cardamoms"], ["yalakulu", "elachi", "elaichi"],
        ["యాలకులు", "యాలక్కాయలు", "इलायची"], ["Cardamoms"],
        720.0, 0.25, 1.15, 120.0, 30, 0.4, None,
    ),
    "Clove": _crop(
        "Clove", "లవంగాలు", "लौंग", "Spice",
        ["clove", "cloves"], ["lavangalu", "laung"],
        ["లవంగాలు", "లవంగం", "लौंग"], ["Cloves"],
        720.0, 0.25, 1.1, 110.0, 30, 0.4, None,
    ),
    "Cinnamon": _crop(
        "Cinnamon", "దాల్చిన చెక్క", "दालचीनी", "Spice",
        ["cinnamon"], ["dalchina chekka", "dalchini"],
        ["దాల్చిన చెక్క", "దాల్చిన", "दालचीनी"], ["Cinnamon(Dalchini)"],
        720.0, 0.25, 1.1, 110.0, 30, 0.4, None,
    ),
    "Fenugreek": _crop(
        "Fenugreek", "మెంతులు", "मेथी", "Spice",
        ["fenugreek", "fenugreek seeds"], ["menthulu", "mentulu", "methi"],
        ["మెంతులు", "మెంతి", "मेथी"], ["Methi Seeds"],
        720.0, 0.25, 1.1, 100.0, 30, 0.4, None,
    ),
    "Fennel": _crop(
        "Fennel", "సోంపు", "सौंफ", "Spice",
        ["fennel", "fennel seeds"], ["sompu", "saunf"],
        ["సోంపు", "सौंफ"], ["Soanf"],
        720.0, 0.25, 1.1, 100.0, 30, 0.4, None,
    ),
    "Tamarind": _crop(
        "Tamarind", "చింతపండు", "इमली", "Spice",
        ["tamarind"], ["chintapandu", "imli"],
        ["చింతపండు", "చింతకాయ", "इमली"], ["Tamarind Fruit"],
        600.0, 0.3, 1.1, 100.0, 30, 0.5, 8900.0,
    ),
    "Curry Leaves": _crop(
        "Curry Leaves", "కరివేపాకు", "कड़ी पत्ता", "Spice",
        ["curry leaves", "curry leaf"], ["karivepaku", "kadi patta"],
        ["కరివేపాకు", "కరివేప", "कड़ी पत्ता"], ["Curry Leaves"],
        36.0, 1.5, 1.2, 120.0, 5, 3.0, None,
    ),

    # ===================== Flowers & Horticulture – పూలు మరియు ఉద్యాన పంటలు =====================
    "Rose": _crop(
        "Rose", "గులాబీ", "गुलाब", "Flowers & Horticulture",
        ["rose", "roses"], ["gulabi", "gulab"],
        ["గులాబీ", "గులాబీ పూలు", "गुलाब"], ["Rose(Loose)", "Rose(Local)"],
        24.0, 1.85, 1.25, 150.0, 4, 4.0, None,
    ),
    "Jasmine": _crop(
        "Jasmine", "మల్లె", "चमेली / मोगरा", "Flowers & Horticulture",
        ["jasmine"], ["malle", "mallepulu", "chameli"],
        ["మల్లె", "మల్లెపూలు", "चमेली"], ["Jasmine"],
        18.0, 1.95, 1.3, 160.0, 3, 4.5, None,
    ),
    "Marigold": _crop(
        "Marigold", "బంతి", "गेंदा", "Flowers & Horticulture",
        ["marigold", "marigolds"], ["banthi", "banti", "genda"],
        ["బంతి", "బంతిపూలు", "గెందా", "गेंदा"], ["Marigold(Calcutta)", "Marigold(loose)"],
        30.0, 1.7, 1.2, 140.0, 4, 3.5, None,
    ),
    "Chrysanthemum": _crop(
        "Chrysanthemum", "చామంతి", "गुलदाउदी", "Flowers & Horticulture",
        ["chrysanthemum", "chrysanthemums"], ["chamanthi", "chamanti", "guldaudi"],
        ["చామంతి", "చామంతి పూలు", "गुलदाउदी"], ["Chrysanthemum"],
        36.0, 1.6, 1.2, 140.0, 5, 3.0, None,
    ),
    "Tuberose": _crop(
        "Tuberose", "సంపంగి", "रजनीगंधा", "Flowers & Horticulture",
        ["tuberose", "rajnigandha"], ["sampangi", "rajnigandha"],
        ["సంపంగి", "సంపంగి పూలు", "रजनीगंधा"], ["Tube Rose(Single)", "Tube Rose(Double)"],
        24.0, 1.8, 1.25, 150.0, 4, 3.8, None,
    ),
    "Hibiscus": _crop(
        "Hibiscus", "మందారం", "गुड़हल", "Flowers & Horticulture",
        ["hibiscus"], ["mandaram", "gudhal"],
        ["మందారం", "మందార పూలు", "गुड़हल"], ["Hibiscus"],
        24.0, 1.8, 1.2, 150.0, 4, 3.8, None,
    ),
    "Gerbera": _crop(
        "Gerbera", "జెర్బెరా", "जरबेरा", "Flowers & Horticulture",
        ["gerbera", "gerberas"], ["jerbera"],
        ["జెర్బెరా", "जरबेरा"], ["Gerbera"],
        36.0, 1.6, 1.2, 160.0, 5, 3.0, None,
    ),
    "Fodder Crops": _crop(
        "Fodder Crops", "పశుగ్రాస పంటలు", "चारा फसलें", "Flowers & Horticulture",
        ["fodder crops", "fodder crop", "fodder", "green fodder"],
        ["pashugrasam", "pasugrasam", "chara"],
        ["పశుగ్రాస పంటలు", "పశుగ్రాసం", "గడ్డి", "चारा"], ["Green Fodder"],
        48.0, 1.4, 1.15, 90.0, 5, 3.0, None,
    ),
    "Nursery Plants": _crop(
        "Nursery Plants", "నర్సరీ మొక్కలు", "नर्सरी पौधे", "Flowers & Horticulture",
        ["nursery plants", "nursery plant", "saplings", "seedlings"],
        ["narsari mokkalu", "mokkalu"],
        ["నర్సరీ మొక్కలు", "మొక్కలు", "नर्सरी पौधे"], ["Nursery Plants"],
        72.0, 1.2, 1.1, 100.0, 7, 2.0, None,
    ),
}
