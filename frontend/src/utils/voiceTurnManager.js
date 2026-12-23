/**
 * SpeechTurnManager & VoiceActivityController
 * Implements natural telephone-style turn detection:
 * - Never submits interim transcripts prematurely on short 0.5s–2.5s speech pauses.
 * - Accumulates speech chunks across browser SpeechRecognition disconnects/restarts.
 * - Waits 3,500 ms (3.5s) of continuous silence AFTER the farmer finishes speaking before finalizing.
 * - Resets the 3,500 ms timer whenever new speech results or VAD speech activity occur.
 * - Guards against AI self-recognition and duplicate callbacks.
 */

export const DEFAULT_POST_SPEECH_SILENCE_MS = 3500;
export const DEFAULT_NO_SPEECH_TIMEOUT_MS = 10000;

function normalizeForEchoCheck(str) {
  return String(str || "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s]/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * Filter accidental acoustic pickup of the AI's own spoken output.
 */
export function isLikelyAiSelfEcho(heardText, lastAiPrompt) {
  const heard = normalizeForEchoCheck(heardText);
  const ai = normalizeForEchoCheck(lastAiPrompt);
  if (!heard || !ai || heard.length < 12) return false;
  if (ai.includes(heard) && heard.length >= 16) return true;
  const heardWords = heard.split(" ").filter(Boolean);
  const aiSet = new Set(ai.split(" ").filter(Boolean));
  if (heardWords.length >= 4) {
    const overlap = heardWords.filter((w) => aiSet.has(w)).length / heardWords.length;
    if (overlap >= 0.85) return true;
  }
  return false;
}

export function createSpeechTurnManager({
  silenceAfterSpeechMs = DEFAULT_POST_SPEECH_SILENCE_MS,
  noSpeechTimeoutMs = DEFAULT_NO_SPEECH_TIMEOUT_MS,
  lastAiPrompt = "",
  onInterim,
  onComplete,
  onNoSpeech,
  onRequestRestart,
  setTimer = setTimeout,
  clearTimer = clearTimeout,
} = {}) {
  let finalizedChunks = [];
  let currentChunk = "";
  let hasSpoken = false;
  let settled = false;
  let noSpeechTimer = null;
  let postSpeechTimer = null;
  let restartTimer = null;

  const clearAllTimers = () => {
    if (noSpeechTimer) {
      clearTimer(noSpeechTimer);
      noSpeechTimer = null;
    }
    if (postSpeechTimer) {
      clearTimer(postSpeechTimer);
      postSpeechTimer = null;
    }
    if (restartTimer) {
      clearTimer(restartTimer);
      restartTimer = null;
    }
  };

  const getFullTranscript = () => {
    const all = [...finalizedChunks];
    const curr = currentChunk.trim();
    if (curr) {
      // Avoid duplicating if the recognizer emitted the exact trailing chunk again
      const last = all[all.length - 1] || "";
      if (!last || (curr.toLowerCase() !== last.toLowerCase() && !last.toLowerCase().endsWith(curr.toLowerCase()))) {
        all.push(curr);
      }
    }
    return all.join(" ").replace(/\s+/g, " ").trim();
  };

  const finalizeTurn = () => {
    if (settled) return;
    const finalText = getFullTranscript();
    settled = true;
    clearAllTimers();
    if (finalText) {
      onComplete && onComplete(finalText);
    } else {
      onNoSpeech && onNoSpeech();
    }
  };

  const armPostSpeechTimer = () => {
    if (settled) return;
    if (postSpeechTimer) {
      clearTimer(postSpeechTimer);
    }
    postSpeechTimer = setTimer(finalizeTurn, silenceAfterSpeechMs);
  };

  const start = () => {
    if (settled) return;
    if (noSpeechTimer) clearTimer(noSpeechTimer);
    noSpeechTimer = setTimer(() => {
      if (settled || hasSpoken) return;
      settled = true;
      clearAllTimers();
      onNoSpeech && onNoSpeech();
    }, noSpeechTimeoutMs);
  };

  const onSpeechResult = ({ transcript = "", isFinal = false } = {}) => {
    if (settled) return;
    const clean = String(transcript || "").trim();
    if (!clean) return;
    if (isLikelyAiSelfEcho(clean, lastAiPrompt)) return;

    hasSpoken = true;
    if (noSpeechTimer) {
      clearTimer(noSpeechTimer);
      noSpeechTimer = null;
    }
    currentChunk = clean;
    if (isFinal) {
      finalizedChunks = [
        ...finalizedChunks,
        clean,
      ].filter((seg, i, arr) => i === 0 || seg.toLowerCase() !== arr[i - 1].toLowerCase());
      currentChunk = "";
    }

    const full = getFullTranscript();
    if (full && onInterim) {
      onInterim(full);
    }
    armPostSpeechTimer();
  };

  const onVadSpeechDetected = () => {
    if (settled) return;
    // If farmer already started speaking and paused briefly (<3.5s), vocal energy resets the post-speech timer!
    if (hasSpoken) {
      armPostSpeechTimer();
    }
  };

  const onRecognitionEnd = ({ delayMs = 110 } = {}) => {
    if (settled) return;
    const curr = currentChunk.trim();
    if (curr) {
      finalizedChunks.push(curr);
      currentChunk = "";
    }
    if (restartTimer) clearTimer(restartTimer);
    if (onRequestRestart) {
      restartTimer = setTimer(() => {
        if (!settled) onRequestRestart();
      }, delayMs);
    }
  };

  const dispose = () => {
    settled = true;
    clearAllTimers();
  };

  return {
    start,
    onSpeechResult,
    onVadSpeechDetected,
    onRecognitionEnd,
    dispose,
    getFullTranscript,
    isSettled: () => settled,
    hasSpoken: () => hasSpoken,
  };
}

