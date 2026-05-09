from src.llm.gemini import generate_text
from src.state import PlanItem, ResearchState, RetrievedChunk, TaskSummary


MAX_CHUNKS_PER_TASK = 5
MAX_CHUNK_CHARS = 1200


def _score_chunk_for_task(chunk: RetrievedChunk, task: PlanItem) -> tuple[int, float]:
    """Rank chunks by direct task-query match first, then vector relevance score."""
    query_matches = chunk["source_query"] == task["query"]
    return (1 if query_matches else 0, chunk["score"])


def _select_chunks_for_task(task: PlanItem, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Choose a small evidence set so each summarization prompt stays focused."""
    ranked_chunks = sorted(
        chunks,
        key=lambda chunk: _score_chunk_for_task(chunk, task),
        reverse=True,
    )
    return ranked_chunks[:MAX_CHUNKS_PER_TASK]

# 把机器内部的 chunk 数据，整理成人类/LLM 好读的证据格式
def _format_evidence(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks with source IDs for citation-style summaries."""
    if not chunks:
        return "No retrieved evidence is available for this task."

    evidence_blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        text = chunk["text"].replace("\n", " ").strip()[:MAX_CHUNK_CHARS]
        evidence_blocks.append(
            f"""[{index}]
Title: {chunk['source_title']}
URL: {chunk['source_url']}
Relevance score: {chunk['score']:.3f}
Content: {text}"""
        )

    return "\n\n".join(evidence_blocks)


def _build_summary_prompt(task: PlanItem, evidence_text: str) -> str:
    return f"""你是一个任务总结专家。你的任务是总结 RAG 检索到的证据，提取关键信息。

任务标题：{task['title']}
任务意图：{task['intent']}
搜索查询：{task['query']}

检索证据：
{evidence_text}

请仔细阅读以上证据，提取关键信息，并以 Markdown 格式返回总结。

总结应该包含：
1. **核心观点**：证据中的核心观点和结论
2. **关键数据**：重要的数字、日期、名称、框架、公司、协议等
3. **来源引用**：为每个观点添加来源引用（使用 [1]、[2] 等标记）
4. **证据不足**：如果证据无法支持某个判断，请明确写出待进一步验证

请确保：
1. 只能基于给定证据总结，不要编造事实或来源
2. 总结简洁明了，避免冗余
3. 保留重要细节和数据
4. 使用 Markdown 格式（标题、列表、加粗等）
5. 在末尾添加“## 来源”，列出所有实际使用的 URL
"""


def _fallback_summary(task: PlanItem) -> str:
    return f"""## 核心观点

当前没有足够可用证据支持“{task['title']}”这一子任务的可靠总结。

## 关键数据

- 证据不足，待进一步检索和验证。

## 证据不足

- 未能从 retrieved chunks 中提取到足够信息。

## 来源

- 暂无可用来源。
"""


def summarizer_node(state: ResearchState) -> dict:
    """Summarize retrieved evidence into per-task research notes."""
    errors = list(state.get("errors", []))
    retrieved_chunks = state.get("retrieved_chunks", [])
    task_summaries: list[TaskSummary] = []

    for task in state.get("plan_items", []):
        selected_chunks = _select_chunks_for_task(task, retrieved_chunks)
        evidence_text = _format_evidence(selected_chunks)
        prompt = _build_summary_prompt(task, evidence_text)

        try:
            # Summaries are Markdown notes, so this call must not force JSON output.
            summary = generate_text(prompt, temperature=0.2, response_mime_type="text/plain")
        except Exception as error:
            errors.append(f"summarizer_error: task={task['title']!r}, error={error}")
            summary = _fallback_summary(task)

        task_summaries.append(
            {
                "title": task["title"],
                "intent": task["intent"],
                "query": task["query"],
                "summary": summary.strip(),
            }
        )

    return {"task_summaries": task_summaries, "errors": errors}
