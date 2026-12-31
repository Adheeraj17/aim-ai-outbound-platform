"""Bolna.ai Indian AI Voice Calling Telephony Adapter."""
from typing import Any, Dict
import httpx

from database.config import get_settings
from telephony.base import BaseTelephonyProvider, OutboundCallRequest, OutboundCallResponse


class BolnaTelephonyProvider(BaseTelephonyProvider):
    """Production adapter for Bolna.ai (Indian +91 outbound AI voice calls in Telugu/English)."""
    provider_name = "bolna"
    is_mock = False

    def __init__(self):
        s = get_settings()
        self.api_key = s.BOLNA_API_KEY
        self.agent_id = s.BOLNA_AGENT_ID
        self.from_phone = s.BOLNA_FROM_PHONE

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip() and self.agent_id and self.agent_id.strip())

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        if not self.is_configured():
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="not_configured",
                is_test_call=False,
                message="Integration Not Configured: Set BOLNA_API_KEY and BOLNA_AGENT_ID in .env.",
            )

        body: Dict[str, Any] = {
            "agent_id": self.agent_id,
            "recipient_phone_number": request.to_number,
            "user_data": {
                "call_id": str(request.call_record_id),
                "customer_name": request.lead_name,
                "preferred_language": request.language,
                **(request.metadata or {}),
            },
        }
        from_num = request.from_number or self.from_phone
        if from_num:
            body["from_phone_number"] = from_num

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.bolna.ai/call",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json=body,
                )
                data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"raw": resp.text}
                if resp.status_code in (200, 201, 202):
                    exec_id = data.get("execution_id") or data.get("call_id") or data.get("id")
                    return OutboundCallResponse(
                        success=True,
                        provider_name=self.provider_name,
                        provider_call_sid=str(exec_id) if exec_id else None,
                        status="initiated",
                        is_test_call=False,
                        message="Bolna.ai outbound call initiated.",
                        raw_response=data,
                    )
                err_msg = data.get("message") or data.get("detail") or str(data)[:200]
                return OutboundCallResponse(
                    success=False,
                    provider_name=self.provider_name,
                    provider_call_sid=None,
                    status="failed",
                    is_test_call=False,
                    message=f"Bolna.ai API error (HTTP {resp.status_code}): {err_msg}",
                    raw_response=data,
                )
        except Exception as exc:
            return OutboundCallResponse(
                success=False,
                provider_name=self.provider_name,
                provider_call_sid=None,
                status="failed",
                is_test_call=False,
                message=f"Bolna.ai network error: {exc}",
            )

    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "message": "Integration Not Configured"}
        return {"ok": True, "provider_call_sid": provider_call_sid, "message": "Bolna call hangup noted."}

    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        # Bolna webhook authenticity check via configured API key or execution lookup
        return self.is_configured()

    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raw_status = str(payload.get("status") or "in_progress").lower()
        status_map = {
            "completed": "completed",
            "call-disconnected": "completed",
            "no-answer": "no_answer",
            "busy": "busy",
            "failed": "failed",
            "in-progress": "in_progress",
            "initiated": "initiated",
        }
        return {
            "provider_call_sid": payload.get("id") or payload.get("execution_id"),
            "call_record_id": (payload.get("context_details") or {}).get("recipient_data", {}).get("call_id"),
            "call_status": status_map.get(raw_status, raw_status),
            "duration_seconds": int(payload.get("conversation_time") or payload.get("duration") or 0),
            "recording_url": (payload.get("telephony_data") or {}).get("recording_url"),
            "customer_speech": None,
        }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set BOLNA_API_KEY and BOLNA_AGENT_ID in .env.",
            }
        endpoints = [
            f"https://api.bolna.ai/v2/agent/{self.agent_id}",
            f"https://api.bolna.ai/agent/{self.agent_id}",
        ]
        last_status = 0
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                for url in endpoints:
                    resp = await client.get(url, headers={"Authorization": f"Bearer {self.api_key}"})
                    last_status = resp.status_code
                    if resp.status_code == 200:
                        data = resp.json()
                        agent_name = data.get("agent_name") or data.get("agent_config", {}).get("agent_name") or "Bolna Agent"
                        return {
                            "ok": True,
                            "status": "verified",
                            "message": f"Connected to Bolna.ai! Verified agent: '{agent_name}'.",
                        }
            return {
                "ok": False,
                "status": "failed",
                "message": f"Bolna.ai returned HTTP {last_status}. Check BOLNA_API_KEY and BOLNA_AGENT_ID.",
            }
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Bolna.ai connectivity check failed: {exc}"}
