import os
from enum import Enum

import requests
from ddgs import DDGS
from dotenv import load_dotenv

from src.runtime.cache import (
    get_search_cache_ttl_seconds,
    normalize_search_query,
    read_through_json_cache,
)
from src.state import Document, SearchResult


load_dotenv(encoding="utf-8-sig")


class SearchAPI(str, Enum):
    TAVILY = "tavily"
    DUCKDUCKGO = "duckduckgo"


TAVILY_SEARCH_URL = "https://api.tavily.com/search"
DEFAULT_SEARCH_API = SearchAPI.TAVILY
DEFAULT_SEARCH_BACKEND = "duckduckgo,brave,yahoo,wikipedia"


def _normalize_search_api(value: str | None) -> SearchAPI:
    if not value:
        return DEFAULT_SEARCH_API
    try:
        return SearchAPI(value.lower())
    except ValueError:
        return DEFAULT_SEARCH_API


def _ddg_search(query: str, max_results: int) -> tuple[list[SearchResult], list[Document]]:
    results: list[SearchResult] = []
    backend = os.getenv("SEARCH_BACKEND", DEFAULT_SEARCH_BACKEND)

    with DDGS(timeout=20, verify=False) as ddgs:
        for item in ddgs.text(
            query,
            max_results=max_results,
            region="us-en",
            safesearch="moderate",
            backend=backend,
        ):
            title = str(item.get("title", "")).strip()
            url = str(item.get("href", "")).strip()
            snippet = str(item.get("body", "")).strip()

            if not title or not url:
                continue

            results.append(
                {
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                    "source_query": query,
                }
            )

    return results, []


def _tavily_search(query: str, max_results: int) -> tuple[list[SearchResult], list[Document]]:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise RuntimeError("TAVILY_API_KEY is not set in .env")

    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": os.getenv("TAVILY_SEARCH_DEPTH", "advanced"),
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": True,
    }
    response = requests.post(TAVILY_SEARCH_URL, json=payload, timeout=60)
    response.raise_for_status()
    data = response.json()

    results: list[SearchResult] = []
    documents: list[Document] = []

    for item in data.get("results", []):
        title = str(item.get("title", "")).strip()
        url = str(item.get("url", "")).strip()
        snippet = str(item.get("content", "")).strip()
        raw_content = str(item.get("raw_content") or "").strip()

        if not title or not url:
            continue

        results.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet,
                "source_query": query,
            }
        )

        if raw_content:
            documents.append(
                {
                    "title": title,
                    "url": url,
                    "content": raw_content,
                    "source_query": query,
                }
            )

    return results, documents


def _search_result_payload(loader_result: tuple[list[SearchResult], list[Document]]) -> dict[str, list[dict[str, object]]]:
    results, documents = loader_result
    return {"results": results, "documents": documents}


def search_tool(query: str, max_results: int = 3) -> tuple[list[SearchResult], list[Document]]:
    """Search with the configured provider and normalize results/documents."""
    search_api = _normalize_search_api(os.getenv("SEARCH_API"))
    normalized_query = normalize_search_query(query)

    if search_api == SearchAPI.TAVILY:
        cache_payload = {
            "query": normalized_query,
            "max_results": max_results,
            "search_depth": os.getenv("TAVILY_SEARCH_DEPTH", "advanced").strip(),
        }
        cached_value = read_through_json_cache(
            kind="search",
            provider=search_api.value,
            payload=cache_payload,
            ttl_seconds=get_search_cache_ttl_seconds(),
            loader=lambda: _search_result_payload(_tavily_search(query, max_results)),
        )
        return list(cached_value.get("results", [])), list(cached_value.get("documents", []))

    cache_payload = {
        "query": normalized_query,
        "max_results": max_results,
        "backend": os.getenv("SEARCH_BACKEND", DEFAULT_SEARCH_BACKEND).strip(),
    }
    cached_value = read_through_json_cache(
        kind="search",
        provider=search_api.value,
        payload=cache_payload,
        ttl_seconds=get_search_cache_ttl_seconds(),
        loader=lambda: _search_result_payload(_ddg_search(query, max_results)),
    )
    return list(cached_value.get("results", [])), list(cached_value.get("documents", []))


def web_search(query: str, max_results: int = 3) -> list[SearchResult]:
    """Backward-compatible search helper that returns only search results."""
    results, _ = search_tool(query, max_results=max_results)
    return results
