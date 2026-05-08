import os

from ddgs import DDGS

from src.state import SearchResult


def web_search(query: str, max_results: int = 3) -> list[SearchResult]:
    """Search the web and normalize results into the project schema."""
    results: list[SearchResult] = []
    backend = os.getenv("SEARCH_BACKEND", "duckduckgo,brave,yahoo,wikipedia")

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

    return results
