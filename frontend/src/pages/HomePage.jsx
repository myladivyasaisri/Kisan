import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sprout,
  Mic,
  MicOff,
  Send,
  Volume2,
  Loader2,
  CheckCircle2,
  Edit3,
  TrendingUp,
  Truck,
  ShieldCheck,
  User,
  X,
  Wrench,
} from "lucide-react";
import { useVoiceFlow, VOICE_STATES } from "../context/VoiceFlowContext";
import LiveCallVisualizer from "../components/LiveCallVisualizer";
import { detectSpokenLanguage, unlockAudioOutput } from "../utils/speech";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export default function HomePage({
  lang,
  onSelectLanguage,
  t,
  offlineMode,
  onToggleOffline,
}) {
  const navigate = useNavigate();
  const {
    farmerAuth,
    logoutFarmer,
    voiceState,
    transcript,
    setTranscript,
    lastAiText,
    isListening,
    isSpeaking,
    audioLevel,
    micActiveStream,
    speechSupported,
    speechError,
    setSpeechError,
    missingQuestion,
    voiceModeActiveRef,
    startHarvestVoiceCapture,
    runAnalysisPipeline,
  } = useVoiceFlow();

  const [showTypeFallback, setShowTypeFallback] = useState(false);
  const [showSignInModal, setShowSignInModal] = useState(false);
  const [signedInName, setSignedInName] = useState("");

  useEffect(() => {
    if (!farmerAuth?.authenticated) {
      navigate("/", { replace: true });
    }
  }, [farmerAuth, navigate]);

  const analyzing = voiceState === VOICE_STATES.ANALYZING_MARKETS;

  const handleManualTextSubmit = async (e) => {
    e.preventDefault();
    unlockAudioOutput();
    const clean = transcript.trim();
    if (!clean || analyzing) return;

    voiceModeActiveRef.current = false;
    const detected = detectSpokenLanguage(clean, lang);
    if (detected !== lang) onSelectLanguage(detected);

    let typedOrigin = null;
    try {
      const extRes = await fetch(`${API_BASE}/api/extract-harvest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          transcript: clean,
          language: detected,
          offline_mode: offlineMode,
        }),
      });
      if (extRes.ok) {
        const ext = await extRes.json();
        if (ext.origin && ext.origin.resolution_status === "RESOLVED" && ext.origin.latitude !== 0) {
          typedOrigin = ext.origin;
        }
        if (ext.needs_clarification) {
          setSpeechError(t.missingInputHint);
          return;
        }
      }
    } catch {
      // Proceed to backend pipeline
    }

    runAnalysisPipeline(clean, detected, typedOrigin);
  };

  return (
    <div className="min-h-screen bg-white text-slate-900 flex flex-col">
      {/* Analyzing Full-Screen Overlay */}
      {analyzing && (
        <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-emerald-950/90 px-6 text-center text-white backdrop-blur-sm">
          <div className="flex h-20 w-20 items-center justify-center rounded-full bg-emerald-500/20 ring-4 ring-emerald-400/40">
            <Loader2 className="h-10 w-10 animate-spin text-emerald-300" />
          </div>
          <h2 className="mt-6 max-w-md text-xl font-extrabold sm:text-2xl">
            {t.analyzingLoading}
          </h2>
        </div>
      )}

      {/* Full-Screen Farmland Hero */}
      <section
        id="home"
        className="relative flex min-h-screen flex-col justify-between overflow-hidden bg-emerald-950 text-white"
      >
        <img
          src="/images/hero-farmland.jpg"
          alt="Lush green agricultural fields in India at sunrise"
          className="absolute inset-0 h-full w-full object-cover object-center"
          onError={(e) => {
            e.currentTarget.style.display = "none";
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-b from-emerald-950/75 via-emerald-950/55 to-emerald-950/85" />

        {/* Navigation */}
        <nav className="relative z-20 mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-8">
          <a href="#home" className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-md">
              <Sprout className="h-6 w-6" />
            </div>
            <span className="text-xl font-extrabold tracking-tight text-white">
              {t.brandTitle}
            </span>
          </a>

          <div className="flex flex-wrap items-center gap-4 sm:gap-6">
            <a href="#home" className="hidden text-sm font-semibold text-white/90 hover:text-white md:inline">
              {t.navHome}
            </a>
            <a href="#how-it-works" className="hidden text-sm font-semibold text-white/90 hover:text-white md:inline">
              {t.navHowItWorks}
            </a>
            <a href="#about" className="hidden text-sm font-semibold text-white/90 hover:text-white md:inline">
              {t.navAbout}
            </a>

            {/* Persistent Language Selector */}
            <div className="inline-flex rounded-full border border-white/25 bg-white/10 p-0.5 text-xs font-bold backdrop-blur-md">
              {[
                { code: "en", label: "English" },
                { code: "te", label: "తెలుగు" },
                { code: "hi", label: "हिन्दी" },
              ].map((item) => (
                <button
                  key={item.code}
                  type="button"
                  onClick={() => onSelectLanguage(item.code)}
                  className={`rounded-full px-3 py-1 transition ${
                    lang === item.code ? "bg-white text-emerald-950 shadow-sm" : "text-white/90 hover:text-white"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => (farmerAuth?.farmer ? logoutFarmer() : setShowSignInModal(true))}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/15 px-4 py-1.5 text-xs font-bold text-white backdrop-blur-md hover:bg-white/25"
            >
              <User className="h-3.5 w-3.5" />
              {farmerAuth?.farmer?.name || signedInName || t.signInBtn}
            </button>
          </div>
        </nav>

        {/* Center Hero Content */}
        <div className="relative z-10 mx-auto flex w-full max-w-4xl flex-1 flex-col items-center justify-center px-5 py-8 text-center">
          <span className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-emerald-300/30 bg-emerald-500/20 px-3.5 py-1 text-xs font-bold tracking-wide text-emerald-100 backdrop-blur-sm">
            <Sprout className="h-3.5 w-3.5" />
            {t.brandTitle}
          </span>

          <h1 className="text-3xl font-extrabold tracking-tight text-white drop-shadow-sm sm:text-5xl lg:text-6xl">
            {t.heroHeadline}
          </h1>

          <p className="mt-4 max-w-2xl text-base font-medium leading-relaxed text-emerald-50/95 sm:text-lg">
            {t.heroSubheadline}
          </p>

          {/* Phone-Call Voice Assistant Console */}
          <div className="flex w-full max-w-xl flex-col items-center">
            <LiveCallVisualizer
              lang={lang}
              voiceState={voiceState}
              isListening={isListening}
              isSpeaking={isSpeaking}
              micActiveStream={micActiveStream}
              audioLevel={audioLevel}
              transcript={transcript}
              lastAiText={lastAiText}
              speechError={speechError}
              missingQuestion={missingQuestion}
              onStartCall={() => startHarvestVoiceCapture(lang)}
              showTypeToggle={showTypeFallback || !speechSupported}
              onToggleTypeFallback={() => setShowTypeFallback(true)}
            />

            {(showTypeFallback || !speechSupported) && (
              <form
                onSubmit={handleManualTextSubmit}
                className="mt-4 flex w-full max-w-lg items-center gap-2 rounded-full border border-white/25 bg-white/95 p-1.5 shadow-xl"
              >
                <input
                  type="text"
                  value={transcript}
                  onChange={(e) => setTranscript(e.target.value)}
                  placeholder={t.heroInputPlaceholder}
                  className="min-w-0 flex-1 bg-transparent px-4 py-2 text-sm text-slate-900 placeholder:text-slate-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={!transcript.trim() || analyzing}
                  className="inline-flex items-center gap-1.5 rounded-full bg-emerald-700 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-emerald-800 disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                  <span>{t.sendBtn}</span>
                </button>
              </form>
            )}
          </div>
        </div>

        <div className="relative z-10 pb-5 text-center text-xs font-medium text-emerald-100/80">
          {t.navHowItWorks} ↓
        </div>
      </section>

      {/* SECTION 1: How KisanRoute AI Works */}
      <section id="how-it-works" className="bg-white py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="text-center">
            <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
              {t.howItWorksTitle}
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">{t.howItWorksSub}</p>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            {[
              {
                icon: Mic,
                title: t.step1Title,
                desc: t.step1Desc,
                img: "/images/farmer-chilli-field.jpg",
                alt: "Indian farmer inspecting green chilli field",
              },
              {
                icon: TrendingUp,
                title: t.step2Title,
                desc: t.step2Desc,
                img: "/images/indian-agri-market.jpg",
                alt: "Modern Indian agricultural wholesale market",
              },
              {
                icon: Truck,
                title: t.step3Title,
                desc: t.step3Desc,
                img: "/images/farm-transport-vehicle.jpg",
                alt: "Agricultural pickup truck carrying harvested vegetables",
              },
            ].map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.title}
                  className="group overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-md"
                >
                  <div className="relative h-48 w-full overflow-hidden bg-emerald-100">
                    <img
                      src={card.img}
                      alt={card.alt}
                      loading="lazy"
                      className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                      onError={(e) => {
                        e.currentTarget.style.display = "none";
                      }}
                    />
                    <div className="absolute left-3 top-3 flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-700 text-white shadow">
                      <Icon className="h-5 w-5" />
                    </div>
                  </div>
                  <div className="p-5">
                    <h3 className="text-base font-extrabold text-slate-900">{card.title}</h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{card.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* SECTION 2: Why KisanRoute AI? */}
      <section className="bg-emerald-50/50 py-16 sm:py-20">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-5 sm:px-8 lg:grid-cols-2">
          <div>
            <span className="text-xs font-extrabold uppercase tracking-wider text-emerald-700">
              {t.brandTitle}
            </span>
            <h2 className="mt-1.5 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
              {t.whyTitle}
            </h2>
            <ul className="mt-6 space-y-3.5">
              {t.whyPoints.map((pt) => (
                <li key={pt} className="flex items-start gap-3 text-sm font-medium text-slate-700 sm:text-base">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="overflow-hidden rounded-2xl border border-emerald-100 bg-emerald-100 shadow-sm">
              <img
                src="/images/farmer-chilli-field.jpg"
                alt="Indian farmer in green chilli field"
                loading="lazy"
                className="h-64 w-full object-cover"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
            </div>
            <div className="mt-6 overflow-hidden rounded-2xl border border-emerald-100 bg-emerald-100 shadow-sm">
              <img
                src="/images/indian-agri-market.jpg"
                alt="Indian agricultural wholesale market"
                loading="lazy"
                className="h-64 w-full object-cover"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 3: Our Mission */}
      <section id="about" className="bg-white py-16 sm:py-20">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-5 sm:px-8 lg:grid-cols-12">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-emerald-100 shadow-sm lg:col-span-6">
            <img
              src="/images/farm-transport-vehicle.jpg"
              alt="Farm goods pickup vehicle carrying harvested vegetables"
              loading="lazy"
              className="h-72 w-full object-cover sm:h-80"
              onError={(e) => {
                e.currentTarget.style.display = "none";
              }}
            />
          </div>
          <div className="lg:col-span-6">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-extrabold uppercase tracking-wider text-emerald-800">
              <ShieldCheck className="h-3.5 w-3.5" />
              {t.missionTag}
            </span>
            <blockquote className="mt-4 text-xl font-bold leading-relaxed text-slate-900 sm:text-2xl">
              “{t.missionQuote}”
            </blockquote>
            <p className="mt-4 text-sm leading-relaxed text-slate-600">{t.heroSubheadline}</p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-5 text-xs text-slate-500 sm:px-8">
          <div className="flex items-center gap-2 font-semibold text-slate-700">
            <Sprout className="h-4 w-4 text-emerald-700" />
            <span>{t.brandTitle} • {t.heroHeadline}</span>
          </div>
          <div className="flex items-center gap-4">
            <label className="inline-flex cursor-pointer items-center gap-1.5 font-medium text-slate-600">
              <input
                type="checkbox"
                checked={offlineMode}
                onChange={(e) => onToggleOffline(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-emerald-600"
              />
              {t.offlineToggleLabel}
            </label>
            <button
              type="button"
              onClick={() => navigate("/judge")}
              className="inline-flex items-center gap-1 font-bold text-emerald-800 hover:underline"
            >
              <Wrench className="h-3.5 w-3.5" />
              {t.judgeViewBtn}
            </button>
          </div>
        </div>
      </footer>

      {/* Sign In Modal */}
      {showSignInModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-slate-900">{t.signInBtn} — {t.brandTitle}</h3>
              <button
                type="button"
                onClick={() => setShowSignInModal(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-3">
              <input
                type="text"
                value={signedInName}
                onChange={(e) => setSignedInName(e.target.value)}
                placeholder="Farmer Name (optional)"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={() => setShowSignInModal(false)}
                className="w-full rounded-xl bg-emerald-700 py-2.5 text-sm font-bold text-white hover:bg-emerald-800"
              >
                Continue
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowSignInModal(false);
                  navigate("/judge");
                }}
                className="w-full rounded-xl border border-slate-200 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Open {t.judgeViewBtn}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
