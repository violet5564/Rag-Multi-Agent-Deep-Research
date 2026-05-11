from pathlib import Path

from src.llm.gemini import PROJECT_ROOT
from src.llm.gemini import generate_text
from src.state import ResearchState, TaskSummary


def _format_task_summaries(task_summaries: list[TaskSummary]) -> str:
    if not task_summaries:
        return "No task summaries are available."

    blocks: list[str] = []
    for index, task_summary in enumerate(task_summaries, start=1):
        blocks.append(
            f"""## Task {index}: {task_summary['title']}

Intent: {task_summary['intent']}
Query: {task_summary['query']}

{task_summary['summary']}"""
        )

    return "\n\n".join(blocks)


def _format_task_reference_map(task_summaries: list[TaskSummary]) -> str:
    """Extract URL-like lines from task summaries so the final report stays traceable."""
    if not task_summaries:
        return "No task references are available."

    blocks: list[str] = []
    for index, task_summary in enumerate(task_summaries, start=1):
        urls: list[str] = []
        for line in task_summary["summary"].splitlines():
            stripped_line = line.strip()
            if stripped_line.startswith("http://") or stripped_line.startswith("https://"):
                urls.append(stripped_line)

        if urls:
            reference_text = "\n".join(f"- {url}" for url in urls)
        else:
            reference_text = "- No explicit URLs captured in this task summary."

        blocks.append(
            f"""### Task {index}: {task_summary['title']}

{reference_text}"""
        )

    return "\n\n".join(blocks)


def _build_report_prompt(
    user_query: str,
    current_date: str,
    task_summaries_text: str,
    task_reference_map: str,
    review_feedback: str | None = None,
) -> str:
    review_section = f"\nReviewer feedback:\n{review_feedback}\n" if review_feedback else ""
    return f"""You are a report-writing expert.
Your task is to synthesize all task summaries into one structured research report.

Research topic: {user_query}
Current date: {current_date}
{review_section}
Task summaries:
{task_summaries_text}

Task reference map:
{task_reference_map}

Write a Markdown report with:
1. A title that matches the research topic.
2. An overview that explains the scope and what the report covers.
3. Detailed analysis sections organized logically from the task summaries.
4. A conclusion that highlights the main findings, risks, and opportunities.
5. References that list the URLs used, grouped by task when possible.

Requirements:
1. Adapt the report to the user query dynamically; do not assume a fixed domain or topic.
2. Prioritize the points emphasized by the user query and task summaries.
3. Remove repetition and keep the report readable.
4. Preserve factual grounding from the task summaries; do not invent new sources or facts.
5. Keep citation markers like [1], [2] when the summaries already include them.
6. Use professional Markdown suitable for a research report.
"""


def _fallback_report(user_query: str, task_summaries: list[TaskSummary]) -> str:
    summary_titles = "\n".join(f"- {summary['title']}" for summary in task_summaries) or "- No task summaries available"
    return f"""# {user_query}

## Overview

Report generation failed during this iteration. The following task summaries are available for debugging.

## Completed Tasks

{summary_titles}

## Conclusion

The retrieval and summarization pipeline is in place, but the report writer could not produce a final draft."""


def _save_report(report: str, user_query: str, thread_id: str, run_id: str) -> None:
    """Persist the latest report under the current run scope."""
    output_dir = PROJECT_ROOT / "outputs" / "runs" / thread_id / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "final_report.md"
    output_path.write_text(
        f"# Research Report\n\n<!-- Thread ID: {thread_id} -->\n<!-- Run ID: {run_id} -->\n<!-- Query: {user_query} -->\n\n{report}\n",
        encoding="utf-8",
    )


def writer_node(state: ResearchState) -> dict:
    """Generate the draft report from task summaries instead of raw chunks."""
    errors = list(state.get("errors", []))
    user_query = state["user_query"]
    thread_id = state["thread_id"]
    run_id = state["run_id"]
    task_summaries = state.get("task_summaries", [])
    iteration = state.get("iteration", 0) + 1
    review_result = state.get("review_result", {})

    task_summaries_text = _format_task_summaries(task_summaries)
    task_reference_map = _format_task_reference_map(task_summaries)
    review_feedback = None
    if review_result:
        review_feedback = (
            f"approved={review_result.get('approved')}, "
            f"score={review_result.get('score')}, "
            f"issues={review_result.get('issues', [])}, "
            f"suggestions={review_result.get('suggestions', [])}"
        )

    prompt = _build_report_prompt(
        user_query,
        state["current_date"],
        task_summaries_text,
        task_reference_map,
        review_feedback=review_feedback,
    )

    try:
        # Writer returns Markdown prose, not structured JSON.
        draft_report = generate_text(prompt, temperature=0.3, response_mime_type="text/plain")
    except Exception as error:
        errors.append(f"writer_error: {error}")
        draft_report = _fallback_report(user_query, task_summaries)

    draft_report = draft_report.strip()
    try:
        _save_report(draft_report, user_query, thread_id, run_id)
    except Exception as error:
        errors.append(f"writer_save_error: {error}")

    return {"draft_report": draft_report, "iteration": iteration, "errors": errors}
