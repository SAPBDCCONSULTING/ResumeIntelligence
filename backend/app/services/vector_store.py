import uuid

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, NearestQuery, PointStruct, VectorParams

from app.config import get_settings
from app.services.embeddings import get_embedder

settings = get_settings()
COLLECTION = "resume_chunks"


def get_qdrant() -> AsyncQdrantClient:
    return AsyncQdrantClient(url=settings.qdrant_url)


async def _ensure_collection(client: AsyncQdrantClient) -> None:
    if not await client.collection_exists(COLLECTION):
        await client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
        )


def chunk_text(text: str, max_chars: int = 800, overlap: int = 100) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap
    return chunks


async def index_resume(
    resume_id: str, candidate_id: str, text: str, person_type: str = "candidate"
) -> None:
    chunks = chunk_text(text)
    if not chunks:
        return
    vectors = await get_embedder().embed(chunks)
    client = get_qdrant()
    try:
        await _ensure_collection(client)
        points = [
            PointStruct(
                id=uuid.uuid4(),
                vector=vec,
                payload={
                    "resume_id": resume_id,
                    "candidate_id": candidate_id,
                    "person_type": person_type,
                    "chunk_text": chunk,
                },
            )
            for vec, chunk in zip(vectors, chunks)
        ]
        await client.upsert(collection_name=COLLECTION, points=points)
    finally:
        await client.close()


async def search_similar_scores(query: str, top_k: int = 100) -> list[tuple[str, float]]:
    embedder = get_embedder()
    vec = (await embedder.embed([query]))[0]
    client = get_qdrant()
    try:
        await _ensure_collection(client)
        res = await client.query_points(
            collection_name=COLLECTION,
            query=NearestQuery(nearest=vec),
            limit=top_k,
            with_payload=True,
        )
    finally:
        await client.close()

    seen: dict[str, float] = {}
    for h in res.points:
        cid = h.payload.get("candidate_id")
        if cid and cid not in seen:
            seen[cid] = float(h.score)
    return list(seen.items())
