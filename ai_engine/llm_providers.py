"""LLM Provider abstraction supporting Groq, OpenAI-compatible APIs, and Deterministic Alex fallback."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List
import httpx

from database.config import get_settings


class BaseLLMProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def generate_reply(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.35,
        max_tokens: int = 220,
    ) -> str:
        ...

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        ...


class GroqLLMProvider(BaseLLMProvider):
    provider_name = "groq"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        s = get_settings()
        self.api_key = api_key if api_key is not None else s.GROQ_API_KEY
        self.model = model or s.GROQ_MODEL
        self.base_url = "https://api.groq.com/openai/v1"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def generate_reply(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.35,
        max_tokens: int = 220,
    ) -> str:
        if not self.is_configured():
            raise RuntimeError("Groq LLM Integration Not Configured: GROQ_API_KEY is missing.")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: GROQ_API_KEY is not set."}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": f"Connected to Groq API (model: {self.model})."}
                return {"ok": False, "status": "failed", "message": f"Groq API returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Groq connectivity check failed: {exc}"}


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    provider_name = "openai_compatible"

    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None):
        s = get_settings()
        self.api_key = api_key if api_key is not None else s.OPENAI_API_KEY
        self.base_url = (base_url or s.OPENAI_BASE_URL).rstrip("/")
        self.model = model or s.OPENAI_MODEL

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def generate_reply(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.35,
        max_tokens: int = 220,
    ) -> str:
        if not self.is_configured():
            raise RuntimeError("OpenAI-Compatible LLM Integration Not Configured: OPENAI_API_KEY is missing.")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "status": "not_configured", "message": "Integration Not Configured: OPENAI_API_KEY is not set."}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                if resp.status_code == 200:
                    return {"ok": True, "status": "verified", "message": f"Connected to OpenAI-compatible endpoint ({self.model})."}
                return {"ok": False, "status": "failed", "message": f"Endpoint returned HTTP {resp.status_code}."}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message": f"Connectivity check failed: {exc}"}


def get_llm_provider(provider_name: str | None = None) -> BaseLLMProvider:
    name = (provider_name or get_settings().LLM_PROVIDER).lower()
    if name == "openai_compatible":
        return OpenAICompatibleLLMProvider()
    return GroqLLMProvider()
