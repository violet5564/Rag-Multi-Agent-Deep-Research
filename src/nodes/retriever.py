import re

from src.rag.vector_store import add_chunks, query_chunks
from src.state import ResearchState, RetrievedChunk


USER_QUERY_TOP_K = 8
PLAN_QUERY_TOP_K = 3
MAX_RETRIEVED_CHUNKS = 15
FALLBACK_TOP_K = 5


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _lexical_score(query: str, chunk: dict) -> float:
    query_tokens = _tokenize(query)
    if not query_tokens:
        return 0.0

    chunk_text = " ".join(
        [
            str(chunk.get("text", "")),
            str(chunk.get("source_title", "")),
            str(chunk.get("source_query", "")),
        ]
    )
    chunk_tokens = _tokenize(chunk_text)
    if not chunk_tokens:
        return 0.0

    overlap = len(query_tokens & chunk_tokens)
    if overlap == 0:
        return 0.0
    return min(1.0, overlap / max(1, len(query_tokens)))


def _fallback_retrieve(query: str, document_chunks: list[dict], top_k: int) -> list[RetrievedChunk]:
    scored_chunks: list[RetrievedChunk] = []
    for chunk in document_chunks:
        score = _lexical_score(query, chunk)
        scored_chunks.append(
            {
                "text": chunk["text"],
                "source_title": chunk["source_title"],
                "source_url": chunk["source_url"],
                "source_query": chunk["source_query"],
                "chunk_index": chunk["chunk_index"],
                "score": score,
            }
        )

    scored_chunks.sort(key=lambda chunk: chunk["score"], reverse=True)
    selected = scored_chunks[:top_k]
    if selected:
        return selected
    return []


def _deduplicate_chunks(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Keep the best chunk for each source URL and chunk index pair."""
    chunks_by_key: dict[tuple[str, int], RetrievedChunk] = {}

    for chunk in chunks:
        # The same chunk can be retrieved by the user query and multiple planner queries.
        # Use its stable source identity as the deduplication key.
        key = (chunk["source_url"], chunk["chunk_index"])
        existing_chunk = chunks_by_key.get(key)

        # If a duplicate appears, keep the version with the higher relevance score.
        if existing_chunk is None or chunk["score"] > existing_chunk["score"]:
            chunks_by_key[key] = chunk

    return sorted(chunks_by_key.values(), key=lambda chunk: chunk["score"], reverse=True)


def retriever_node(state: ResearchState) -> dict:
    """Index document chunks in ChromaDB and retrieve the most relevant evidence."""
    errors = list(state.get("errors", []))
    document_chunks = state.get("document_chunks", [])
    run_id = state["run_id"]

    if not document_chunks:
        errors.append("retriever_no_document_chunks")
        return {"retrieved_chunks": [], "errors": errors}

    try:
        # Build a fresh vector index for the current research run.
        add_chunks(document_chunks, run_id=run_id)

        retrieved_chunks: list[RetrievedChunk] = []
        retrieved_chunks_by_task: dict[str, list[RetrievedChunk]] = {}

        # Retrieve evidence for the user's original high-level research question.
        retrieved_chunks.extend(query_chunks(state["user_query"], run_id=run_id, top_k=USER_QUERY_TOP_K))

        # Also retrieve evidence for each planner query to improve topic coverage.
        for task in state.get("plan_items", []):
            task_query = task["query"]
            task_chunks = query_chunks(task_query, run_id=run_id, top_k=PLAN_QUERY_TOP_K)
            retrieved_chunks.extend(task_chunks)
            retrieved_chunks_by_task[task["title"]] = task_chunks

        # Merge overlapping retrieval results and keep only the strongest evidence.
        deduplicated_chunks = _deduplicate_chunks(retrieved_chunks)
        if deduplicated_chunks:
            return {
                "retrieved_chunks": deduplicated_chunks[:MAX_RETRIEVED_CHUNKS],
                "retrieved_chunks_by_task": retrieved_chunks_by_task,
                "errors": errors,
            }

        errors.append("retriever_empty_vector_results")
    except Exception as error:
        # Retrieval depends on external embedding APIs and a local vector DB.
        # Record failures in state so the graph can continue instead of crashing.
        errors.append(f"retriever_embedding_error: {error}")

    # Fallback path: rank the already-fetched document chunks without embeddings.
    fallback_retrieved_chunks: list[RetrievedChunk] = []
    fallback_retrieved_chunks_by_task: dict[str, list[RetrievedChunk]] = {}

    user_fallback = _fallback_retrieve(state["user_query"], document_chunks, USER_QUERY_TOP_K)
    fallback_retrieved_chunks.extend(user_fallback)

    for task in state.get("plan_items", []):
        task_chunks = _fallback_retrieve(task["query"], document_chunks, PLAN_QUERY_TOP_K)
        fallback_retrieved_chunks.extend(task_chunks)
        fallback_retrieved_chunks_by_task[task["title"]] = task_chunks

    deduplicated_fallback_chunks = _deduplicate_chunks(fallback_retrieved_chunks)
    if deduplicated_fallback_chunks:
        errors.append("retriever_fallback_mode: lexical")
        return {
            "retrieved_chunks": deduplicated_fallback_chunks[:MAX_RETRIEVED_CHUNKS],
            "retrieved_chunks_by_task": fallback_retrieved_chunks_by_task,
            "errors": errors,
        }

    errors.append("retriever_fallback_empty")
    return {"retrieved_chunks": [], "retrieved_chunks_by_task": {}, "errors": errors}
