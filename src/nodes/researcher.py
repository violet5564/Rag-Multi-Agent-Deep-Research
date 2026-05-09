import hashlib
import re
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from src.state import Document, ResearchState, SearchResult
from src.tools.search import search_tool
from src.tools.webpage import fetch_webpage_text


SEARCH_RESULTS_PER_QUERY = 3
MAX_SEARCH_RETRIES = 2
RETRY_DELAY_SECONDS = 1.0
MIN_DOCUMENT_CHARS = 500
LOW_QUALITY_TITLE_PATTERNS = (
    "sponsored",
    "advertisement",
    "promo",
    "subscribe",
    "newsletter",
    "buy now",
)
LOW_QUALITY_CONTENT_PATTERNS = (
    "subscribe to our newsletter",
    "accept all cookies",
    "cookie settings",
    "sign up for free",
    "contact us for a quote",
)


def _normalize_url(url: str) -> str:
    """Normalize URLs so tracking parameters do not create duplicate records."""
    parsed = urlsplit(url.strip())
    filtered_query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
        and key.lower() not in {"srsltid", "gclid", "fbclid", "yclid"}
    ]
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/"),
            urlencode(filtered_query, doseq=True),
            "",
        )
    )


def _content_fingerprint(title: str, content: str) -> str:
    """Build a lightweight duplicate detector for reposted pages."""
    normalized = f"{title.strip().lower()}::{re.sub(r'\\s+', ' ', content).strip().lower()[:2000]}"
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()


def _is_low_quality_document(title: str, content: str) -> bool:
    """Filter obvious marketing pages and very weak evidence pages."""
    normalized_title = title.lower()
    normalized_content = content.lower()
    if len(content) < MIN_DOCUMENT_CHARS:
        return True
    if any(pattern in normalized_title for pattern in LOW_QUALITY_TITLE_PATTERNS):
        return True
    if any(pattern in normalized_content for pattern in LOW_QUALITY_CONTENT_PATTERNS):
        return True
    return False


def _deduplicate_results(results: list[SearchResult]) -> list[SearchResult]:
    """Remove duplicate search results by URL."""
    seen_urls: set[str] = set()
    unique_results: list[SearchResult] = []

    for result in results:
        url = _normalize_url(result["url"])
        if url in seen_urls:
            continue
        seen_urls.add(url)
        unique_results.append({**result, "url": url})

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
    seen_fingerprints: set[str] = set()

    for result in search_results:
        url = _normalize_url(result["url"])

        try:
            fetched_title, content = fetch_webpage_text(url)
            title = fetched_title or result["title"]
            if _is_low_quality_document(title, content):
                errors.append(f"researcher_low_quality_document: url={url!r}, chars={len(content)}")
                continue

            fingerprint = _content_fingerprint(title, content)
            if fingerprint in seen_fingerprints:
                errors.append(f"researcher_duplicate_document: url={url!r}")
                continue

            seen_fingerprints.add(fingerprint)
            documents.append(
                {
                    "title": title,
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
        normalized_url = _normalize_url(document["url"])
        title = document["title"].strip()
        content = document["content"].strip()
        if _is_low_quality_document(title, content):
            continue

        candidate = {**document, "url": normalized_url, "title": title, "content": content}
        existing = documents_by_url.get(normalized_url)
        if existing is None or len(candidate["content"]) > len(existing["content"]):
            documents_by_url[normalized_url] = candidate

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
