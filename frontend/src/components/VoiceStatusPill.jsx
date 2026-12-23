import React from "react";
import { Volume2 } from "lucide-react";
import { useVoiceFlow, VOICE_STATES } from "../context/VoiceFlowContext";

const COMPACT_LABELS = {
  en: {
    speaking: "AI Speaking",
    farmerSpeaking: "Listening...",
    listening: "Listening",
    processing: "Processing",
    completed: "Completed",
    error: "Microphone Unavailable",
  },
  te: {
    speaking: "AI మాట్లాడుతోంది",
    farmerSpeaking: "వింటోంది...",
    listening: "వింటోంది",
    processing: "ప్రాసెస్ చేస్తోంది",
    completed: "పూర్తయింది",
    error: "మైక్ అందుబాటులో లేదు",
  },
  hi: {
    speaking: "AI बोल रहा है",
    farmerSpeaking: "सुन रहा है...",
    listening: "सुन रहा है",
    processing: "प्रोसेस हो रहा है",
    completed: "पूर्ण",
    error: "माइक्रोफ़ोन उपलब्ध नहीं",
  },
};

/**
 * Passive, button-free status indicator pill (shows only Listening / AI Speaking / Processing / Completed).
 */
export default function VoiceStatusPill({ lang }) {
  const { voiceState, isListening, isSpeaking, audioLevel, micActiveStream } = useVoiceFlow();
  const labels = COMPACT_LABELS[lang] || COMPACT_LABELS.en;
  const activeSession = isListening || isSpeaking || micActiveStream;

  if (!activeSession && voiceState === VOICE_STATES.IDLE) {
    return null;
  }

  let statusLabel = labels.listening;
  if (isSpeaking) statusLabel = labels.speaking;
  else if (voiceState === VOICE_STATES.PROCESSING_FARMER_SPEECH || voiceState === VOICE_STATES.ANALYZING_MARKETS)
    statusLabel = labels.processing;
  else if (voiceState === VOICE_STATES.COMPLETED || voiceState === VOICE_STATES.BOOKING_CONFIRMED)
    statusLabel = labels.completed;
  else if (voiceState === VOICE_STATES.ERROR) statusLabel = labels.error;
  else if (isListening || micActiveStream) statusLabel = labels.listening;

  const waveHeight = (idx) => {
    if (isSpeaking) return `${6 + ((idx * 5) % 9)}px`;
    if (isListening || micActiveStream) return `${Math.max(4, Math.min(14, 4 + audioLevel * 12))}px`;
    return "4px";
  };

  return (
    <div className="no-print inline-flex items-center gap-2 rounded-full border border-emerald-200/60 bg-white/90 px-3 py-1 text-[11px] font-bold text-emerald-950 shadow-sm backdrop-blur">
      {activeSession && (
        <span className="flex h-3 items-center gap-0.5" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <span
              key={i}
              style={{ height: waveHeight(i) }}
              className={`w-1 rounded-full transition-all duration-100 ${
                isSpeaking ? "animate-pulse bg-sky-500" : "bg-emerald-600"
              }`}
            />
          ))}
        </span>
      )}
      <span className="flex items-center gap-1">
        {isSpeaking && <Volume2 className="h-3 w-3 text-sky-600" />}
        {statusLabel}
      </span>
    </div>
  );
}
