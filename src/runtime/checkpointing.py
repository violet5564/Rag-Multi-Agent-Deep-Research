from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver

from src.llm.gemini import PROJECT_ROOT


load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig")


def build_checkpoint_config(thread_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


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
                    },
                }
            )

        return checkpoints
