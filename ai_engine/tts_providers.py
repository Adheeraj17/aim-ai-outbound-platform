"""Text-to-Speech (TTS) provider abstraction supporting Sarvam Bulbul, ElevenLabs, Google Cloud, and Mock."""
from abc import ABC, abstractmethod
import base64
from typing import Any, Dict
import httpx

from database.config import get_settings


TTS_LANG_MAP = {
    "Telugu": "te-IN",
    "English": "en-IN",
    "Telugu-English": "te-IN",
    "Hindi": "hi-IN",
}


class BaseTTSProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        language: str = "Telugu",
        voice_id: str | None = None,
        speaking_speed: float = 1.0,
    ) -> Dict[str, Any]:
        ...

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        ...


class SarvamTTSProvider(BaseTTSProvider):
    """Sarvam AI Bulbul TTS for natural Telugu and Indian English pronunciation."""
    provider_name = "sarvam"

    def __init__(self, api_key: str | None = None, default_voice: str | None = None):
        s = get_settings()
        self.api_key = api_key if api_key is not None else s.SARVAM_API_KEY
        self.default_voice = default_voice or s.TTS_DEFAULT_VOICE or "meera"
        self.endpoint = "https://api.sarvam.ai/text-to-speech"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def synthesize(
        self,
        text: str,
        language: str = "Telugu",
        voice_id: str | None = None,
        speaking_speed: float = 1.0,
    ) -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("Sarvam TTS Integration Not Configured: SARVAM_API_KEY is missing.")
        lang_code = TTS_LANG_MAP.get(language, "te-IN")
        pace = max(0.5, min(1.8, float(speaking_speed)))
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.endpoint,
                headers={"api-subscription-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "inputs": [text[:490]],
                    "target_language_code": lang_code,
                    "speaker": voice_id or self.default_voice,
                    "pace": pace,
                    "model": "bulbul:v1",
                    "enable_preprocessing": True,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            audio_b64 = data["audios"][0]
            return {
                "audio_base64": audio_b64,
                "mime_type": "audio/wav",
                "provider": self.provider_name,
                "voice": voice_id or self.default_voice,
                "language_code": lang_code,
            }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: SARVAM_API_KEY is not set."}
        return {"ok": True, "status": "verified", "message": f"Sarvam Bulbul TTS configured (voice: {self.default_voice})."}


class ElevenLabsTTSProvider(BaseTTSProvider):
    provider_name = "elevenlabs"

    def __init__(self, api_key: str | None = None, voice_id: str | None = None):
        s = get_settings()
        self.api_key = api_key if api_key is not None else s.ELEVENLABS_API_KEY
        self.voice_id = voice_id or s.ELEVENLABS_VOICE_ID

    def is_configured(self) -> bool:
        return bool(self.api_key and self.voice_id)

    async def synthesize(
        self,
        text: str,
        language: str = "English",
        voice_id: str | None = None,
        speaking_speed: float = 1.0,
    ) -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("ElevenLabs TTS Integration Not Configured: ELEVENLABS_API_KEY / VOICE_ID missing.")
        vid = voice_id or self.voice_id
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.55, "similarity_boost": 0.75, "speed": max(0.7, min(1.3, speaking_speed))},
                },
            )
            resp.raise_for_status()
            return {
                "audio_base64": base64.b64encode(resp.content).decode("utf-8"),
                "mime_type": "audio/mpeg",
                "provider": self.provider_name,
                "voice": vid,
            }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are required."}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get("https://api.elevenlabs.io/v1/user", headers={"xi-api-key": self.api_key})
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": "Connected to ElevenLabs API."}
                return {"ok": False, "status": "failed", "message": f"ElevenLabs returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"ElevenLabs check failed: {exc}"}


class GoogleCloudTTSProvider(BaseTTSProvider):
    provider_name = "google"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key if api_key is not None else get_settings().GOOGLE_TTS_API_KEY

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def synthesize(
        self,
        text: str,
        language: str = "Telugu",
        voice_id: str | None = None,
        speaking_speed: float = 1.0,
    ) -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("Google Cloud TTS Integration Not Configured: GOOGLE_TTS_API_KEY is missing.")
        lang_code = TTS_LANG_MAP.get(language, "te-IN")
        default_voice = "te-IN-Standard-A" if lang_code == "te-IN" else "en-IN-Neural2-A"
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"https://texttospeech.googleapis.com/v1/text:synthesize?key={self.api_key}",
                json={
                    "input": {"text": text},
                    "voice": {"languageCode": lang_code, "name": voice_id or default_voice},
                    "audioConfig": {"audioEncoding": "MP3", "speakingRate": max(0.5, min(2.0, speaking_speed))},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "audio_base64": data["audioContent"],
                "mime_type": "audio/mpeg",
                "provider": self.provider_name,
                "voice": voice_id or default_voice,
                "language_code": lang_code,
            }

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: GOOGLE_TTS_API_KEY is not set."}
        return {"ok": True, "status": "verified", "message": "Google Cloud TTS key configured (te-IN / en-IN)."}


class MockTTSProvider(BaseTTSProvider):
    provider_name = "mock"

    def is_configured(self) -> bool:
        return True

    async def synthesize(
        self,
        text: str,
        language: str = "Telugu",
        voice_id: str | None = None,
        speaking_speed: float = 1.0,
    ) -> Dict[str, Any]:
        return {
            "audio_base64": None,
            "mime_type": "text/plain",
            "provider": self.provider_name,
            "voice": voice_id or "browser_speech_synthesis",
            "language_code": TTS_LANG_MAP.get(language, "te-IN"),
            "speaking_speed": speaking_speed,
            "is_mock": True,
        }

    async def test_connection(self) -> Dict[str, Any]:
        return {"ok": True, "status": "verified", "message": "Mock TTS adapter active (browser SpeechSynthesis fallback for local testing)."}


def get_tts_provider(provider_name: str | None = None) -> BaseTTSProvider:
    name = (provider_name or get_settings().TTS_PROVIDER).lower()
    if name == "elevenlabs":
        return ElevenLabsTTSProvider()
    if name == "google":
        return GoogleCloudTTSProvider()
    if name == "mock":
        return MockTTSProvider()
    return SarvamTTSProvider()
