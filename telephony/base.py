"""Provider-independent Telephony & WhatsApp adapter interfaces."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class OutboundCallRequest:
    call_record_id: int
    to_number: str
    from_number: Optional[str]
    webhook_url: str
    status_callback_url: str
    lead_name: str
    language: str = "Telugu"
    record_call: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OutboundCallResponse:
    success: bool
    provider_name: str
    provider_call_sid: Optional[str]
    status: str
    is_test_call: bool
    message: str
    raw_response: Dict[str, Any] = field(default_factory=dict)


class BaseTelephonyProvider(ABC):
    provider_name: str = "base"
    is_mock: bool = False

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResponse:
        ...

    @abstractmethod
    async def hangup_call(self, provider_call_sid: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def verify_webhook_signature(self, payload: bytes, headers: Dict[str, str], url: str = "") -> bool:
        ...

    @abstractmethod
    def parse_webhook_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        ...

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        ...


class BaseWhatsAppProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def send_course_details(self, to_number: str, message_text: str, permission_granted: bool) -> Dict[str, Any]:
        ...

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        ...
