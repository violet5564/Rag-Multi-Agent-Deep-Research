import time

from src.state import Document, ResearchState, SearchResult
from src.tools.search import search_tool
from src.tools.webpage import fetch_webpage_text


SEARCH_RESULTS_PER_QUERY = 3
MAX_SEARCH_RETRIES = 2
RETRY_DELAY_SECONDS = 1.0
MIN_DOCUMENT_CHARS = 500


def _deduplicate_results(results: list[SearchResult]) -> list[SearchResult]:
    """Remove duplicate search results by URL."""
    seen_urls: set[str] = set()
    unique_results: list[SearchResult] = []

    for result in results:
        url = result["url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)
        unique_results.append(result)

    return unique_results


def _search_with_retry(query: str) -> tuple[list[SearchResult], list[Document]]:
    """Run a web search with a small retry budget for transient failures."""
    last_error: Exception | None = None

    for attempt in range(1, MAX_SEARCH_RETRIES + 1):
        try:
            return search_tool(query, max_results=SEARCH_RESULTS_PER_QUERY)
        except Exception as error:
            last_error = error
            if attempt < MAX_SEARCH_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)

    if last_error is not None:
        raise last_error
    return [], []


def _fetch_documents(search_results: list[SearchResult], errors: list[str]) -> list[Document]:
    """Fetch webpage content for search results and keep usable documents."""
    documents: list[Document] = []

    for result in search_results:
        url = result["url"]

        try:
            fetched_title, content = fetch_webpage_text(url)
            if len(content) < MIN_DOCUMENT_CHARS:
                errors.append(f"researcher_short_document: url={url!r}, chars={len(content)}")
                continue

            documents.append(
                {
                    "title": fetched_title or result["title"],
                    "url": url,
                    "content": content,
                    "source_query": result["source_query"],
                }
            )
        except Exception as error:
            errors.append(f"researcher_fetch_error: url={url!r}, error={error}")

    return documents


def _merge_documents(primary_documents: list[Document], fallback_documents: list[Document]) -> list[Document]:
    """Merge Tavily documents and fallback fetched documents by URL."""
    documents_by_url: dict[str, Document] = {}

    for document in primary_documents + fallback_documents:
        if len(document["content"]) < MIN_DOCUMENT_CHARS:
            continue
        documents_by_url.setdefault(document["url"], document)

    return list(documents_by_url.values())


def researcher_node(state: ResearchState) -> dict:
    """Search the web, fetch pages, and store normalized research documents."""
    errors = list(state.get("errors", []))
    all_results: list[SearchResult] = []
    provider_documents: list[Document] = []

    for item in state["plan_items"]:
        query = item["query"]

        try:
            query_results, query_documents = _search_with_retry(query)
            if not query_results:
                errors.append(f"researcher_empty_results: query={query!r}")
            all_results.extend(query_results)
            provider_documents.extend(query_documents)
        except Exception as error:
            errors.append(f"researcher_search_error: query={query!r}, error={error}")

    search_results = _deduplicate_results(all_results)
    fallback_documents = _fetch_documents(search_results, errors)
    documents = _merge_documents(provider_documents, fallback_documents)
    return {"search_results": search_results, "documents": documents, "errors": errors}
