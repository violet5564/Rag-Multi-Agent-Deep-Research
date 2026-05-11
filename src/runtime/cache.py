from __future__ import annotations

import hashlib
import json
import logging
import os
from functools import lru_cache
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import redis
from dotenv import load_dotenv

from src.llm.gemini import PROJECT_ROOT


logger = logging.getLogger(__name__)

load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig")


CACHE_NAMESPACE = "cache:v1"
DEFAULT_REDIS_URL = "redis://localhost:6379/0"
DEFAULT_SEARCH_CACHE_TTL_SECONDS = 12 * 60 * 60
DEFAULT_WEBPAGE_CACHE_TTL_SECONDS = 72 * 60 * 60
DEFAULT_EMBEDDING_CACHE_TTL_SECONDS = 30 * 24 * 60 * 60

_REDIS_DISABLED = False
_REDIS_WARNING_EMITTED = False


def _env_int(name: str, default: int) -> int:
    raw_value = os.getenv(name, "").strip()
    if not raw_value:
        return default
    try:
        value = int(raw_value)
    except ValueError:
        return default
    return value if value > 0 else default


def get_redis_url() -> str:
    """Return the configured Redis connection string or a safe local default."""
    return os.getenv("REDIS_URL", DEFAULT_REDIS_URL).strip()


def get_search_cache_ttl_seconds() -> int:
    return _env_int("SEARCH_CACHE_TTL_SECONDS", DEFAULT_SEARCH_CACHE_TTL_SECONDS)


def get_webpage_cache_ttl_seconds() -> int:
    return _env_int("WEBPAGE_CACHE_TTL_SECONDS", DEFAULT_WEBPAGE_CACHE_TTL_SECONDS)


def get_embedding_cache_ttl_seconds() -> int:
    return _env_int("EMBEDDING_CACHE_TTL_SECONDS", DEFAULT_EMBEDDING_CACHE_TTL_SECONDS)


def normalize_whitespace(value: str) -> str:
    return " ".join(value.split()).strip()


def normalize_search_query(query: str) -> str:
    return normalize_whitespace(query).casefold()


def normalize_url(url: str) -> str:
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


def _hash_payload(payload: Any) -> str:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def build_cache_key(kind: str, provider: str, payload: Any) -> str:
    return f"{CACHE_NAMESPACE}:{kind}:{provider}:{_hash_payload(payload)}"


def _redact_redis_url(redis_url: str) -> str:
    if "@" not in redis_url:
        return redis_url
    scheme, _, tail = redis_url.partition("://")
    if "@" not in tail:
        return redis_url
    credentials, _, host_part = tail.rpartition("@")
    if not credentials:
        return redis_url
    return f"{scheme}://***@{host_part}"


@lru_cache(maxsize=1)
def _create_redis_client(redis_url: str) -> redis.Redis[str]:
    client = redis.Redis.from_url(redis_url, decode_responses=True)
    client.ping()
    return client


def get_redis_client() -> redis.Redis[str] | None:
    global _REDIS_DISABLED, _REDIS_WARNING_EMITTED

    if _REDIS_DISABLED:
        return None

    redis_url = get_redis_url()
    if not redis_url:
        return None

    try:
        return _create_redis_client(redis_url)
    except Exception as error:
        if not _REDIS_WARNING_EMITTED:
            logger.warning(
                "redis_cache_disabled: url=%s, error=%s",
                _redact_redis_url(redis_url),
                error,
            )
            _REDIS_WARNING_EMITTED = True
        _REDIS_DISABLED = True
        return None


def get_cached_json(key: str) -> Any | None:
    client = get_redis_client()
    if client is None:
        return None

    try:
        raw_value = client.get(key)
    except Exception as error:
        logger.warning("redis_cache_get_failed: key=%s, error=%s", key, error)
        return None

    if raw_value is None:
        return None

    try:
        return json.loads(raw_value)
    except json.JSONDecodeError as error:
        logger.warning("redis_cache_decode_failed: key=%s, error=%s", key, error)
        return None


def set_cached_json(key: str, value: Any, ttl_seconds: int) -> None:
    client = get_redis_client()
    if client is None:
        return

    try:
        client.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)
    except Exception as error:
        logger.warning("redis_cache_set_failed: key=%s, error=%s", key, error)


def read_through_json_cache(
    *,
    kind: str,
    provider: str,
    payload: Any,
    ttl_seconds: int,
    loader,
) -> Any:
    key = build_cache_key(kind, provider, payload)
    cached_value = get_cached_json(key)
    if cached_value is not None:
        return cached_value

    value = loader()
    set_cached_json(key, value, ttl_seconds)
    return value
