"""Twilio Programmable Voice & Media Streams Provider Adapter."""
import base64
import hashlib
import hmac
from typing import Any, Dict
import httpx

from database.config import get_settings
from telephony.base import BaseTelephonyProvider, OutboundCallRequest, OutboundCallResponse


class TwilioTelephonyProvider(BaseTelephonyProvider):
    provider_name = "twilio"
    is_mock = False

    def __init__(self):
        s = get_settings()
        self.account_sid = s.TWILIO_ACCOUNT_SID
        self.auth_token = s.TWILIO_AUTH_TOKEN
        self.caller_id = s.TWILIO_CALLER_ID

    def is_configured(self) -> bool:
        return bool(self.account_sid and self.auth_token and self.caller_id)

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        if not self.is_configured():
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="not_configured",
                is_test_call=False,
                message="Integration Not Configured: Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_CALLER_ID.",
            )
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Calls.json"
        form_data = {
            "To": request.to_number,
            "From": request.from_number or self.caller_id,
            "Url": request.webhook_url,
            "StatusCallback": request.status_callback_url,
            "Record": "true" if request.record_call else "false",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, auth=(self.account_sid, self.auth_token), data=form_data)
                data = resp.json()
                if resp.status_code in (200, 201):
                    return OutboundCallResponse(
                        success=True,
                        provider_name=self.provider_name,
                        provider_call_sid=data.get("sid"),
                        status="initiated",
                        is_test_call=False,
                        message="Twilio outbound call initiated.",
                        raw_response=data,
                    )
                return OutboundCallResponse(
                    success=False,
                    provider_name=self.provider_name,
                    provider_call_sid=None,
                    status="failed",
                    is_test_call=False,
                    message=f"Twilio API error (HTTP {resp.status_code}): {data}",
                    raw_response=data,
                )
        except Exception as exc:
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="failed",
                is_test_call=False,
                message=f"Twilio request error: {exc}",
            )

    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "message": "Integration Not Configured"}
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Calls/{provider_call_sid}.json"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, auth=(self.account_sid, self.auth_token), data={"Status": "completed"})
            return {"ok": resp.status_code == 200, "status_code": resp.status_code}

    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        if not self.auth_token:
            return False
        sig = headers.get("x-twilio-signature") or headers.get("X-Twilio-Signature") or ""
        expected = base64.b64encode(
            hmac.new(self.auth_token.encode("utf-8"), (url + payload.decode("utf-8", errors="ignore")).encode("utf-8"), hashlib.sha1).digest()
        ).decode("utf-8")
        return hmac.compare_digest(sig, expected)

    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider_call_sid": payload.get("CallSid"),
            "call_record_id": payload.get("call_record_id"),
            "call_status": str(payload.get("CallStatus") or "in_progress").lower().replace("-", "_"),
            "duration_seconds": int(payload.get("CallDuration") or 0),
            "recording_url": payload.get("RecordingUrl"),
            "customer_speech": payload.get("SpeechResult") or payload.get("customer_speech"),
        }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_CALLER_ID.",
            }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}.json",
                    auth=(self.account_sid, self.auth_token),
                )
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": "Connected to Twilio Voice API."}
                return {"ok": False, "status": "failed", "message": f"Twilio returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Twilio connectivity failed: {exc}"}
