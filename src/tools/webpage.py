import re

import requests
from bs4 import BeautifulSoup

from src.runtime.cache import (
    get_webpage_cache_ttl_seconds,
    normalize_url,
    read_through_json_cache,
)


REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "Mozilla/5.0 (compatible; ResearchAgent/0.1; +https://example.com/bot)"


def _clean_text(text: str) -> str:
    """Normalize whitespace in extracted webpage text."""
    return re.sub(r"\s+", " ", text).strip()


def _fetch_webpage_text_uncached(url: str) -> tuple[str, str]:
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    title = _clean_text(soup.title.get_text(" ")) if soup.title else ""
    paragraphs = [_clean_text(paragraph.get_text(" ")) for paragraph in soup.find_all("p")]
    content = "\n".join(paragraph for paragraph in paragraphs if paragraph)

    if not content:
        content = _clean_text(soup.get_text(" "))

    return title, content


def _webpage_payload(fetched_page: tuple[str, str]) -> dict[str, str]:
    title, content = fetched_page
    return {"title": title, "content": content}


def fetch_webpage_text(url: str) -> tuple[str, str]:
    """Fetch a webpage and return its title and readable text content."""
    normalized_url = normalize_url(url)
    cached_value = read_through_json_cache(
        kind="webpage",
        provider="requests",
        payload={"url": normalized_url},
        ttl_seconds=get_webpage_cache_ttl_seconds(),
        loader=lambda: _webpage_payload(_fetch_webpage_text_uncached(normalized_url)),
    )

    return str(cached_value.get("title", "")), str(cached_value.get("content", ""))
