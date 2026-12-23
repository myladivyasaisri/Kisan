import React from "react";

/**
 * Lightweight layered agricultural SVG illustration with gentle cloud drift,
 * swaying green crops, village market stall, harvested baskets, and a moving tractor/truck.
 */
export default function AgriSceneBanner({ compact = false }) {
  return (
    <div
      className={`relative overflow-hidden rounded-2xl border border-emerald-200/80 bg-gradient-to-b from-sky-100 via-emerald-50 to-amber-50 ${
        compact ? "h-24" : "h-36 sm:h-44"
      }`}
      aria-hidden="true"
    >
      <svg viewBox="0 0 900 220" preserveAspectRatio="xMidYMid slice" className="h-full w-full">
        {/* Warm Sun */}
        <circle cx="775" cy="48" r="28" fill="#fde047" opacity="0.85" />
        <circle cx="775" cy="48" r="38" fill="#fef08a" opacity="0.35" />

        {/* Drifting Clouds */}
        <g className="animate-cloud-slow" opacity="0.9">
          <path
            d="M110 56 C110 44, 126 38, 138 44 C146 32, 168 34, 174 46 C188 46, 196 58, 186 66 L116 66 C106 66, 104 58, 110 56 Z"
            fill="#ffffff"
          />
          <path
            d="M470 42 C470 32, 484 26, 494 32 C502 22, 520 24, 526 34 C538 34, 544 44, 536 52 L476 52 C466 52, 464 44, 470 42 Z"
            fill="#ffffff"
          />
        </g>

        {/* Distant Hills */}
        <path d="M0 148 Q160 95, 340 135 T700 128 T900 140 L900 220 L0 220 Z" fill="#86efac" opacity="0.55" />
        <path d="M0 162 Q220 120, 460 155 T900 150 L900 220 L0 220 Z" fill="#4ade80" opacity="0.5" />

        {/* Village Mandi Stall (Right) */}
        <g transform="translate(730, 104)">
          <rect x="6" y="24" width="66" height="44" rx="4" fill="#fef3c7" stroke="#92400e" strokeWidth="2" />
          <path d="M0 24 L40 6 L78 24 Z" fill="#d97706" />
          <rect x="26" y="42" width="24" height="26" rx="2" fill="#92400e" />
          {/* Harvest baskets */}
          <ellipse cx="16" cy="68" rx="9" ry="5" fill="#b45309" />
          <circle cx="14" cy="64" r="3" fill="#ef4444" />
          <circle cx="19" cy="64" r="3" fill="#ef4444" />
          <ellipse cx="64" cy="68" rx="9" ry="5" fill="#b45309" />
          <circle cx="62" cy="64" r="3" fill="#facc15" />
          <circle cx="67" cy="64" r="3" fill="#facc15" />
        </g>

        {/* Rural Road */}
        <path d="M0 186 Q450 170, 900 186 L900 220 L0 220 Z" fill="#d6d3d1" />
        <path d="M0 198 Q450 182, 900 198" fill="none" stroke="#fef3c7" strokeWidth="2.5" strokeDasharray="14 10" />

        {/* Swaying Green Crops (Foreground Left) */}
        {[40, 72, 104, 136, 168, 210, 242].map((xPos, i) => (
          <g key={xPos} transform={`translate(${xPos}, 178)`}>
            <g className="animate-crop-sway" style={{ animationDelay: `${i * 0.3}s` }}>
              <path d="M0 0 Q-5 -18, -2 -30" fill="none" stroke="#15803d" strokeWidth="3" strokeLinecap="round" />
              <path d="M0 0 Q6 -16, 4 -28" fill="none" stroke="#16a34a" strokeWidth="3" strokeLinecap="round" />
              <circle cx="-2" cy="-22" r="3.5" fill={i % 2 === 0 ? "#ef4444" : "#facc15"} />
            </g>
          </g>
        ))}

        {/* Slowly Moving Farm Pickup / Mini-Truck */}
        <g className="animate-tractor-slow" transform="translate(390, 146)">
          <rect x="0" y="10" width="52" height="22" rx="4" fill="#15803d" />
          <path d="M52 14 L74 14 L82 24 L82 32 L52 32 Z" fill="#059669" />
          <rect x="56" y="17" width="14" height="8" rx="1.5" fill="#e0f2fe" />
          {/* Produce crates inside */}
          <rect x="6" y="4" width="14" height="8" rx="2" fill="#ef4444" />
          <rect x="23" y="4" width="14" height="8" rx="2" fill="#f59e0b" />
          <circle cx="18" cy="34" r="7" fill="#1e293b" stroke="#cbd5e1" strokeWidth="2" />
          <circle cx="67" cy="34" r="7" fill="#1e293b" stroke="#cbd5e1" strokeWidth="2" />
        </g>
      </svg>
    </div>
  );
}

