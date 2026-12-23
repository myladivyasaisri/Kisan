const LAST_ANALYSIS_KEY = "kisanroute_last_analysis_v2";
const OFFLINE_QUEUE_KEY = "kisanroute_offline_queue_v1";
const LANGUAGE_KEY = "kisanroute_language_v1";
const CONFIRMED_ORIGIN_KEY = "kisanroute_origin_v1";

export function saveLanguagePref(lang) {
  try {
    localStorage.setItem(LANGUAGE_KEY, lang);
  } catch {
    // Ignore
  }
}

export function loadLanguagePref() {
  try {
    const val = localStorage.getItem(LANGUAGE_KEY);
    return val === "te" || val === "en" || val === "hi" ? val : "en";
  } catch {
    return "en";
  }
}

export function saveConfirmedOrigin(origin) {
  try {
    if (origin) localStorage.setItem(CONFIRMED_ORIGIN_KEY, JSON.stringify(origin));
  } catch {
    // Ignore
  }
}

export function loadConfirmedOrigin() {
  try {
    const raw = localStorage.getItem(CONFIRMED_ORIGIN_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveLastAnalysis(analysis) {
  try {
    localStorage.setItem(LAST_ANALYSIS_KEY, JSON.stringify(analysis));
  } catch {
    // Ignore storage quota errors
  }
}

export function loadLastAnalysis() {
  try {
    const raw = localStorage.getItem(LAST_ANALYSIS_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function loadOfflineQueue() {
  try {
    const raw = localStorage.getItem(OFFLINE_QUEUE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function saveOfflineDraft(bookingPayload) {
  const current = loadOfflineQueue();
  const idempotencyKey =
    bookingPayload.idempotency_key ||
    `${bookingPayload.analysis_id}:${bookingPayload.option_id}:${bookingPayload.quantity_quintals}`;
  if (current.some((item) => item.idempotency_key === idempotencyKey)) {
    return { queue: current, duplicate: true };
  }
  const entry = {
    ...bookingPayload,
    idempotency_key: idempotencyKey,
    offline_queued: true,
    local_draft_id: `DRAFT-${Date.now().toString().slice(-6)}`,
    queued_at: new Date().toISOString(),
  };
  const updated = [entry, ...current];
  try {
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore storage quota errors
  }
  return { queue: updated, duplicate: false, entry };
}

export function removeSyncedFromQueue(syncedKeys) {
  const keySet = new Set(syncedKeys);
  const updated = loadOfflineQueue().filter((item) => !keySet.has(item.idempotency_key));
  try {
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore
  }
  return updated;
}
