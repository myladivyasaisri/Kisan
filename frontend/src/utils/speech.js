/**
 * Persistent Dual-Tier Audio Playback & Telugu Neural TTS Engine.
 * - Unlocks shared HTMLAudioElement + AudioContext on initial user click so route navigation
 *   (/ -> /market-results -> /vehicle-booking) never triggers browser autoplay NotAllowedError.
 * - Guarantees Telugu text is NEVER spoken with an English voice.
 * - Caches server-side neural MP3 Blobs for near-zero latency and retries transient failures.
 */

let sharedAudioEl = null;
let sharedAudioCtx = null;
let currentSpeechEpoch = 0;
let activeSynthesisWatchdog = null;
const ttsBlobCache = new Map();
const MAX_TTS_CACHE = 32;

const SILENT_WAV_DATA_URI =
  "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=";

function getSharedAudioEl() {
  if (typeof window === "undefined") return null;
  if (!sharedAudioEl) {
    sharedAudioEl = new Audio();
    sharedAudioEl.preload = "auto";
  }
  return sharedAudioEl;
}

/**
 * Call synchronously inside user click ("Start Call") to unlock audio playback across all routes.
 */
export function unlockAudioOutput() {
  if (typeof window === "undefined") return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      if (!sharedAudioCtx) sharedAudioCtx = new AudioCtx();
      if (sharedAudioCtx.state === "suspended") {
        sharedAudioCtx.resume().catch(() => {});
      }
      const osc = sharedAudioCtx.createOscillator();
      const gain = sharedAudioCtx.createGain();
      gain.gain.value = 0.0001;
      osc.connect(gain);
      gain.connect(sharedAudioCtx.destination);
      osc.start(0);
      osc.stop(sharedAudioCtx.currentTime + 0.02);
    }
  } catch {
    // AudioContext optional
  }

  try {
    const el = getSharedAudioEl();
    if (el) {
      el.src = SILENT_WAV_DATA_URI;
      const p = el.play();
      if (p && typeof p.catch === "function") p.catch(() => {});
    }
  } catch {
    // Ignore unlock fallback errors
  }
}

export function stopAllSpeech() {
  currentSpeechEpoch += 1;
  if (activeSynthesisWatchdog) {
    clearTimeout(activeSynthesisWatchdog);
    activeSynthesisWatchdog = null;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // Ignore
    }
  }
  if (sharedAudioEl) {
    try {
      sharedAudioEl.onplay = null;
      sharedAudioEl.onended = null;
      sharedAudioEl.onerror = null;
      sharedAudioEl.pause();
      sharedAudioEl.currentTime = 0;
    } catch {
      // Ignore cleanup errors
    }
  }
}

export function waitForVoices(timeoutMs = 1200) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) {
    return Promise.resolve([]);
  }
  const initial = window.speechSynthesis.getVoices() || [];
  if (initial.length > 0) {
    return Promise.resolve(initial);
  }
  return new Promise((resolve) => {
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      window.speechSynthesis.onvoiceschanged = null;
      resolve(window.speechSynthesis.getVoices() || []);
    };
    window.speechSynthesis.onvoiceschanged = finish;
    setTimeout(finish, timeoutMs);
  });
}

export function findNativeVoice(voices, lang) {
  if (!voices?.length) return null;
  if (lang === "te") {
    return (
      voices.find((v) => v.lang.toLowerCase() === "te-in") ||
      voices.find((v) => v.lang.toLowerCase().startsWith("te")) ||
      voices.find((v) => v.name.toLowerCase().includes("telugu")) ||
      null
    );
  }
  if (lang === "hi") {
    return (
      voices.find((v) => v.lang.toLowerCase() === "hi-in") ||
      voices.find((v) => v.lang.toLowerCase().startsWith("hi")) ||
      voices.find((v) => v.name.toLowerCase().includes("hindi")) ||
      null
    );
  }
  return (
    voices.find((v) => v.lang.toLowerCase() === "en-in") ||
    voices.find((v) => v.lang.toLowerCase().startsWith("en")) ||
    null
  );
}

export function detectSpokenLanguage(text, fallback = "en") {
  if (/[\u0c00-\u0c7f]/.test(text)) return "te";
  if (/[\u0900-\u097f]/.test(text)) return "hi";
  const lower = text.toLowerCase();
  if (
    /\b(nundi|chesanu|ekkada|ammithe|ekkuva|labham|vasthundi|kavali|kaavali|nenu|naa|naaku|avunu|avnu|vaddu|vaddhu|avasaram|ledhu|ledu|cheyyandi|cheyyi|cheyyoddu|vahanam|ippudu)\b/.test(
      lower
    )
  ) {
    return "te";
  }
  if (/\b(maine|humne|bechna|bechu|kahan|kitna|mandi|tamatar|pyaz|mirch|kela|gaadi|haan|nahi)\b/.test(lower)) {
    return "hi";
  }
  if (/\b(harvest|harvested|grown|tomato|chilli|chillies|quintal|where|sell|arrange|transport|confirm)\b/.test(lower)) {
    return "en";
  }
  return fallback;
}

function base64ToBlobUrl(b64, mime = "audio/mpeg") {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return URL.createObjectURL(new Blob([bytes], { type: mime }));
}

async function fetchBackendTtsBlobUrl(text, lang, apiBase, offlineMode) {
  const cacheKey = `${lang}:${text}`;
  if (ttsBlobCache.has(cacheKey)) {
    return { blobUrl: ttsBlobCache.get(cacheKey), provider: "cached_tts", reason: null };
  }
  if (offlineMode) {
    return { blobUrl: null, provider: "offline", reason: "Offline mode active." };
  }

  let lastReason = "Backend TTS request failed.";
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const res = await fetch(`${apiBase}/api/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language: lang, offline_mode: offlineMode }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.audio_available && data.audio_base64) {
          const blobUrl = base64ToBlobUrl(data.audio_base64, data.mime_type || "audio/mpeg");
          ttsBlobCache.set(cacheKey, blobUrl);
          if (ttsBlobCache.size > MAX_TTS_CACHE) {
            const oldestKey = ttsBlobCache.keys().next().value;
            const oldestUrl = ttsBlobCache.get(oldestKey);
            ttsBlobCache.delete(oldestKey);
            try {
              URL.revokeObjectURL(oldestUrl);
            } catch {
              // Ignore
            }
          }
          return { blobUrl, provider: data.provider || "edge_tts", reason: null };
        }
        lastReason = data.reason || "Audio unavailable from server TTS.";
      } else {
        lastReason = `HTTP ${res.status} from /api/tts`;
      }
    } catch (err) {
      lastReason = err?.message || "Network error reaching /api/tts";
    }
  }
  return { blobUrl: null, provider: "unavailable", reason: lastReason };
}

export async function speakWithFallback({
  text,
  lang = "en",
  offlineMode = false,
  apiBase = "",
  onStart,
  onEnd,
  onUnavailable,
  onDiagnostic,
}) {
  if (!text?.trim()) {
    onEnd && onEnd();
    return;
  }
  stopAllSpeech();
  const epoch = currentSpeechEpoch;
  const bcp47 = lang === "te" ? "te-IN" : lang === "hi" ? "hi-IN" : "en-IN";
  const browserSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  // For Telugu/Hindi, server-side neural voice (te-IN-ShrutiNeural / hi-IN-SwaraNeural) sounds
  // natural & reliable when online; fallback smoothly to native OS voice when offline or offline-first.
  let tryBrowserVoice = browserSupported;
  if (browserSupported && (lang === "te" || lang === "hi") && !offlineMode) {
    // Prefer reliable server-side neural Telugu/Hindi TTS first when online so Chrome Web Speech
    // never drops syllables or hangs; fall back to native te-IN/hi-IN OS voice if network fails.
    tryBrowserVoice = false;
  }

  const playBrowserSpeech = async () => {
    if (!browserSupported) return false;
    const voices = await waitForVoices(1000);
    const nativeVoice = findNativeVoice(voices, lang);
    // Strict safety rule: NEVER read Telugu or Hindi text using an English OS voice!
    if (!nativeVoice) return false;

    return new Promise((resolve) => {
      try {
        const utt = new SpeechSynthesisUtterance(text);
        utt.lang = nativeVoice.lang || bcp47;
        utt.voice = nativeVoice;
        utt.rate = 0.96;
        let finished = false;
        const done = (ok) => {
          if (finished) return;
          finished = true;
          if (activeSynthesisWatchdog) {
            clearTimeout(activeSynthesisWatchdog);
            activeSynthesisWatchdog = null;
          }
          resolve(ok);
        };
        utt.onstart = () => {
          if (currentSpeechEpoch === epoch) onStart && onStart();
        };
        utt.onend = () => {
          if (currentSpeechEpoch === epoch) onEnd && onEnd();
          done(true);
        };
        utt.onerror = () => done(false);
        // Watchdog against Chrome Web Speech silent stalls
        activeSynthesisWatchdog = setTimeout(() => done(false), 18000);
        window.speechSynthesis.speak(utt);
      } catch {
        resolve(false);
      }
    });
  };

  if (tryBrowserVoice) {
    const ok = await playBrowserSpeech();
    if (ok || currentSpeechEpoch !== epoch) {
      onDiagnostic && onDiagnostic({ provider: "browser_speech_synthesis", lang, status: "ok" });
      return;
    }
  }

  // Server-side neural Telugu/Hindi/English TTS playback via persistent unlocked HTMLAudioElement
  const { blobUrl, provider, reason } = await fetchBackendTtsBlobUrl(text, lang, apiBase, offlineMode);
  if (currentSpeechEpoch !== epoch) return;

  if (blobUrl) {
    const audio = getSharedAudioEl();
    if (audio) {
      try {
        audio.src = blobUrl;
        audio.onplay = () => {
          if (currentSpeechEpoch === epoch) onStart && onStart();
        };
        audio.onended = () => {
          if (currentSpeechEpoch === epoch) onEnd && onEnd();
        };
        audio.onerror = () => {
          if (currentSpeechEpoch !== epoch) return;
          onDiagnostic && onDiagnostic({ provider, lang, status: "audio_element_error" });
          onUnavailable && onUnavailable("Audio playback element error");
        };
        await audio.play();
        onDiagnostic && onDiagnostic({ provider, lang, status: "ok" });
        return;
      } catch (err) {
        onDiagnostic &&
          onDiagnostic({ provider, lang, status: "autoplay_blocked", reason: err?.message });
      }
    }
  }

  // Last-resort native OS voice check (only if strictly matching te-IN / hi-IN / en-IN exists)
  if (!tryBrowserVoice && browserSupported) {
    const ok = await playBrowserSpeech();
    if (ok || currentSpeechEpoch !== epoch) {
      onDiagnostic && onDiagnostic({ provider: "browser_speech_fallback", lang, status: "ok" });
      return;
    }
  }

  if (currentSpeechEpoch === epoch) {
    onDiagnostic && onDiagnostic({ provider: provider || "none", lang, status: "failed", reason });
    onUnavailable && onUnavailable(reason);
  }
}
