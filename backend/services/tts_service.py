"""Server-side Telugu, Hindi, and English Text-to-Speech fallback service."""

import asyncio
import base64
from collections import OrderedDict
import logging
from typing import Any

import httpx

from config import get_settings

logger = logging.getLogger("kisanroute.tts")

_TTS_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_TTS_CACHE_MAX = 48

EDGE_VOICES = {
    "te": "te-IN-ShrutiNeural",
    "hi": "hi-IN-SwaraNeural",
    "en": "en-IN-NeerjaNeural",
}

GOOGLE_VOICES = {
    "te": ("te-IN", "te-IN-Standard-A"),
    "hi": ("hi-IN", "hi-IN-Standard-A"),
    "en": ("en-IN", "en-IN-Standard-A"),
}


async def _synthesize_edge_tts(text: str, voice: str) -> bytes:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


class TtsService:
    """Provides playable MP3 audio when browser lacks a native Telugu/Hindi voice."""

    @classmethod
    def synthesize(cls, text: str, language: str = "te", offline_mode: bool = False) -> dict[str, Any]:
        cleaned = text.strip()
        if not cleaned:
            return {"audio_available": False, "provider": "none", "reason": "Empty text."}

        settings = get_settings()
        if offline_mode or settings.tts_provider == "none":
            return {
                "audio_available": False,
                "provider": "none",
                "reason": "Voice playback unavailable in offline/disabled mode.",
            }

        cache_key = f"{language}:{cleaned[:1800]}"
        cached = _TTS_CACHE.get(cache_key)
        if cached:
            _TTS_CACHE.move_to_end(cache_key)
            return dict(cached)

        def _store_cache(payload: dict[str, Any]) -> dict[str, Any]:
            _TTS_CACHE[cache_key] = payload
            if len(_TTS_CACHE) > _TTS_CACHE_MAX:
                _TTS_CACHE.popitem(last=False)
            return dict(payload)

        # 1. Official Google Cloud TTS when GOOGLE_TTS_API_KEY is configured
        if settings.google_tts_api_key.strip():
            lang_code, voice_name = GOOGLE_VOICES.get(language, GOOGLE_VOICES["te"])
            try:
                url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={settings.google_tts_api_key}"
                with httpx.Client(timeout=settings.request_timeout_seconds) as client:
                    resp = client.post(
                        url,
                        json={
                            "input": {"text": cleaned[:1800]},
                            "voice": {"languageCode": lang_code, "name": voice_name},
                            "audioConfig": {"audioEncoding": "MP3"},
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                audio_b64 = data.get("audioContent")
                if audio_b64:
                    return _store_cache({
                        "audio_available": True,
                        "audio_base64": audio_b64,
                        "mime_type": "audio/mpeg",
                        "provider": "google_cloud_tts",
                        "voice": voice_name,
                    })
            except Exception as exc:
                logger.warning("Google Cloud TTS failed (%s); checking Edge TTS fallback.", exc)

        # 2. Edge Neural TTS fallback (works out-of-the-box online without paid key, with single retry)
        if settings.tts_provider in ("edge_tts", "auto", "google_cloud"):
            voice = EDGE_VOICES.get(language, EDGE_VOICES["te"])
            for attempt in range(2):
                try:
                    audio_bytes = asyncio.run(_synthesize_edge_tts(cleaned[:1800], voice))
                    if audio_bytes:
                        return _store_cache({
                            "audio_available": True,
                            "audio_base64": base64.b64encode(audio_bytes).decode("ascii"),
                            "mime_type": "audio/mpeg",
                            "provider": "edge_tts",
                            "voice": voice,
                        })
                except Exception as exc:
                    logger.warning("Edge TTS attempt %s failed for lang=%s (%s)", attempt + 1, language, exc)

        return {
            "audio_available": False,
            "provider": "unavailable",
            "reason": "Neither browser nor server-side Telugu/regional voice playback is currently available.",
        }

