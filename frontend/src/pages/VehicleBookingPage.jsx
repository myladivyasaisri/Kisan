import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sprout,
  ArrowLeft,
  Truck,
  MapPin,
  CheckCircle2,
  PhoneCall,
  Loader2,
  AlertTriangle,
  RotateCcw,
} from "lucide-react";
import DispatchPassCard from "../components/DispatchPassCard";
import { useVoiceFlow, VOICE_STATES } from "../context/VoiceFlowContext";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export default function VehicleBookingPage({
  lang,
  onSelectLanguage,
  t,
  analysis,
  selectedOptionId,
}) {
  const navigate = useNavigate();
  const [loadingDrivers, setLoadingDrivers] = useState(false);

  const {
    voiceState,
    setVoiceState,
    drivers,
    setDrivers,
    searchRadiusKm,
    setSearchRadiusKm,
    driverIndex,
    setDriverIndex,
    confirmedBooking,
    bookingError,
    announceVehicleOptions,
    executeBookingForDriver,
    stopVoiceSession,
  } = useVoiceFlow();

  const announcedDriversRef = useRef("");

  const activeOpt =
    analysis?.options?.find((o) => o.option_id === selectedOptionId) || analysis?.options?.[0];

  useEffect(() => {
    if (!analysis || !activeOpt) return;
    setLoadingDrivers(true);
    setVoiceState(VOICE_STATES.SEARCHING_FOR_DRIVERS);

    const params = new URLSearchParams({
      lat: String(analysis.origin.latitude),
      lon: String(analysis.origin.longitude),
      quantity_quintals: String(analysis.entities.quantity_quintals),
      option_type: activeOpt.option_type,
      destination_city: activeOpt.city,
      trip_distance_km: String(activeOpt.distance_km),
      limit: "6",
    });

    fetch(`${API_BASE}/api/drivers/nearby?${params.toString()}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const list = data?.drivers || [];
        setDrivers(list);
        setDriverIndex(0);
        setSearchRadiusKm(data?.search_radius_used_km || 50);

        const key = `${analysis.analysis_id}:${activeOpt.option_id}:${lang}`;
        if (announcedDriversRef.current !== key && !confirmedBooking) {
          announcedDriversRef.current = key;
          announceVehicleOptions(list, analysis, activeOpt, lang);
        }
      })
      .catch(() => {})
      .finally(() => setLoadingDrivers(false));
  }, [analysis?.analysis_id, activeOpt?.option_id]);

  if (!analysis || !activeOpt) {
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

  const selectedDriver = drivers[driverIndex] || drivers[0] || null;
  const confirming = voiceState === VOICE_STATES.CREATING_BOOKING;

  const qtyDisplay =
    analysis.entities.quantity_quintals < 1
      ? `${Math.round(analysis.entities.quantity_quintals * 100)} kg (${analysis.entities.quantity_quintals}q)`
      : `${analysis.entities.quantity_quintals} ${lang === "te" ? "క్వింటాళ్లు" : lang === "hi" ? "क्विंटल" : "Quintals"}`;
  const cropDisplay = lang === "te" ? analysis.entities.crop_te : analysis.entities.crop;
  const destDisplay = lang === "te" ? activeOpt.name_te : activeOpt.name;

  return (
    <div className="relative min-h-screen bg-emerald-950 text-slate-900 flex flex-col">
      <img
        src={confirmedBooking ? "/images/farm-transport-vehicle.jpg" : "/images/vehicle-booking-farmer.jpg"}
        alt={
          confirmedBooking
            ? "Agricultural produce truck travelling along green farmland"
            : "Happy Indian farmer standing near a mini truck loaded with freshly harvested crops"
        }
        className="fixed inset-0 h-full w-full object-cover object-top opacity-100 pointer-events-none"
      />
      <div className="fixed inset-0 bg-gradient-to-b from-emerald-950/45 via-emerald-950/15 to-emerald-950/35 pointer-events-none" />

      {/* Header */}
      <header className="no-print sticky top-0 z-30 border-b border-white/20 bg-emerald-950/55 text-white backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => {
                stopVoiceSession();
                navigate(`/market-results?id=${encodeURIComponent(analysis.analysis_id)}`);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/20"
            >
              <ArrowLeft className="h-4 w-4" />
              {t.backToResultsBtn}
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
        <div className="no-print flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-extrabold text-white drop-shadow-md sm:text-3xl">
            {t.bookingPageTitle}
          </h1>
        </div>

        {/* Short Summary */}
        <div className="no-print grid grid-cols-2 gap-3 rounded-2xl border border-emerald-100 bg-white/95 p-4 shadow-lg backdrop-blur sm:grid-cols-4">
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
            <div className="mt-0.5 text-sm font-extrabold text-slate-900">{analysis.origin.name}</div>
          </div>
          <div>
            <div className="text-[11px] font-semibold text-slate-500">{t.destinationLabel}</div>
            <div className="mt-0.5 text-sm font-extrabold text-emerald-800">{destDisplay}</div>
          </div>
        </div>

        {confirmedBooking ? (
          <div className="space-y-4">
            <div className="no-print rounded-2xl border-2 border-emerald-400 bg-emerald-50/95 p-5 shadow-xl backdrop-blur">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-600 text-white ring-4 ring-emerald-300/60 animate-pulse">
                    <CheckCircle2 className="h-7 w-7" />
                  </div>
                  <div>
                    <h2 className="text-xl font-extrabold text-emerald-950">{t.bookingSuccessTitle}</h2>
                    <p className="text-xs font-semibold text-emerald-800">
                      {t.bookingIdLabel}: {confirmedBooking.booking_id}
                    </p>
                  </div>
                </div>

                {confirmedBooking.vehicle.driver_phone_confirmed && (
                  <a
                    href={`tel:${confirmedBooking.vehicle.driver_phone_confirmed.replace(/[^+\d]/g, "")}`}
                    className="inline-flex items-center gap-2 rounded-xl bg-emerald-700 px-5 py-3 text-sm font-extrabold text-white shadow-sm hover:bg-emerald-800"
                  >
                    <PhoneCall className="h-4 w-4" />
                    {t.callDriverBtn}: {confirmedBooking.vehicle.driver_phone_confirmed}
                  </a>
                )}
              </div>

              <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-900">
                <strong>{t.smsStatusLabel}:</strong> {confirmedBooking.notifications.sms_status_message}
              </div>
            </div>

            <DispatchPassCard booking={confirmedBooking} t={t} />

            <div className="no-print">
              <button
                type="button"
                onClick={() => {
                  stopVoiceSession();
                  setVoiceState(VOICE_STATES.IDLE);
                  navigate("/home");
                }}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-bold text-slate-800 hover:bg-slate-50"
              >
                <RotateCcw className="h-4 w-4" />
                {t.anotherHarvestBtn}
              </button>
            </div>
          </div>
        ) : (
          <>
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-extrabold text-white">{t.availableDriversTitle}</h2>
                <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-emerald-100 backdrop-blur">
                  Radius: ≤ {searchRadiusKm} {t.km}
                </span>
              </div>

              {loadingDrivers ? (
                <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white p-6 text-sm font-semibold text-slate-600">
                  <Loader2 className="h-5 w-5 animate-spin text-emerald-700" />
                  <span>{t.searchingDrivers}</span>
                </div>
              ) : drivers.length === 0 ? (
                <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm font-semibold text-amber-900">
                  {t.noDriversFound}
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {drivers.map((drv, idx) => {
                    const isSel = selectedDriver?.driver_id === drv.driver_id;
                    const estCost = drv.estimated_transport_cost_inr ?? activeOpt.transport_cost_inr;
                    return (
                      <div
                        key={drv.driver_id}
                        onClick={() => setDriverIndex(idx)}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") setDriverIndex(idx);
                        }}
                        className={`cursor-pointer rounded-2xl border-2 bg-white p-4 shadow-sm transition ${
                          isSel
                            ? "border-emerald-600 bg-emerald-50/40 ring-2 ring-emerald-500/20"
                            : "border-slate-200 hover:border-emerald-300"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
                              <Truck className="h-5 w-5" />
                            </div>
                            <div>
                              <h3 className="text-base font-extrabold text-slate-900">{drv.driver_name}</h3>
                              <p className="text-xs font-semibold text-slate-600">
                                {drv.vehicle_type} • {drv.vehicle_number}
                              </p>
                            </div>
                          </div>
                          <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                            {drv.availability_status}
                          </span>
                        </div>

                        <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-2.5 text-xs">
                          <div>
                            <div className="text-[10px] text-slate-500">{t.capacityLabel}</div>
                            <div className="font-bold text-slate-900">{drv.capacity_range}</div>
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-500">{t.distanceAvailLabel}</div>
                            <div className="font-bold text-slate-900">
                              {drv.distance_to_origin_km} {t.km}
                            </div>
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-500">{t.estTransportCostLabel}</div>
                            <div className="font-bold text-amber-700">
                              ₹{Math.round(estCost).toLocaleString("en-IN")}
                            </div>
                          </div>
                        </div>

                        <div className="mt-3 flex items-center justify-between text-xs">
                          <span className="inline-flex items-center gap-1 text-slate-500">
                            <MapPin className="h-3.5 w-3.5" />
                            {drv.service_location || analysis.origin.name}
                          </span>
                          <span className="font-bold text-emerald-700">
                            {idx === 0 ? "★ Recommended" : t.selectDriverBtn}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Confirmation Panel (voice or button fallback) */}
            {selectedDriver && (
              <div className="rounded-2xl border-2 border-emerald-600 bg-white p-5 shadow-md">
                <h3 className="text-lg font-extrabold text-slate-900">{t.confirmSectionTitle}</h3>

                <div className="mt-3 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3.5 text-xs sm:grid-cols-3">
                  <div>
                    <div className="text-slate-500">{t.driverNameLabel}</div>
                    <div className="font-bold text-slate-900">{selectedDriver.driver_name}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">{t.vehicleTypeLabel}</div>
                    <div className="font-bold text-slate-900">
                      {selectedDriver.vehicle_type} ({selectedDriver.vehicle_number})
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">{t.estTransportCostLabel}</div>
                    <div className="font-bold text-amber-700">
                      ₹
                      {Math.round(
                        selectedDriver.estimated_transport_cost_inr ?? activeOpt.transport_cost_inr
                      ).toLocaleString("en-IN")}
                    </div>
                  </div>
                </div>

                {bookingError && (
                  <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-800">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>{bookingError}</span>
                  </div>
                )}

                <div className="mt-4 flex flex-col gap-3 sm:flex-row">
                  <button
                    type="button"
                    disabled={confirming}
                    onClick={() => executeBookingForDriver(selectedDriver, analysis, activeOpt, lang)}
                    className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl bg-emerald-700 px-6 py-3.5 text-base font-extrabold text-white shadow-sm hover:bg-emerald-800 disabled:opacity-60"
                  >
                    {confirming ? (
                      <Loader2 className="h-5 w-5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-5 w-5" />
                    )}
                    {t.confirmBookingBtn}
                  </button>
                  <button
                    type="button"
                    disabled={confirming}
                    onClick={() => {
                      stopVoiceSession();
                      setVoiceState(VOICE_STATES.COMPLETED);
                      navigate(`/market-results?id=${encodeURIComponent(analysis.analysis_id)}`);
                    }}
                    className="inline-flex items-center justify-center rounded-2xl border-2 border-slate-300 bg-white px-6 py-3.5 text-sm font-bold text-slate-700 hover:bg-slate-50"
                  >
                    {t.cancelBtn}
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
