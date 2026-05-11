from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date
from uuid import uuid4

from src.graph import build_graph
from src.runtime.checkpointing import build_checkpoint_config, open_postgres_checkpointer
from src.state import ResearchState


DEFAULT_QUERY = "Write a 2026 global AI agent industry report, focusing on open-source framework comparison."
NON_APPROVAL_WARNING = "⚠️ 本报告未通过系统严格审核，证据来源可能存在缺失，仅供参考。"
EMPTY_REPORT_MESSAGE = "报告生成失败：当前没有可展示的报告内容。"


def build_report_display(final_state: ResearchState) -> dict[str, object]:
    review_result = final_state.get("review_result", {})
    approved = bool(review_result.get("approved", False))
    draft_report = str(final_state.get("draft_report", "")).strip()
    final_report = str(final_state.get("final_report", "")).strip()

    if approved and final_report:
        content = final_report
    elif draft_report:
        content = draft_report
    elif final_report:
        content = final_report
    else:
        content = EMPTY_REPORT_MESSAGE

    warning = "" if approved else NON_APPROVAL_WARNING
    return {
        "content": content,
        "approved": approved,
        "warning": warning,
        "review_result": review_result,
        "thread_id": final_state.get("thread_id", ""),
        "run_id": final_state.get("run_id", ""),
    }


def build_initial_state(
    user_query: str,
    thread_id: str | None = None,
    run_id: str | None = None,
) -> ResearchState:
    resolved_thread_id = thread_id or uuid4().hex
    resolved_run_id = run_id or uuid4().hex
    return {
        "thread_id": resolved_thread_id,
        "run_id": resolved_run_id,
        "user_query": user_query,
        "current_date": date.today().isoformat(),
        "search_queries": [],
        "plan_items": [],
        "search_results": [],
        "documents": [],
        "document_chunks": [],
        "retrieved_chunks": [],
        "retrieved_chunks_by_task": {},
        "task_summaries": [],
        "draft_report": "",
        "review_result": {
            "approved": False,
            "score": 0,
            "issues": [],
            "suggestions": [],
        },
        "final_report": "",
        "iteration": 0,
        "max_iterations": 2,
        "errors": [],
    }


def run_research(
    user_query: str,
    *,
    thread_id: str | None = None,
    run_id: str | None = None,
) -> ResearchState:
    initial_state = build_initial_state(user_query, thread_id=thread_id, run_id=run_id)
    config = build_checkpoint_config(
        initial_state["thread_id"],
        run_id=initial_state["run_id"],
        user_query=user_query,
    )

    with open_postgres_checkpointer() as checkpointer:
        app = build_graph(checkpointer=checkpointer)
        return app.invoke(initial_state, config=config)


async def stream_research(
    user_query: str,
    *,
    thread_id: str | None = None,
    run_id: str | None = None,
) -> AsyncIterator[tuple[str, dict[str, object], ResearchState]]:
    """Stream graph updates as (node_name, partial_state) tuples.

    This is used by Chainlit to render one step per LangGraph node while keeping
    the CLI/smoke test path unchanged.
    """
    initial_state = build_initial_state(user_query, thread_id=thread_id, run_id=run_id)
    config = build_checkpoint_config(
        initial_state["thread_id"],
        run_id=initial_state["run_id"],
        user_query=user_query,
    )

    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    from src.runtime.checkpointing import get_postgres_url

    postgres_url = get_postgres_url()
    latest_state = initial_state.copy()

    if not postgres_url:
        app = build_graph(checkpointer=None)
        async for chunk in app.astream(initial_state, config=config, stream_mode="updates"):
            if isinstance(chunk, dict) and chunk:
                node_name, partial_state = next(iter(chunk.items()))
                if isinstance(partial_state, dict):
                    latest_state = {**latest_state, **partial_state}
                    yield node_name, partial_state, latest_state
        return

    async with AsyncPostgresSaver.from_conn_string(postgres_url) as checkpointer:
        await checkpointer.setup()
        app = build_graph(checkpointer=checkpointer)
        async for chunk in app.astream(initial_state, config=config, stream_mode="updates"):
            if isinstance(chunk, dict) and chunk:
                node_name, partial_state = next(iter(chunk.items()))
                if isinstance(partial_state, dict):
                    latest_state = {**latest_state, **partial_state}
                    yield node_name, partial_state, latest_state


def format_run_summary(final_state: ResearchState) -> str:
    display = build_report_display(final_state)
    lines: list[str] = []

    lines.append("=== Plan Items ===")
    for item in final_state["plan_items"]:
        lines.append(f"- {item['title']}")
        lines.append(f"  intent: {item['intent']}")
        lines.append(f"  query: {item['query']}")

    lines.append("")
    lines.append("=== Search Results ===")
    for index, result in enumerate(final_state["search_results"], start=1):
        lines.append(f"{index}. {result['title']}")
        lines.append(f"   url: {result['url']}")
        lines.append(f"   query: {result['source_query']}")

    lines.append("")
    lines.append("=== Documents ===")
    lines.append(f"Fetched documents: {len(final_state['documents'])}")
    for index, document in enumerate(final_state["documents"][:5], start=1):
        lines.append(f"{index}. {document['title']}")
        lines.append(f"   url: {document['url']}")
        lines.append(f"   chars: {len(document['content'])}")

    lines.append("")
    lines.append("=== Document Chunks ===")
    lines.append(f"Generated chunks: {len(final_state['document_chunks'])}")
    for index, chunk in enumerate(final_state["document_chunks"][:5], start=1):
        lines.append(f"{index}. {chunk['source_title']}")
        lines.append(f"   url: {chunk['source_url']}")
        lines.append(f"   chunk_index: {chunk['chunk_index']}")
        lines.append(f"   chars: {len(chunk['text'])}")

    lines.append("")
    lines.append("=== Retrieved Chunks ===")
    lines.append(f"Retrieved chunks: {len(final_state['retrieved_chunks'])}")
    for index, chunk in enumerate(final_state["retrieved_chunks"][:5], start=1):
        preview = chunk["text"].replace("\n", " ")[:120]
        lines.append(f"{index}. {chunk['source_title']}")
        lines.append(f"   url: {chunk['source_url']}")
        lines.append(f"   score: {chunk['score']:.3f}")
        lines.append(f"   chunk_index: {chunk['chunk_index']}")
        lines.append(f"   preview: {preview}...")

    if final_state.get("retrieved_chunks_by_task"):
        lines.append("")
        lines.append("=== Retrieved Chunks by Task ===")
        for task_title, chunks in final_state["retrieved_chunks_by_task"].items():
            lines.append(f"- {task_title}: {len(chunks)} chunks")

    lines.append("")
    lines.append("=== Task Summaries ===")
    lines.append(f"Task summaries: {len(final_state['task_summaries'])}")
    for index, summary in enumerate(final_state["task_summaries"][:5], start=1):
        preview = summary["summary"].replace("\n", " ")[:200]
        lines.append(f"{index}. {summary['title']}")
        lines.append(f"   query: {summary['query']}")
        lines.append(f"   preview: {preview}...")

    if final_state["errors"]:
        lines.append("")
        lines.append("=== Errors ===")
        for error in final_state["errors"]:
            lines.append(f"- {error}")

    lines.append("")
    lines.append("=== Report ===")
    if display["warning"]:
        lines.append(str(display["warning"]))
        lines.append("")
    lines.append(str(display["content"]))

    lines.append("")
    lines.append("=== Review Result ===")
    lines.append(str(display["review_result"]))

    lines.append("")
    lines.append("=== Iteration ===")
    lines.append(f"{final_state['iteration']} / {final_state['max_iterations']}")

    return "\n".join(lines)
