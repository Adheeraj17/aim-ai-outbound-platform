"""WhatsApp Messaging Providers (Meta WhatsApp Cloud API, Twilio WhatsApp, and Mock).

Strictly requires customer opt-in permission and NEVER fabricates delivery when
credentials are not configured.
"""
from typing import Any, Dict, Optional
import httpx

from database.config import get_settings
from telephony.base import BaseWhatsAppProvider


class MetaWhatsAppProvider(BaseWhatsAppProvider):
    """Official Meta WhatsApp Cloud API — supports automatic zero-click message delivery."""
    provider_name = "meta"

    def __init__(self):
        s = get_settings()
        self.access_token = s.WHATSAPP_ACCESS_TOKEN
        self.phone_number_id = s.WHATSAPP_PHONE_NUMBER_ID
        self.template_name = s.WHATSAPP_TEMPLATE_NAME
        self.template_lang = s.WHATSAPP_TEMPLATE_LANG or "en"

    def is_configured(self) -> bool:
        return bool(self.access_token and self.access_token.strip() and self.phone_number_id and self.phone_number_id.strip())

    async def send_course_details(
        self,
        to_number: str,
        message_text: str,
        permission_granted: bool,
        template_params: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        if not permission_granted:
            return {"ok": False, "status": "skipped_no_consent", "message": "Blocked: Customer opt-in consent has not been granted."}
        if not self.is_configured():
            return {
                "ok": False,
                "status": "api_not_configured",
                "message": "WhatsApp API Not Configured: Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID in Render Environment Variables.",
            }
        url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/messages"
        digits = to_number.replace("+", "").replace(" ", "").replace("-", "")

        # Use approved template if configured (required by Meta for business-initiated messages), else free-form text
        if self.template_name:
            components = []
            if template_params:
                components = [
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": str(p)} for p in template_params],
                    }
                ]
            payload: Dict[str, Any] = {
                "messaging_product": "whatsapp",
                "to": digits,
                "type": "template",
                "template": {
                    "name": self.template_name,
                    "language": {"code": self.template_lang},
                    **({"components": components} if components else {}),
                },
            }
        else:
            payload = {
                "messaging_product": "whatsapp",
                "to": digits,
                "type": "text",
                "text": {"preview_url": True, "body": message_text},
            }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {self.access_token}", "Content-Type": "application/json"},
                    json=payload,
                )
                data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"raw": resp.text}
                if resp.status_code in (200, 201):
                    msg_id = (data.get("messages") or [{}])[0].get("id")
                    return {
                        "ok": True,
                        "status": "sent",
                        "provider": self.provider_name,
                        "message_id": msg_id,
                        "message": f"WhatsApp call link sent automatically (ID: {msg_id}).",
                    }
                err_msg = (data.get("error") or {}).get("message") or str(data)[:200]
                return {"ok": False, "status": "failed", "message": f"Meta WhatsApp error (HTTP {resp.status_code}): {err_msg}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Meta WhatsApp network error: {exc}"}

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID.",
            }
        try:
            url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers={"Authorization": f"Bearer {self.access_token}"})
                if resp.status_code == 200:
                    data = resp.json()
                    display_num = data.get("display_phone_number") or self.phone_number_id
                    return {"ok": True, "status": "verified", "message": f"Connected to Meta WhatsApp Cloud API ({display_num})."}
                return {"ok": False, "status": "failed", "message": f"Meta WhatsApp returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Meta WhatsApp check failed: {exc}"}


class TwilioWhatsAppProvider(BaseWhatsAppProvider):
    """Twilio WhatsApp Messaging API for automatic background delivery."""
    provider_name = "twilio_whatsapp"

    def __init__(self):
        s = get_settings()
        self.account_sid = s.TWILIO_ACCOUNT_SID
        self.auth_token = s.TWILIO_AUTH_TOKEN
        self.from_whatsapp = s.TWILIO_WHATSAPP_FROM

    def is_configured(self) -> bool:
        return bool(self.account_sid and self.auth_token and self.from_whatsapp)

    async def send_course_details(
        self,
        to_number: str,
        message_text: str,
        permission_granted: bool,
        template_params: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        if not permission_granted:
            return {"ok": False, "status": "skipped_no_consent", "message": "Blocked: Customer opt-in consent has not been granted."}
        if not self.is_configured():
            return {
                "ok": False,
                "status": "api_not_configured",
                "message": "Twilio WhatsApp Not Configured: Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_WHATSAPP_FROM.",
            }
        from_val = self.from_whatsapp if self.from_whatsapp.startswith("whatsapp:") else f"whatsapp:{self.from_whatsapp}"
        to_val = to_number if to_number.startswith("whatsapp:") else f"whatsapp:{to_number}"
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    auth=(self.account_sid, self.auth_token),
                    data={"From": from_val, "To": to_val, "Body": message_text},
                )
                data = resp.json()
                if resp.status_code in (200, 201):
                    return {
                        "ok": True,
                        "status": "sent",
                        "provider": self.provider_name,
                        "message_id": data.get("sid"),
                        "message": f"Twilio WhatsApp sent automatically (SID: {data.get('sid')}).",
                    }
                return {"ok": False, "status": "failed", "message": f"Twilio WhatsApp error (HTTP {resp.status_code}): {data.get('message', data)}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Twilio WhatsApp error: {exc}"}

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "message": "Integration Not Configured: Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_WHATSAPP_FROM.",
            }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}.json",
                    auth=(self.account_sid, self.auth_token),
                )
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": f"Connected to Twilio WhatsApp ({self.from_whatsapp})."}
                return {"ok": False, "status": "failed", "message": f"Twilio returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Twilio WhatsApp check failed: {exc}"}


class MockWhatsAppProvider(BaseWhatsAppProvider):
    provider_name = "mock"

    def is_configured(self) -> bool:
        return True

    async def send_course_details(
        self,
        to_number: str,
        message_text: str,
        permission_granted: bool,
        template_params: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        if not permission_granted:
            return {"ok": False, "status": "skipped_no_consent", "message": "Blocked: Customer permission has not been granted."}
        return {
            "ok": False,
            "status": "api_not_configured",
            "is_test": True,
            "to": to_number,
            "message": "WhatsApp API Not Configured (currently in Mock mode). Configure Meta WhatsApp Cloud API or Twilio WhatsApp in Render Environment Variables for real automatic delivery.",
        }

    async def test_connection(self) -> Dict[str, Any]:
        return {"ok": True, "status": "verified", "message": "Mock WhatsApp adapter active (test mode only — does not send real WhatsApp messages)."}


def get_whatsapp_provider(provider_name: str | None = None) -> BaseWhatsAppProvider:
    name = (provider_name or get_settings().WHATSAPP_PROVIDER).lower()
    if name == "twilio" or name == "twilio_whatsapp":
        return TwilioWhatsAppProvider()
    if name == "mock":
        return MockWhatsAppProvider()
    return MetaWhatsAppProvider()
