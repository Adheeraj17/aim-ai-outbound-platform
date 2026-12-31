"""Mock Telephony Adapter strictly for development and automated testing.

NEVER claims to place a real PSTN phone call — always marks calls with is_test_call=True.
"""
import uuid
from typing import Any, Dict

from telephony.base import BaseTelephonyProvider, OutboundCallRequest, OutboundCallResponse


class MockTelephonyProvider(BaseTelephonyProvider):
    provider_name = "mock_telephony"
    is_mock = True

    def is_configured(self) -> bool:
        return True

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        sid = f"MOCK-TEST-{uuid.uuid4().hex[:12].upper()}"
        return OutboundCallResponse(
            success=True,
            provider_name=self.provider_name,
            provider_call_sid=sid,
            status="in_progress",
            is_test_call=True,
            message="[MOCK / TEST CALL] Simulated call session started for development testing only. No real phone call was placed.",
            raw_response={"mock_sid": sid, "to": request.to_number, "is_test_call": True},
        )

    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        return {"ok": True, "provider_call_sid": provider_call_sid, "is_test_call": True}

    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        return True

    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider_call_sid": payload.get("provider_call_sid") or payload.get("CallSid"),
            "call_record_id": payload.get("call_record_id"),
            "call_status": str(payload.get("call_status") or "in_progress").lower(),
            "duration_seconds": int(payload.get("duration_seconds") or 0),
            "recording_url": payload.get("recording_url"),
            "customer_speech": payload.get("customer_speech"),
            "interrupted": bool(payload.get("interrupted", False)),
            "is_test_call": True,
        }

    async def test_connection(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "status": "verified",
            "message": "Mock Telephony Adapter active (DEVELOPMENT / TEST ONLY — does not dial real phone numbers).",
        }
