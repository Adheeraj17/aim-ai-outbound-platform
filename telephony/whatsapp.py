"""Optional WhatsApp Messaging Provider (Meta Cloud API + Mock) — strictly opt-in."""
from typing import Any, Dict
import httpx

from database.config import get_settings
from telephony.base import BaseWhatsAppProvider


class MetaWhatsAppProvider(BaseWhatsAppProvider):
    provider_name = "meta"

    def __init__(self):
        s = get_settings()
        self.access_token = s.WHATSAPP_ACCESS_TOKEN
        self.phone_number_id = s.WHATSAPP_PHONE_NUMBER_ID

    def is_configured(self) -> bool:
        return bool(self.access_token and self.phone_number_id)

    async def send_course_details(self, to_number: str, message_text: str, permission_granted: bool) -> Dict[str, Any]:
        if not permission_granted:
            return {"ok": False, "message": "Blocked: Customer permission for WhatsApp messaging has not been granted."}
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID."}
        url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/messages"
        digits = to_number.replace("+", "")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.access_token}", "Content-Type": "application/json"},
                json={"messaging_product": "whatsapp", "to": digits, "type": "text", "text": {"body": message_text}},
            )
            return {"ok": resp.status_code in (200, 201), "status_code": resp.status_code, "data": resp.json()}

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID."}
        return {"ok": True, "status": "verified", "message": "Meta WhatsApp Cloud API credentials configured."}


class MockWhatsAppProvider(BaseWhatsAppProvider):
    provider_name = "mock"

    def is_configured(self) -> bool:
        return True

    async def send_course_details(self, to_number: str, message_text: str, permission_granted: bool) -> Dict[str, Any]:
        if not permission_granted:
            return {"ok": False, "message": "Blocked: Customer permission for WhatsApp messaging has not been granted."}
        return {"ok": True, "is_test": True, "to": to_number, "message": "[MOCK] WhatsApp details queued (test mode only)."}

    async def test_connection(self) -> Dict[str, Any]:
        return {"ok": True, "status": "verified", "message": "Mock WhatsApp adapter active (test mode only)."}


def get_whatsapp_provider(provider_name: str | None = None) -> BaseWhatsAppProvider:
    name = (provider_name or get_settings().WHATSAPP_PROVIDER).lower()
    if name == "meta":
        return MetaWhatsAppProvider()
    return MockWhatsAppProvider()
