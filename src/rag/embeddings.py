import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from src.llm.gemini import PROJECT_ROOT
from src.runtime.cache import (
    get_embedding_cache_ttl_seconds,
    read_through_json_cache,
)


DEFAULT_EMBEDDING_MODEL = "models/gemini-embedding-001"

load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig")


@lru_cache(maxsize=1)
def get_embedding_model() -> GoogleGenerativeAIEmbeddings:
    """Create the Gemini embedding client used by the RAG pipeline."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")

    return GoogleGenerativeAIEmbeddings(
        model=os.getenv("GEMINI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
        google_api_key=api_key,
    )


def _embedding_model_name() -> str:
    return os.getenv("GEMINI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed document chunks with the configured Gemini embedding model."""
    if not texts:
        return []

    cached_value = read_through_json_cache(
        kind="embedding",
        provider="gemini",
        payload={
            "model": _embedding_model_name(),
            "texts": texts,
        },
        ttl_seconds=get_embedding_cache_ttl_seconds(),
        loader=lambda: get_embedding_model().embed_documents(texts),
    )
    return [[float(value) for value in vector] for vector in cached_value]


def embed_query(query: str) -> list[float]:
    """Embed a retrieval query with the same Gemini embedding model."""
    cached_value = read_through_json_cache(
        kind="embedding_query",
        provider="gemini",
        payload={
            "model": _embedding_model_name(),
            "query": query,
        },
        ttl_seconds=get_embedding_cache_ttl_seconds(),
        loader=lambda: get_embedding_model().embed_query(query),
    )
    return [float(value) for value in cached_value]
