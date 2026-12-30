from math import sqrt
from typing import Any

from openai import OpenAI

from campusgrow_engine.config import settings


def _create_client() -> Any | None:
    base_url = settings.embedding_base_url or settings.llm_base_url
    if not base_url:
        return None
    return OpenAI(
        base_url=base_url,
        api_key=settings.embedding_api_key or settings.llm_api_key or "not-needed",
    )


def embed_texts(texts: list[str], *, client=None) -> list[list[float]] | None:
    if not settings.embedding_enabled:
        return None
    active_client = client or _create_client()
    if active_client is None:
        return None
    kwargs = {
        "model": settings.embedding_model,
        "input": texts,
        "dimensions": settings.embedding_dim,
    }
    try:
        response = active_client.embeddings.create(**kwargs)
    except Exception as exc:
        if getattr(exc, "status_code", None) != 400 or "dimension" not in str(exc).lower():
            raise
        kwargs.pop("dimensions")
        response = active_client.embeddings.create(**kwargs)
    result = []
    for item in response.data:
        vector = list(item.embedding)
        if len(vector) != settings.embedding_dim:
            raise ValueError(
                f"Expected embedding dimension {settings.embedding_dim}, got {len(vector)}"
            )
        norm = sqrt(sum(value * value for value in vector))
        result.append([value / norm for value in vector] if norm else vector)
    return result


def embed_text(text: str, *, client=None) -> list[float] | None:
    vectors = embed_texts([text], client=client)
    return vectors[0] if vectors else None


def format_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(f"{value:.6f}" for value in vec) + "]"
