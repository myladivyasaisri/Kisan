import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { BarChart3 } from "lucide-react";

export default function ProfitChart({ options = [], lang = "en" }) {
  const data = options.map((opt) => ({
    name: opt.city ? `${opt.city}${opt.option_type === "cold_storage" ? " Cold" : ""}` : opt.name,
    netProfit: Math.round(opt.net_profit_inr),
    transport: Math.round(opt.transport_cost_inr),
    spoilage: Math.round(opt.spoilage_loss_inr),
    storageFee: Math.round(opt.cold_storage_cost_inr),
  }));

  const formatInr = (val) => `₹${Number(val).toLocaleString("en-IN")}`;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-center gap-2">
        <BarChart3 className="h-4 w-4 text-emerald-600" />
        <h3 className="text-sm font-semibold text-slate-900">
          {lang === "te" ? "ఆదాయం, ఖర్చులు & నికర లాభం విశ్లేషణ (₹)" : "Net Profit vs. Transport, Storage & Spoilage Deductions (₹)"}
        </h3>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#334155" }} />
            <YAxis
              tick={{ fontSize: 11, fill: "#475569" }}
              tickFormatter={(v) => (v >= 100000 ? `₹${(v / 100000).toFixed(1)}L` : `₹${Math.round(v / 1000)}k`)}
            />
            <Tooltip
              formatter={(value, name) => [formatInr(value), name]}
              contentStyle={{
                borderRadius: "10px",
                borderColor: "#cbd5e1",
                fontSize: "12px",
              }}
            />
            <Legend wrapperStyle={{ fontSize: "11px" }} />
            <Bar dataKey="netProfit" name={lang === "te" ? "నికర లాభం" : "Net Take-Home"} fill="#059669" radius={[4, 4, 0, 0]} />
            <Bar dataKey="spoilage" name={lang === "te" ? "పంట నష్టం" : "Spoilage Loss"} fill="#ef4444" radius={[4, 4, 0, 0]} />
            <Bar dataKey="transport" name={lang === "te" ? "రవాణా ఖర్చు" : "Transport Cost"} fill="#f59e0b" radius={[4, 4, 0, 0]} />
            <Bar dataKey="storageFee" name={lang === "te" ? "కోల్డ్ స్టోరేజ్" : "Storage Fee"} fill="#0284c7" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

