from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver

from src.llm.gemini import PROJECT_ROOT
from src.state import ResearchState


load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig")


def build_checkpoint_config(
    thread_id: str,
    *,
    run_id: str | None = None,
    user_query: str | None = None,
) -> dict[str, dict[str, str]]:
    configurable = {"thread_id": thread_id}
    if run_id:
        configurable["run_id"] = run_id
    if user_query:
        configurable["user_query"] = user_query
    return {"configurable": configurable}


def get_postgres_url() -> str:
    return os.getenv("POSTGRES_URL", "").strip()


def _read_field(value: object, field: str) -> object:
    if isinstance(value, dict):
        return value.get(field)
    return getattr(value, field, None)


@contextmanager
def open_postgres_checkpointer() -> Iterator[PostgresSaver | None]:
    postgres_url = get_postgres_url()
    if not postgres_url:
        yield None
        return

    with PostgresSaver.from_conn_string(postgres_url) as checkpointer:
        checkpointer.setup()
        yield checkpointer


def list_thread_checkpoints(thread_id: str, limit: int = 20) -> list[dict[str, object]]:
    with open_postgres_checkpointer() as checkpointer:
        if checkpointer is None:
            return []

        checkpoints: list[dict[str, object]] = []
        for checkpoint_tuple in checkpointer.list(build_checkpoint_config(thread_id), limit=limit):
            metadata = checkpoint_tuple.metadata
            checkpoints.append(
                {
                    "config": checkpoint_tuple.config,
                    "parent_config": checkpoint_tuple.parent_config,
                    "metadata": {
                        "source": _read_field(metadata, "source"),
                        "step": _read_field(metadata, "step"),
                        "parents": _read_field(metadata, "parents"),
                        "run_id": _read_field(metadata, "run_id"),
                        "user_query": _read_field(metadata, "user_query"),
                    },
                }
            )

        return checkpoints


def list_recent_runs(limit: int = 20) -> list[dict[str, object]]:
    """Return one recent checkpoint metadata record per run_id.

    LangGraph stores scalar configurable values in checkpoint metadata, so this
    gives Chainlit a lightweight run list without creating a custom table.
    """
    with open_postgres_checkpointer() as checkpointer:
        if checkpointer is None:
            return []

        runs: list[dict[str, object]] = []
        seen_run_ids: set[str] = set()
        checkpoint_limit = max(limit * 30, 100)

        for checkpoint_tuple in checkpointer.list(None, limit=checkpoint_limit):
            metadata = checkpoint_tuple.metadata
            run_id = str(_read_field(metadata, "run_id") or "")
            if not run_id or run_id in seen_run_ids:
                continue

            config = checkpoint_tuple.config or {}
            configurable = config.get("configurable", {}) if isinstance(config, dict) else {}

            seen_run_ids.add(run_id)
            runs.append(
                {
                    "thread_id": configurable.get("thread_id"),
                    "run_id": run_id,
                    "user_query": _read_field(metadata, "user_query"),
                    "checkpoint_id": configurable.get("checkpoint_id"),
                    "source": _read_field(metadata, "source"),
                    "step": _read_field(metadata, "step"),
                }
            )
            if len(runs) >= limit:
                break

        return runs


def load_run_state(thread_id: str, checkpoint_id: str) -> ResearchState | None:
    """Load the state snapshot stored at a specific checkpoint."""
    with open_postgres_checkpointer() as checkpointer:
        if checkpointer is None:
            return None

        checkpoint_tuple = checkpointer.get_tuple(
            {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": "",
                    "checkpoint_id": checkpoint_id,
                }
            }
        )
        if checkpoint_tuple is None:
            return None

        channel_values = checkpoint_tuple.checkpoint.get("channel_values", {})
        if not isinstance(channel_values, dict):
            return None
        return channel_values  # type: ignore[return-value]
