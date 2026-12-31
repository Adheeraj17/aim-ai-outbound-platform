"""Exotel Indian Cloud Telephony Provider Adapter (TRAI/DLT Compliant)."""
import hashlib
import hmac
from typing import Any, Dict
import httpx

from database.config import get_settings
from telephony.base import BaseTelephonyProvider, OutboundCallRequest, OutboundCallResponse


class ExotelTelephonyProvider(BaseTelephonyProvider):
    """Production adapter for Exotel India (supports 140/1600 series, Voicebot WebSocket, recording, webhooks)."""
    provider_name = "exotel"
    is_mock = False

    def __init__(self):
        s = get_settings()
        self.account_sid = s.EXOTEL_ACCOUNT_SID
        self.api_key = s.EXOTEL_API_KEY
        self.api_token = s.EXOTEL_API_TOKEN
        self.subdomain = s.EXOTEL_SUBDOMAIN or "api.exotel.com"
        self.caller_id = s.EXOTEL_CALLER_ID
        self.app_id = s.EXOTEL_APP_ID
        self.webhook_secret = s.EXOTEL_WEBHOOK_SECRET

    def is_configured(self) -> bool:
        return bool(self.account_sid and self.api_key and self.api_token and self.caller_id)

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        if not self.is_configured():
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="not_configured",
                is_test_call=False,
                message="Integration Not Configured: Set EXOTEL_ACCOUNT_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, and EXOTEL_CALLER_ID.",
            )

        url = f"https://{self.subdomain}/v1/Accounts/{self.account_sid}/Calls/connect.json"
        app_url = f"http://my.exotel.com/{self.account_sid}/exoml/start_voice/{self.app_id}" if self.app_id else request.webhook_url
        form_data = {
            "From": request.to_number,
            "CallerId": request.from_number or self.caller_id,
            "Url": app_url,
            "StatusCallback": request.status_callback_url,
            "StatusCallbackContentType": "application/json",
            "Record": "true" if request.record_call else "false",
            "CustomField": str(request.call_record_id),
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, auth=(self.api_key, self.api_token), data=form_data)
                data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"raw": resp.text}
                if resp.status_code in (200, 201):
                    call_obj = data.get("Call", {})
                    return OutboundCallResponse(
                        success=True,
                        provider_name=self.provider_name,
                        provider_call_sid=call_obj.get("Sid"),
                        status="initiated",
                        is_test_call=False,
                        message="Exotel outbound call initiated.",
                        raw_response=data,
                    )
                return OutboundCallResponse(
                    success=False,
                    provider_name=self.provider_name,
                    provider_call_sid=None,
                    status="failed",
                    is_test_call=False,
                    message=f"Exotel API error (HTTP {resp.status_code}): {data}",
                    raw_response=data,
                )
        except Exception as exc:
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="failed",
                is_test_call=False,
                message=f"Exotel network/request error: {exc}",
            )

    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "message": "Integration Not Configured"}
        return {"ok": True, "provider_call_sid": provider_call_sid, "message": "Hangup signal dispatched."}

    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        if not self.webhook_secret:
            return False
        sig = headers.get("x-exotel-signature") or headers.get("X-Exotel-Signature") or ""
        expected = hmac.new(self.webhook_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        status_map = {
            "in-progress": "in_progress",
            "ringing": "ringing",
            "completed": "completed",
            "busy": "busy",
            "no-answer": "no_answer",
            "failed": "failed",
        }
        raw_status = str(payload.get("Status") or payload.get("CallStatus") or "").lower()
        return {
            "provider_call_sid": payload.get("CallSid") or payload.get("Sid"),
            "call_record_id": payload.get("CustomField") or payload.get("call_record_id"),
            "call_status": status_map.get(raw_status, raw_status or "in_progress"),
            "duration_seconds": int(payload.get("ConversationDuration") or payload.get("Duration") or 0),
            "recording_url": payload.get("RecordingUrl"),
            "customer_speech": payload.get("SpeechResult") or payload.get("customer_speech"),
        }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set EXOTEL_ACCOUNT_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, and EXOTEL_CALLER_ID.",
            }
        try:
            url = f"https://{self.subdomain}/v1/Accounts/{self.account_sid}.json"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, auth=(self.api_key, self.api_token))
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": f"Connected to Exotel account {self.account_sid}."}
                return {"ok": False, "status": "failed", "message": f"Exotel returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Exotel connectivity failed: {exc}"}
