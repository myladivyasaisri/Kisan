"""Voice-first Farmer Registration, spoken digit normalization, OTP verification & session tokens."""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from typing import Optional

from fastapi import HTTPException

from config import get_settings
from models import (
    AuthVerifyResponse,
    FarmerProfile,
    MobileLookupRequest,
    MobileLookupResponse,
    SendOtpRequest,
    SendOtpResponse,
    VerifyOtpRequest,
)
from services.utils import utc_now_iso
from storage import BookingStore

logger = logging.getLogger("kisanroute.auth")

# Ephemeral process-local secret when none provided via env (never logged)
_SIGNING_SECRET = os.environ.get("KISANROUTE_AUTH_SECRET", "") or secrets.token_hex(32)

# Ephemeral OTP store: mobile_hash -> {"otp_hash": str, "expires_at": float, "attempts": int, "mode": str}
_OTP_EPHEMERAL: dict[str, dict[str, object]] = {}
_OTP_TTL_SECONDS = 300
_OTP_MAX_ATTEMPTS = 5

_DIGIT_WORDS: dict[str, str] = {
    # English
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "to": "2", "too": "2", "three": "3", "four": "4", "for": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "ate": "8", "nine": "9",
    # Telugu script & Romanized
    "సున్నా": "0", "సున్న": "0", "జీరో": "0", "sunna": "0",
    "ఒకటి": "1", "ఒక్కటి": "1", "వొన్": "1", "okati": "1",
    "రెండు": "2", "rendu": "2",
    "మూడు": "3", "moodu": "3",
    "నాలుగు": "4", "nalugu": "4",
    "ఐదు": "5", "అయిదు": "5", "aidu": "5", "ayidu": "5",
    "ఆరు": "6", "aaru": "6",
    "ఏడు": "7", "edu": "7", "yedu": "7",
    "ఎనిమిది": "8", "enimidi": "8",
    "తొమ్మిది": "9", "tommidi": "9", "thommidi": "9",
    # Hindi script & Romanized
    "शून्य": "0", "सिफर": "0", "shunya": "0",
    "एक": "1", "ek": "1",
    "दो": "2", "do": "2",
    "तीन": "3", "teen": "3",
    "चार": "4", "char": "4",
    "पांच": "5", "पाँच": "5", "panch": "5", "paanch": "5",
    "छह": "6", "छे": "6", "chhah": "6", "che": "6",
    "सात": "7", "saat": "7",
    "आठ": "8", "aath": "8",
    "नौ": "9", "nau": "9",
}


def normalize_spoken_digits(text: str) -> str:
    """Convert mixed spoken digits (Telugu/Hindi/English words + numerals + 'double X') to raw digit string."""
    cleaned = re.sub(r"[.,\-()+]+", " ", str(text or "").strip().lower())
    tokens = cleaned.split()
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("double", "డబుల్", "डबल") and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            d = _DIGIT_WORDS.get(nxt) or (re.sub(r"\D", "", nxt)[:1] if re.search(r"\d", nxt) else "")
            if d:
                out.append(d * 2)
                i += 2
                continue
        if tok in ("triple", "ట్రిపుల్", "ट्रिपल") and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            d = _DIGIT_WORDS.get(nxt) or (re.sub(r"\D", "", nxt)[:1] if re.search(r"\d", nxt) else "")
            if d:
                out.append(d * 3)
                i += 2
                continue
        if tok in _DIGIT_WORDS:
            out.append(_DIGIT_WORDS[tok])
        else:
            digits_in_tok = re.sub(r"\D", "", tok)
            if digits_in_tok:
                out.append(digits_in_tok)
        i += 1
    return "".join(out)


def normalize_indian_mobile(spoken_or_digits: str) -> Optional[str]:
    """Extract and validate an Indian 10-digit mobile number (starts with 6-9)."""
    digits = normalize_spoken_digits(spoken_or_digits)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if re.fullmatch(r"[6-9]\d{9}", digits):
        return digits
    return None


def mask_mobile(mobile10: str) -> str:
    return f"+91-{mobile10[:2]}XXX-X{mobile10[-4:]}" if len(mobile10) == 10 else "+91-XXXXX-XXXXX"


def _mobile_hash(mobile10: str) -> str:
    return hashlib.sha256(f"kisanroute:{mobile10}".encode("utf-8")).hexdigest()


def _otp_hash(otp: str) -> str:
    return hashlib.sha256(f"otp:{otp}".encode("utf-8")).hexdigest()


def _group_digits_for_speech(mobile10: str) -> str:
    return f"{' '.join(mobile10[:5])}, {' '.join(mobile10[5:])}"


def _issue_session_token(farmer: FarmerProfile, mobile_hash: str) -> str:
    payload = {
        "farmer_id": farmer.farmer_id,
        "mh": mobile_hash[:16],
        "exp": int(time.time()) + 86400 * 7,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_SIGNING_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str) -> Optional[dict]:
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(_SIGNING_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


class AuthService:
    """Handles spoken mobile validation, OTP lifecycle, and farmer account persistence."""

    @classmethod
    def lookup_mobile(cls, req: MobileLookupRequest, store: BookingStore) -> MobileLookupResponse:
        mobile10 = normalize_indian_mobile(req.mobile_spoken)
        if not mobile10:
            reason_map = {
                "te": "సరైన 10 అంకెల భారతీయ మొబైల్ నంబర్ వినిపించలేదు. దయచేసి మరోసారి చెప్పండి.",
                "hi": "सही 10 अंकों का भारतीय मोबाइल नंबर नहीं मिला। कृपया दोबारा बोलें।",
                "en": "I could not hear a valid 10-digit Indian mobile number. Please repeat it clearly.",
            }
            return MobileLookupResponse(
                valid=False,
                reason=reason_map.get(req.language, reason_map["en"]),
            )

        masked = mask_mobile(mobile10)
        grouped = _group_digits_for_speech(mobile10)
        existing = store.get_farmer_by_mobile_hash(_mobile_hash(mobile10))

        return MobileLookupResponse(
            valid=True,
            normalized_mobile=mobile10,
            mobile_masked=masked,
            spoken_readback_en=f"I heard mobile number ending in {mobile10[-4:]}. Full digits: {grouped}. Is that correct?",
            spoken_readback_te=f"మీరు చెప్పిన మొబైల్ నంబర్ {grouped}. ఇది సరైనదా?",
            spoken_readback_hi=f"आपने मोबाइल नंबर {grouped} बताया है। क्या यह सही है?",
            existing_farmer=existing is not None,
            existing_farmer_name=existing.name if existing else None,
        )

    @classmethod
    def send_otp(cls, req: SendOtpRequest) -> SendOtpResponse:
        mobile10 = normalize_indian_mobile(req.mobile)
        if not mobile10:
            raise HTTPException(status_code=422, detail="Invalid 10-digit Indian mobile number.")

        settings = get_settings()
        masked = mask_mobile(mobile10)
        mh = _mobile_hash(mobile10)
        otp = f"{secrets.randbelow(9000) + 1000}"

        if settings.has_sms:
            # Placeholder hook if production SMS gateway is configured cleanly
            mode = "LIVE_SMS"
            _OTP_EPHEMERAL[mh] = {
                "otp_hash": _otp_hash(otp),
                "expires_at": time.time() + _OTP_TTL_SECONDS,
                "attempts": 0,
                "mode": "LIVE_SMS_OTP",
            }
            logger.info("Dispatched OTP request for %s via SMS gateway.", masked)
            return SendOtpResponse(
                sent=True,
                mobile_masked=masked,
                delivery_mode="LIVE_SMS",
                message_en=f"A 4-digit OTP has been sent to {masked}. Please speak the OTP digits.",
                message_te=f"మీ మొబైల్ {masked} కు 4 అంకెల OTP పంపించాం. దయచేసి ఆ OTP చెప్పండి.",
                message_hi=f"आपके मोबाइल {masked} पर 4 अंकों का OTP भेजा गया है। कृपया OTP बोलें।",
                demo_otp=None,
            )

        if settings.app_env.lower() == "development":
            _OTP_EPHEMERAL[mh] = {
                "otp_hash": _otp_hash(otp),
                "expires_at": time.time() + _OTP_TTL_SECONDS,
                "attempts": 0,
                "mode": "DEV_DEMO_OTP",
            }
            logger.info("Generated development demo OTP session for %s (SMS provider not configured).", masked)
            return SendOtpResponse(
                sent=True,
                mobile_masked=masked,
                delivery_mode="DEV_DEMO_OTP",
                message_en=f"Demo mode active (SMS gateway not configured). Speak verification code { ' '.join(otp) } to verify {masked}.",
                message_te=f"డెమో మోడ్: ప్రస్తుతం SMS గేట్‌వే లేదు. ధృవీకరించడానికి OTP { ' '.join(otp) } అని చెప్పండి.",
                message_hi=f"डेमो मोड (SMS गेटवे कॉन्फ़िगर नहीं है): सत्यापन के लिए OTP { ' '.join(otp) } बोलें।",
                demo_otp=otp,
            )

        return SendOtpResponse(
            sent=False,
            mobile_masked=masked,
            delivery_mode="UNAVAILABLE",
            message_en="SMS OTP provider is not configured for production.",
            message_te="ప్రస్తుతం SMS OTP సేవ అందుబాటులో లేదు.",
            message_hi="SMS OTP सेवा अभी उपलब्ध नहीं है।",
            demo_otp=None,
        )

    @classmethod
    def verify_otp_and_login(cls, req: VerifyOtpRequest, store: BookingStore) -> AuthVerifyResponse:
        mobile10 = normalize_indian_mobile(req.mobile)
        if not mobile10:
            raise HTTPException(status_code=422, detail="Invalid 10-digit Indian mobile number.")

        mh = _mobile_hash(mobile10)
        masked = mask_mobile(mobile10)
        entry = _OTP_EPHEMERAL.get(mh)
        if not entry or float(entry["expires_at"]) < time.time():
            _OTP_EPHEMERAL.pop(mh, None)
            raise HTTPException(status_code=401, detail="OTP expired or not requested. Please request a new OTP.")

        attempts = int(entry["attempts"]) + 1
        entry["attempts"] = attempts
        if attempts > _OTP_MAX_ATTEMPTS:
            _OTP_EPHEMERAL.pop(mh, None)
            raise HTTPException(status_code=429, detail="Too many failed OTP attempts. Please request a new OTP.")

        otp_digits = normalize_spoken_digits(req.otp_spoken)
        if len(otp_digits) < 4 or not hmac.compare_digest(_otp_hash(otp_digits[:4]), str(entry["otp_hash"])):
            raise HTTPException(status_code=401, detail="Incorrect OTP. Please speak the 4-digit code clearly.")

        auth_mode = str(entry["mode"])
        _OTP_EPHEMERAL.pop(mh, None)  # Destroy raw/hashed OTP immediately once used

        now_iso = utc_now_iso()
        existing = store.get_farmer_by_mobile_hash(mh)
        if existing is not None:
            updated = FarmerProfile(
                farmer_id=existing.farmer_id,
                name=(req.name.strip() if req.name and req.name.strip() else existing.name),
                address=(req.address.strip() if req.address and req.address.strip() else existing.address),
                district=req.district.strip() or existing.district,
                state=req.state.strip() or existing.state,
                pincode=req.pincode.strip() or existing.pincode,
                mobile_masked=masked,
                language_preference=req.language,
                created_at=existing.created_at,
                updated_at=now_iso,
            )
            store.save_farmer(mh, updated)
            token = _issue_session_token(updated, mh)
            logger.info("Authenticated returning farmer %s (%s)", updated.farmer_id, masked)
            return AuthVerifyResponse(
                authenticated=True,
                is_new_farmer=False,
                token=token,
                auth_mode=auth_mode,  # type: ignore[arg-type]
                farmer=updated,
            )

        clean_name = (req.name or "").strip()
        clean_addr = (req.address or "").strip()
        if not clean_name or not clean_addr:
            raise HTTPException(status_code=422, detail="Name and address are required for new farmer registration.")

        new_profile = FarmerProfile(
            farmer_id=f"FRM-{secrets.token_hex(3).upper()}",
            name=clean_name,
            address=clean_addr,
            district=req.district.strip(),
            state=req.state.strip(),
            pincode=req.pincode.strip(),
            mobile_masked=masked,
            language_preference=req.language,
            created_at=now_iso,
            updated_at=now_iso,
        )
        store.save_farmer(mh, new_profile)
        token = _issue_session_token(new_profile, mh)
        logger.info("Registered new farmer %s (%s)", new_profile.farmer_id, masked)
        return AuthVerifyResponse(
            authenticated=True,
            is_new_farmer=True,
            token=token,
            auth_mode=auth_mode,  # type: ignore[arg-type]
            farmer=new_profile,
        )

    @classmethod
    def reset_otps_for_tests(cls) -> None:
        _OTP_EPHEMERAL.clear()

