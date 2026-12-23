import React, { useState } from "react";
import { Award, ChevronDown, ChevronUp, Store, Snowflake, Truck } from "lucide-react";
import LeafletRouteMap from "./LeafletRouteMap";

const SOURCE_BADGES = {
  LIVE: "bg-emerald-100 text-emerald-800",
  CACHED: "bg-amber-100 text-amber-800",
  FARMER_PROVIDED: "bg-indigo-100 text-indigo-800",
  SIMULATED: "bg-slate-100 text-slate-700",
  UNAVAILABLE: "bg-rose-100 text-rose-700",
};

export default function ProfitRecommendationCard({
  analysis,
  selectedOptionId,
  onSelectOption,
  onArrangeTransport,
  offlineMode,
  lang,
  t,
}) {
  const [showMap, setShowMap] = useState(false);

  if (!analysis?.options?.length) return null;

  const activeOpt =
    analysis.options.find((o) => o.option_id === selectedOptionId) || analysis.options[0];
  const otherCosts =
    (activeOpt.handling_cost_inr || 0) +
    (activeOpt.spoilage_loss_inr || 0) +
    (activeOpt.other_costs_inr || 0);

  const qtyText =
    analysis.entities.quantity_quintals < 1
      ? `${Math.round(analysis.entities.quantity_quintals * 100)} kg (${analysis.entities.quantity_quintals}q)`
      : `${analysis.entities.quantity_quintals} Quintals`;

  return (
    <div className="mt-3 overflow-hidden rounded-2xl border border-emerald-200 bg-white shadow-sm">
      {/* Highlighted Net Profit Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-emerald-700 to-emerald-600 px-4 py-3 text-white">
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/20 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide">
            <Award className="h-3 w-3" />
            {t.bestMarketBadge}
          </span>
          <h4 className="mt-1 text-base font-extrabold">
            {lang === "te" ? activeOpt.name_te : activeOpt.name}
          </h4>
          <p className="text-xs text-emerald-100">
            {[activeOpt.city, activeOpt.state].filter(Boolean).join(", ")} • {activeOpt.distance_km} {t.km}
          </p>
        </div>
        <div className="text-right">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-100">
            {t.estNetProfit}
          </div>
          <div className="text-2xl font-extrabold">
            ₹{Math.round(activeOpt.net_profit_inr).toLocaleString("en-IN")}
          </div>
        </div>
      </div>

      {/* Compact Breakdown */}
      <div className="p-4">
        <div className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-3">
          <div className="rounded-xl bg-slate-50 p-2.5">
            <div className="text-[11px] text-slate-500">{t.cropLabel} & {t.qtyLabel}</div>
            <div className="mt-0.5 font-bold text-slate-900">
              {lang === "te"
                ? analysis.entities.crop_te || analysis.entities.crop
                : lang === "hi"
                ? analysis.entities.crop_hi || analysis.entities.crop
                : analysis.entities.crop}{" "}
              • {qtyText}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5">
            <div className="text-[11px] text-slate-500">{t.expectedRevenue}</div>
            <div className="mt-0.5 font-bold text-slate-900">
              ₹{Math.round(activeOpt.gross_revenue_inr).toLocaleString("en-IN")}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5">
            <div className="text-[11px] text-slate-500">{t.transportExpense}</div>
            <div className="mt-0.5 font-bold text-amber-700">
              -₹{Math.round(activeOpt.transport_cost_inr).toLocaleString("en-IN")}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5">
            <div className="text-[11px] text-slate-500">{t.otherExpenses}</div>
            <div className="mt-0.5 font-bold text-rose-700">
              -₹{Math.round(otherCosts).toLocaleString("en-IN")}
            </div>
          </div>
          <div className="col-span-2 flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 sm:col-span-2">
            <span className="text-[11px] text-slate-500">
              {t.priceDateLabel}: <strong className="text-slate-700">{activeOpt.price_date || "Latest"}</strong>
            </span>
            <span className={`rounded px-2 py-0.5 text-[10px] font-bold ${SOURCE_BADGES[activeOpt.price_source] || "bg-slate-100"}`}>
              {activeOpt.price_status_label}
            </span>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onArrangeTransport}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-emerald-800"
          >
            <Truck className="h-4 w-4" />
            {t.arrangeTransportBtn}
          </button>
          <button
            type="button"
            onClick={() => setShowMap((v) => !v)}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5 text-xs font-bold text-emerald-900 hover:bg-emerald-100"
          >
            {showMap ? t.hideMapBtn : t.showMapBtn}
            {showMap ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>

        {showMap && (
          <div className="mt-3 space-y-3 border-t border-slate-100 pt-3">
            <LeafletRouteMap
              origin={analysis.origin}
              options={analysis.options}
              selectedOptionId={activeOpt.option_id}
              onSelectOption={onSelectOption}
              offlineMode={offlineMode}
              lang={lang}
              heightClass="h-56"
            />
            <div className="space-y-1.5">
              {analysis.options.map((opt) => (
                <button
                  key={opt.option_id}
                  type="button"
                  onClick={() => onSelectOption(opt.option_id)}
                  className={`flex w-full items-center justify-between rounded-xl border px-3 py-2 text-left text-xs ${
                    opt.option_id === activeOpt.option_id
                      ? "border-emerald-600 bg-emerald-50"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <span className="flex items-center gap-1.5 font-semibold text-slate-800">
                    {opt.option_type === "cold_storage" ? (
                      <Snowflake className="h-3.5 w-3.5 text-sky-600" />
                    ) : (
                      <Store className="h-3.5 w-3.5 text-emerald-600" />
                    )}
                    #{opt.rank} {lang === "te" ? opt.name_te : opt.name} ({opt.distance_km} {t.km})
                  </span>
                  <span className="font-extrabold text-emerald-700">
                    ₹{Math.round(opt.net_profit_inr).toLocaleString("en-IN")}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

