import React, { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Cpu, AlertTriangle, Clock } from "lucide-react";

const SOURCE_STYLE = {
  LIVE: "bg-emerald-100 text-emerald-800 border-emerald-200",
  CACHED: "bg-amber-100 text-amber-800 border-amber-200",
  SIMULATED: "bg-slate-100 text-slate-700 border-slate-200",
};

export default function AgentTraceTimeline({ trace = [], orchestratorMode, lang = "en" }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-emerald-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            {lang === "te" ? "ఏజెంట్ ఆలోచనా దశలు (4-Step Trace)" : "Agent Reasoning Trace (4-Step Pipeline)"}
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
              orchestratorMode === "GEMINI_TOOL_CALLING"
                ? "border-indigo-200 bg-indigo-50 text-indigo-700"
                : "border-emerald-200 bg-emerald-50 text-emerald-700"
            }`}
          >
            {orchestratorMode === "GEMINI_TOOL_CALLING" ? "Gemini 2.5 Flash Tools" : "Deterministic Tool Pipeline"}
          </span>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-0.5 text-xs text-slate-600 hover:bg-slate-50"
          >
            {expanded ? (
              <>
                {lang === "te" ? "కుదించు" : "Compact"} <ChevronUp className="h-3.5 w-3.5" />
              </>
            ) : (
              <>
                {lang === "te" ? "పూర్తి వివరాలు" : "Logs"} <ChevronDown className="h-3.5 w-3.5" />
              </>
            )}
          </button>
        </div>
      </div>

      {/* Horizontal 4-step visual progress bar */}
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {trace.map((step) => (
          <div
            key={step.step_number}
            className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/70 p-2.5"
          >
            <div className="flex items-start justify-between gap-1.5">
              <div className="flex items-center gap-1.5">
                {step.status === "error" ? (
                  <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                )}
                <span className="text-xs font-semibold text-slate-800">
                  [{step.step_number}] {lang === "te" ? step.title_te : step.title}
                </span>
              </div>
            </div>
            <p className="mt-1.5 line-clamp-2 text-[11px] text-slate-600">{step.output_summary}</p>
            <div className="mt-2 flex items-center justify-between gap-1">
              <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${SOURCE_STYLE[step.data_source]}`}>
                {step.data_source}
              </span>
              <span className="inline-flex items-center gap-0.5 text-[10px] text-slate-500">
                <Clock className="h-2.5 w-2.5" /> {step.duration_ms}ms
              </span>
            </div>
          </div>
        ))}
      </div>

      {expanded && (
        <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
          {trace.map((step) => (
            <div key={`detail-${step.step_number}`} className="rounded-lg bg-slate-900 p-2.5 font-mono text-[11px] text-slate-100">
              <div className="flex flex-wrap items-center justify-between gap-2 text-emerald-300">
                <span>
                  Step {step.step_number}: {step.tool_name}()
                </span>
                <span className="text-slate-400">{new Date(step.timestamp).toLocaleTimeString()}</span>
              </div>
              <div className="mt-1 text-slate-300">IN: {step.input_summary}</div>
              <div className="text-white">OUT: {step.output_summary}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

