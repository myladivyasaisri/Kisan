import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Sprout,
  ArrowLeft,
  Award,
  Truck,
  Store,
  Snowflake,
  Loader2,
  MapPin,
} from "lucide-react";
import LeafletRouteMap from "../components/LeafletRouteMap";
import { useVoiceFlow, VOICE_STATES } from "../context/VoiceFlowContext";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

const SOURCE_BADGES = {
  LIVE: "bg-emerald-100 text-emerald-800",
  CACHED: "bg-amber-100 text-amber-800",
  FARMER_PROVIDED: "bg-indigo-100 text-indigo-800",
  SIMULATED: "bg-slate-100 text-slate-700",
  UNAVAILABLE: "bg-rose-100 text-rose-700",
};

export default function MarketResultsPage({
  lang,
  onSelectLanguage,
  t,
  offlineMode,
  analysis,
  onAnalysisLoaded,
  selectedOptionId,
  onSelectOption,
}) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryId = searchParams.get("id");
  const [loading, setLoading] = useState(false);

  const {
    announceMarketResults,
    stopVoiceSession,
    setVoiceState,
    setTransportDecision,
  } = useVoiceFlow();

  const announcedKeyRef = useRef("");

  useEffect(() => {
    if (!analysis && queryId) {
      setLoading(true);
      fetch(`${API_BASE}/api/market-results/${encodeURIComponent(queryId)}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => {
          if (data) onAnalysisLoaded(data);
        })
        .finally(() => setLoading(false));
    }
  }, [analysis, queryId]);

  useEffect(() => {
    if (!analysis) return;
    const key = `${analysis.analysis_id}:${lang}`;
    if (announcedKeyRef.current !== key) {
      announcedKeyRef.current = key;
      announceMarketResults(analysis, lang);
    }
  }, [analysis?.analysis_id, lang]);

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 p-6">
        <Loader2 className="h-10 w-10 animate-spin text-emerald-700" />
        <p className="mt-3 text-sm font-bold text-slate-700">{t.analyzingLoading}</p>
      </div>
    );
  }

  if (!analysis) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 p-6 text-center">
        <p className="text-base font-bold text-slate-700">{t.noAnalysisYet}</p>
        <button
          type="button"
          onClick={() => navigate("/home")}
          className="mt-4 rounded-xl bg-emerald-700 px-5 py-3 text-sm font-bold text-white"
        >
          {t.backToHomeBtn}
        </button>
      </div>
    );
  }

  const activeOpt =
    analysis.options.find((o) => o.option_id === selectedOptionId) || analysis.options[0];
  const otherCosts =
    (activeOpt.handling_cost_inr || 0) +
    (activeOpt.spoilage_loss_inr || 0) +
    (activeOpt.other_costs_inr || 0);
  const qtyDisplay =
    analysis.entities.quantity_quintals < 1
      ? `${Math.round(analysis.entities.quantity_quintals * 100)} kg (${analysis.entities.quantity_quintals}q)`
      : `${analysis.entities.quantity_quintals} ${lang === "te" ? "క్వింటాళ్లు" : lang === "hi" ? "क्विंटल" : "Quintals"}`;
  const cropDisplay =
    lang === "te"
      ? analysis.entities.crop_te || analysis.entities.crop
      : lang === "hi"
      ? analysis.entities.crop_hi || analysis.entities.crop
      : analysis.entities.crop;

  const fullText =
    lang === "te"
      ? analysis.recommendation.spoken_full_te || analysis.recommendation.explanation_te
      : lang === "hi"
      ? analysis.recommendation.spoken_full_hi || analysis.recommendation.explanation_hi
      : analysis.recommendation.spoken_full_en || analysis.recommendation.explanation_en;

  return (
    <div className="relative min-h-screen bg-emerald-950 text-slate-900 flex flex-col">
      <img
        src="/images/market-harvest-woman.jpg"
        alt="Indian woman farmer harvesting fresh crops in sunlit green agricultural field"
        className="fixed inset-0 h-full w-full object-cover object-top opacity-100 pointer-events-none"
      />
      <div className="fixed inset-0 bg-gradient-to-b from-emerald-950/45 via-emerald-950/15 to-emerald-950/35 pointer-events-none" />

      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-white/20 bg-emerald-950/55 text-white backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => {
                stopVoiceSession();
                setVoiceState(VOICE_STATES.IDLE);
                navigate("/home");
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/20"
            >
              <ArrowLeft className="h-4 w-4" />
              {t.backToHomeBtn}
            </button>
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-500 text-white">
                <Sprout className="h-4 w-4" />
              </div>
              <span className="text-base font-extrabold text-white">{t.brandTitle}</span>
            </div>
          </div>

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
        </div>
      </header>

      <main className="relative z-10 mx-auto w-full max-w-5xl flex-1 space-y-5 px-4 py-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-extrabold text-white drop-shadow-sm sm:text-3xl">
            {t.resultsPageTitle}
          </h1>
        </div>

        {/* Farmer Request Summary */}
        <div className="grid grid-cols-2 gap-3 rounded-2xl border border-emerald-100 bg-white/95 p-4 shadow-lg backdrop-blur sm:grid-cols-4">
          <div>
            <div className="text-[11px] font-semibold text-slate-500">{t.cropLabel}</div>
            <div className="mt-0.5 text-sm font-extrabold text-slate-900">{cropDisplay}</div>
          </div>
          <div>
            <div className="text-[11px] font-semibold text-slate-500">{t.qtyLabel}</div>
            <div className="mt-0.5 text-sm font-extrabold text-slate-900">{qtyDisplay}</div>
          </div>
          <div>
            <div className="text-[11px] font-semibold text-slate-500">{t.pickupLabel}</div>
            <div className="mt-0.5 flex items-center gap-1 text-sm font-extrabold text-slate-900">
              <MapPin className="h-3.5 w-3.5 text-emerald-700" />
              {analysis.origin.name}{analysis.origin.state ? `, ${analysis.origin.state}` : ""}
            </div>
          </div>
          <div>
            <div className="text-[11px] font-semibold text-slate-500">{t.languageLabel}</div>
            <div className="mt-0.5 text-sm font-extrabold text-emerald-800">
              {lang === "te" ? "తెలుగు" : lang === "hi" ? "हिन्दी" : "English"}
            </div>
          </div>
        </div>

        {/* Recommended Market Card */}
        <section className="overflow-hidden rounded-3xl border-2 border-emerald-600 bg-white shadow-md">
          <div className="flex flex-wrap items-center justify-between gap-4 bg-gradient-to-r from-emerald-700 to-emerald-600 px-6 py-5 text-white">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-bold uppercase tracking-wide">
                <Award className="h-3.5 w-3.5" />
                {t.recommendedMarketTitle}
              </span>
              <h2 className="mt-2 text-2xl font-extrabold sm:text-3xl">
                {lang === "te" ? activeOpt.name_te : activeOpt.name}
              </h2>
              <p className="mt-0.5 text-sm text-emerald-100">
                {[activeOpt.city, activeOpt.district, activeOpt.state].filter(Boolean).join(", ")} •{" "}
                {activeOpt.distance_km} {t.km} ({activeOpt.transit_hours} {t.hrs})
              </p>
            </div>
            <div className="rounded-2xl bg-white/15 px-5 py-3 text-right backdrop-blur-sm">
              <div className="text-xs font-semibold uppercase tracking-wide text-emerald-100">
                {t.estNetProfit}
              </div>
              <div className="text-3xl font-extrabold sm:text-4xl">
                ₹{Math.round(activeOpt.net_profit_inr).toLocaleString("en-IN")}
              </div>
            </div>
          </div>

          <div className="space-y-4 p-6">
            <p className="rounded-2xl bg-emerald-50/70 p-4 text-base font-semibold leading-relaxed text-emerald-950">
              {fullText}
            </p>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-2xl bg-slate-50 p-3.5">
                <div className="text-xs text-slate-500">{t.expectedRevenue}</div>
                <div className="mt-1 text-lg font-extrabold text-slate-900">
                  ₹{Math.round(activeOpt.gross_revenue_inr).toLocaleString("en-IN")}
                </div>
                <div className="text-[11px] text-slate-500">
                  ₹{Math.round(activeOpt.rate_per_quintal).toLocaleString("en-IN")}/q
                </div>
              </div>
              <div className="rounded-2xl bg-slate-50 p-3.5">
                <div className="text-xs text-slate-500">{t.transportExpense}</div>
                <div className="mt-1 text-lg font-extrabold text-amber-700">
                  -₹{Math.round(activeOpt.transport_cost_inr).toLocaleString("en-IN")}
                </div>
              </div>
              <div className="rounded-2xl bg-slate-50 p-3.5">
                <div className="text-xs text-slate-500">{t.otherExpenses}</div>
                <div className="mt-1 text-lg font-extrabold text-rose-700">
                  -₹{Math.round(otherCosts).toLocaleString("en-IN")}
                </div>
              </div>
              <div className="rounded-2xl bg-slate-50 p-3.5">
                <div className="text-xs text-slate-500">{t.priceDateLabel}</div>
                <div className="mt-1 text-sm font-bold text-slate-900">{activeOpt.price_date || "Latest"}</div>
                <span className={`mt-1 inline-block rounded px-2 py-0.5 text-[10px] font-bold ${SOURCE_BADGES[activeOpt.price_source] || "bg-slate-100"}`}>
                  {activeOpt.price_status_label}
                </span>
              </div>
            </div>

            {/* Accessible fallback buttons (voice also triggers this automatically) */}
            <div className="flex flex-col gap-3 pt-2 sm:flex-row">
              <button
                type="button"
                onClick={() => {
                  onSelectOption(activeOpt.option_id);
                  setTransportDecision("YES");
                  setVoiceState(VOICE_STATES.SEARCHING_FOR_DRIVERS);
                  navigate("/vehicle-booking");
                }}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl bg-emerald-700 px-6 py-4 text-base font-extrabold text-white shadow-sm transition hover:bg-emerald-800"
              >
                <Truck className="h-5 w-5" />
                {t.bookVehicleBtn}
              </button>
              <button
                type="button"
                onClick={() => {
                  stopVoiceSession();
                  setTransportDecision("NO");
                  setVoiceState(VOICE_STATES.COMPLETED);
                  navigate("/home");
                }}
                className="inline-flex items-center justify-center rounded-2xl border-2 border-slate-300 bg-white px-6 py-4 text-sm font-bold text-slate-700 hover:bg-slate-50"
              >
                {t.maybeLaterBtn}
              </button>
            </div>
          </div>
        </section>

        {/* Simple Comparison & Map */}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="space-y-3 rounded-2xl border border-emerald-100 bg-white/95 p-5 shadow-lg backdrop-blur lg:col-span-6">
            <h3 className="text-base font-extrabold text-slate-900">{t.otherMarketsTitle}</h3>
            {analysis.options.map((opt) => {
              const isSel = opt.option_id === activeOpt.option_id;
              return (
                <button
                  key={opt.option_id}
                  type="button"
                  onClick={() => onSelectOption(opt.option_id)}
                  className={`flex w-full items-center justify-between gap-3 rounded-2xl border p-3.5 text-left transition ${
                    isSel
                      ? "border-emerald-600 bg-emerald-50/70 shadow-sm"
                      : "border-slate-200 bg-slate-50/60 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start gap-2.5">
                    {opt.option_type === "cold_storage" ? (
                      <Snowflake className="mt-0.5 h-5 w-5 shrink-0 text-sky-600" />
                    ) : (
                      <Store className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                    )}
                    <div>
                      <div className="text-sm font-extrabold text-slate-900">
                        #{opt.rank} {lang === "te" ? opt.name_te : opt.name}
                      </div>
                      <div className="text-xs text-slate-500">
                        {opt.distance_km} {t.km} • ₹{Math.round(opt.rate_per_quintal).toLocaleString("en-IN")}/q •{" "}
                        {t.transportExpense}: ₹{Math.round(opt.transport_cost_inr).toLocaleString("en-IN")}
                      </div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-base font-extrabold text-emerald-700">
                      ₹{Math.round(opt.net_profit_inr).toLocaleString("en-IN")}
                    </div>
                    <span className="text-[10px] font-semibold text-slate-500">{opt.price_source}</span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-6">
            <LeafletRouteMap
              origin={analysis.origin}
              options={analysis.options}
              selectedOptionId={activeOpt.option_id}
              onSelectOption={onSelectOption}
              offlineMode={offlineMode}
              lang={lang}
              heightClass="h-80"
            />
          </div>
        </div>
      </main>
    </div>
  );
}
