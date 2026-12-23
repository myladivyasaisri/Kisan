import React from "react";
import { Truck, Phone, MapPin, CheckCircle2, X } from "lucide-react";

export default function DriverBookingCard({
  driver,
  estimatedTransportCost,
  isConfirmed = false,
  onConfirm,
  onCancel,
  loading = false,
  t,
}) {
  if (!driver) return null;

  return (
    <div className="mt-3 rounded-2xl border border-emerald-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
            <Truck className="h-4 w-4" />
          </div>
          <div>
            <h4 className="text-sm font-extrabold text-slate-900">{t.driverCardTitle}</h4>
            <p className="text-[11px] text-slate-500">{driver.availability_status}</p>
          </div>
        </div>
        <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
          {driver.capacity_range}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] text-slate-500">{t.driverNameLabel}</div>
          <div className="mt-0.5 font-bold text-slate-900">{driver.driver_name}</div>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] text-slate-500">{t.vehicleTypeLabel}</div>
          <div className="mt-0.5 font-bold text-slate-900">{driver.vehicle_type}</div>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] text-slate-500">{t.vehicleNumberLabel}</div>
          <div className="mt-0.5 font-bold text-slate-900">{driver.vehicle_number}</div>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] text-slate-500">{t.estCostLabel}</div>
          <div className="mt-0.5 font-bold text-amber-700">
            {estimatedTransportCost != null
              ? `₹${Math.round(estimatedTransportCost).toLocaleString("en-IN")}`
              : `₹${driver.transport_rate_per_km}/km`}
          </div>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-emerald-50/60 px-3 py-2 text-xs">
        <span className="inline-flex items-center gap-1.5 text-slate-700">
          <MapPin className="h-3.5 w-3.5 text-emerald-700" />
          <strong>{t.distanceAvailLabel}:</strong>{" "}
          {driver.distance_to_origin_km != null ? `${driver.distance_to_origin_km} km away` : "Nearby"} • ~
          {driver.estimated_arrival_mins} mins ETA
        </span>
        <span className="inline-flex items-center gap-1 font-bold text-emerald-900">
          <Phone className="h-3.5 w-3.5" />
          {isConfirmed && driver.driver_phone_confirmed
            ? driver.driver_phone_confirmed
            : `${driver.driver_phone_masked} (${t.mobileHiddenHint})`}
        </span>
      </div>

      {!isConfirmed && onConfirm && (
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={onConfirm}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-700 px-4 py-2.5 text-xs font-extrabold text-white shadow-sm hover:bg-emerald-800 disabled:opacity-60"
          >
            <CheckCircle2 className="h-4 w-4" />
            {t.confirmBookingBtn}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onCancel}
            className="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
          >
            <X className="h-4 w-4" />
            {t.cancelBtn}
          </button>
        </div>
      )}
    </div>
  );
}

