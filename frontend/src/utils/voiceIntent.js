import { detectSpokenLanguage } from "./speech.js";

export function normalizeIntentText(text) {
  return String(text || "")
    .trim()
    .toLowerCase()
    .replace(/[’‘']/g, "")
    .replace(/[.,!?;:"()\-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const NEGATIVE_MULTIWORD = [
  "అవసరం లేదు",
  "అవసరం లే",
  "వాహనం వద్దు",
  "బుక్ చేయొద్దు",
  "బుక్ చేయవద్దు",
  "నాకు అవసరం లేదు",
  "నాకు వాహనం అవసరం లేదు",
  "ఇప్పుడు వద్దు",
  "వద్దనుకుంటున్నాను",
  "avasaram ledhu",
  "avasaram ledu",
  "avasaram le",
  "naaku avasaram ledhu",
  "naaku avasaram ledu",
  "naaku transport avasaram ledhu",
  "naaku transport avasaram ledu",
  "naaku vehicle avasaram ledhu",
  "transport avasaram ledhu",
  "transport avasaram ledu",
  "vehicle avasaram ledhu",
  "vehicle avasaram ledu",
  "vahanam vaddu",
  "book cheyyoddu",
  "book cheyoddu",
  "book cheyavaddu",
  "book cheyyavaddu",
  "ippudu vaddu",
  "transport vaddu",
  "vehicle vaddu",
  "no thanks",
  "no thank you",
  "not required",
  "not needed",
  "don't need",
  "dont need",
  "do not need",
  "i don't need transport",
  "i dont need transport",
  "i do not need transport",
  "don't book",
  "dont book",
  "do not book",
  "maybe later",
  "no transport",
  "जरूरत नहीं",
  "नहीं चाहिए",
  "बुक मत करो",
  "मत करो",
  "nahi chahiye",
  "zaroorat nahi",
  "mat karo",
];

const NEGATIVE_TOKENS = [
  "no",
  "nope",
  "nah",
  "cancel",
  "skip",
  "stop",
  "finish",
  "వద్దు",
  "వద్దండి",
  "కాదు",
  "ఆపండి",
  "ఆపు",
  "ముగించు",
  "vaddu",
  "vaddhu",
  "voddu",
  "oddu",
  "kadu",
  "kaadu",
  "नहीं",
  "नही",
  "रद्द",
  "nahi",
  "nahin",
];

const ALTERNATIVE_PHRASES = [
  "another vehicle",
  "another driver",
  "other vehicle",
  "next vehicle",
  "show another",
  "different vehicle",
  "another option",
  "వేరే వాహనం",
  "ఇంకో వాహనం",
  "మరో వాహనం",
  "వేరే డ్రైవర్",
  "మరో ఎంపిక",
  "vere vahanam",
  "inko vahanam",
  "maro vahanam",
  "vere vehicle",
  "another one",
  "दूसरा वाहन",
  "दूसरी गाड़ी",
  "दूसरा ड्राइवर",
  "दूसरा विकल्प",
];

const POSITIVE_MULTIWORD = [
  "that's correct",
  "thats correct",
  "book it",
  "book vehicle",
  "book this vehicle",
  "confirm booking",
  "i need a vehicle",
  "need a vehicle",
  "need transport",
  "yes book",
  "yes confirm",
  "yes proceed",
  "arrange transport",
  "book cheyyi",
  "book cheyi",
  "book cheyyandi",
  "book cheyandi",
  "vehicle kavali",
  "vehicle kaavali",
  "naaku vehicle kavali",
  "naaku transport kavali",
  "avasaram undhi",
  "avasaram undi",
  "confirm cheyyandi",
  "confirm cheyandi",
  "confirm cheyyi",
  "confirm cheyi",
  "avunu confirm",
  "బుక్ చేయి",
  "బుక్ చెయ్యి",
  "బుక్ చేయండి",
  "వాహనం కావాలి",
  "కన్ఫర్మ్ చేయండి",
  "సరే బుక్ చేయండి",
  "సరే కన్ఫర్మ్",
  "అవును బుక్ చేయండి",
  "అవును కన్ఫర్మ్ చేయండి",
  "अच्छा ठीक है",
  "सही है",
  "बुक करो",
  "बुक कीजिए",
  "गाड़ी चाहिए",
  "हाँ बुक",
];

const POSITIVE_TOKENS = [
  "yes",
  "yeah",
  "yep",
  "correct",
  "right",
  "ok",
  "okay",
  "sure",
  "confirm",
  "proceed",
  "arrange",
  "అవును",
  "సరైనది",
  "సరే",
  "కావాలి",
  "కన్ఫర్మ్",
  "నిర్ధారించు",
  "ఓకే",
  "avunu",
  "avnu",
  "avuna",
  "sari",
  "sare",
  "sarey",
  "kavali",
  "kaavali",
  "हाँ",
  "हां",
  "हाँजी",
  "haan",
  "ha",
];

function hasPhraseOrToken(norm, phrases, tokens) {
  if (phrases.some((p) => norm.includes(p))) return true;
  const words = norm.split(" ");
  return tokens.some((t) => words.includes(t));
}

/**
 * Context-aware classification for transport / booking confirmation.
 * Returns: "YES" | "NO" | "ALTERNATIVE" | "UNCLEAR"
 * Negative intent ALWAYS overrides positive keywords in the same utterance.
 */
export function classifyTransportIntent(transcript, _language = "en") {
  const norm = normalizeIntentText(transcript);
  if (!norm) return "UNCLEAR";

  if (hasPhraseOrToken(norm, NEGATIVE_MULTIWORD, NEGATIVE_TOKENS)) {
    return "NO";
  }
  if (ALTERNATIVE_PHRASES.some((p) => norm.includes(p))) {
    return "ALTERNATIVE";
  }
  if (hasPhraseOrToken(norm, POSITIVE_MULTIWORD, POSITIVE_TOKENS)) {
    return "YES";
  }
  return "UNCLEAR";
}

export function classifyStageIntentLocal(transcript, stage, language = "en") {
  const norm = normalizeIntentText(transcript);
  const detected_language = detectSpokenLanguage(transcript, language);

  const repeatPhrases = [
    "repeat",
    "say again",
    "pardon",
    "once more",
    "మళ్ళీ చెప్పు",
    "మళ్ళీ",
    "మరోసారి",
    "malli cheppu",
    "फिर से",
    "दोबारा",
  ];
  if (repeatPhrases.some((p) => norm.includes(p))) {
    return { intent: "repeat", detected_language };
  }

  const editPhrases = [
    "edit",
    "change",
    "wrong",
    "incorrect",
    "not correct",
    "correction",
    "మార్చు",
    "తప్పు",
    "సరికాదు",
    "marchu",
    "बदलो",
    "गलत",
    "सही नहीं",
  ];
  if (editPhrases.some((p) => norm.includes(p))) {
    return { intent: "edit", detected_language };
  }

  const ti = classifyTransportIntent(transcript, detected_language);
  if (ti === "NO") return { intent: "decline", detected_language };
  if (ti === "ALTERNATIVE") return { intent: "next_option", detected_language };
  if (ti === "YES") return { intent: "confirm", detected_language };

  return { intent: "unclear", detected_language, stage };
}
