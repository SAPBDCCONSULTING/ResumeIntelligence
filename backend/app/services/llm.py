import json
from abc import ABC, abstractmethod

import httpx
from openai import AsyncOpenAI

from app.config import get_settings

settings = get_settings()


class LLMProvider(ABC):
    @abstractmethod
    async def complete_json(self, system: str, prompt: str) -> dict:
        raise NotImplementedError


class OpenAIProvider(LLMProvider):
    def __init__(self) -> None:
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def complete_json(self, system: str, prompt: str) -> dict:
        resp = await self.client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)


class OllamaProvider(LLMProvider):
    async def complete_json(self, system: str, prompt: str) -> dict:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{settings.ollama_url}/api/chat",
                json={
                    "model": "llama3.1",
                    "format": "json",
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            resp.raise_for_status()
            content = resp.json()["message"]["content"]
            return json.loads(content)


def get_llm() -> LLMProvider:
    if settings.llm_provider == "ollama":
        return OllamaProvider()
    return OpenAIProvider()
