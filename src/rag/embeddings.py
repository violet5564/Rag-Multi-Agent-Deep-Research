import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from src.llm.gemini import PROJECT_ROOT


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


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed document chunks with the configured Gemini embedding model."""
    if not texts:
        return []
    return get_embedding_model().embed_documents(texts)


def embed_query(query: str) -> list[float]:
    """Embed a retrieval query with the same Gemini embedding model."""
    return get_embedding_model().embed_query(query)
