import re

import requests
from bs4 import BeautifulSoup


REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "Mozilla/5.0 (compatible; ResearchAgent/0.1; +https://example.com/bot)"


def _clean_text(text: str) -> str:
    """Normalize whitespace in extracted webpage text."""
    return re.sub(r"\s+", " ", text).strip()


def fetch_webpage_text(url: str) -> tuple[str, str]:
    """Fetch a webpage and return its title and readable text content."""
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
