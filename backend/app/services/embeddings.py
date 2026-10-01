from abc import ABC, abstractmethod

from openai import AsyncOpenAI

from app.config import get_settings

settings = get_settings()


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self) -> None:
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        resp = await self.client.embeddings.create(
            model=settings.openai_embedding_model, input=texts
        )
        return [d.embedding for d in resp.data]


class LocalEmbeddingProvider(EmbeddingProvider):
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("Local embeddings not configured; use OpenAI.")


def get_embedder() -> EmbeddingProvider:
    if settings.llm_provider == "ollama":
        return LocalEmbeddingProvider()
    return OpenAIEmbeddingProvider()
