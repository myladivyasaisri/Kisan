import React from "react";
import { Award, Snowflake, Store, Check } from "lucide-react";

const SOURCE_PILL = {
  LIVE: "bg-emerald-100 text-emerald-800",
  CACHED: "bg-amber-100 text-amber-800",
  SIMULATED: "bg-slate-100 text-slate-600",
};

export default function MandiComparisonCards({ options = [], selectedOptionId, onSelectOption, t, lang }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-900">{t.comparisonTitle}</h3>
        <span className="text-xs text-slate-500">
          {lang === "te" ? "బుకింగ్ కోసం ఒక ఎంపికను క్లిక్ చేయండి" : "Click a card to select destination for dispatch"}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {options.map((opt) => {
          const isBest = opt.is_recommended;
          const isSelected = opt.option_id === selectedOptionId;

          return (
            <div
              key={opt.option_id}
              onClick={() => onSelectOption(opt.option_id)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") onSelectOption(opt.option_id);
              }}
              className={`relative cursor-pointer rounded-xl border p-3.5 transition ${
                isBest
                  ? "border-emerald-500 bg-emerald-50/40 shadow-sm ring-1 ring-emerald-500/30"
                  : isSelected
                  ? "border-sky-500 bg-sky-50/30 shadow-sm"
                  : "border-slate-200 bg-white hover:border-slate-300"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2">
                  <div
                    className={`mt-0.5 rounded-lg p-1.5 ${
                      opt.option_type === "cold_storage"
                        ? "bg-sky-100 text-sky-700"
                        : "bg-emerald-100 text-emerald-700"
                    }`}
                  >
                    {opt.option_type === "cold_storage" ? (
                      <Snowflake className="h-4 w-4" />
                    ) : (
                      <Store className="h-4 w-4" />
                    )}
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-bold text-slate-400">#{opt.rank}</span>
                      <h4 className="text-sm font-bold text-slate-900">
                        {lang === "te" ? opt.name_te : opt.name}
                      </h4>
                    </div>
                    <p className="text-[11px] text-slate-500">
                      {opt.distance_km} {t.km} ({opt.transit_hours} {t.hrs}) • ₹
                      {Math.round(opt.rate_per_quintal).toLocaleString("en-IN")}/q •{" "}
                      {lang === "te" ? opt.reason_tag_te : opt.reason_tag}
                    </p>
                  </div>
                </div>

                <div className="flex flex-col items-end gap-1">
                  {isBest && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white">
                      <Award className="h-3 w-3" /> {t.bestBadge}
                    </span>
                  )}
                  {isSelected && (
                    <span className="inline-flex items-center gap-0.5 rounded-full bg-slate-900 px-2 py-0.5 text-[10px] font-semibold text-white">
                      <Check className="h-2.5 w-2.5" /> {t.selectedBadge}
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 border-t border-slate-200/80 pt-2.5 text-xs">
                <div className="flex justify-between text-slate-600">
                  <span>{t.grossRevenue}:</span>
                  <span className="font-semibold text-slate-800">
                    ₹{Math.round(opt.gross_revenue_inr).toLocaleString("en-IN")}
                  </span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>{t.transportCost}:</span>
                  <span className="font-medium text-amber-700">
                    -₹{Math.round(opt.transport_cost_inr).toLocaleString("en-IN")}
                  </span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>{t.spoilageLoss} ({opt.spoilage_loss_pct}%):</span>
                  <span className="font-medium text-rose-600">
                    -₹{Math.round(opt.spoilage_loss_inr).toLocaleString("en-IN")}
                  </span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>{t.storageCost}:</span>
                  <span className="font-medium text-sky-700">
                    {opt.cold_storage_cost_inr > 0
                      ? `-₹${Math.round(opt.cold_storage_cost_inr).toLocaleString("en-IN")}`
                      : "₹0"}
                  </span>
                </div>
              </div>

              <div className="mt-2.5 flex items-center justify-between rounded-lg bg-white/90 px-2.5 py-2 ring-1 ring-slate-200/80">
                <div>
                  <div className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
                    {t.netTakeHome}
                  </div>
                  <div className="text-base font-extrabold text-emerald-700">
                    ₹{Math.round(opt.net_profit_inr).toLocaleString("en-IN")}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[11px] font-semibold text-slate-700">
                    ₹{Math.round(opt.profit_per_quintal_inr).toLocaleString("en-IN")}/q
                  </div>
                  <div className="mt-0.5 flex items-center justify-end gap-1">
                    <span className={`rounded px-1.5 py-0.5 text-[9px] font-bold ${SOURCE_PILL[opt.price_source]}`}>
                      Rate: {opt.price_source}
                    </span>
                    <span className={`rounded px-1.5 py-0.5 text-[9px] font-bold ${SOURCE_PILL[opt.distance_source]}`}>
                      Dist: {opt.distance_source}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

