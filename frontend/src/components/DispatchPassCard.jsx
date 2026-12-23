import React from "react";
import { QRCodeSVG } from "qrcode.react";
import { Printer, Download, CheckCircle2, Truck, MessageSquare, Send, ShieldAlert } from "lucide-react";

export default function DispatchPassCard({ booking, t }) {
  if (!booking) return null;

  const isLiveTelegram = booking.notifications?.telegram_status === "LIVE_SENT";
  const isOffline = booking.status === "OFFLINE_QUEUED";

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(booking, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${booking.booking_id}-dispatch-pass.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="print-only-card rounded-2xl border-2 border-emerald-500/80 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-dashed border-slate-200 pb-3">
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
            <CheckCircle2 className="h-3.5 w-3.5" />
            {isOffline
              ? "OFFLINE QUEUED DRAFT"
              : isLiveTelegram
              ? "TELEGRAM SENT (DEMO FLEET)"
              : "SIMULATED DEMO DISPATCH"}
          </span>
          <h4 className="mt-1.5 text-lg font-extrabold text-slate-900">{booking.booking_id}</h4>
          <p className="text-xs text-slate-600">
            {booking.crop} •{" "}
            {booking.quantity_quintals < 1
              ? `${Math.round(booking.quantity_quintals * 100)} kg (${booking.quantity_quintals}q)`
              : `${booking.quantity_quintals} Quintals`}{" "}
            • {booking.origin_city} → {booking.destination_name}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-400">
            {new Date(booking.created_at).toLocaleString()}
          </p>
        </div>

        {/* Genuine Scannable QR Code */}
        <div className="shrink-0 rounded-xl border border-slate-200 bg-white p-1.5">
          <QRCodeSVG value={booking.qr_reference} size={86} level="M" includeMargin={false} />
        </div>
      </div>

      {/* Honest carrier simulation notice */}
      <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <span>
          {isOffline
            ? "Saved locally in Offline Queue. Will require your confirmation to sync when online."
            : "This dispatch pass uses a simulated vehicle/slot assignment (no live carrier API connected)."}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] uppercase tracking-wide text-slate-400">{t.vehicleAssigned}</div>
          <div className="mt-0.5 flex items-center gap-1 font-bold text-slate-800">
            <Truck className="h-3.5 w-3.5 text-emerald-600" />
            {booking.vehicle.vehicle_type}
          </div>
          <div className="text-[11px] text-slate-500">{booking.vehicle.vehicle_number}</div>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5">
          <div className="text-[10px] uppercase tracking-wide text-slate-400">{t.etaLabel}</div>
          <div className="mt-0.5 font-bold text-slate-800">~{booking.vehicle.estimated_arrival_mins} mins</div>
          <div className="text-[11px] text-slate-500">{booking.vehicle.driver_name}</div>
          <div className="text-[11px] font-semibold text-emerald-700">
            {booking.vehicle.driver_phone_confirmed || booking.vehicle.driver_phone_masked}
          </div>
        </div>
      </div>

      {booking.vehicle.cold_storage_slot && (
        <div className="mt-2 rounded-xl border border-sky-200 bg-sky-50 px-3 py-2 text-xs text-sky-900">
          <strong>Cold Storage Slot:</strong> {booking.vehicle.cold_storage_slot}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between rounded-xl bg-emerald-50 px-3.5 py-2.5">
        <span className="text-xs font-semibold text-emerald-900">{t.expectedPayout}</span>
        <span className="text-lg font-extrabold text-emerald-700">
          ₹{Math.round(booking.estimated_payout_inr).toLocaleString("en-IN")}
        </span>
      </div>

      <div className="mt-3 space-y-2">
        <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs">
          <Send className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${isLiveTelegram ? "text-emerald-600" : "text-slate-500"}`} />
          <div>
            <div className="font-semibold text-slate-800">
              {t.telegramStatus}:{" "}
              <span className={isLiveTelegram ? "text-emerald-700" : "text-amber-700"}>
                {booking.notifications.telegram_status}
              </span>
            </div>
            <div className="text-[11px] text-slate-600">{booking.notifications.telegram_message}</div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-900 p-2.5 text-[11px] text-slate-100">
          <div className="mb-1 flex items-center gap-1.5 font-semibold text-emerald-300">
            <MessageSquare className="h-3 w-3" />
            {t.smsPreviewTitle}
          </div>
          <p className="font-mono leading-relaxed text-slate-200">{booking.notifications.sms_preview_text}</p>
        </div>
      </div>

      <div className="no-print mt-3 flex gap-2">
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
        >
          <Printer className="h-4 w-4" />
          {t.printTicket}
        </button>
        <button
          type="button"
          onClick={handleDownloadJson}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-4 w-4" />
          {t.downloadJson}
        </button>
      </div>
    </div>
  );
}
