import React from "react";
import { Cpu, Database, Globe, History, Play, RefreshCw, ShieldCheck } from "lucide-react";
import AgentTraceTimeline from "./AgentTraceTimeline";
import MandiComparisonCards from "./MandiComparisonCards";
import ProfitChart from "./ProfitChart";
import MarketPricesTable from "./MarketPricesTable";
import DispatchPassCard from "./DispatchPassCard";

export default function JudgeTechnicalView({
  presets = [],
  onRunDemoScenario,
  analyzing,
  analysis,
  selectedOptionId,
  onSelectOption,
  health,
  effectiveOffline,
  marketPrices,
  bookings = [],
  offlineQueue = [],
  onSyncOffline,
  syncLoading,
  activeBooking,
  onSelectBooking,
  t,
  lang,
}) {
  return (
    <div className="space-y-5">
      {/* Banner */}
      <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-extrabold text-indigo-950">
              Judge / Technical Diagnostics View
            </h2>
            <p className="text-xs text-indigo-800">
              Inspect multi-step tool calling, Pan-India location coordinates, radius expansion, price provenance, and exact profit formulas.
            </p>
          </div>
          {health && (
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {[
                { label: "Gemini", ok: health.gemini_configured && !effectiveOffline },
                { label: "OpenWeather", ok: health.openweather_configured && !effectiveOffline },
                { label: "AGMARKNET", ok: health.data_gov_configured && !effectiveOffline },
                { label: `Geo: ${health.geocoding_provider}`, ok: !effectiveOffline },
                { label: `Route: ${health.routing_provider}`, ok: !effectiveOffline },
                { label: "Telegram", ok: health.telegram_configured && !effectiveOffline },
              ].map((item) => (
                <span
                  key={item.label}
                  className={`rounded-full border px-2 py-0.5 font-semibold ${
                    item.ok
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-slate-200 bg-white text-slate-600"
                  }`}
                >
                  {item.label}: {item.ok ? "LIVE" : "FALLBACK"}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 6 Pan-India Demo Scenarios */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
          <Play className="h-3.5 w-3.5 text-emerald-600" />
          One-Click Demo Scenarios (AP & Pan-India)
        </h3>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {presets.map((preset) => (
            <button
              key={preset.id}
              type="button"
              disabled={analyzing}
              onClick={() => onRunDemoScenario(preset)}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-emerald-400 hover:bg-emerald-50/50 disabled:opacity-60"
            >
              <div className="text-xs font-bold text-slate-900">
                {lang === "te" ? preset.label_te : preset.label}
              </div>
              <div className="mt-0.5 line-clamp-1 text-[11px] text-slate-500">{preset.query}</div>
            </button>
          ))}
        </div>
      </div>

      {analysis && (
        <>
          {/* Agent Trace */}
          <AgentTraceTimeline
            trace={analysis.agent_trace}
            orchestratorMode={analysis.orchestrator_mode}
            lang={lang}
          />

          {/* Coordinates, Discovery Radius & Structured Extraction JSON */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-2 flex items-center gap-2 text-xs font-bold text-slate-800">
                <Globe className="h-4 w-4 text-emerald-600" />
                Dynamic Location & Radius Discovery
              </div>
              <div className="space-y-1.5 text-xs text-slate-700">
                <div>
                  <strong>Origin:</strong> {analysis.origin?.name}
                  {analysis.origin?.district ? `, ${analysis.origin.district}` : ""}
                  {analysis.origin?.state ? `, ${analysis.origin.state}` : ""} (
                  {analysis.origin?.latitude?.toFixed(4)}, {analysis.origin?.longitude?.toFixed(4)})
                </div>
                <div>
                  <strong>Search Radius Used:</strong> {analysis.search_radius_used_km} km
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {(analysis.radius_progression || []).map((step, i) => (
                    <span
                      key={i}
                      className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px]"
                    >
                      {step.radius_km} km → {step.found} found
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-2 flex items-center gap-2 text-xs font-bold text-slate-800">
                <Cpu className="h-4 w-4 text-indigo-600" />
                Structured Extraction Payload
              </div>
              <pre className="max-h-36 overflow-auto rounded-xl bg-slate-900 p-2.5 text-[11px] text-emerald-300">
                {JSON.stringify(analysis.entities, null, 2)}
              </pre>
            </div>
          </div>

          <MandiComparisonCards
            options={analysis.options}
            selectedOptionId={selectedOptionId}
            onSelectOption={onSelectOption}
            t={t}
            lang={lang}
          />

          <ProfitChart options={analysis.options} lang={lang} />
        </>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <MarketPricesTable marketData={marketPrices} lang={lang} />
        </div>

        <div className="space-y-4 lg:col-span-5">
          {activeBooking && <DispatchPassCard booking={activeBooking} t={t} />}

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-2.5 flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                <History className="h-4 w-4 text-slate-600" />
                {t.historyTitle}
              </div>
              {health && (
                <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                  <Database className="h-3 w-3" /> {health.storage_backend}
                </span>
              )}
            </div>

            {offlineQueue.length > 0 && (
              <div className="mb-3 rounded-xl border border-amber-200 bg-amber-50 p-2.5">
                <div className="text-xs font-semibold text-amber-900">
                  {offlineQueue.length} offline booking draft(s) queued locally.
                </div>
                <button
                  type="button"
                  disabled={effectiveOffline || syncLoading}
                  onClick={onSyncOffline}
                  className="mt-2 inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-amber-700 disabled:opacity-50"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${syncLoading ? "animate-spin" : ""}`} />
                  {effectiveOffline ? "Go Online to Sync" : t.syncOfflineBtn}
                </button>
              </div>
            )}

            {bookings.length === 0 ? (
              <p className="text-xs text-slate-400">No dispatches recorded yet.</p>
            ) : (
              <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
                {bookings.map((bk) => (
                  <button
                    key={bk.booking_id}
                    type="button"
                    onClick={() => onSelectBooking(bk)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 text-left text-xs hover:border-emerald-400"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">{bk.booking_id}</span>
                      <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                        {bk.status}
                      </span>
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-600">
                      {bk.crop} ({bk.quantity_quintals}q) • {bk.origin_city} → {bk.destination_city}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

