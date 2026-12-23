import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Navigation, Snowflake, Store } from "lucide-react";

function makeBadgeIcon(bgColor, labelText, isLarge = false) {
  const size = isLarge ? 30 : 22;
  return L.divIcon({
    className: "kisan-leaflet-pin",
    html: `<div style="
      width:${size}px;height:${size}px;border-radius:9999px;
      background:${bgColor};color:#fff;border:2.5px solid #fff;
      box-shadow:0 2px 6px rgba(0,0,0,0.35);
      display:flex;align-items:center;justify-content:center;
      font-weight:800;font-size:${isLarge ? 12 : 10}px;">
      ${labelText}
    </div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

/**
 * Interactive Leaflet + OpenStreetMap map displaying farmer origin,
 * nearby eligible mandis, cold storage hubs, and actual OSRM road route polylines.
 */
export default function LeafletRouteMap({
  origin,
  options = [],
  selectedOptionId,
  onSelectOption,
  offlineMode = false,
  lang = "en",
  heightClass = "h-72",
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const hasCoords = Boolean(origin?.latitude && origin?.longitude);
    const map = L.map(containerRef.current, {
      center: [hasCoords ? origin.latitude : 22.5937, hasCoords ? origin.longitude : 78.9629],
      zoom: hasCoords ? 9 : 5,
      scrollWheelZoom: false,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group || !origin?.latitude || !origin?.longitude) return;

    group.clearLayers();
    const bounds = L.latLngBounds([]);

    const originLatLng = [origin.latitude, origin.longitude];
    bounds.extend(originLatLng);

    // Farmer Origin Marker
    L.marker(originLatLng, { icon: makeBadgeIcon("#d97706", "F", true) })
      .bindPopup(
        `<strong>${lang === "te" ? "మీ ప్రాంతం" : "Your Location"}</strong><br/>${origin.name}${
          origin.state ? `, ${origin.state}` : ""
        }`
      )
      .addTo(group);

    // Route lines + Market Markers
    options.forEach((opt) => {
      const destLatLng = [opt.coordinates.lat, opt.coordinates.lng];
      bounds.extend(destLatLng);

      const isSelected = opt.option_id === selectedOptionId;
      const isBest = opt.is_recommended;
      const isCold = opt.option_type === "cold_storage";

      // Draw OSRM polyline for selected route (or faint dashed for others)
      const polyCoords =
        opt.route_geometry && opt.route_geometry.length >= 2
          ? opt.route_geometry
          : [originLatLng, destLatLng];

      if (isSelected) {
        L.polyline(polyCoords, {
          color: "#059669",
          weight: 5,
          opacity: 0.9,
          dashArray: opt.road_distance_available ? null : "8 6",
        }).addTo(group);
      } else {
        L.polyline([originLatLng, destLatLng], {
          color: "#94a3b8",
          weight: 2,
          opacity: 0.5,
          dashArray: "5 5",
        }).addTo(group);
      }

      const color = isSelected
        ? "#059669"
        : isBest
        ? "#10b981"
        : isCold
        ? "#0284c7"
        : "#475569";
      const label = isBest ? "★" : isCold ? "❄" : String(opt.rank || "M");

      const marker = L.marker(destLatLng, { icon: makeBadgeIcon(color, label, isSelected || isBest) })
        .bindPopup(
          `<strong>#${opt.rank} ${lang === "te" ? opt.name_te : opt.name}</strong><br/>` +
            `${opt.distance_km} km • ₹${Math.round(opt.net_profit_inr).toLocaleString("en-IN")} ${
              lang === "te" ? "నికర లాభం" : "est. net"
            }`
        )
        .addTo(group);

      marker.on("click", () => {
        if (onSelectOption) onSelectOption(opt.option_id);
      });
    });

    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 11 });
    }
    setTimeout(() => map.invalidateSize(), 150);
  }, [origin, options, selectedOptionId, lang]);

  return (
    <div className="rounded-2xl border border-emerald-200/80 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Navigation className="h-4 w-4 text-emerald-700" />
          <h3 className="text-sm font-bold text-slate-900">
            {lang === "te" ? "మార్కెట్ & రహదారి మ్యాప్ (OpenStreetMap)" : "Interactive Market & Road Route Map"}
          </h3>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-600" />
            {lang === "te" ? "మీ ప్రాంతం" : "Your Farm"}
          </span>
          <span className="inline-flex items-center gap-1">
            <Store className="h-3 w-3 text-emerald-600" />
            {lang === "te" ? "ఉత్తమ మండి" : "Recommended"}
          </span>
          <span className="inline-flex items-center gap-1">
            <Snowflake className="h-3 w-3 text-sky-600" />
            {lang === "te" ? "కోల్డ్ స్టోరేజ్" : "Cold Storage"}
          </span>
        </div>
      </div>

      {offlineMode && (
        <div className="mb-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
          {lang === "te"
            ? "ఆఫ్‌లైన్ మోడ్‌లో మ్యాప్ టైల్స్ లోడ్ కాకపోవచ్చు, కానీ మార్కర్లు & దూర అంచనాలు చూపబడతాయి."
            : "Map background tiles may be unavailable while offline; markers and distance estimates remain visible."}
        </div>
      )}

      <div ref={containerRef} className={`${heightClass} w-full overflow-hidden rounded-xl border border-slate-200 bg-emerald-50/40`} />

      {options.length > 0 && (
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {options.slice(0, 6).map((opt) => {
            const isSelected = opt.option_id === selectedOptionId;
            return (
              <button
                key={opt.option_id}
                type="button"
                onClick={() => onSelectOption && onSelectOption(opt.option_id)}
                className={`flex items-center gap-2 rounded-xl border px-2.5 py-2 text-left text-xs transition ${
                  isSelected
                    ? "border-emerald-600 bg-emerald-50 text-emerald-950 shadow-sm"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {opt.option_type === "cold_storage" ? (
                  <Snowflake className="h-4 w-4 shrink-0 text-sky-600" />
                ) : (
                  <Store className="h-4 w-4 shrink-0 text-emerald-600" />
                )}
                <div className="min-w-0">
                  <div className="truncate font-bold">{opt.city}</div>
                  <div className="text-[11px] text-slate-500">
                    {opt.distance_km} km • ₹{Math.round(opt.net_profit_inr).toLocaleString("en-IN")}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

