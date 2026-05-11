from __future__ import annotations

import asyncio
import sys
from uuid import uuid4

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import chainlit as cl

from src.runtime.checkpointing import list_recent_runs, load_run_state
from src.runtime.health import get_startup_warnings
from src.runtime.research_runner import build_report_display, stream_research


THREAD_SESSION_KEY = "thread_id"
RUN_SESSION_KEY = "run_id"
HISTORY_MESSAGE_KEY = "history_message"
OPEN_REPORT_MESSAGE_KEY = "open_report_message"
OPEN_REPORT_ID_KEY = "open_report_run_id"


def _history_actions(runs: list[dict[str, object]]) -> list[cl.Action]:
    actions: list[cl.Action] = []
    for index, run in enumerate(runs[:10], start=1):
        query = str(run.get("user_query") or "Untitled run").strip()
        label = f"Open {index}"
        actions.append(
            cl.Action(
                name="open_run_report",
                label=label,
                tooltip=query[:120],
                icon="file-text",
                payload={
                    "thread_id": run.get("thread_id"),
                    "run_id": run.get("run_id"),
                    "checkpoint_id": run.get("checkpoint_id"),
                },
            )
        )
    return actions


def _format_recent_runs(runs: list[dict[str, object]]) -> str:
    if not runs:
        return "No recent runs found."

    lines: list[str] = ["### Recent Runs"]
    for index, run in enumerate(runs[:10], start=1):
        query = str(run.get("user_query") or "Untitled run").strip()
        run_id = str(run.get("run_id") or "")
        short_run_id = run_id[:8] if run_id else "unknown"
        lines.append(f"{index}. {query}  \n   Run: `{short_run_id}`")
    return "\n".join(lines)


def _summarize_update(node_name: str, partial_state: dict[str, object]) -> str:
    if node_name == "planner":
        return f"Generated {len(partial_state.get('plan_items', []))} plan items."
    if node_name == "researcher":
        return (
            f"Search results: {len(partial_state.get('search_results', []))}; "
            f"documents: {len(partial_state.get('documents', []))}."
        )
    if node_name == "chunker":
        return f"Generated {len(partial_state.get('document_chunks', []))} chunks."
    if node_name == "retriever":
        return f"Retrieved {len(partial_state.get('retrieved_chunks', []))} chunks."
    if node_name == "summarizer":
        return f"Created {len(partial_state.get('task_summaries', []))} task summaries."
    if node_name == "writer":
        return "Draft report generated."
    if node_name == "reviewer":
        review = partial_state.get("review_result", {})
        if isinstance(review, dict):
            return f"Review score: {review.get('score', 0)}; approved: {review.get('approved', False)}."
        return "Review completed."
    return "Node updated."


def _step_output(node_name: str, partial_state: dict[str, object]) -> str:
    if node_name == "planner":
        return str(
            {
                "plan_items": len(partial_state.get("plan_items", [])),
                "search_queries": len(partial_state.get("search_queries", [])),
            }
        )
    if node_name == "researcher":
        return str(
            {
                "search_results": len(partial_state.get("search_results", [])),
                "documents": len(partial_state.get("documents", [])),
            }
        )
    if node_name == "chunker":
        return str({"document_chunks": len(partial_state.get("document_chunks", []))})
    if node_name == "retriever":
        return str(
            {
                "retrieved_chunks": len(partial_state.get("retrieved_chunks", [])),
                "tasks": len(partial_state.get("retrieved_chunks_by_task", {})),
            }
        )
    if node_name == "summarizer":
        return str({"task_summaries": len(partial_state.get("task_summaries", []))})
    if node_name == "writer":
        draft = str(partial_state.get("draft_report", "")).strip()
        return str({"draft_report_chars": len(draft)})
    if node_name == "reviewer":
        review = partial_state.get("review_result", {})
        if isinstance(review, dict):
            return str(
                {
                    "approved": review.get("approved", False),
                    "score": review.get("score", 0),
                    "issues": len(review.get("issues", [])),
                    "suggestions": len(review.get("suggestions", [])),
                }
            )
    return str({k: type(v).__name__ for k, v in partial_state.items()})


async def _show_recent_runs() -> None:
    runs = await cl.make_async(list_recent_runs)()
    content = _format_recent_runs(runs)
    actions = _history_actions(runs)
    existing = cl.user_session.get(HISTORY_MESSAGE_KEY)

    if existing is not None:
        await existing.remove()
        cl.user_session.set(HISTORY_MESSAGE_KEY, None)
        return

    message = cl.Message(content=content, actions=actions)
    await message.send()
    cl.user_session.set(HISTORY_MESSAGE_KEY, message)


@cl.action_callback("show_recent_runs")
async def show_recent_runs(action: cl.Action):
    await _show_recent_runs()


@cl.action_callback("open_run_report")
async def open_run_report(action: cl.Action):
    payload = action.payload or {}
    thread_id = str(payload.get("thread_id") or "")
    checkpoint_id = str(payload.get("checkpoint_id") or "")
    if not thread_id or not checkpoint_id:
        await cl.ErrorMessage(content="Cannot open this run: missing checkpoint metadata.").send()
        return

    existing = cl.user_session.get(OPEN_REPORT_MESSAGE_KEY)
    open_run_id = cl.user_session.get(OPEN_REPORT_ID_KEY)
    if existing is not None and open_run_id == str(payload.get("run_id") or ""):
        await existing.remove()
        cl.user_session.set(OPEN_REPORT_MESSAGE_KEY, None)
        cl.user_session.set(OPEN_REPORT_ID_KEY, "")
        return
    if existing is not None:
        await existing.remove()
        cl.user_session.set(OPEN_REPORT_MESSAGE_KEY, None)
        cl.user_session.set(OPEN_REPORT_ID_KEY, "")

    state = await cl.make_async(load_run_state)(thread_id, checkpoint_id)
    if state is None:
        await cl.ErrorMessage(content="Cannot open this run: checkpoint state was not found.").send()
        return

    display = build_report_display(state)
    parts: list[str] = [
        f"### Historical Report",
        f"Thread: `{display['thread_id']}`",
        f"Run: `{display['run_id']}`",
        "",
    ]
    if display["warning"]:
        parts.append(str(display["warning"]))
        parts.append("")
    parts.append(str(display["content"]))
    message = cl.Message(content="\n".join(parts))
    await message.send()
    cl.user_session.set(OPEN_REPORT_MESSAGE_KEY, message)
    cl.user_session.set(OPEN_REPORT_ID_KEY, str(payload.get("run_id") or ""))


@cl.on_chat_start
async def on_chat_start():
    thread_id = uuid4().hex
    cl.user_session.set(THREAD_SESSION_KEY, thread_id)
    cl.user_session.set(RUN_SESSION_KEY, "")
    cl.user_session.set(HISTORY_MESSAGE_KEY, None)
    cl.user_session.set(OPEN_REPORT_MESSAGE_KEY, None)
    cl.user_session.set(OPEN_REPORT_ID_KEY, "")

    startup_warnings = await cl.make_async(get_startup_warnings)()
    await cl.Message(
        content="Research assistant is ready. Enter a topic, or click below to view recent runs.",
        actions=[
            cl.Action(
                name="show_recent_runs",
                label="View History",
                tooltip="Show recent research runs",
                icon="history",
                payload={},
            )
        ],
    ).send()
    if startup_warnings:
        warning_lines = ["Runtime warnings:"] + [f"- {warning}" for warning in startup_warnings]
        await cl.Message(content="\n".join(warning_lines)).send()


@cl.on_message
async def on_message(message: cl.Message):
    thread_id = cl.user_session.get(THREAD_SESSION_KEY) or uuid4().hex
    run_id = uuid4().hex
    cl.user_session.set(THREAD_SESSION_KEY, thread_id)
    cl.user_session.set(RUN_SESSION_KEY, run_id)

    status = cl.Message(content=f"Researching: {message.content}")
    await status.send()

    run_step = cl.Step(
        name="research_run",
        type="run",
        metadata={"thread_id": thread_id, "run_id": run_id},
        default_open=False,
        auto_collapse=True,
    )
    await run_step.send()

    latest_state = None
    try:
        async for node_name, partial_state, state in stream_research(
            message.content,
            thread_id=thread_id,
            run_id=run_id,
        ):
            latest_state = state
            summary = _summarize_update(node_name, partial_state)
            step = cl.Step(
                name=node_name,
                type="run",
                parent_id=run_step.id,
                metadata={"thread_id": thread_id, "run_id": run_id},
                default_open=False,
                auto_collapse=True,
            )
            step.input = summary
            step.output = _step_output(node_name, partial_state)
            await step.send()

            status.content = f"Researching: {message.content}\n\n{summary}"
            await status.update()

        if latest_state is None:
            raise RuntimeError("stream_research produced no final state")

        display = build_report_display(latest_state)
        result_step = cl.Step(
            name="final_report",
            type="run",
            parent_id=run_step.id,
            metadata={"thread_id": thread_id, "run_id": run_id},
            default_open=True,
            auto_collapse=False,
        )
        result_step.input = f"approved={display['approved']}"
        result_step.output = str(display["review_result"])
        await result_step.send()

        parts: list[str] = []
        if display["warning"]:
            parts.append(str(display["warning"]))
            parts.append("")
        parts.append(str(display["content"]))
        await cl.Message(content="\n".join(parts)).send()
    except Exception as error:
        error_step = cl.Step(
            name="error",
            type="run",
            parent_id=run_step.id,
            metadata={"thread_id": thread_id, "run_id": run_id},
            default_open=True,
            auto_collapse=False,
        )
        error_step.is_error = True
        error_step.output = str(error)
        await error_step.send()
        await cl.ErrorMessage(content=f"Research failed: {error}").send()
