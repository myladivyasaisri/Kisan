import React from "react";
import { Mic, Phone, Volume2, Loader2, CheckCircle2 } from "lucide-react";
import { VOICE_STATES } from "../context/VoiceFlowContext";

const BAR_FACTORS = [0.45, 0.72, 1.0, 0.85, 0.58, 0.92, 0.68, 0.88, 0.5];

const CALL_LABELS = {
  en: {
    startCall: "How can we help you?",
    tapSpeak: "Tap once — then speak naturally like a phone call.",
    listening: "Listening — speak naturally",
    farmerSpeaking: "Hearing you...",
    connecting: "Requesting microphone...",
    processing: "Understanding...",
    analyzing: "Checking nearby mandis & profits...",
    aiSpeaking: "AI Speaking",
    regName: "Please tell me your name",
    regAddress: "Please tell me your village or town",
    regMobile: "Please tell me your mobile number",
    regOtp: "Please speak the verification OTP",
    regConfirm: "Confirm your details — say 'Yes' or 'No'",
    confirming: "Confirm details — say 'Yes' or 'No'",
    transportPrompt: "Say 'Yes' for vehicle or 'No' if not needed",
    searchingDrivers: "Finding suitable nearby drivers...",
    bookingConfirmPrompt: "Say 'Yes, confirm' to book or 'No'",
    creatingBooking: "Reserving vehicle...",
    confirmed: "Vehicle Booked",
    completed: "Completed",
    error: "Microphone Paused",
    typeFallback: "Trouble speaking? Type instead",
  },
  te: {
    startCall: "మీకు ఎలా సహాయం చేయగలం?",
    tapSpeak: "ఒక్కసారి నొక్కండి — ఆపై ఫోన్ కాల్‌లా సహజంగా మాట్లాడండి.",
    listening: "మీ మాట వింటున్నాను — సహజంగా మాట్లాడండి",
    farmerSpeaking: "మీ మాట వినబడుతోంది...",
    connecting: "మైక్రోఫోన్ అనుమతి తీసుకుంటోంది...",
    processing: "అర్థం చేసుకుంటోంది...",
    analyzing: "దగ్గరలోని మండీలు మరియు లాభాన్ని చూస్తోంది...",
    aiSpeaking: "AI మాట్లాడుతోంది",
    regName: "దయచేసి మీ పేరు చెప్పండి",
    regAddress: "మీ గ్రామం లేదా చిరునామా చెప్పండి",
    regMobile: "మీ మొబైల్ నంబర్ చెప్పండి",
    regOtp: "ధృవీకరణ OTP చెప్పండి",
    regConfirm: "వివరాలు సరియేనా? 'అవును' లేదా 'కాదు' చెప్పండి",
    confirming: "సరియేనా? 'అవును' లేదా 'కాదు' చెప్పండి",
    transportPrompt: "వాహనం కావాలా? 'అవును' లేదా 'అవసరం లేదు' చెప్పండి",
    searchingDrivers: "సమీప డ్రైవర్లను వెతుకుతోంది...",
    bookingConfirmPrompt: "'అవును, కన్ఫర్మ్ చేయండి' లేదా 'వద్దు' చెప్పండి",
    creatingBooking: "వాహనాన్ని రిజర్వ్ చేస్తోంది...",
    confirmed: "వాహనం బుక్ అయింది",
    completed: "పూర్తయింది",
    error: "మైక్రోఫోన్ ఆగింది",
    typeFallback: "మాట్లాడలేకపోతున్నారా? టైప్ చేయండి",
  },
  hi: {
    startCall: "हम आपकी कैसे मदद कर सकते हैं?",
    tapSpeak: "एक बार दबाएं — फिर फ़ोन कॉल की तरह स्वाभाविक रूप से बात करें।",
    listening: "सुन रहे हैं — स्वाभाविक रूप से बोलें",
    farmerSpeaking: "आपकी आवाज़ आ रही है...",
    connecting: "माइक्रोफ़ोन जुड़ रहा है...",
    processing: "समझ रहे हैं...",
    analyzing: "नजदीकी मंडियां और शुद्ध लाभ देख रहे हैं...",
    aiSpeaking: "AI बोल रहा है",
    regName: "कृपया अपना नाम बताएं",
    regAddress: "अपना गाँव या पता बताएं",
    regMobile: "अपना मोबाइल नंबर बताएं",
    regOtp: "सत्यापन OTP बोलें",
    regConfirm: "क्या विवरण सही हैं? 'हाँ' या 'नहीं' बोलें",
    confirming: "क्या यह सही है? 'हाँ' या 'नहीं' बोलें",
    transportPrompt: "वाहन के लिए 'हाँ' या 'नहीं' बोलें",
    searchingDrivers: "नजदीकी ड्राइवर खोज रहे हैं...",
    bookingConfirmPrompt: "'हाँ, बुक करें' या 'नहीं' बोलें",
    creatingBooking: "वाहन बुक हो रहा है...",
    confirmed: "वाहन बुक हो गया",
    completed: "पूर्ण",
    error: "माइक्रोफ़ोन रुका",
    typeFallback: "बोल नहीं पा रहे? टाइप करें",
  },
};

export default function LiveCallVisualizer({
  lang,
  voiceState,
  isListening,
  isSpeaking,
  micActiveStream,
  audioLevel,
  transcript,
  lastAiText,
  speechError,
  missingQuestion,
  onStartCall,
  showTypeToggle,
  onToggleTypeFallback,
  startButtonLabel,
}) {
  const labels = CALL_LABELS[lang] || CALL_LABELS.en;
  const activeCall =
    micActiveStream ||
    isListening ||
    isSpeaking ||
    voiceState === VOICE_STATES.REQUESTING_MICROPHONE_PERMISSION ||
    voiceState === VOICE_STATES.ANALYZING_MARKETS ||
    voiceState === VOICE_STATES.PROCESSING_FARMER_SPEECH;

  let statusText = labels.tapSpeak;
  if (voiceState === VOICE_STATES.REQUESTING_MICROPHONE_PERMISSION) statusText = labels.connecting;
  else if (voiceState === VOICE_STATES.FARMER_SPEAKING) statusText = labels.farmerSpeaking;
  else if (voiceState === VOICE_STATES.PROCESSING_FARMER_SPEECH) statusText = labels.processing;
  else if (voiceState === VOICE_STATES.ANALYZING_MARKETS) statusText = labels.analyzing;
  else if (voiceState === VOICE_STATES.SEARCHING_FOR_DRIVERS) statusText = labels.searchingDrivers;
  else if (voiceState === VOICE_STATES.CREATING_BOOKING) statusText = labels.creatingBooking;
  else if (voiceState === VOICE_STATES.BOOKING_CONFIRMED) statusText = labels.confirmed;
  else if (voiceState === VOICE_STATES.COMPLETED) statusText = labels.completed;
  else if (voiceState === VOICE_STATES.ERROR) statusText = labels.error;
  else if (isSpeaking) statusText = labels.aiSpeaking;
  else if (voiceState === VOICE_STATES.FARMER_REGISTRATION_NAME) statusText = labels.regName;
  else if (voiceState === VOICE_STATES.FARMER_REGISTRATION_ADDRESS) statusText = labels.regAddress;
  else if (voiceState === VOICE_STATES.FARMER_REGISTRATION_MOBILE) statusText = labels.regMobile;
  else if (voiceState === VOICE_STATES.VERIFYING_OTP) statusText = labels.regOtp;
  else if (voiceState === VOICE_STATES.REGISTRATION_CONFIRMATION) statusText = labels.regConfirm;
  else if (voiceState === VOICE_STATES.CONFIRMING_HARVEST_DETAILS) statusText = labels.confirming;
  else if (voiceState === VOICE_STATES.WAITING_FOR_TRANSPORT_DECISION)
    statusText = labels.transportPrompt;
  else if (voiceState === VOICE_STATES.WAITING_FOR_BOOKING_CONFIRMATION)
    statusText = labels.bookingConfirmPrompt;
  else if (isListening) statusText = labels.listening;

  const isBusy =
    voiceState === VOICE_STATES.REQUESTING_MICROPHONE_PERMISSION ||
    voiceState === VOICE_STATES.PROCESSING_FARMER_SPEECH ||
    voiceState === VOICE_STATES.ANALYZING_MARKETS ||
    voiceState === VOICE_STATES.CREATING_BOOKING;

  return (
    <div className="mt-7 w-full max-w-lg rounded-3xl border border-emerald-200/25 bg-emerald-950/65 p-6 text-center shadow-2xl backdrop-blur-md">
      {/* Subtle Non-Intrusive Call Status Indicator */}
      <div className="flex items-center justify-center gap-2">
        <span
          className={`inline-block h-2.5 w-2.5 rounded-full ${
            isSpeaking
              ? "animate-pulse bg-sky-400"
              : isListening
              ? "animate-ping bg-emerald-400"
              : voiceState === VOICE_STATES.BOOKING_CONFIRMED
              ? "bg-emerald-400"
              : voiceState === VOICE_STATES.ERROR
              ? "bg-amber-400"
              : "bg-emerald-300/60"
          }`}
        />
        <span className="text-xs font-extrabold uppercase tracking-wider text-emerald-200">
          {statusText}
        </span>
      </div>

      {/* Center Animated Voice Orb (single initial trigger when idle; passive visual orb during active call) */}
      <div className="relative my-6 flex items-center justify-center">
        <span
          className={`pointer-events-none absolute h-32 w-32 rounded-full transition duration-300 ${
            isSpeaking
              ? "animate-ping bg-sky-400/35"
              : voiceState === VOICE_STATES.FARMER_SPEAKING
              ? "scale-110 animate-ping bg-emerald-400/45"
              : isListening
              ? "animate-pulse bg-emerald-400/30"
              : "animate-pulse bg-emerald-400/20"
          }`}
        />

        {activeCall ? (
          <div
            aria-label={statusText}
            className={`relative flex h-24 w-24 items-center justify-center rounded-full shadow-2xl transition duration-200 ${
              isSpeaking
                ? "bg-sky-500 ring-4 ring-sky-300/60"
                : voiceState === VOICE_STATES.FARMER_SPEAKING
                ? "bg-emerald-400 ring-4 ring-emerald-200/80"
                : "bg-emerald-500 ring-4 ring-emerald-300/70"
            }`}
          >
            {isBusy ? (
              <Loader2 className="h-10 w-10 animate-spin text-white" />
            ) : voiceState === VOICE_STATES.BOOKING_CONFIRMED ? (
              <CheckCircle2 className="h-10 w-10 text-white" />
            ) : isSpeaking ? (
              <Volume2 className="h-10 w-10 text-white" />
            ) : (
              <Phone className="h-9 w-9 text-white" />
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={onStartCall}
            aria-label={startButtonLabel || labels.startCall}
            className="relative flex h-24 w-24 items-center justify-center rounded-full bg-emerald-500 shadow-2xl ring-4 ring-emerald-300/60 transition duration-200 hover:scale-105 hover:bg-emerald-400"
          >
            <Mic className="h-10 w-10 text-white" />
          </button>
        )}
      </div>

      {/* Real-Time Audio Waveform Bars */}
      <div className="mx-auto flex h-10 max-w-xs items-center justify-center gap-1.5" aria-hidden="true">
        {BAR_FACTORS.map((factor, i) => {
          let heightPct = 20;
          if (isSpeaking) {
            heightPct = 38 + factor * 55;
          } else if (isListening || micActiveStream) {
            heightPct = Math.min(100, 18 + audioLevel * factor * 92);
          }
          return (
            <span
              key={i}
              style={{ height: `${Math.round(heightPct)}%` }}
              className={`w-1.5 rounded-full transition-all duration-100 ${
                isSpeaking
                  ? "animate-pulse bg-sky-300"
                  : isListening || micActiveStream
                  ? "bg-emerald-300"
                  : "bg-emerald-300/35"
              }`}
            />
          );
        })}
      </div>

      {/* Initial Start Button ONLY when conversation is not yet active (NO visible End Call button) */}
      {!activeCall && (
        <div className="mt-4 flex flex-wrap items-center justify-center">
          <button
            type="button"
            onClick={onStartCall}
            className="inline-flex items-center gap-2 rounded-full bg-emerald-500 px-6 py-2.5 text-sm font-extrabold text-emerald-950 shadow-lg transition hover:bg-emerald-400"
          >
            <Phone className="h-4 w-4" />
            {startButtonLabel || labels.startCall}
          </button>
        </div>
      )}

      {/* Minimal Supporting Voice Caption */}
      {(missingQuestion || transcript || (isSpeaking && lastAiText)) && (
        <div className="mt-4 space-y-1.5 rounded-2xl bg-black/25 px-4 py-2.5 text-xs text-emerald-50">
          {missingQuestion && <p className="font-bold text-amber-200">{missingQuestion}</p>}
          {transcript && <p className="font-semibold text-white">“{transcript}”</p>}
          {isSpeaking && lastAiText && (
            <p className="line-clamp-2 text-[11px] text-sky-200">{lastAiText}</p>
          )}
        </div>
      )}

      {speechError && (
        <p className="mt-3 rounded-xl bg-amber-950/75 px-3 py-1.5 text-xs font-semibold text-amber-200">
          {speechError}
        </p>
      )}

      {!showTypeToggle && (
        <button
          type="button"
          onClick={onToggleTypeFallback}
          className="mt-4 text-[11px] font-semibold text-emerald-200/80 underline-offset-2 hover:text-white hover:underline"
        >
          {labels.typeFallback}
        </button>
      )}
    </div>
  );
}
