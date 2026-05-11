from __future__ import annotations

from src.rag import vector_store
from src.runtime.cache import build_cache_key, normalize_search_query, normalize_url


def test_cache_key_normalization_is_stable():
    assert normalize_search_query("  Foo   BAR  ") == "foo bar"
    assert normalize_url("HTTPS://Example.COM/path/?utm_source=ads&a=1&fbclid=test") == "https://example.com/path?a=1"

    key_a = build_cache_key("search", "tavily", {"query": "foo"})
    key_b = build_cache_key("search", "tavily", {"query": "foo"})
    assert key_a == key_b


def test_chroma_client_uses_embedded_persistent_path(tmp_path, monkeypatch):
    chroma_dir = tmp_path / ".chroma"
    monkeypatch.setattr(vector_store, "CHROMA_DIR", chroma_dir)

    client = vector_store.get_chroma_client()

    assert chroma_dir.exists()
    assert hasattr(client, "create_collection")
    assert vector_store.build_collection_name("phase6_run_001") == "deep_research_chunks__phase6run001"
