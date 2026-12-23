import React, { useMemo } from "react";
import { MapPin, Snowflake, Store, Navigation } from "lucide-react";

const CITY_POINTS = {
  Vijayawada: { x: 280, y: 58, label: "Vijayawada", labelTe: "విజయవాడ" },
  Guntur: { x: 112, y: 175, label: "Guntur", labelTe: "గుంటూరు" },
  Tenali: { x: 298, y: 218, label: "Tenali", labelTe: "తెనాలి" },
};

const HUB_POINTS = {
  vijayawada_mandi: { x: 286, y: 46 },
  guntur_yard: { x: 118, y: 168 },
  guntur_cold_storage: { x: 96, y: 204 },
  tenali_mandi: { x: 304, y: 214 },
};

export default function AndhraMap({ originCity, options = [], selectedOptionId, onSelectOption, lang = "en" }) {
  const originPt = CITY_POINTS[originCity] || CITY_POINTS.Tenali;

  const sortedForLines = useMemo(
    () => [...options].sort((a, b) => (a.option_id === selectedOptionId ? 1 : b.option_id === selectedOptionId ? -1 : 0)),
    [options, selectedOptionId]
  );

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Navigation className="h-4 w-4 text-emerald-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            {lang === "te" ? "ఆంధ్రప్రదేశ్ రూట్ & మండి మ్యాప్" : "Andhra Pradesh Route & Hub Map"}
          </h3>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-slate-500">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
            {lang === "te" ? "మూలం" : "Origin"}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" />
            {lang === "te" ? "సిఫార్సు రూట్" : "Recommended"}
          </span>
          <span className="inline-flex items-center gap-1">
            <Snowflake className="h-3 w-3 text-sky-600" />
            {lang === "te" ? "కోల్డ్ స్టోరేజ్" : "Cold Storage"}
          </span>
        </div>
      </div>

      <div className="relative overflow-hidden rounded-lg border border-slate-100 bg-gradient-to-br from-emerald-50/70 via-sky-50/50 to-amber-50/40">
        <svg viewBox="0 0 420 265" className="h-56 w-full select-none">
          {/* Subtle geographic grid */}
          <defs>
            <pattern id="mapGrid" width="28" height="28" patternUnits="userSpaceOnUse">
              <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#e2e8f0" strokeWidth="0.6" />
            </pattern>
          </defs>
          <rect width="420" height="265" fill="url(#mapGrid)" />

          {/* Krishna River stylized curve */}
          <path
            d="M 15 92 Q 145 72, 265 92 T 410 128"
            fill="none"
            stroke="#bae6fd"
            strokeWidth="8"
            strokeLinecap="round"
          />
          <text x="172" y="75" fill="#0284c7" fontSize="9" fontWeight="600" opacity="0.8">
            Krishna River
          </text>

          {/* Highway corridors */}
          <line x1="112" y1="175" x2="280" y2="58" stroke="#cbd5e1" strokeWidth="2.5" strokeDasharray="4 4" />
          <line x1="280" y1="58" x2="298" y2="218" stroke="#cbd5e1" strokeWidth="2.5" strokeDasharray="4 4" />
          <line x1="112" y1="175" x2="298" y2="218" stroke="#cbd5e1" strokeWidth="2.5" strokeDasharray="4 4" />

          {/* Route lines from origin to each evaluated hub */}
          {sortedForLines.map((opt) => {
            const dest = HUB_POINTS[opt.option_id];
            if (!dest) return null;
            const isSelected = opt.option_id === selectedOptionId;
            const isBest = opt.is_recommended;
            const midX = (originPt.x + dest.x) / 2;
            const midY = (originPt.y + dest.y) / 2 - (isSelected ? 12 : 4);

            return (
              <g key={`line-${opt.option_id}`}>
                <path
                  d={`M ${originPt.x} ${originPt.y} Q ${midX} ${midY} ${dest.x} ${dest.y}`}
                  fill="none"
                  stroke={isSelected ? "#059669" : isBest ? "#10b981" : "#94a3b8"}
                  strokeWidth={isSelected ? 3.5 : 1.6}
                  strokeDasharray={isSelected ? "6 4" : "3 3"}
                  opacity={isSelected ? 1 : 0.55}
                />
                {isSelected && (
                  <g transform={`translate(${midX}, ${midY})`}>
                    <rect x="-26" y="-10" width="52" height="18" rx="9" fill="#059669" />
                    <text x="0" y="2" textAnchor="middle" fill="#ffffff" fontSize="9.5" fontWeight="700">
                      {opt.distance_km} km
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Origin marker */}
          <g transform={`translate(${originPt.x}, ${originPt.y})`}>
            <circle r="14" fill="#f59e0b" opacity="0.22" />
            <circle r="7" fill="#d97706" stroke="#ffffff" strokeWidth="2" />
            <text x="0" y="21" textAnchor="middle" fill="#92400e" fontSize="10" fontWeight="700">
              {lang === "te" ? `${CITY_POINTS[originCity]?.labelTe || originCity} (మూలం)` : `${originCity} (Origin)`}
            </text>
          </g>

          {/* 4 Hub Nodes */}
          {options.map((opt) => {
            const pt = HUB_POINTS[opt.option_id];
            if (!pt) return null;
            const isSelected = opt.option_id === selectedOptionId;
            const isCold = opt.option_type === "cold_storage";
            const fill = isSelected ? "#059669" : isCold ? "#0284c7" : "#334155";
            const labelY = opt.option_id === "guntur_cold_storage" ? 19 : opt.option_id === "vijayawada_mandi" ? -14 : -13;

            return (
              <g
                key={opt.option_id}
                transform={`translate(${pt.x}, ${pt.y})`}
                onClick={() => onSelectOption && onSelectOption(opt.option_id)}
                className="cursor-pointer"
              >
                {isSelected && <circle r="15" fill="#10b981" opacity="0.24" />}
                <circle r={isSelected ? 8.5 : 6.5} fill={fill} stroke="#ffffff" strokeWidth="2" />
                <text x="0" y={labelY} textAnchor="middle" fill="#0f172a" fontSize="9.5" fontWeight={isSelected ? "700" : "600"}>
                  {opt.option_id === "vijayawada_mandi"
                    ? "Nunna / Vijayawada"
                    : opt.option_id === "guntur_yard"
                    ? "Guntur Yard"
                    : opt.option_id === "guntur_cold_storage"
                    ? "Guntur Cold Storage"
                    : "Tenali Mandi"}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {options.map((opt) => {
          const isSelected = opt.option_id === selectedOptionId;
          return (
            <button
              key={opt.option_id}
              type="button"
              onClick={() => onSelectOption && onSelectOption(opt.option_id)}
              className={`flex items-center gap-1.5 rounded-lg border px-2 py-1.5 text-left text-xs transition ${
                isSelected
                  ? "border-emerald-500 bg-emerald-50 text-emerald-900"
                  : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {opt.option_type === "cold_storage" ? (
                <Snowflake className="h-3.5 w-3.5 shrink-0 text-sky-600" />
              ) : (
                <Store className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
              )}
              <div className="min-w-0">
                <div className="truncate font-medium">{opt.city}</div>
                <div className="text-[10px] text-slate-500">
                  {opt.distance_km} km • ₹{Math.round(opt.net_profit_inr).toLocaleString("en-IN")}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

