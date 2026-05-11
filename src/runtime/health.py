from __future__ import annotations

import os
from dataclasses import dataclass
from uuid import uuid4

from dotenv import load_dotenv

from src.llm.gemini import PROJECT_ROOT


load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig")


@dataclass(frozen=True)
class HealthCheckResult:
    name: str
    ok: bool
    message: str


def _missing_keys() -> list[str]:
    missing: list[str] = []
    if not os.getenv("GEMINI_API_KEY", "").strip():
        missing.append("GEMINI_API_KEY")
    if os.getenv("SEARCH_API", "tavily").strip().lower() == "tavily" and not os.getenv("TAVILY_API_KEY", "").strip():
        missing.append("TAVILY_API_KEY")
    return missing


def get_startup_warnings() -> list[str]:
    return [f"Missing optional API key: {key}" for key in _missing_keys()]


def check_postgres_health() -> HealthCheckResult:
    import psycopg

    postgres_url = os.getenv("POSTGRES_URL", "").strip()
    if not postgres_url:
        return HealthCheckResult("postgres", False, "POSTGRES_URL is not set")

    try:
        with psycopg.connect(postgres_url, connect_timeout=5) as connection:
            with connection.cursor() as cursor:
                cursor.execute("select 1")
                cursor.fetchone()
    except Exception as error:
        return HealthCheckResult("postgres", False, str(error))

    return HealthCheckResult("postgres", True, "connection ok")


def check_redis_health() -> HealthCheckResult:
    import redis

    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        return HealthCheckResult("redis", False, "REDIS_URL is not set")

    try:
        client = redis.Redis.from_url(redis_url, decode_responses=True)
        if client.ping() is not True:
            return HealthCheckResult("redis", False, "ping failed")
    except Exception as error:
        return HealthCheckResult("redis", False, str(error))

    return HealthCheckResult("redis", True, "ping ok")


def check_chroma_health() -> HealthCheckResult:
    from pathlib import Path

    from src.rag.vector_store import CHROMA_DIR, get_chroma_client

    try:
        Path(CHROMA_DIR).mkdir(parents=True, exist_ok=True)
        client = get_chroma_client()
        collection_name = f"healthcheck_{uuid4().hex[:16]}"
        client.create_collection(name=collection_name, metadata={"purpose": "healthcheck"})
        client.delete_collection(collection_name)
    except Exception as error:
        return HealthCheckResult("chroma", False, str(error))

    return HealthCheckResult("chroma", True, "embedded client ready")


def build_startup_health_report() -> dict[str, object]:
    checks = [
        check_postgres_health(),
        check_redis_health(),
        check_chroma_health(),
    ]
    warnings = get_startup_warnings()
    ok = all(check.ok for check in checks)
    return {
        "ok": ok,
        "checks": checks,
        "warnings": warnings,
    }


def format_startup_health_report(report: dict[str, object]) -> str:
    checks = report.get("checks", [])
    warnings = report.get("warnings", [])

    lines: list[str] = ["Runtime health:"]
    for check in checks:
        if isinstance(check, HealthCheckResult):
            status = "ok" if check.ok else "fail"
            lines.append(f"- {check.name}: {status} ({check.message})")

    if warnings:
        lines.append("Warnings:")
        for warning in warnings:
            lines.append(f"- {warning}")

    return "\n".join(lines)
