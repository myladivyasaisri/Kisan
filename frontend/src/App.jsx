import React, { useEffect, useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { ArrowLeft, Sprout } from "lucide-react";
import { TRANSLATIONS } from "./i18n/translations";
import { VoiceFlowProvider } from "./context/VoiceFlowContext";
import FarmerLoginPage from "./pages/FarmerLoginPage";
import HomePage from "./pages/HomePage";
import MarketResultsPage from "./pages/MarketResultsPage";
import VehicleBookingPage from "./pages/VehicleBookingPage";
import JudgeTechnicalView from "./components/JudgeTechnicalView";
import {
  loadLanguagePref,
  loadLastAnalysis,
  loadOfflineQueue,
  removeSyncedFromQueue,
  saveLanguagePref,
  saveLastAnalysis,
} from "./utils/offlineStore";

const API_BASE = "https://kisanroute-ai-backend.onrender.com";

export default function App() {
  const navigate = useNavigate();
  const [lang, setLang] = useState(() => loadLanguagePref());
  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;

  const [offlineMode, setOfflineMode] = useState(false);
  const [analysis, setAnalysis] = useState(() => loadLastAnalysis());
  const [selectedOptionId, setSelectedOptionId] = useState(() => {
    const cached = loadLastAnalysis();
    return cached?.recommendation?.recommended_option_id || "";
  });

  // Judge / Technical metadata
  const [health, setHealth] = useState(null);
  const [presets, setPresets] = useState([]);
  const [marketPrices, setMarketPrices] = useState(null);
  const [bookings, setBookings] = useState([]);
  const [offlineQueue, setOfflineQueue] = useState(() => loadOfflineQueue());
  const [syncLoading, setSyncLoading] = useState(false);
  const [latestBooking, setLatestBooking] = useState(null);
  const [judgeAnalyzing, setJudgeAnalyzing] = useState(false);

  const handleSelectLanguage = (nextLang) => {
    setLang(nextLang);
    saveLanguagePref(nextLang);
  };

  const handleAnalysisReady = (nextAnalysis, detectedLang = null) => {
    if (detectedLang && (detectedLang === "en" || detectedLang === "te" || detectedLang === "hi")) {
      handleSelectLanguage(detectedLang);
    }
    setAnalysis(nextAnalysis);
    setSelectedOptionId(nextAnalysis.recommendation?.recommended_option_id || "");
    saveLastAnalysis(nextAnalysis);
  };

  const fetchMeta = async () => {
    try {
      const [hRes, pRes, mRes, bRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`),
        fetch(`${API_BASE}/api/presets`),
        fetch(`${API_BASE}/api/market-prices?offline_mode=${offlineMode}`),
        fetch(`${API_BASE}/api/bookings?limit=15`),
      ]);
      if (hRes.ok) setHealth(await hRes.json());
      if (pRes.ok) {
        const d = await pRes.json();
        if (d?.presets) setPresets(d.presets);
      }
      if (mRes.ok) setMarketPrices(await mRes.json());
      if (bRes.ok) setBookings(await bRes.json());
    } catch {
      // Offline / unreachable
    }
  };

  useEffect(() => {
    fetchMeta();
  }, [offlineMode]);

  const handleRunJudgeScenario = async (preset) => {
    setJudgeAnalyzing(true);
    try {
      const res = await fetch(`${API_BASE}/api/analyze-harvest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: preset.query,
          transcript: preset.query,
          confirmed: true,
          language: lang,
          offline_mode: offlineMode,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        handleAnalysisReady(data);
      }
    } finally {
      setJudgeAnalyzing(false);
    }
  };

  const handleSyncOffline = async () => {
    if (!offlineQueue.length || offlineMode) return;
    setSyncLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/bookings/sync`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bookings: offlineQueue }),
      });
      if (res.ok) {
        const data = await res.json();
        setOfflineQueue(removeSyncedFromQueue(offlineQueue.map((i) => i.idempotency_key)));
        if (data.results?.length) setLatestBooking(data.results[0].booking);
        fetchMeta();
      }
    } finally {
      setSyncLoading(false);
    }
  };

  return (
    <VoiceFlowProvider
      lang={lang}
      onSelectLanguage={handleSelectLanguage}
      offlineMode={offlineMode}
      analysis={analysis}
      onAnalysisReady={handleAnalysisReady}
      selectedOptionId={selectedOptionId}
      onSelectOption={setSelectedOptionId}
      onBookingSaved={(bk) => {
        setLatestBooking(bk);
        fetchMeta();
      }}
    >
      <Routes>
        <Route
          path="/"
          element={
            <FarmerLoginPage
              lang={lang}
              onSelectLanguage={handleSelectLanguage}
            />
          }
        />
        <Route
          path="/home"
          element={
            <HomePage
              lang={lang}
              onSelectLanguage={handleSelectLanguage}
              t={t}
              offlineMode={offlineMode}
              onToggleOffline={setOfflineMode}
            />
          }
        />
        <Route
          path="/market-results"
          element={
            <MarketResultsPage
              lang={lang}
              onSelectLanguage={handleSelectLanguage}
              t={t}
              offlineMode={offlineMode}
              analysis={analysis}
              onAnalysisLoaded={handleAnalysisReady}
              selectedOptionId={selectedOptionId}
              onSelectOption={setSelectedOptionId}
            />
          }
        />
        <Route
          path="/vehicle-booking"
          element={
            <VehicleBookingPage
              lang={lang}
              onSelectLanguage={handleSelectLanguage}
              t={t}
              offlineMode={offlineMode}
              analysis={analysis}
              selectedOptionId={selectedOptionId}
            />
          }
        />
        <Route
          path="/judge"
          element={
            <div className="relative min-h-screen bg-emerald-950/95">
              <img
                src="/images/farmer-chilli-field.jpg"
                alt="Farmer inspecting lush chilli field"
                className="fixed inset-0 h-full w-full object-cover opacity-20 pointer-events-none"
              />
              <header className="relative z-30 border-b border-emerald-700/40 bg-emerald-950/90 text-white backdrop-blur-md">
                <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white">
                      <Sprout className="h-5 w-5" />
                    </div>
                    <span className="text-base font-extrabold text-white">
                      {t.brandTitle} — {t.judgeViewBtn}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate("/")}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/20"
                  >
                    <ArrowLeft className="h-3.5 w-3.5" />
                    {t.backToHomeBtn}
                  </button>
                </div>
              </header>
              <main className="relative z-10 mx-auto max-w-6xl px-4 py-6">
                <JudgeTechnicalView
                  presets={presets}
                  onRunDemoScenario={handleRunJudgeScenario}
                  analyzing={judgeAnalyzing}
                  analysis={analysis}
                  selectedOptionId={selectedOptionId}
                  onSelectOption={setSelectedOptionId}
                  health={health}
                  effectiveOffline={offlineMode}
                  marketPrices={marketPrices}
                  bookings={bookings}
                  offlineQueue={offlineQueue}
                  onSyncOffline={handleSyncOffline}
                  syncLoading={syncLoading}
                  activeBooking={latestBooking}
                  onSelectBooking={setLatestBooking}
                  t={t}
                  lang={lang}
                />
              </main>
            </div>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </VoiceFlowProvider>
  );
}
