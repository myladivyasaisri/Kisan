import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { useNavigate } from "react-router-dom";
import {
  detectSpokenLanguage,
  speakWithFallback,
  stopAllSpeech,
  unlockAudioOutput,
} from "../utils/speech";
import { classifyStageIntentLocal, classifyTransportIntent } from "../utils/voiceIntent";
import {
  createSpeechTurnManager,
  DEFAULT_NO_SPEECH_TIMEOUT_MS,
  DEFAULT_POST_SPEECH_SILENCE_MS,
} from "../utils/voiceTurnManager";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";
const VOICE_SESSION_KEY = "kisanroute_voice_session_v4";
const FARMER_AUTH_KEY = "kisanroute_farmer_auth_v1";

export const VOICE_STATES = {
  IDLE: "IDLE",
  REQUESTING_MICROPHONE_PERMISSION: "REQUESTING_MICROPHONE_PERMISSION",
  FARMER_REGISTRATION_NAME: "FARMER_REGISTRATION_NAME",
  FARMER_REGISTRATION_ADDRESS: "FARMER_REGISTRATION_ADDRESS",
  FARMER_REGISTRATION_MOBILE: "FARMER_REGISTRATION_MOBILE",
  VERIFYING_OTP: "VERIFYING_OTP",
  REGISTRATION_CONFIRMATION: "REGISTRATION_CONFIRMATION",
  LISTENING_TO_HARVEST: "LISTENING_TO_HARVEST",
  CONFIRMING_HARVEST_DETAILS: "CONFIRMING_HARVEST_DETAILS",
  ANALYZING_MARKETS: "ANALYZING_MARKETS",
  SPEAKING_MARKET_RESULTS: "SPEAKING_MARKET_RESULTS",
  WAITING_FOR_TRANSPORT_DECISION: "WAITING_FOR_TRANSPORT_DECISION",
  SEARCHING_FOR_DRIVERS: "SEARCHING_FOR_DRIVERS",
  SPEAKING_VEHICLE_OPTIONS: "SPEAKING_VEHICLE_OPTIONS",
  WAITING_FOR_BOOKING_CONFIRMATION: "WAITING_FOR_BOOKING_CONFIRMATION",
  CREATING_BOOKING: "CREATING_BOOKING",
  BOOKING_CONFIRMED: "BOOKING_CONFIRMED",
  COMPLETED: "COMPLETED",
  ERROR: "ERROR",
  // Compatibility aliases
  CONNECTING_AUDIO: "REQUESTING_MICROPHONE_PERMISSION",
  LISTENING: "LISTENING_TO_HARVEST",
  FARMER_SPEAKING: "LISTENING_TO_HARVEST",
  PROCESSING_FARMER_SPEECH: "ANALYZING_MARKETS",
  AI_SPEAKING: "SPEAKING_MARKET_RESULTS",
  CONFIRMING_DETAILS: "CONFIRMING_HARVEST_DETAILS",
  TRANSCRIPT_CONFIRMATION: "CONFIRMING_HARVEST_DETAILS",
  BOOKING_FAILED: "ERROR",
};

function makeConversationId() {
  return `KR-CALL-${Date.now().toString(36).toUpperCase()}`;
}

function loadPersistedSession() {
  try {
    const raw = sessionStorage.getItem(VOICE_SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (
      parsed.voiceState === VOICE_STATES.CREATING_BOOKING ||
      parsed.voiceState === VOICE_STATES.ANALYZING_MARKETS ||
      parsed.voiceState === VOICE_STATES.REQUESTING_MICROPHONE_PERMISSION
    ) {
      parsed.voiceState = VOICE_STATES.IDLE;
    }
    return parsed;
  } catch {
    return null;
  }
}

function loadFarmerAuth() {
  try {
    const raw = localStorage.getItem(FARMER_AUTH_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.authenticated && parsed?.farmer ? parsed : null;
  } catch {
    return null;
  }
}

const VoiceFlowContext = createContext(null);

export function VoiceFlowProvider({
  children,
  lang,
  onSelectLanguage,
  offlineMode,
  analysis,
  onAnalysisReady,
  selectedOptionId,
  onSelectOption,
  onBookingSaved,
}) {
  const navigate = useNavigate();
  const initialSession = loadPersistedSession();

  const [farmerAuth, setFarmerAuth] = useState(() => loadFarmerAuth());
  const [regDraft, setRegDraft] = useState({
    name: "",
    address: "",
    district: "",
    state: "",
    pincode: "",
    mobileNormalized: "",
    mobileMasked: "",
    existingFarmer: false,
    demoOtp: "",
    authDeliveryMode: "",
  });

  const [conversationId, setConversationId] = useState(
    () => initialSession?.conversationId || makeConversationId()
  );
  const [voiceState, setVoiceState] = useState(
    () => initialSession?.voiceState || VOICE_STATES.IDLE
  );
  const [transportDecision, setTransportDecision] = useState(
    () => initialSession?.transportDecision || null
  );
  const [transcript, setTranscript] = useState(() => initialSession?.transcript || "");
  const [lastAiText, setLastAiText] = useState(() => initialSession?.lastAiText || "");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [speechError, setSpeechError] = useState("");
  const [ttsDiagnostic, setTtsDiagnostic] = useState(null);
  const [missingQuestion, setMissingQuestion] = useState("");
  const [micPermission, setMicPermission] = useState("prompt");
  const [micActiveStream, setMicActiveStream] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);

  // Vehicle booking state shared across Voice & Booking Page
  const [drivers, setDrivers] = useState([]);
  const [searchRadiusKm, setSearchRadiusKm] = useState(50);
  const [driverIndex, setDriverIndex] = useState(0);
  const [confirmedBooking, setConfirmedBooking] = useState(
    () => initialSession?.confirmedBooking || null
  );
  const [confirmedOrigin, setConfirmedOrigin] = useState(
    () => initialSession?.confirmedOrigin || null
  );
  const [bookingError, setBookingError] = useState("");

  // Centralized refs for single-session locking, 10s silence waiting, VAD barge-in & stale rejection
  const confirmedOriginRef = useRef(confirmedOrigin);
  confirmedOriginRef.current = confirmedOrigin;
  const recognitionRef = useRef(null);
  const activeTurnManagerRef = useRef(null);
  const lastAiSpokenRef = useRef("");
  const mediaStreamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const vadTimerRef = useRef(null);
  const resumeTimerRef = useRef(null);
  const silenceTimerRef = useRef(null);
  const silenceRemindedRef = useRef(false);
  const currentQuestionTextRef = useRef("");
  const flowEpochRef = useRef(0);
  const operationIdRef = useRef(0);
  const bookingInFlightRef = useRef(false);
  const voiceModeActiveRef = useRef(false);
  const isSpeakingRef = useRef(false);
  const speechStartTimeRef = useRef(0);
  const bargeInCallbackRef = useRef(null);
  const awaitingPostDeclineChoiceRef = useRef(false);
  const regDraftRef = useRef(regDraft);
  regDraftRef.current = regDraft;

  const speechSupported =
    typeof window !== "undefined" &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  useEffect(() => {
    try {
      sessionStorage.setItem(
        VOICE_SESSION_KEY,
        JSON.stringify({
          conversationId,
          voiceState:
            voiceState === VOICE_STATES.CREATING_BOOKING
              ? VOICE_STATES.WAITING_FOR_BOOKING_CONFIRMATION
              : voiceState,
          transportDecision,
          transcript,
          lastAiText,
          confirmedBooking,
          confirmedOrigin,
        })
      );
    } catch {
      // Ignore storage quota errors
    }
  }, [confirmedBooking, confirmedOrigin, conversationId, lastAiText, transcript, transportDecision, voiceState]);

  const persistFarmerAuth = useCallback((authPayload) => {
    setFarmerAuth(authPayload);
    try {
      if (authPayload) {
        localStorage.setItem(FARMER_AUTH_KEY, JSON.stringify(authPayload));
      } else {
        localStorage.removeItem(FARMER_AUTH_KEY);
      }
    } catch {
      // Ignore
    }
  }, []);

  const clearPendingTimers = useCallback(() => {
    if (resumeTimerRef.current) {
      clearTimeout(resumeTimerRef.current);
      resumeTimerRef.current = null;
    }
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
  }, []);

  const stopVadLoop = useCallback(() => {
    if (vadTimerRef.current) {
      clearInterval(vadTimerRef.current);
      vadTimerRef.current = null;
    }
    setAudioLevel(0);
  }, []);

  const abortRecognition = useCallback(() => {
    clearPendingTimers();
    if (activeTurnManagerRef.current) {
      try {
        activeTurnManagerRef.current.dispose();
      } catch {
        // Ignore
      }
      activeTurnManagerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onstart = null;
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        recognitionRef.current.abort();
      } catch {
        // Ignore
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
  }, [clearPendingTimers]);

  const releaseMicResources = useCallback(() => {
    voiceModeActiveRef.current = false;
    awaitingPostDeclineChoiceRef.current = false;
    bargeInCallbackRef.current = null;
    stopVadLoop();
    abortRecognition();
    if (mediaStreamRef.current) {
      try {
        mediaStreamRef.current.getTracks().forEach((track) => {
          track.onended = null;
          track.stop();
        });
      } catch {
        // Ignore
      }
      mediaStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      try {
        audioCtxRef.current.close();
      } catch {
        // Ignore
      }
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
    setMicActiveStream(false);
  }, [abortRecognition, stopVadLoop]);

  const startVadLoop = useCallback(() => {
    if (vadTimerRef.current || !analyserRef.current) return;
    const analyser = analyserRef.current;
    const buf = new Uint8Array(analyser.frequencyBinCount);
    let bargeFramesWhileSpeaking = 0;
    let baselineNoise = 0.03;

    vadTimerRef.current = setInterval(() => {
      if (!analyserRef.current || !mediaStreamRef.current) return;
      analyser.getByteTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i += 1) {
        const v = (buf[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / buf.length);
      setAudioLevel(Math.min(1, rms * 4.2));

      if (!isSpeakingRef.current) {
        baselineNoise = baselineNoise * 0.92 + rms * 0.08;
        bargeFramesWhileSpeaking = 0;
        if (
          activeTurnManagerRef.current &&
          rms > Math.max(0.085, baselineNoise * 2.4)
        ) {
          activeTurnManagerRef.current.onVadSpeechDetected();
        }
      } else {
        const elapsed = Date.now() - speechStartTimeRef.current;
        if (elapsed > 750 && voiceModeActiveRef.current && bargeInCallbackRef.current) {
          if (rms > Math.max(0.12, baselineNoise * 2.7)) {
            bargeFramesWhileSpeaking += 1;
            if (bargeFramesWhileSpeaking >= 5) {
              bargeFramesWhileSpeaking = 0;
              const resumeCb = bargeInCallbackRef.current;
              bargeInCallbackRef.current = null;
              stopAllSpeech();
              isSpeakingRef.current = false;
              setIsSpeaking(false);
              if (resumeCb) resumeCb();
            }
          } else {
            bargeFramesWhileSpeaking = 0;
          }
        }
      }
    }, 65);
  }, []);

  const ensureMicStream = useCallback(
    async (activeLang) => {
      if (mediaStreamRef.current) {
        const liveTracks = mediaStreamRef.current
          .getAudioTracks()
          .filter((t) => t.readyState === "live");
        if (liveTracks.length > 0) {
          setMicActiveStream(true);
          setMicPermission("granted");
          startVadLoop();
          return true;
        }
      }
      if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
        return speechSupported;
      }
      setVoiceState(VOICE_STATES.REQUESTING_MICROPHONE_PERMISSION);
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        stream.getAudioTracks().forEach((track) => {
          track.onended = () => {
            setMicActiveStream(false);
            setIsListening(false);
            stopVadLoop();
          };
        });
        mediaStreamRef.current = stream;
        setMicPermission("granted");
        setMicActiveStream(true);

        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx && !audioCtxRef.current) {
          try {
            const ctx = new AudioCtx();
            const source = ctx.createMediaStreamSource(stream);
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 256;
            source.connect(analyser);
            audioCtxRef.current = ctx;
            analyserRef.current = analyser;
            startVadLoop();
          } catch {
            // Optional analyser
          }
        }
        return true;
      } catch (err) {
        const denied = err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError";
        setMicPermission(denied ? "denied" : "unsupported");
        setMicActiveStream(false);
        setVoiceState(VOICE_STATES.ERROR);
        setSpeechError(
          activeLang === "te"
            ? "మైక్రోఫోన్ అనుమతి ఇవ్వలేదు. దయచేసి మైక్ అనుమతి ఇవ్వండి."
            : activeLang === "hi"
            ? "माइक्रोफ़ोन की अनुमति नहीं मिली। कृपया अनुमति दें।"
            : "Microphone permission is needed for voice conversation."
        );
        return false;
      }
    },
    [speechSupported, startVadLoop, stopVadLoop]
  );

  const stopVoiceSession = useCallback(() => {
    flowEpochRef.current += 1;
    operationIdRef.current += 1;
    releaseMicResources();
    stopAllSpeech();
    isSpeakingRef.current = false;
    setIsSpeaking(false);
  }, [releaseMicResources]);

  const speakUtterance = useCallback(
    (text, targetLang, { onDone, onInterrupt, releaseOnDone = false, stateWhileSpeaking } = {}) => {
      if (!text?.trim()) {
        if (releaseOnDone) releaseMicResources();
        onDone && onDone();
        return;
      }
      const epoch = flowEpochRef.current;
      abortRecognition();
      isSpeakingRef.current = true;
      speechStartTimeRef.current = Date.now();
      lastAiSpokenRef.current = text;
      bargeInCallbackRef.current = onInterrupt || null;
      setIsSpeaking(true);
      setLastAiText(text);
      if (stateWhileSpeaking) {
        setVoiceState(stateWhileSpeaking);
      }

      speakWithFallback({
        text,
        lang: targetLang,
        offlineMode,
        apiBase: API_BASE,
        onStart: () => {
          if (flowEpochRef.current === epoch) {
            isSpeakingRef.current = true;
            speechStartTimeRef.current = Date.now();
            setIsSpeaking(true);
          }
        },
        onDiagnostic: (diag) => {
          if (flowEpochRef.current === epoch) setTtsDiagnostic(diag);
        },
        onEnd: () => {
          isSpeakingRef.current = false;
          bargeInCallbackRef.current = null;
          if (flowEpochRef.current !== epoch) return;
          setIsSpeaking(false);
          if (releaseOnDone) releaseMicResources();
          if (onDone) {
            resumeTimerRef.current = setTimeout(() => {
              if (flowEpochRef.current === epoch) onDone();
            }, 180);
          }
        },
        onUnavailable: (reason) => {
          isSpeakingRef.current = false;
          bargeInCallbackRef.current = null;
          if (flowEpochRef.current !== epoch) return;
          setIsSpeaking(false);
          setTtsDiagnostic({ provider: "unavailable", lang: targetLang, status: "failed", reason });
          if (releaseOnDone) releaseMicResources();
          if (onDone) {
            resumeTimerRef.current = setTimeout(() => {
              if (flowEpochRef.current === epoch) onDone();
            }, 160);
          }
        },
      });
    },
    [abortRecognition, offlineMode, releaseMicResources]
  );

  // Natural telephone-style voice capture:
  // - Collects interim + final speech across transient browser disconnects without responding early
  // - Waits 3,500ms of continuous silence AFTER the farmer finishes speaking before finalizing
  // - Waits ~10s before initial speech before politely repeating once
  const startSpeechCapture = useCallback(
    (targetLang, callbacks, questionPrompt = "") => {
      setSpeechError("");
      if (!speechSupported) {
        setSpeechError(
          targetLang === "te"
            ? "ఈ బ్రౌజర్‌లో వాయిస్ గుర్తింపు అందుబాటులో లేదు."
            : "Speech recognition is not supported in this browser."
        );
        return;
      }
      if (isSpeakingRef.current) return;

      abortRecognition();
      if (questionPrompt) {
        currentQuestionTextRef.current = questionPrompt;
        silenceRemindedRef.current = false;
      }

      const epoch = flowEpochRef.current;
      const opId = ++operationIdRef.current;
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

      let activeRec = null;
      let turnManager = null;

      const teardownActiveRec = () => {
        if (activeRec) {
          try {
            activeRec.onstart = null;
            activeRec.onresult = null;
            activeRec.onerror = null;
            activeRec.onend = null;
            activeRec.abort();
          } catch {
            // Ignore
          }
          activeRec = null;
          recognitionRef.current = null;
        }
        setIsListening(false);
      };

      const launchRecognizer = () => {
        if (
          flowEpochRef.current !== epoch ||
          operationIdRef.current !== opId ||
          isSpeakingRef.current ||
          !turnManager ||
          turnManager.isSettled()
        ) {
          return;
        }
        const rec = new SpeechRecognition();
        rec.lang = targetLang === "te" ? "te-IN" : targetLang === "hi" ? "hi-IN" : "en-IN";
        rec.interimResults = true;
        rec.continuous = true;
        rec.maxAlternatives = 1;

        rec.onstart = () => {
          if (flowEpochRef.current === epoch && operationIdRef.current === opId && !turnManager.isSettled()) {
            setIsListening(true);
          }
        };

        rec.onresult = (event) => {
          if (
            flowEpochRef.current !== epoch ||
            operationIdRef.current !== opId ||
            isSpeakingRef.current ||
            !turnManager ||
            turnManager.isSettled()
          ) {
            return;
          }
          const segs = Array.from(event.results || []);
          const combinedText = segs
            .map((r) => r[0]?.transcript || "")
            .join(" ")
            .trim();
          const lastSeg = segs[segs.length - 1];
          const isFinal = Boolean(lastSeg && lastSeg.isFinal);
          if (combinedText) {
            silenceRemindedRef.current = false;
            turnManager.onSpeechResult({ transcript: combinedText, isFinal });
          }
        };

        rec.onerror = (ev) => {
          if (flowEpochRef.current !== epoch || operationIdRef.current !== opId) return;
          if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
            turnManager?.dispose();
            activeTurnManagerRef.current = null;
            clearPendingTimers();
            releaseMicResources();
            setMicPermission("denied");
            setVoiceState(VOICE_STATES.ERROR);
            setSpeechError(
              targetLang === "te"
                ? "మైక్రోఫోన్ అనుమతి ఇవ్వలేదు."
                : "Microphone permission was denied."
            );
            return;
          }
          if (ev.error === "no-speech" || ev.error === "audio-capture" || ev.error === "network") {
            // Let onend silently restart while the 3.5s post-speech or 10s initial timer runs
            return;
          }
          if (ev.error !== "aborted") {
            setSpeechError(
              targetLang === "te"
                ? `వాయిస్ పాజ్ అయింది (${ev.error}).`
                : `Listening paused (${ev.error}).`
            );
          }
        };

        rec.onend = () => {
          if (flowEpochRef.current !== epoch || operationIdRef.current !== opId) return;
          setIsListening(false);
          recognitionRef.current = null;
          activeRec = null;
          if (isSpeakingRef.current || !turnManager || turnManager.isSettled()) return;

          // Wait out the 3.5s post-speech / 10s initial silence window instead of submitting early!
          turnManager.onRecognitionEnd({ delayMs: 120 });
        };

        activeRec = rec;
        recognitionRef.current = rec;
        try {
          rec.start();
        } catch {
          setIsListening(false);
        }
      };

      turnManager = createSpeechTurnManager({
        silenceAfterSpeechMs: DEFAULT_POST_SPEECH_SILENCE_MS,
        noSpeechTimeoutMs: DEFAULT_NO_SPEECH_TIMEOUT_MS,
        lastAiPrompt: lastAiSpokenRef.current,
        onInterim: (fullPartial) => {
          if (flowEpochRef.current === epoch && operationIdRef.current === opId && callbacks.onInterim) {
            callbacks.onInterim(fullPartial);
          }
        },
        onComplete: (finalTranscript) => {
          if (activeTurnManagerRef.current === turnManager) {
            activeTurnManagerRef.current = null;
          }
          teardownActiveRec();
          if (flowEpochRef.current !== epoch || operationIdRef.current !== opId || isSpeakingRef.current) {
            return;
          }
          callbacks.onComplete(finalTranscript);
        },
        onNoSpeech: () => {
          if (activeTurnManagerRef.current === turnManager) {
            activeTurnManagerRef.current = null;
          }
          teardownActiveRec();
          if (flowEpochRef.current !== epoch || operationIdRef.current !== opId || isSpeakingRef.current) {
            return;
          }
          if (!silenceRemindedRef.current && currentQuestionTextRef.current) {
            silenceRemindedRef.current = true;
            const reminderPrefix =
              targetLang === "te"
                ? "మీరు ఇంకా అక్కడే ఉన్నారా? "
                : targetLang === "hi"
                ? "क्या आप सुन रहे हैं? "
                : "Are you still there? ";
            speakUtterance(`${reminderPrefix}${currentQuestionTextRef.current}`, targetLang, {
              onDone: () => {
                if (flowEpochRef.current === epoch && voiceModeActiveRef.current) {
                  startSpeechCapture(targetLang, callbacks, "");
                }
              },
            });
          } else {
            setSpeechError(
              targetLang === "te"
                ? "సమాధానం వినిపించలేదు. మీరు సిద్ధంగా ఉన్నప్పుడు మైక్ ట్యాప్ చేసి మాట్లాడండి."
                : targetLang === "hi"
                ? "कोई आवाज़ नहीं मिली। तैयार होने पर फिर बोलें।"
                : "Waiting silently — tap the mic whenever you are ready to continue."
            );
          }
        },
        onRequestRestart: () => {
          if (
            flowEpochRef.current === epoch &&
            operationIdRef.current === opId &&
            voiceModeActiveRef.current &&
            !isSpeakingRef.current
          ) {
            launchRecognizer();
          }
        },
      });

      activeTurnManagerRef.current = turnManager;
      turnManager.start();
      launchRecognizer();
    },
    [abortRecognition, clearPendingTimers, releaseMicResources, speakUtterance, speechSupported]
  );

  // Forward declarations
  const listenForIntentRef = useRef(null);
  const authStepRef = useRef(null);
  const harvestCaptureRef = useRef(null);

  // Complete authentication & navigate cleanly to /home + greet farmer
  const finalizeFarmerAuth = useCallback(
    (authRes, activeLang) => {
      persistFarmerAuth({
        authenticated: true,
        is_new_farmer: authRes.is_new_farmer,
        token: authRes.token,
        auth_mode: authRes.auth_mode,
        farmer: authRes.farmer,
      });
      setTranscript("");
      setSpeechError("");
      setVoiceState(VOICE_STATES.LISTENING_TO_HARVEST);
      navigate("/home");

      const fname = authRes.farmer.name;
      const greet =
        activeLang === "te"
          ? `నమస్కారం ${fname} గారు! మీ పంట వివరాలు చెప్పండి. మీరు ఏ పంట పండించారు, ఎంత పరిమాణంలో పండించారు, ఎక్కడ ఉన్నారు?`
          : activeLang === "hi"
          ? `नमस्ते ${fname} जी! अपनी फसल का विवरण बताएं। आपने कौन सी फसल, कितनी मात्रा और कहाँ उगाई है?`
          : `Welcome ${fname}! Please tell me about your harvest. Which crop, how much quantity, and where are you located?`;

      speakUtterance(greet, activeLang, {
        stateWhileSpeaking: VOICE_STATES.LISTENING_TO_HARVEST,
        onInterrupt: () => voiceModeActiveRef.current && harvestCaptureRef.current?.(activeLang, "", greet),
        onDone: () => voiceModeActiveRef.current && harvestCaptureRef.current?.(activeLang, "", greet),
      });
    },
    [navigate, persistFarmerAuth, speakUtterance]
  );

  // --- PART 3: VOICE-BASED FARMER REGISTRATION & LOGIN WORKFLOW ---
  const askAuthQuestion = useCallback(
    (stepName, activeLang, extraData = {}) => {
      const epoch = flowEpochRef.current;

      if (stepName === "name") {
        setVoiceState(VOICE_STATES.FARMER_REGISTRATION_NAME);
        const q =
          activeLang === "te"
            ? "నమస్కారం! ముందుగా మీ పేరు చెప్పండి."
            : activeLang === "hi"
            ? "नमस्ते! सबसे पहले अपना नाम बताइए।"
            : "Welcome! First, please tell me your name.";
        speakUtterance(q, activeLang, {
          stateWhileSpeaking: VOICE_STATES.FARMER_REGISTRATION_NAME,
          onDone: () => {
            if (flowEpochRef.current !== epoch || !voiceModeActiveRef.current) return;
            startSpeechCapture(
              activeLang,
              {
                onInterim: (p) => setTranscript(p),
                onComplete: (spokenName) => {
                  const cleanName = spokenName.replace(/^(నా పేరు|my name is|मेरा नाम)\s*/i, "").trim();
                  setTranscript(cleanName);
                  setRegDraft((prev) => ({ ...prev, name: cleanName }));
                  const confirmNameQ =
                    activeLang === "te"
                      ? `మీ పేరు ${cleanName} కదా? అవును లేదా కాదు చెప్పండి.`
                      : activeLang === "hi"
                      ? `आपका नाम ${cleanName} है, सही है?`
                      : `Your name is ${cleanName}, is that right?`;
                  speakUtterance(confirmNameQ, activeLang, {
                    stateWhileSpeaking: VOICE_STATES.FARMER_REGISTRATION_NAME,
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      startSpeechCapture(
                        activeLang,
                        {
                          onComplete: (ans) => {
                            const yn = classifyTransportIntent(ans, activeLang);
                            if (yn === "NO") {
                              authStepRef.current?.("name", activeLang);
                            } else if (yn === "YES") {
                              authStepRef.current?.("address", activeLang);
                            } else {
                              authStepRef.current?.("address", activeLang);
                            }
                          },
                        },
                        confirmNameQ
                      ),
                  });
                },
              },
              q
            );
          },
        });
        return;
      }

      if (stepName === "address") {
        setVoiceState(VOICE_STATES.FARMER_REGISTRATION_ADDRESS);
        const q =
          extraData.customPrompt ||
          (activeLang === "te"
            ? "మీరు ఏ గ్రామం లేదా పట్టణంలో ఉంటున్నారు? మీ చిరునామా చెప్పండి."
            : activeLang === "hi"
            ? "आप किस गांव या शहर में रहते हैं? कृपया अपना पता बताइए।"
            : "Which village or town do you live in? Please tell me your address.");
        speakUtterance(q, activeLang, {
          stateWhileSpeaking: VOICE_STATES.FARMER_REGISTRATION_ADDRESS,
          onDone: () => {
            if (flowEpochRef.current !== epoch || !voiceModeActiveRef.current) return;
            startSpeechCapture(
              activeLang,
              {
                onInterim: (p) => setTranscript(p),
                onComplete: async (spokenAddr) => {
                  const basePrefix = extraData.prefixPlace ? `${extraData.prefixPlace}, ` : "";
                  const queryStr = `${basePrefix}${spokenAddr.trim()}`;
                  let resolvedLabel = spokenAddr.trim();
                  let district = "";
                  let state = "";
                  let isAmbig = false;
                  let resolvedObj = null;
                  try {
                    const res = await fetch(
                      `${API_BASE}/api/location/search?q=${encodeURIComponent(queryStr)}&limit=3&offline_mode=${offlineMode}`
                    );
                    if (res.ok) {
                      const data = await res.json();
                      isAmbig = Boolean(data?.ambiguous) && !extraData.prefixPlace;
                      const top = data?.results?.[0];
                      if (top) {
                        resolvedLabel = top.name || resolvedLabel;
                        district = top.district || "";
                        state = top.state || "";
                        resolvedObj = top;
                      } else if (!offlineMode) {
                        const retryAddr =
                          activeLang === "te"
                            ? "ఆ ప్రాంతం పేరు స్పష్టంగా గుర్తించలేదు. దయచేసి మీ ఊరి పేరు మరియు జిల్లా పేరు చెప్పండి."
                            : activeLang === "hi"
                            ? "वह स्थान स्पष्ट नहीं मिला। कृपया अपने गाँव और जिले का नाम बताएं।"
                            : "I could not find that exact location. Please repeat your village or town along with your district.";
                        authStepRef.current?.("address", activeLang, { customPrompt: retryAddr });
                        return;
                      }
                    }
                  } catch {
                    // Keep spoken address gracefully
                  }

                  if (isAmbig) {
                    const ambigQ =
                      activeLang === "te"
                        ? `${resolvedLabel} పేరుతో ఒకటికంటే ఎక్కువ గ్రామాలు ఉన్నాయి. ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉంది?`
                        : activeLang === "hi"
                        ? `${resolvedLabel} नाम के कई गाँव हैं। यह गाँव किस मंडल या जिले में है?`
                        : `There are multiple villages named ${resolvedLabel}. Which mandal or district is this village in?`;
                    authStepRef.current?.("address", activeLang, {
                      customPrompt: ambigQ,
                      prefixPlace: resolvedLabel,
                    });
                    return;
                  }

                  const fullAddr = [resolvedLabel, district ? `${district} జిల్లా` : "", state]
                    .filter(Boolean)
                    .join(", ");
                  setTranscript([resolvedLabel, district, state].filter(Boolean).join(", "));
                  setRegDraft((prev) => ({ ...prev, address: resolvedLabel, district, state }));
                  if (resolvedObj) {
                    setConfirmedOrigin({
                      name: resolvedLabel,
                      latitude: resolvedObj.latitude,
                      longitude: resolvedObj.longitude,
                      district,
                      state,
                      country: "India",
                      source: resolvedObj.source || "LIVE",
                    });
                  }

                  const confirmAddrQ =
                    activeLang === "te"
                      ? `మీరు ${fullAddr}లో ఉన్నారా?`
                      : activeLang === "hi"
                      ? `क्या आप ${[resolvedLabel, district, state].filter(Boolean).join(", ")} में रहते हैं?`
                      : `Are you located in ${[resolvedLabel, district, state].filter(Boolean).join(", ")}?`;
                  speakUtterance(confirmAddrQ, activeLang, {
                    stateWhileSpeaking: VOICE_STATES.FARMER_REGISTRATION_ADDRESS,
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      startSpeechCapture(
                        activeLang,
                        {
                          onComplete: (ans) => {
                            const yn = classifyTransportIntent(ans, activeLang);
                            if (yn === "NO") {
                              authStepRef.current?.("address", activeLang);
                            } else {
                              authStepRef.current?.("mobile", activeLang);
                            }
                          },
                        },
                        confirmAddrQ
                      ),
                  });
                },
              },
              q
            );
          },
        });
        return;
      }

      if (stepName === "mobile") {
        setVoiceState(VOICE_STATES.FARMER_REGISTRATION_MOBILE);
        const q =
          activeLang === "te"
            ? "ఇప్పుడు మీ 10 అంకెల మొబైల్ నంబర్ చెప్పండి."
            : activeLang === "hi"
            ? "अब कृपया अपना 10 अंकों का मोबाइल नंबर बताइए।"
            : "Now, please tell me your 10-digit mobile number.";
        speakUtterance(q, activeLang, {
          stateWhileSpeaking: VOICE_STATES.FARMER_REGISTRATION_MOBILE,
          onDone: () => {
            if (flowEpochRef.current !== epoch || !voiceModeActiveRef.current) return;
            startSpeechCapture(
              activeLang,
              {
                onInterim: (p) => setTranscript(p),
                onComplete: async (spokenMob) => {
                  try {
                    const res = await fetch(`${API_BASE}/api/auth/lookup-mobile`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ mobile_spoken: spokenMob, language: activeLang }),
                    });
                    const data = res.ok ? await res.json() : { valid: false };
                    if (!data.valid) {
                      const errQ =
                        data.reason ||
                        (activeLang === "te"
                          ? "సరైన 10 అంకెల మొబైల్ నంబర్ వినిపించలేదు. మళ్ళీ చెప్పండి."
                          : "Please repeat a valid 10-digit mobile number.");
                      speakUtterance(errQ, activeLang, {
                        onDone: () => authStepRef.current?.("mobile", activeLang),
                      });
                      return;
                    }

                    setTranscript(data.mobile_masked);
                    setRegDraft((prev) => ({
                      ...prev,
                      mobileNormalized: data.normalized_mobile,
                      mobileMasked: data.mobile_masked,
                      existingFarmer: data.existing_farmer,
                      name: prev.name || data.existing_farmer_name || "",
                    }));

                    const readback =
                      activeLang === "te"
                        ? data.spoken_readback_te
                        : activeLang === "hi"
                        ? data.spoken_readback_hi
                        : data.spoken_readback_en;
                    const returningGreet = data.existing_farmer
                      ? activeLang === "te"
                        ? `తిరిగి స్వాగతం ${data.existing_farmer_name} గారు! `
                        : `Welcome back ${data.existing_farmer_name}! `
                      : "";

                    speakUtterance(`${returningGreet}${readback}`, activeLang, {
                      stateWhileSpeaking: VOICE_STATES.REGISTRATION_CONFIRMATION,
                      onDone: () =>
                        voiceModeActiveRef.current &&
                        startSpeechCapture(
                          activeLang,
                          {
                            onComplete: async (ans) => {
                              const yn = classifyTransportIntent(ans, activeLang);
                              if (yn === "NO") {
                                authStepRef.current?.("mobile", activeLang);
                              } else {
                                authStepRef.current?.("send_otp", activeLang, {
                                  mobile: data.normalized_mobile,
                                });
                              }
                            },
                          },
                          readback
                        ),
                    });
                  } catch {
                    authStepRef.current?.("mobile", activeLang);
                  }
                },
              },
              q
            );
          },
        });
        return;
      }

      if (stepName === "send_otp") {
        setVoiceState(VOICE_STATES.VERIFYING_OTP);
        const mobileNum = extraData.mobile || regDraftRef.current.mobileNormalized;
        fetch(`${API_BASE}/api/auth/send-otp`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mobile: mobileNum, language: activeLang }),
        })
          .then((r) => r.json())
          .then((otpRes) => {
            if (flowEpochRef.current !== epoch) return;
            setRegDraft((prev) => ({
              ...prev,
              demoOtp: otpRes.demo_otp || "",
              authDeliveryMode: otpRes.delivery_mode,
            }));
            const otpPrompt =
              activeLang === "te"
                ? otpRes.message_te
                : activeLang === "hi"
                ? otpRes.message_hi
                : otpRes.message_en;

            speakUtterance(otpPrompt, activeLang, {
              stateWhileSpeaking: VOICE_STATES.VERIFYING_OTP,
              onDone: () => {
                if (flowEpochRef.current !== epoch || !voiceModeActiveRef.current) return;
                startSpeechCapture(
                  activeLang,
                  {
                    onComplete: async (spokenOtp) => {
                      try {
                        const d = regDraftRef.current;
                        const vRes = await fetch(`${API_BASE}/api/auth/verify-otp`, {
                          method: "POST",
                          headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({
                            mobile: mobileNum,
                            otp_spoken: spokenOtp,
                            name: d.name,
                            address: d.address,
                            district: d.district,
                            state: d.state,
                            pincode: d.pincode,
                            language: activeLang,
                          }),
                        });
                        if (!vRes.ok) {
                          const retryOtpMsg =
                            activeLang === "te"
                              ? "OTP సరిపోలలేదు. దయచేసి 4 అంకెల OTP మళ్ళీ చెప్పండి."
                              : activeLang === "hi"
                              ? "OTP गलत है। कृपया 4 अंकों का OTP फिर से बोलें।"
                              : "OTP did not match. Please speak the 4-digit OTP again.";
                          speakUtterance(retryOtpMsg, activeLang, {
                            onDone: () => authStepRef.current?.("verify_otp_listen", activeLang, { mobile: mobileNum }),
                          });
                          return;
                        }
                        const authData = await vRes.json();
                        finalizeFarmerAuth(authData, activeLang);
                      } catch {
                        setVoiceState(VOICE_STATES.ERROR);
                      }
                    },
                  },
                  otpPrompt
                );
              },
            });
          })
          .catch(() => setVoiceState(VOICE_STATES.ERROR));
        return;
      }

      if (stepName === "verify_otp_listen") {
        const mobileNum = extraData.mobile || regDraftRef.current.mobileNormalized;
        startSpeechCapture(
          activeLang,
          {
            onComplete: async (spokenOtp) => {
              const d = regDraftRef.current;
              const vRes = await fetch(`${API_BASE}/api/auth/verify-otp`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  mobile: mobileNum,
                  otp_spoken: spokenOtp,
                  name: d.name,
                  address: d.address,
                  district: d.district,
                  state: d.state,
                  pincode: d.pincode,
                  language: activeLang,
                }),
              });
              if (vRes.ok) {
                finalizeFarmerAuth(await vRes.json(), activeLang);
              } else {
                const retryOtp =
                  activeLang === "te"
                    ? "OTP సరిపోలలేదు. మళ్ళీ చెప్పండి."
                    : "Incorrect OTP, please say the 4 digits again.";
                speakUtterance(retryOtp, activeLang, {
                  onDone: () => authStepRef.current?.("verify_otp_listen", activeLang, { mobile: mobileNum }),
                });
              }
            },
          },
          activeLang === "te" ? "దయచేసి OTP చెప్పండి." : "Please speak the 4-digit OTP."
        );
      }
    },
    [finalizeFarmerAuth, offlineMode, speakUtterance, startSpeechCapture]
  );

  authStepRef.current = askAuthQuestion;

  const startFarmerAuthVoiceFlow = useCallback(
    async (preferredLang = lang) => {
      unlockAudioOutput();
      flowEpochRef.current += 1;
      operationIdRef.current += 1;
      setSpeechError("");
      setTranscript("");
      const ok = await ensureMicStream(preferredLang);
      if (!ok) return;
      voiceModeActiveRef.current = true;
      askAuthQuestion("name", preferredLang);
    },
    [askAuthQuestion, ensureMicStream, lang]
  );

  const runAnalysisPipeline = useCallback(
    async (confirmedText, activeLang, overrideOrigin = null) => {
      flowEpochRef.current += 1;
      operationIdRef.current += 1;
      const epoch = flowEpochRef.current;
      abortRecognition();
      setVoiceState(VOICE_STATES.ANALYZING_MARKETS);
      setTransportDecision(null);
      setSpeechError("");

      const loadingMsg =
        activeLang === "te"
          ? "మీ పంటకు అత్యుత్తమ మార్కెట్ను గుర్తిస్తున్నాము..."
          : activeLang === "hi"
          ? "आपकी फसल के लिए सबसे अच्छी मंडी खोज रहे हैं..."
          : "Finding the most profitable market for your harvest...";

      speakUtterance(loadingMsg, activeLang, { stateWhileSpeaking: VOICE_STATES.ANALYZING_MARKETS });

      try {
        const originToSend = overrideOrigin || confirmedOriginRef.current || undefined;
        const res = await fetch(`${API_BASE}/api/analyze-harvest`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query: confirmedText,
            transcript: confirmedText,
            confirmed: true,
            origin: originToSend,
            language: activeLang,
            language_preference: activeLang,
            offline_mode: offlineMode,
          }),
        });
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Server error ${res.status}`);
        }
        const data = await res.json();
        if (flowEpochRef.current !== epoch) return;

        setConfirmedBooking(null);
        setDrivers([]);
        setDriverIndex(0);
        awaitingPostDeclineChoiceRef.current = false;
        onAnalysisReady(data, activeLang);
        navigate(`/market-results?id=${encodeURIComponent(data.analysis_id)}`);
      } catch (err) {
        if (flowEpochRef.current !== epoch) return;
        stopAllSpeech();
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        setSpeechError(err.message || "Analysis failed.");
        setVoiceState(VOICE_STATES.ERROR);
      }
    },
    [abortRecognition, navigate, offlineMode, onAnalysisReady, speakUtterance]
  );

  const executeBookingForDriver = useCallback(
    async (driverObj, activeAnalysis, activeOpt, activeLang) => {
      if (!driverObj || !activeAnalysis || !activeOpt || bookingInFlightRef.current) return;
      bookingInFlightRef.current = true;
      flowEpochRef.current += 1;
      operationIdRef.current += 1;
      const epoch = flowEpochRef.current;
      abortRecognition();
      setVoiceState(VOICE_STATES.CREATING_BOOKING);
      setBookingError("");

      const estCost = driverObj.estimated_transport_cost_inr ?? activeOpt.transport_cost_inr;
      const fName = farmerAuth?.farmer?.name || "Farmer";
      const fPhone = farmerAuth?.farmer?.mobile_masked || "Not provided";

      try {
        const res = await fetch(`${API_BASE}/api/bookings`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            analysis_id: activeAnalysis.analysis_id,
            driver_id: driverObj.driver_id,
            option_id: activeOpt.option_id,
            option_name: activeOpt.name,
            option_type: activeOpt.option_type,
            crop: activeAnalysis.entities.crop,
            quantity_quintals: activeAnalysis.entities.quantity_quintals,
            origin_city: activeAnalysis.origin.name,
            origin_lat: activeAnalysis.origin.latitude,
            origin_lng: activeAnalysis.origin.longitude,
            destination_city: activeOpt.city,
            distance_km: activeOpt.distance_km,
            estimated_transport_cost_inr: estCost,
            estimated_payout_inr: activeOpt.net_profit_inr,
            farmer_name: fName,
            farmer_phone: fPhone,
            idempotency_key: `${activeAnalysis.analysis_id}:${driverObj.driver_id}:${activeOpt.option_id}`,
            offline_queued: offlineMode,
          }),
        });
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Booking failed (${res.status})`);
        }
        const data = await res.json();
        if (flowEpochRef.current !== epoch) return;

        setConfirmedBooking(data.booking);
        onBookingSaved && onBookingSaved(data.booking);
        setVoiceState(VOICE_STATES.BOOKING_CONFIRMED);

        const bk = data.booking;
        const phoneNum = bk.vehicle.driver_phone_confirmed || bk.vehicle.driver_phone_masked;
        const smsLive = bk.notifications?.sms_status === "LIVE_SENT";

        let confirmSpeech = "";
        if (activeLang === "te") {
          const smsSentence = smsLive
            ? "మీకు SMS కూడా పంపించాం."
            : "ప్రస్తుతం SMS పంపడం సాధ్యపడలేదు. మీ బుకింగ్ వివరాలు ఇక్కడ కనిపిస్తున్నాయి.";
          confirmSpeech =
            `మీ వాహనం విజయవంతంగా బుక్ అయింది. మీ బుకింగ్ ఐడి ${bk.booking_id}. ` +
            `మీ డ్రైవర్ పేరు ${bk.vehicle.driver_name}. వాహనం నంబర్ ${bk.vehicle.vehicle_number}. ` +
            `డ్రైవర్ మొబైల్ నంబర్ ${phoneNum}. మీ డ్రైవర్ వివరాలు స్క్రీన్పై కనిపిస్తాయి. ${smsSentence}`;
        } else if (activeLang === "hi") {
          const smsSentence = smsLive
            ? "हमने आपको SMS भी भेज दिया है।"
            : "अभी SMS सेवा उपलब्ध नहीं है। आपकी बुकिंग का पूरा विवरण स्क्रीन पर दिख रहा है।";
          confirmSpeech =
            `आपका वाहन सफलतापूर्वक बुक हो गया है। आपकी बुकिंग आईडी ${bk.booking_id} है। ` +
            `ड्राइवर का नाम ${bk.vehicle.driver_name}। वाहन नंबर ${bk.vehicle.vehicle_number}। ` +
            `मोबाइल नंबर ${phoneNum}। ${smsSentence}`;
        } else {
          const smsSentence = smsLive
            ? "We have also sent an SMS with your driver details."
            : "SMS could not be sent right now, and your booking details are shown on the screen.";
          confirmSpeech =
            `Your vehicle has been successfully booked. Your booking ID is ${bk.booking_id}. ` +
            `Driver name: ${bk.vehicle.driver_name}. Vehicle number: ${bk.vehicle.vehicle_number}. ` +
            `Driver mobile number: ${phoneNum}. ${smsSentence}`;
        }

        speakUtterance(confirmSpeech, activeLang, {
          stateWhileSpeaking: VOICE_STATES.BOOKING_CONFIRMED,
          releaseOnDone: true,
        });
      } catch (err) {
        if (flowEpochRef.current !== epoch) return;
        setBookingError(err.message);
        setVoiceState(VOICE_STATES.ERROR);
        const failSpeech =
          activeLang === "te"
            ? `క్షమించండి, బుకింగ్ చేయలేకపోయాము: ${err.message}`
            : activeLang === "hi"
            ? `क्षमा करें, बुकिंग नहीं हो सकी: ${err.message}`
            : `Sorry, we could not complete the booking: ${err.message}`;
        speakUtterance(failSpeech, activeLang, { releaseOnDone: true });
      } finally {
        bookingInFlightRef.current = false;
      }
    },
    [abortRecognition, farmerAuth, offlineMode, onBookingSaved, speakUtterance]
  );

  // Close voice session cleanly when farmer declines transport ("అవసరం లేదు")
  const completeTransportDeclined = useCallback(
    (activeLang) => {
      flowEpochRef.current += 1;
      operationIdRef.current += 1;
      voiceModeActiveRef.current = false;
      awaitingPostDeclineChoiceRef.current = false;
      setTransportDecision("NO");
      setDrivers([]);
      setDriverIndex(0);
      setVoiceState(VOICE_STATES.COMPLETED);

      const bye =
        activeLang === "te"
          ? "సరే! మీకు వాహనం అవసరం లేదని అర్థమైంది. మీ పంట విక్రయం విజయవంతం కావాలని కోరుకుంటున్నాం. ధన్యవాదాలు!"
          : activeLang === "hi"
          ? "ठीक है! मैं समझ गया कि आपको वाहन की आवश्यकता नहीं है। आपकी फसल की बिक्री सफल हो, धन्यवाद!"
          : "Alright! I understand that you don't need transportation. Wishing you a successful sale. Thank you!";

      speakUtterance(bye, activeLang, {
        stateWhileSpeaking: VOICE_STATES.COMPLETED,
        releaseOnDone: true,
      });
    },
    [speakUtterance]
  );

  const listenForStageIntent = useCallback(
    (stage, contextPayload) => {
      const targetLang = contextPayload?.lang || lang;
      const callEpoch = flowEpochRef.current;

      if (stage === "transport_decision") {
        setVoiceState(VOICE_STATES.WAITING_FOR_TRANSPORT_DECISION);
      } else if (stage === "booking_confirm") {
        setVoiceState(VOICE_STATES.WAITING_FOR_BOOKING_CONFIRMATION);
      } else if (stage === "transcript_confirm") {
        setVoiceState(VOICE_STATES.CONFIRMING_HARVEST_DETAILS);
      } else {
        setVoiceState(VOICE_STATES.LISTENING_TO_HARVEST);
      }

      const activeQuestion =
        contextPayload?.questionPrompt ||
        (stage === "transport_decision"
          ? targetLang === "te"
            ? "మీ పంటను ఈ మార్కెట్కు తీసుకెళ్లడానికి వాహనం బుక్ చేయమంటారా?"
            : targetLang === "hi"
            ? "क्या आप अपनी फसल को इस बाजार तक पहुंचाने के लिए वाहन बुक करना चाहते हैं?"
            : "Would you like me to arrange a vehicle to transport your crop to this market?"
          : stage === "booking_confirm"
          ? targetLang === "te"
            ? "ఈ వాహనాన్ని బుక్ చేయమంటారా?"
            : "Would you like me to confirm this vehicle booking?"
          : "");

      startSpeechCapture(
        targetLang,
        {
          onInterim: (partial) => setTranscript(partial),
          onComplete: async (spoken) => {
            if (flowEpochRef.current !== callEpoch) return;
            setTranscript(spoken);

            const localDecision = classifyStageIntentLocal(spoken, stage, targetLang);
            let resolved = localDecision;

            const hasQuestionHint =
              /లో|నుండి|గురించి|చూస్తే|చూద్దాం|కాకుండా|మార్కెట్|ధర|లో|lo|nundi|about|compare|rate|price|market|\b(?:in|from|at|near)\s+[a-z]/i.test(
                spoken
              );
            if ((resolved.intent === "unclear" || hasQuestionHint) && !offlineMode) {
              try {
                const res = await fetch(`${API_BASE}/api/voice-intent`, {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    transcript: spoken,
                    stage,
                    language: targetLang,
                    analysis_id:
                      contextPayload?.analysis?.analysis_id || analysis?.analysis_id || null,
                    offline_mode: offlineMode,
                  }),
                });
                if (res.ok && flowEpochRef.current === callEpoch) {
                  resolved = await res.json();
                }
              } catch {
                // Keep local intent
              }
            }

            if (flowEpochRef.current !== callEpoch) return;
            const activeLang = targetLang;

            if (resolved.intent === "market_query" && resolved.spoken_reply) {
              if (resolved.target_option_id && onSelectOption) {
                onSelectOption(resolved.target_option_id);
              }
              const resumePrompt =
                stage === "transport_decision"
                  ? activeLang === "te"
                    ? "మీకు వాహనం బుక్ చేయమంటారా?"
                    : activeLang === "hi"
                    ? "क्या आप वाहन बुक करना चाहते हैं?"
                    : "Would you like me to book a vehicle?"
                  : "";
              speakUtterance(`${resolved.spoken_reply} ${resumePrompt}`.trim(), activeLang, {
                onInterrupt: () =>
                  voiceModeActiveRef.current && listenForIntentRef.current?.(stage, contextPayload),
                onDone: () =>
                  voiceModeActiveRef.current && listenForIntentRef.current?.(stage, contextPayload),
              });
              return;
            }

            if (stage === "transcript_confirm") {
              if (resolved.intent === "confirm") {
                runAnalysisPipeline(contextPayload.text, activeLang, contextPayload.origin || null);
                return;
              }
              if (resolved.intent === "edit") {
                if (resolved.corrected_text) {
                  setTranscript(resolved.corrected_text);
                  const ack =
                    activeLang === "te"
                      ? `సవరించబడింది: ${resolved.corrected_text}. సరియేనా?`
                      : activeLang === "hi"
                      ? `सुधारा गया: ${resolved.corrected_text}। क्या यह सही है?`
                      : `Updated to: ${resolved.corrected_text}. Is that correct?`;
                  speakUtterance(ack, activeLang, {
                    onInterrupt: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("transcript_confirm", {
                        text: resolved.corrected_text,
                        lang: activeLang,
                        questionPrompt: ack,
                      }),
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("transcript_confirm", {
                        text: resolved.corrected_text,
                        lang: activeLang,
                        questionPrompt: ack,
                      }),
                  });
                } else {
                  harvestCaptureRef.current?.(activeLang, "");
                }
                return;
              }
              if (resolved.intent === "decline") {
                const askAgainHarvest =
                  activeLang === "te"
                    ? "సరే, దయచేసి మీ పంట, పరిమాణం మరియు గ్రామం పేరు మళ్ళీ చెప్పండి."
                    : activeLang === "hi"
                    ? "ठीक है, कृपया अपनी फसल, मात्रा और स्थान फिर से बताएं।"
                    : "Okay, please tell me your crop, quantity, and location again.";
                setTranscript("");
                speakUtterance(askAgainHarvest, activeLang, {
                  onDone: () =>
                    voiceModeActiveRef.current && harvestCaptureRef.current?.(activeLang, "", askAgainHarvest),
                });
                return;
              }
              const retryMsg =
                activeLang === "te"
                  ? "ఇది సరియేనా? దయచేసి అవును లేదా కాదు అని చెప్పండి."
                  : activeLang === "hi"
                  ? "क्या यह सही है? कृपया हाँ या नहीं बोलें।"
                  : "Is that correct? Please say yes or no.";
              speakUtterance(retryMsg, activeLang, {
                onDone: () =>
                  voiceModeActiveRef.current &&
                  listenForIntentRef.current?.("transcript_confirm", {
                    ...contextPayload,
                    questionPrompt: retryMsg,
                  }),
              });
              return;
            }

            if (stage === "transport_decision") {
              const transportIntent = classifyTransportIntent(spoken, activeLang);
              if (transportIntent === "NO" || resolved.intent === "decline") {
                completeTransportDeclined(activeLang);
                return;
              }
              if (transportIntent === "YES" || resolved.intent === "confirm") {
                setTransportDecision("YES");
                setVoiceState(VOICE_STATES.SEARCHING_FOR_DRIVERS);
                navigate("/vehicle-booking");
                return;
              }
              if (resolved.intent === "repeat" && contextPayload.profitSpeech) {
                speakUtterance(contextPayload.profitSpeech, activeLang, {
                  onDone: () =>
                    voiceModeActiveRef.current &&
                    listenForIntentRef.current?.("transport_decision", contextPayload),
                });
                return;
              }
              const clarify =
                activeLang === "te"
                  ? "వాహనం కావాలా? అవును లేదా అవసరం లేదు అని చెప్పండి."
                  : activeLang === "hi"
                  ? "क्या आपको वाहन चाहिए? हाँ या नहीं बोलें।"
                  : "Would you like a vehicle? Please say yes or no.";
              speakUtterance(clarify, activeLang, {
                onDone: () =>
                  voiceModeActiveRef.current &&
                  listenForIntentRef.current?.("transport_decision", {
                    ...contextPayload,
                    questionPrompt: clarify,
                  }),
              });
              return;
            }

            if (stage === "booking_confirm") {
              const drvs = contextPayload.drivers || [];
              const idx = contextPayload.driverIndex || 0;
              const currentDrv = drvs[idx];
              const transportIntent = classifyTransportIntent(spoken, activeLang);

              if (awaitingPostDeclineChoiceRef.current) {
                awaitingPostDeclineChoiceRef.current = false;
                if (transportIntent === "NO" || resolved.intent === "decline") {
                  completeTransportDeclined(activeLang);
                  return;
                }
                if (
                  (transportIntent === "ALTERNATIVE" ||
                    transportIntent === "YES" ||
                    resolved.intent === "next_option" ||
                    resolved.intent === "confirm") &&
                  drvs.length > 1
                ) {
                  const nextIdx = (idx + 1) % drvs.length;
                  setDriverIndex(nextIdx);
                  const nextDrv = drvs[nextIdx];
                  const nextCost =
                    nextDrv.estimated_transport_cost_inr ??
                    contextPayload.activeOpt.transport_cost_inr;
                  const nextMsg =
                    activeLang === "te"
                      ? `మరో వాహనం: డ్రైవర్ పేరు ${nextDrv.driver_name}. వాహనం ${nextDrv.vehicle_type}. నంబర్ ${nextDrv.vehicle_number}. అంచనా ఖర్చు ₹${Math.round(nextCost)} రూపాయలు. ఈ వాహనాన్ని బుక్ చేయమంటారా?`
                      : activeLang === "hi"
                      ? `दूसरा वाहन: ड्राइवर ${nextDrv.driver_name}, ${nextDrv.vehicle_type}, नंबर ${nextDrv.vehicle_number}, किराया ₹${Math.round(nextCost)}। क्या इसे बुक करें?`
                      : `Another option: Driver ${nextDrv.driver_name}, ${nextDrv.vehicle_type}, number ${nextDrv.vehicle_number}, estimated cost ₹${Math.round(nextCost)}. Should I book this vehicle?`;
                  speakUtterance(nextMsg, activeLang, {
                    stateWhileSpeaking: VOICE_STATES.SPEAKING_VEHICLE_OPTIONS,
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("booking_confirm", {
                        ...contextPayload,
                        driverIndex: nextIdx,
                        questionPrompt: nextMsg,
                      }),
                  });
                  return;
                }
                completeTransportDeclined(activeLang);
                return;
              }

              if (transportIntent === "NO" || resolved.intent === "decline") {
                if (drvs.length > 1) {
                  awaitingPostDeclineChoiceRef.current = true;
                  const askAltOrStop =
                    activeLang === "te"
                      ? "సరే, ఈ వాహనాన్ని బుక్ చేయలేదు. మరో వాహనం చూడమంటారా లేదా ముగించమంటారా?"
                      : activeLang === "hi"
                      ? "ठीक है, यह वाहन बुक नहीं किया गया है। क्या आप दूसरा वाहन देखना चाहेंगे या समाप्त करें?"
                      : "Okay, I did not book this vehicle. Would you like to see another option, or finish here?";
                  speakUtterance(askAltOrStop, activeLang, {
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("booking_confirm", {
                        ...contextPayload,
                        questionPrompt: askAltOrStop,
                      }),
                  });
                } else {
                  completeTransportDeclined(activeLang);
                }
                return;
              }

              if (transportIntent === "ALTERNATIVE" || resolved.intent === "next_option") {
                if (drvs.length > 1) {
                  const nextIdx = (idx + 1) % drvs.length;
                  setDriverIndex(nextIdx);
                  const nextDrv = drvs[nextIdx];
                  const nextCost =
                    nextDrv.estimated_transport_cost_inr ??
                    contextPayload.activeOpt.transport_cost_inr;
                  const nextMsg =
                    activeLang === "te"
                      ? `మరో వాహనం: డ్రైవర్ పేరు ${nextDrv.driver_name}. వాహనం ${nextDrv.vehicle_type}. నంబర్ ${nextDrv.vehicle_number}. అంచనా ఖర్చు ₹${Math.round(nextCost)} రూపాయలు. ఈ వాహనాన్ని బుక్ చేయమంటారా?`
                      : `Another vehicle: Driver ${nextDrv.driver_name}, ${nextDrv.vehicle_type}, number ${nextDrv.vehicle_number}, estimated cost ₹${Math.round(nextCost)}. Confirm this booking?`;
                  speakUtterance(nextMsg, activeLang, {
                    stateWhileSpeaking: VOICE_STATES.SPEAKING_VEHICLE_OPTIONS,
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("booking_confirm", {
                        ...contextPayload,
                        driverIndex: nextIdx,
                        questionPrompt: nextMsg,
                      }),
                  });
                } else {
                  const onlyOne =
                    activeLang === "te"
                      ? "ప్రస్తుతం ఇదే ఒక్క వాహనం అందుబాటులో ఉంది. బుక్ చేయమంటారా లేదా వద్దు అని చెప్పండి."
                      : "This is the only suitable driver available right now. Say yes to confirm or no to cancel.";
                  speakUtterance(onlyOne, activeLang, {
                    onDone: () =>
                      voiceModeActiveRef.current &&
                      listenForIntentRef.current?.("booking_confirm", {
                        ...contextPayload,
                        questionPrompt: onlyOne,
                      }),
                  });
                }
                return;
              }

              if ((transportIntent === "YES" || resolved.intent === "confirm") && currentDrv) {
                executeBookingForDriver(
                  currentDrv,
                  contextPayload.analysis,
                  contextPayload.activeOpt,
                  activeLang
                );
                return;
              }

              const askAgain =
                activeLang === "te"
                  ? "ఈ వాహనాన్ని బుక్ చేయమంటారా? అవును లేదా వద్దు అని చెప్పండి."
                  : activeLang === "hi"
                  ? "क्या इस वाहन को बुक करें? हाँ या नहीं बोलें।"
                  : "Would you like me to confirm this booking? Say yes or no.";
              speakUtterance(askAgain, activeLang, {
                onDone: () =>
                  voiceModeActiveRef.current &&
                  listenForIntentRef.current?.("booking_confirm", {
                    ...contextPayload,
                    questionPrompt: askAgain,
                  }),
              });
            }
          },
        },
        activeQuestion
      );
    },
    [
      analysis?.analysis_id,
      completeTransportDeclined,
      executeBookingForDriver,
      lang,
      navigate,
      offlineMode,
      onSelectOption,
      runAnalysisPipeline,
      speakUtterance,
      startSpeechCapture,
    ]
  );

  listenForIntentRef.current = listenForStageIntent;

  // Step 1 on Homepage: Capture harvest description (any crop) with 10s silence waiting
  const startHarvestVoiceCapture = useCallback(
    async (preferredLang = lang, prefixText = "", questionPrompt = "") => {
      unlockAudioOutput();
      flowEpochRef.current += 1;
      operationIdRef.current += 1;
      awaitingPostDeclineChoiceRef.current = false;
      setSpeechError("");
      setMissingQuestion("");

      const ok = await ensureMicStream(preferredLang);
      if (!ok) return;

      voiceModeActiveRef.current = true;
      setVoiceState(VOICE_STATES.LISTENING_TO_HARVEST);
      if (!prefixText) {
        setConversationId(makeConversationId());
        setTransportDecision(null);
      }

      const defaultHarvestQ =
        questionPrompt ||
        (preferredLang === "te"
          ? "మీరు ఏ పంట పండించారు, ఎంత పరిమాణంలో పండించారు, ఎక్కడ ఉన్నారు?"
          : preferredLang === "hi"
          ? "आपने कौन सी फसल, कितनी मात्रा और कहाँ उगाई है?"
          : "Which crop, how much quantity, and where did you harvest?");

      startSpeechCapture(
        preferredLang,
        {
          onInterim: (partial) => {
            setTranscript(prefixText ? `${prefixText} ${partial}` : partial);
          },
          onComplete: async (spoken) => {
            const combined = prefixText ? `${prefixText} ${spoken}` : spoken;
            const detected = detectSpokenLanguage(combined, preferredLang);
            if (detected !== lang) onSelectLanguage(detected);
            setTranscript(combined);

            let confirmationSentence = "";
            let resolvedHarvestOrigin = null;
            try {
              const res = await fetch(`${API_BASE}/api/extract-harvest`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  transcript: combined,
                  language: detected,
                  offline_mode: offlineMode,
                }),
              });
              if (res.ok) {
                const ext = await res.json();
                if (ext.origin && ext.origin.resolution_status === "RESOLVED" && ext.origin.latitude !== 0) {
                  resolvedHarvestOrigin = ext.origin;
                  setConfirmedOrigin(ext.origin);
                }
                if (ext.needs_clarification && ext.missing_fields?.length) {
                  const firstMissing = ext.missing_fields[0];
                  let q = "";
                  if (firstMissing === "crop") {
                    q =
                      detected === "te"
                        ? "మీరు చెప్పిన పంట పేరు సరిగ్గా అర్థం కాలేదు. దయచేసి మరోసారి చెప్పండి."
                        : detected === "hi"
                        ? "आपकी फसल का नाम स्पष्ट नहीं हुआ। कृपया दोबारा बताएं।"
                        : "I could not understand the crop name clearly. Which crop did you harvest?";
                  } else if (firstMissing === "quantity_quintals") {
                    q =
                      detected === "te"
                        ? "మీరు ఎన్ని క్వింటాళ్లు లేదా కిలోలు పండించారు?"
                        : detected === "hi"
                        ? "आपने कितने क्विंटल काटे हैं?"
                        : "How many quintals did you harvest?";
                  } else if (firstMissing === "location_ambiguous") {
                    q =
                      detected === "te"
                        ? "ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉంది?"
                        : detected === "hi"
                        ? "यह गाँव किस मंडल या जिले में है?"
                        : "Which mandal or district is this village in?";
                  } else if (firstMissing === "location_unresolved") {
                    q =
                      detected === "te"
                        ? "మీ గ్రామం పేరు సరిగ్గా గుర్తించలేదు. దయచేసి ఈ గ్రామం ఏ మండలం లేదా జిల్లాలో ఉందో చెప్పండి."
                        : detected === "hi"
                        ? "यह गाँव स्पष्ट नहीं मिला। कृपया मंडल या जिले का नाम बताएं।"
                        : "I could not locate that village. Could you tell me which mandal or district it is in?";
                  } else {
                    q =
                      detected === "te"
                        ? "మీ గ్రామం లేదా పట్టణం పేరు చెప్పండి."
                        : detected === "hi"
                        ? "अपने गाँव या शहर का नाम बताएं।"
                        : "Which village or town are you from?";
                  }
                  setMissingQuestion(q);
                  speakUtterance(q, detected, {
                    onDone: () =>
                      voiceModeActiveRef.current && startHarvestVoiceCapture(detected, combined, q),
                  });
                  return;
                }
                confirmationSentence =
                  detected === "te"
                    ? ext.confirmation_sentence_te
                    : ext.confirmation_sentence_en;
              }
            } catch {
              // Proceed cleanly
            }

            setVoiceState(VOICE_STATES.CONFIRMING_HARVEST_DETAILS);
            const confirmPrompt =
              confirmationSentence ||
              (detected === "te"
                ? `మీరు చెప్పినది: ${combined}. సరియేనా?`
                : detected === "hi"
                ? `हमने सुना: ${combined}। क्या यह सही है?`
                : `I heard: ${combined}. Is that correct?`);

            speakUtterance(confirmPrompt, detected, {
              stateWhileSpeaking: VOICE_STATES.CONFIRMING_HARVEST_DETAILS,
              onInterrupt: () =>
                voiceModeActiveRef.current &&
                listenForIntentRef.current?.("transcript_confirm", {
                  text: combined,
                  lang: detected,
                  origin: resolvedHarvestOrigin,
                  questionPrompt: confirmPrompt,
                }),
              onDone: () =>
                voiceModeActiveRef.current &&
                listenForIntentRef.current?.("transcript_confirm", {
                  text: combined,
                  lang: detected,
                  origin: resolvedHarvestOrigin,
                  questionPrompt: confirmPrompt,
                }),
            });
          },
        },
        defaultHarvestQ
      );
    },
    [ensureMicStream, lang, offlineMode, onSelectLanguage, speakUtterance, startSpeechCapture]
  );

  harvestCaptureRef.current = startHarvestVoiceCapture;

  const announceMarketResults = useCallback(
    (activeAnalysis, activeLang) => {
      if (!activeAnalysis?.recommendation) return;
      if (transportDecision === "NO") return;

      flowEpochRef.current += 1;
      const rec = activeAnalysis.recommendation;
      const profitSpeech =
        activeLang === "te"
          ? rec.spoken_full_te || rec.explanation_te
          : activeLang === "hi"
          ? rec.spoken_full_hi || rec.explanation_hi
          : rec.spoken_full_en || rec.explanation_en;

      const askTransport =
        activeLang === "te"
          ? "మీ పంటను ఈ మార్కెట్కు తీసుకెళ్లడానికి వాహనం బుక్ చేయమంటారా?"
          : activeLang === "hi"
          ? "क्या आप अपनी फसल को इस बाजार तक पहुंचाने के लिए वाहन बुक करना चाहते हैं?"
          : "Would you like me to arrange a vehicle to transport your crop to this market?";

      const nextPayload = {
        lang: activeLang,
        profitSpeech,
        analysis: activeAnalysis,
        questionPrompt: askTransport,
      };

      speakUtterance(`${profitSpeech} ${askTransport}`, activeLang, {
        stateWhileSpeaking: VOICE_STATES.SPEAKING_MARKET_RESULTS,
        onInterrupt: () =>
          voiceModeActiveRef.current &&
          listenForIntentRef.current?.("transport_decision", nextPayload),
        onDone: () => {
          setVoiceState(VOICE_STATES.WAITING_FOR_TRANSPORT_DECISION);
          if (voiceModeActiveRef.current) {
            listenForIntentRef.current?.("transport_decision", nextPayload);
          }
        },
      });
    },
    [speakUtterance, transportDecision]
  );

  const announceVehicleOptions = useCallback(
    (driversList, activeAnalysis, activeOpt, activeLang) => {
      if (!driversList?.length) {
        const noneMsg =
          activeLang === "te"
            ? "క్షమించండి, ప్రస్తుతం మీ పంట బరువుకు సరిపోయే డ్రైవర్లు అందుబాటులో లేరు."
            : activeLang === "hi"
            ? "क्षमा करें, अभी उपयुक्त क्षमता वाला कोई ड्राइवर उपलब्ध नहीं है।"
            : "Sorry, no suitable available drivers were found nearby right now.";
        setVoiceState(VOICE_STATES.ERROR);
        speakUtterance(noneMsg, activeLang, { releaseOnDone: true });
        return;
      }

      flowEpochRef.current += 1;
      awaitingPostDeclineChoiceRef.current = false;
      const drv = driversList[0];
      const estCost = Math.round(drv.estimated_transport_cost_inr ?? activeOpt.transport_cost_inr);

      let msg = "";
      if (activeLang === "te") {
        msg =
          `మీ పంటను తీసుకెళ్లడానికి ఒక మంచి వాహనం దొరికింది. ` +
          `డ్రైవర్ పేరు ${drv.driver_name}. వాహనం ${drv.vehicle_type}. నంబర్ ${drv.vehicle_number}. ` +
          `ఇది ${drv.capacity_quintals} క్వింటాళ్ల వరకు తీసుకెళ్లగలదు. అంచనా రవాణా ఖర్చు ₹${estCost} రూపాయలు. ` +
          `ఈ వాహనాన్ని బుక్ చేయమంటారా?`;
      } else if (activeLang === "hi") {
        msg =
          `आपकी फसल के लिए वाहन उपलब्ध है। ड्राइवर का नाम ${drv.driver_name}, वाहन ${drv.vehicle_type}, नंबर ${drv.vehicle_number}, क्षमता ${drv.capacity_quintals} क्विंटल, अनुमानित किराया ₹${estCost}। क्या इस वाहन को बुक करें?`;
      } else {
        msg =
          `A suitable vehicle is available. Driver: ${drv.driver_name}, ${drv.vehicle_type}, number ${drv.vehicle_number}, capacity ${drv.capacity_quintals} quintals, estimated transport cost ₹${estCost}. Would you like me to confirm this booking?`;
      }

      const payload = {
        lang: activeLang,
        drivers: driversList,
        driverIndex: 0,
        analysis: activeAnalysis,
        activeOpt,
        questionPrompt: msg,
      };

      speakUtterance(msg, activeLang, {
        stateWhileSpeaking: VOICE_STATES.SPEAKING_VEHICLE_OPTIONS,
        onInterrupt: () =>
          voiceModeActiveRef.current &&
          listenForIntentRef.current?.("booking_confirm", payload),
        onDone: () => {
          setVoiceState(VOICE_STATES.WAITING_FOR_BOOKING_CONFIRMATION);
          if (voiceModeActiveRef.current) {
            listenForIntentRef.current?.("booking_confirm", payload);
          }
        },
      });
    },
    [speakUtterance]
  );

  const endVoiceConversation = useCallback(() => {
    stopVoiceSession();
    setVoiceState(VOICE_STATES.COMPLETED);
  }, [stopVoiceSession]);

  const logoutFarmer = useCallback(() => {
    stopVoiceSession();
    persistFarmerAuth(null);
    setVoiceState(VOICE_STATES.IDLE);
    navigate("/");
  }, [navigate, persistFarmerAuth, stopVoiceSession]);

  const value = {
    farmerAuth,
    persistFarmerAuth,
    finalizeFarmerAuth,
    logoutFarmer,
    regDraft,
    setRegDraft,
    startFarmerAuthVoiceFlow,
    conversationId,
    voiceState,
    setVoiceState,
    transportDecision,
    setTransportDecision,
    transcript,
    setTranscript,
    lastAiText,
    isListening,
    isSpeaking,
    audioLevel,
    speechError,
    setSpeechError,
    ttsDiagnostic,
    missingQuestion,
    speechSupported,
    micPermission,
    micActiveStream,
    drivers,
    setDrivers,
    searchRadiusKm,
    setSearchRadiusKm,
    driverIndex,
    setDriverIndex,
    confirmedBooking,
    setConfirmedBooking,
    bookingError,
    setBookingError,
    voiceModeActiveRef,
    startHarvestVoiceCapture,
    runAnalysisPipeline,
    announceMarketResults,
    announceVehicleOptions,
    executeBookingForDriver,
    speakUtterance,
    stopVoiceSession,
    endVoiceConversation,
  };

  return <VoiceFlowContext.Provider value={value}>{children}</VoiceFlowContext.Provider>;
}

export function useVoiceFlow() {
  const ctx = useContext(VoiceFlowContext);
  if (!ctx) throw new Error("useVoiceFlow must be used inside VoiceFlowProvider");
  return ctx;
}
