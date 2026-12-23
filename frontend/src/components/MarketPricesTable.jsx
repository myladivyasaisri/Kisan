import React from "react";
import { TrendingUp } from "lucide-react";

const BADGE = {
  LIVE: "bg-emerald-100 text-emerald-800",
  CACHED: "bg-amber-100 text-amber-800",
  SIMULATED: "bg-slate-100 text-slate-700",
};

export default function MarketPricesTable({ marketData, lang = "en" }) {
  if (!marketData?.crops?.length) return null;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-emerald-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            {lang === "te" ? "పంటల వారీగా AP మండి ధరల పోలిక (₹/క్వింటాల్)" : "Crop-Wise AP Mandi Price Comparison (₹/Quintal)"}
          </h3>
        </div>
        <span className="text-[11px] text-slate-500">{marketData.region}</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[540px] text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
              <th className="py-2 pr-3">{lang === "te" ? "పంట" : "Crop"}</th>
              <th className="py-2 px-2">Tenali</th>
              <th className="py-2 px-2">Vijayawada</th>
              <th className="py-2 px-2">Guntur Yard</th>
              <th className="py-2 px-2">Cold Storage (Proj.)</th>
              <th className="py-2 pl-2 text-right">{lang === "te" ? "మూలం" : "Source"}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {marketData.crops.map((row) => (
              <tr key={row.crop} className="hover:bg-slate-50/70">
                <td className="py-2 pr-3 font-semibold text-slate-800">
                  {lang === "te" ? `${row.crop_te} (${row.crop})` : row.crop}
                </td>
                <td className="py-2 px-2 text-slate-700">₹{Math.round(row.tenali_rate).toLocaleString("en-IN")}</td>
                <td className="py-2 px-2 font-medium text-emerald-700">
                  ₹{Math.round(row.vijayawada_rate).toLocaleString("en-IN")}
                </td>
                <td className="py-2 px-2 text-slate-700">₹{Math.round(row.guntur_rate).toLocaleString("en-IN")}</td>
                <td className="py-2 px-2 font-medium text-sky-700">
                  ₹{Math.round(row.cold_storage_projected_rate).toLocaleString("en-IN")}
                </td>
                <td className="py-2 pl-2 text-right">
                  <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${BADGE[row.data_source]}`}>
                    {row.data_source}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

