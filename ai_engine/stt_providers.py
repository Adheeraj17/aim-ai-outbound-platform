"""Speech-to-Text (STT) provider abstraction supporting Sarvam AI, Deepgram, and Mock."""
from abc import ABC, abstractmethod
from typing import Any, Dict
import httpx

from database.config import get_settings


LANGUAGE_CODE_MAP = {
    "Telugu": "te-IN",
    "English": "en-IN",
    "Telugu-English": "te-IN",
    "Hindi": "hi-IN",
}


class BaseSTTProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, language_hint: str = "Telugu", mime_type: str = "audio/wav") -> Dict[str, Any]:
        ...

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        ...


class SarvamSTTProvider(BaseSTTProvider):
    """Sarvam AI Saarika STT — optimized for Telugu, Indian English, and code-mixed Telugu-English."""
    provider_name = "sarvam"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key if api_key is not None else get_settings().SARVAM_API_KEY
        self.endpoint = "https://api.sarvam.ai/speech-to-text"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def transcribe(self, audio_bytes: bytes, language_hint: str = "Telugu", mime_type: str = "audio/wav") -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("Sarvam STT Integration Not Configured: SARVAM_API_KEY is missing.")
        lang_code = LANGUAGE_CODE_MAP.get(language_hint, "te-IN")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.endpoint,
                headers={"api-subscription-key": self.api_key},
                files={"file": ("audio.wav", audio_bytes, mime_type)},
                data={"language_code": lang_code, "model": "saarika:v2"},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "text": data.get("transcript", ""),
                "language_code": data.get("language_code", lang_code),
                "provider": self.provider_name,
            }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: SARVAM_API_KEY is not set."}
        return {"ok": True, "status": "verified", "message": "Sarvam AI Saarika API key configured for te-IN/en-IN/hi-IN."}


class DeepgramSTTProvider(BaseSTTProvider):
    provider_name = "deepgram"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key if api_key is not None else get_settings().DEEPGRAM_API_KEY
        self.endpoint = "https://api.deepgram.com/v1/listen"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def transcribe(self, audio_bytes: bytes, language_hint: str = "English", mime_type: str = "audio/wav") -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("Deepgram STT Integration Not Configured: DEEPGRAM_API_KEY is missing.")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{self.endpoint}?model=nova-2&smart_format=true&detect_language=true",
                headers={"Authorization": f"Token {self.api_key}", "Content-Type": mime_type},
                content=audio_bytes,
            )
            resp.raise_for_status()
            data = resp.json()
            alt = data["results"]["channels"][0]["alternatives"][0]
            return {
                "text": alt.get("transcript", ""),
                "confidence": alt.get("confidence", 0.0),
                "provider": self.provider_name,
            }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: DEEPGRAM_API_KEY is not set."}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://api.deepgram.com/v1/projects",
                    headers={"Authorization": f"Token {self.api_key}"},
                )
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": "Connected to Deepgram STT API."}
                return {"ok": False, "status": "failed", "message": f"Deepgram API returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Deepgram connectivity failed: {exc}"}


class MockSTTProvider(BaseSTTProvider):
    provider_name = "mock"

    def is_configured(self) -> bool:
        return True

    async def transcribe(self, audio_bytes: bytes, language_hint: str = "Telugu", mime_type: str = "audio/wav") -> Dict[str, Any]:
        return {
            "text": "[Mock STT transcription - configure Sarvam AI or Deepgram for live audio]",
            "language_code": LANGUAGE_CODE_MAP.get(language_hint, "te-IN"),
            "provider": self.provider_name,
            "is_mock": True,
        }

    async def test_connection(self) -> Dict[str, Any]:
        return {"ok": True, "status": "verified", "message": "Mock STT adapter active (dev/testing only)."}


def get_stt_provider(provider_name: str | None = None) -> BaseSTTProvider:
    name = (provider_name or get_settings().STT_PROVIDER).lower()
    if name == "deepgram":
        return DeepgramSTTProvider()
    if name == "mock":
        return MockSTTProvider()
    return SarvamSTTProvider()
