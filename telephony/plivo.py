"""Plivo Indian Voice Provider Adapter."""
import base64
import hashlib
import hmac
from typing import Any, Dict
import httpx

from database.config import get_settings
from telephony.base import BaseTelephonyProvider, OutboundCallRequest, OutboundCallResponse


class PlivoTelephonyProvider(BaseTelephonyProvider):
    provider_name = "plivo"
    is_mock = False

    def __init__(self):
        s = get_settings()
        self.auth_id = s.PLIVO_AUTH_ID
        self.auth_token = s.PLIVO_AUTH_TOKEN
        self.caller_id = s.PLIVO_CALLER_ID

    def is_configured(self) -> bool:
        return bool(self.auth_id and self.auth_token and self.caller_id)

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        if not self.is_configured():
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="not_configured",
                is_test_call=False,
                message="Integration Not Configured: Set PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, and PLIVO_CALLER_ID.",
            )
        url = f"https://api.plivo.com/v1/Account/{self.auth_id}/Call/"
        payload = {
            "from": request.from_number or self.caller_id,
            "to": request.to_number,
            "answer_url": request.webhook_url,
            "hangup_url": request.status_callback_url,
            "record": request.record_call,
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, auth=(self.auth_id, self.auth_token), json=payload)
                data = resp.json()
                if resp.status_code in (200, 201, 202):
                    return OutboundCallResponse(
                        success=True,
                        provider_name=self.provider_name,
                        provider_call_sid=data.get("request_uuid"),
                        status="initiated",
                        is_test_call=False,
                        message="Plivo outbound call initiated.",
                        raw_response=data,
                    )
                return OutboundCallResponse(
                    success=False,
                    provider_name=self.provider_name,
                    provider_call_sid=None,
                    status="failed",
                    is_test_call=False,
                    message=f"Plivo API error (HTTP {resp.status_code}): {data}",
                    raw_response=data,
                )
        except Exception as exc:
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="failed",
                is_test_call=False,
                message=f"Plivo call initiation failed: {exc}",
            )

    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "message": "Integration Not Configured"}
        url = f"https://api.plivo.com/v1/Account/{self.auth_id}/Call/{provider_call_sid}/"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(url, auth=(self.auth_id, self.auth_token))
            return {"ok": resp.status_code in (200, 204), "status_code": resp.status_code}

    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        if not self.auth_token:
            return False
        sig = headers.get("x-plivo-signature-v2") or headers.get("X-Plivo-Signature-V2") or ""
        nonce = headers.get("x-plivo-signature-v2-nonce") or headers.get("X-Plivo-Signature-V2-Nonce") or ""
        expected = base64.b64encode(
            hmac.new(self.auth_token.encode("utf-8"), (url + nonce).encode("utf-8"), hashlib.sha256).digest()
        ).decode("utf-8")
        return hmac.compare_digest(sig, expected)

    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider_call_sid": payload.get("CallUUID") or payload.get("RequestUUID"),
            "call_record_id": payload.get("call_record_id"),
            "call_status": str(payload.get("CallStatus") or "in_progress").lower(),
            "duration_seconds": int(payload.get("Duration") or 0),
            "recording_url": payload.get("RecordUrl"),
            "customer_speech": payload.get("Speech") or payload.get("customer_speech"),
        }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, and PLIVO_CALLER_ID.",
            }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"https://api.plivo.com/v1/Account/{self.auth_id}/", auth=(self.auth_id, self.auth_token))
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": "Connected to Plivo API."}
                return {"ok": False, "status": "failed", "message": f"Plivo returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Plivo connectivity failed: {exc}"}
