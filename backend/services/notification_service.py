"""Telegram Bot API dispatch notification service with honest simulation preview."""

import logging

import httpx

from config import get_settings
from models import BookingRecord, NotificationStatus

logger = logging.getLogger("kisanroute.notifications")


class TelegramService:
    """Sends Digital Dispatch Pass via Telegram Bot API when configured."""

    @classmethod
    def send_dispatch_pass(cls, record: BookingRecord) -> NotificationStatus:
        settings = get_settings()
        sms_text = (
            f"KisanRoute AI Pass [{record.booking_id}] | {record.crop} {record.quantity_quintals}q | "
            f"{record.origin_city} -> {record.destination_name} | Vehicle: {record.vehicle.vehicle_type} "
            f"({record.vehicle.vehicle_number}) | Est. Net: Rs.{record.estimated_payout_inr:,.0f} | "
            f"Mode: {record.dispatch_mode}"
        )

        if record.status == "OFFLINE_QUEUED":
            return NotificationStatus(
                telegram_status="SIMULATED_PREVIEW",
                telegram_message="Offline mode active — Telegram dispatch queued locally until connectivity returns.",
                sms_preview_text=sms_text,
            )

        if not settings.has_telegram:
            return NotificationStatus(
                telegram_status="SIMULATED_PREVIEW",
                telegram_message=(
                    "Telegram credentials not configured in .env; generated simulated Digital Dispatch Pass preview."
                ),
                sms_preview_text=sms_text,
            )

        msg_text = (
            f"*KisanRoute AI — Digital Dispatch Pass*\n"
            f"Booking ID: `{record.booking_id}`\n"
            f"Farmer: {record.farmer_name}\n"
            f"Crop: *{record.crop}* ({record.quantity_quintals} Quintals)\n"
            f"Route: {record.origin_city} -> *{record.destination_name}*\n"
            f"Vehicle: {record.vehicle.vehicle_type} (`{record.vehicle.vehicle_number}`)\n"
            f"ETA: ~{record.vehicle.estimated_arrival_mins} mins\n"
            f"Est. Net Payout: *Rs. {record.estimated_payout_inr:,.0f}*\n"
            f"QR Ref: `{record.qr_reference}`\n"
            f"_Note: Carrier slot assignment is demo-simulated unless live fleet API is connected._"
        )
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        try:
            with httpx.Client(timeout=settings.request_timeout_seconds) as client:
                resp = client.post(
                    url,
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "text": msg_text,
                        "parse_mode": "Markdown",
                    },
                )
                resp.raise_for_status()
            return NotificationStatus(
                telegram_status="LIVE_SENT",
                telegram_message="Digital Dispatch Pass sent live to Telegram chat.",
                sms_preview_text=sms_text,
            )
        except Exception as exc:
            logger.error("Telegram send failed: %s", exc)
            return NotificationStatus(
                telegram_status="FAILED_FALLBACK",
                telegram_message=f"Telegram API error ({exc}); showing local SMS/Pass preview instead.",
                sms_preview_text=sms_text,
            )

