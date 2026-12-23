import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sprout, CheckCircle2, ShieldAlert } from "lucide-react";
import LiveCallVisualizer from "../components/LiveCallVisualizer";
import { useVoiceFlow, VOICE_STATES } from "../context/VoiceFlowContext";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

const LOGIN_COPY = {
  en: {
    brand: "KisanRoute AI",
    title: "Welcome to KisanRoute AI",
    sub: "We help you find the best market and earn maximum net profit for your harvest.",
    startBtn: "How can we help you?",
    nameLabel: "Name",
    addrLabel: "Village / Town",
    mobileLabel: "Mobile",
    demoOtpNote: "Demo Mode (SMS gateway unconfigured): Verification code",
    fallbackPlaceholder: "Type your answer here...",
    fallbackNameHint: "Step 1/4: Enter your name",
    fallbackAddrHint: "Step 2/4: Enter your village or town",
    fallbackMobHint: "Step 3/4: Enter 10-digit mobile number",
    fallbackOtpHint: "Step 4/4: Enter 4-digit OTP",
    nextBtn: "Verify",
  },
  te: {
    brand: "కిసాన్‌రూట్ AI",
    title: "కిసాన్రూట్ AI కి స్వాగతం",
    sub: "మీ పంటకు మంచి మార్కెట్ను కనుగొనడంలో మేము సహాయం చేస్తాం.",
    startBtn: "మీకు ఎలా సహాయం చేయగలం?",
    nameLabel: "పేరు",
    addrLabel: "గ్రామం / చిరునామా",
    mobileLabel: "మొబైల్",
    demoOtpNote: "డెమో మోడ్ (SMS లేదు): OTP కోడ్",
    fallbackPlaceholder: "ఇక్కడ మీ సమాధానం రాయండి...",
    fallbackNameHint: "దశ 1/4: మీ పేరు రాయండి",
    fallbackAddrHint: "దశ 2/4: మీ ఊరి పేరు రాయండి",
    fallbackMobHint: "దశ 3/4: 10 అంకెల మొబైల్ నంబర్",
    fallbackOtpHint: "దశ 4/4: 4 అంకెల OTP రాయండి",
    nextBtn: "నమోదు",
  },
  hi: {
    brand: "किसानरूट AI",
    title: "किसानरूट AI में आपका स्वागत है",
    sub: "हम आपकी फसल के लिए सबसे अच्छी मंडी खोजने में आपकी मदद करेंगे।",
    startBtn: "हम आपकी कैसे मदद कर सकते हैं?",
    nameLabel: "नाम",
    addrLabel: "गाँव / पता",
    mobileLabel: "मोबाइल",
    demoOtpNote: "डेमो मोड (SMS सेवा नहीं): OTP कोड",
    fallbackPlaceholder: "यहाँ अपना उत्तर लिखें...",
    fallbackNameHint: "चरण 1/4: अपना नाम लिखें",
    fallbackAddrHint: "चरण 2/4: अपने गाँव या शहर का नाम",
    fallbackMobHint: "चरण 3/4: 10 अंकों का मोबाइल नंबर",
    fallbackOtpHint: "चरण 4/4: 4 अंकों का OTP लिखें",
    nextBtn: "सत्यापित करें",
  },
};

export default function FarmerLoginPage({ lang, onSelectLanguage }) {
  const navigate = useNavigate();
  const {
    farmerAuth,
    regDraft,
    setRegDraft,
    finalizeFarmerAuth,
    startFarmerAuthVoiceFlow,
    voiceState,
    isListening,
    isSpeaking,
    micActiveStream,
    audioLevel,
    transcript,
    lastAiText,
    speechError,
    setSpeechError,
    speechSupported,
  } = useVoiceFlow();

  const [showFallbackInput, setShowFallbackInput] = useState(false);
  const [fallbackText, setFallbackText] = useState("");
  const [fallbackStep, setFallbackStep] = useState("name"); // name -> address -> mobile -> otp

  const copy = LOGIN_COPY[lang] || LOGIN_COPY.en;

  useEffect(() => {
    if (farmerAuth?.authenticated) {
      navigate("/home", { replace: true });
    }
  }, [farmerAuth, navigate]);

  const handleAccessibilityStep = async (e) => {
    e.preventDefault();
    const clean = fallbackText.trim();
    if (!clean) return;
    setSpeechError("");

    if (fallbackStep === "name") {
      setRegDraft((prev) => ({ ...prev, name: clean }));
      setFallbackText("");
      setFallbackStep("address");
      return;
    }
    if (fallbackStep === "address") {
      setRegDraft((prev) => ({ ...prev, address: clean }));
      setFallbackText("");
      setFallbackStep("mobile");
      return;
    }
    if (fallbackStep === "mobile") {
      const res = await fetch(`${API_BASE}/api/auth/lookup-mobile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mobile_spoken: clean, language: lang }),
      });
      const data = await res.json();
      if (!data.valid) {
        setSpeechError(data.reason || "Invalid 10-digit Indian mobile number.");
        return;
      }
      setRegDraft((prev) => ({
        ...prev,
        mobileNormalized: data.normalized_mobile,
        mobileMasked: data.mobile_masked,
      }));
      const otpRes = await fetch(`${API_BASE}/api/auth/send-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mobile: data.normalized_mobile, language: lang }),
      }).then((r) => r.json());
      setRegDraft((prev) => ({
        ...prev,
        demoOtp: otpRes.demo_otp || "",
        authDeliveryMode: otpRes.delivery_mode,
      }));
      setFallbackText("");
      setFallbackStep("otp");
      return;
    }
    if (fallbackStep === "otp") {
      const vRes = await fetch(`${API_BASE}/api/auth/verify-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mobile: regDraft.mobileNormalized,
          otp_spoken: clean,
          name: regDraft.name,
          address: regDraft.address,
          language: lang,
        }),
      });
      if (!vRes.ok) {
        const err = await vRes.json().catch(() => ({}));
        setSpeechError(err.detail || "OTP verification failed.");
        return;
      }
      const authRes = await vRes.json();
      finalizeFarmerAuth(authRes, lang);
    }
  };

  const stepPlaceholder =
    fallbackStep === "name"
      ? copy.fallbackNameHint
      : fallbackStep === "address"
      ? copy.fallbackAddrHint
      : fallbackStep === "mobile"
      ? copy.fallbackMobHint
      : copy.fallbackOtpHint;

  return (
    <div className="relative flex min-h-screen flex-col justify-between overflow-x-hidden bg-emerald-950 text-white">
      <img
        src="/images/farmer-login-field.jpg"
        alt="Indian farmer in sunlit green agricultural crop field"
        className="fixed inset-0 h-full w-full object-cover object-top opacity-100 pointer-events-none"
      />
      <div className="fixed inset-0 bg-gradient-to-b from-emerald-950/45 via-emerald-950/20 to-emerald-950/40 pointer-events-none" />

      {/* Top Navigation */}
      <nav className="relative z-20 mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-5 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-md">
            <Sprout className="h-6 w-6" />
          </div>
          <span className="text-xl font-extrabold tracking-tight text-white drop-shadow">
            {copy.brand}
          </span>
        </div>

        <div className="inline-flex rounded-full border border-white/30 bg-emerald-950/45 p-0.5 text-xs font-bold backdrop-blur-md">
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
                lang === item.code ? "bg-white text-emerald-950 shadow-sm" : "text-white/95"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </nav>

      {/* Center Voice Registration / Login Stage */}
      <main className="relative z-10 mx-auto flex w-full max-w-2xl flex-1 flex-col items-center justify-center px-5 pb-10 text-center">
        <h1 className="text-3xl font-extrabold tracking-tight text-white drop-shadow-md sm:text-5xl">
          {copy.title}
        </h1>
        <p className="mt-3 max-w-xl text-base font-semibold text-emerald-50 drop-shadow sm:text-lg">
          {copy.sub}
        </p>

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
          missingQuestion=""
          onStartCall={() => startFarmerAuthVoiceFlow(lang)}
          startButtonLabel={copy.startBtn}
          showTypeToggle={showFallbackInput || !speechSupported}
          onToggleTypeFallback={() => setShowFallbackInput(true)}
        />

        {/* Compact Verification Progress Summary (masked phone — zero registration form) */}
        {(regDraft.name || regDraft.address || regDraft.mobileMasked) && (
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs">
            {regDraft.name && (
              <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-3 py-1 font-bold text-emerald-950 shadow">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                {copy.nameLabel}: {regDraft.name}
              </span>
            )}
            {regDraft.address && (
              <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-3 py-1 font-bold text-emerald-950 shadow">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                {copy.addrLabel}: {regDraft.address}
              </span>
            )}
            {regDraft.mobileMasked && (
              <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-3 py-1 font-bold text-emerald-950 shadow">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                {copy.mobileLabel}: {regDraft.mobileMasked}
              </span>
            )}
          </div>
        )}

        {regDraft.authDeliveryMode === "DEV_DEMO_OTP" && regDraft.demoOtp && (
          <div className="mt-3 inline-flex items-center gap-2 rounded-xl border border-amber-300/60 bg-amber-950/80 px-4 py-2 text-xs font-bold text-amber-100 shadow-lg backdrop-blur">
            <ShieldAlert className="h-4 w-4 text-amber-300" />
            <span>
              {copy.demoOtpNote}: <strong className="tracking-widest text-white">{regDraft.demoOtp}</strong>
            </span>
          </div>
        )}

        {(showFallbackInput || !speechSupported) && (
          <form
            onSubmit={handleAccessibilityStep}
            className="mt-4 flex w-full max-w-md items-center gap-2 rounded-full border border-white/30 bg-white/95 p-1.5 shadow-xl"
          >
            <input
              type="text"
              value={fallbackText}
              onChange={(e) => setFallbackText(e.target.value)}
              placeholder={stepPlaceholder}
              className="min-w-0 flex-1 bg-transparent px-4 py-2 text-sm text-slate-900 placeholder:text-slate-500 focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-full bg-emerald-700 px-5 py-2 text-xs font-extrabold text-white hover:bg-emerald-800"
            >
              {copy.nextBtn}
            </button>
          </form>
        )}
      </main>
    </div>
  );
}

