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


def _build_report_prompt(user_query: str, current_date: str, task_summaries_text: str) -> str:
    return f"""你是一个报告撰写专家。你的任务是整合所有子任务总结，生成一份结构化研究报告。

研究主题：{user_query}
当前日期：{current_date}

子任务总结：
{task_summaries_text}

请整合以上所有子任务总结，生成一份结构化 Markdown 研究报告。

报告应该包含：
1. **标题**：准确反映研究主题
2. **概述**：简要介绍研究主题、用户关注重点和报告结构（2-3 段）
3. **详细分析**：按照逻辑顺序组织各子任务发现，使用二级标题
4. **总结**：总结主要发现、趋势、机会和风险（1-2 段）
5. **参考文献**：整理所有来源 URL，尽量按主题或子任务分组

请确保：
1. 动态分析研究主题，识别用户明确强调的重点，并在报告中优先展开
2. 不要把任何固定领域当作默认重点；重点必须来自研究主题和子任务总结
3. 只能基于子任务总结中的证据写作，不要编造事实或来源
4. 消除重复信息，保留关键数据、名称、日期和对比结论
5. 保留来源引用，例如 [1]、[2]，并在参考文献中列出 URL
6. 使用自然、专业、适合简历项目展示的中文 Markdown
"""


def _fallback_report(user_query: str, task_summaries: list[TaskSummary]) -> str:
    summary_titles = "\n".join(f"- {summary['title']}" for summary in task_summaries) or "- 暂无子任务总结"
    return f"""# {user_query}

## 概述

报告生成阶段暂时失败。以下是已经完成的子任务总结列表，可用于排查 Writer Agent 的输入。

## 已完成的子任务总结

{summary_titles}

## 总结

当前 RAG 检索和任务总结链路已完成，但 Writer 未能生成正式报告。
"""


def writer_node(state: ResearchState) -> dict:
    """Generate the draft report from task summaries instead of raw chunks."""
    errors = list(state.get("errors", []))
    user_query = state["user_query"]
    task_summaries = state.get("task_summaries", [])
    iteration = state.get("iteration", 0) + 1

    task_summaries_text = _format_task_summaries(task_summaries)
    prompt = _build_report_prompt(user_query, state["current_date"], task_summaries_text)

    try:
        # Writer returns Markdown prose, not structured JSON.
        draft_report = generate_text(prompt, temperature=0.3, response_mime_type="text/plain")
    except Exception as error:
        errors.append(f"writer_error: {error}")
        draft_report = _fallback_report(user_query, task_summaries)

    return {"draft_report": draft_report.strip(), "iteration": iteration, "errors": errors}
