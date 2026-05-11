from typing import TypedDict


class SearchResult(TypedDict):
    title: str
    url: str
    snippet: str
    source_query: str


class Document(TypedDict):
    title: str
    url: str
    content: str
    source_query: str


class DocumentChunk(TypedDict):
    text: str
    source_title: str
    source_url: str
    source_query: str
    chunk_index: int


class RetrievedChunk(TypedDict):
    text: str
    source_title: str
    source_url: str
    source_query: str
    chunk_index: int
    score: float


class PlanItem(TypedDict):
    title: str
    intent: str
    query: str


class TaskSummary(TypedDict):
    title: str
    intent: str
    query: str
    summary: str


class ReviewResult(TypedDict):
    approved: bool
    score: int
    issues: list[str]
    suggestions: list[str]


class ResearchState(TypedDict):
    thread_id: str
    run_id: str
    user_query: str
    current_date: str
    search_queries: list[str]
    plan_items: list[PlanItem]
    search_results: list[SearchResult]
    documents: list[Document]
    document_chunks: list[DocumentChunk]
    retrieved_chunks: list[RetrievedChunk]
    retrieved_chunks_by_task: dict[str, list[RetrievedChunk]]
    task_summaries: list[TaskSummary]
    draft_report: str
    review_result: ReviewResult
    final_report: str
    iteration: int
    max_iterations: int
    errors: list[str]
