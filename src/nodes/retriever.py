from src.rag.vector_store import add_chunks, query_chunks
from src.state import ResearchState, RetrievedChunk


USER_QUERY_TOP_K = 8
PLAN_QUERY_TOP_K = 3
MAX_RETRIEVED_CHUNKS = 15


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

    if not document_chunks:
        errors.append("retriever_no_document_chunks")
        return {"retrieved_chunks": [], "errors": errors}

    try:
        # Build a fresh vector index for the current research run.
        add_chunks(document_chunks)

        retrieved_chunks: list[RetrievedChunk] = []
        retrieved_chunks_by_task: dict[str, list[RetrievedChunk]] = {}

        # Retrieve evidence for the user's original high-level research question.
        retrieved_chunks.extend(query_chunks(state["user_query"], top_k=USER_QUERY_TOP_K))

        # Also retrieve evidence for each planner query to improve topic coverage.
        for task in state.get("plan_items", []):
            task_query = task["query"]
            task_chunks = query_chunks(task_query, top_k=PLAN_QUERY_TOP_K)
            retrieved_chunks.extend(task_chunks)
            retrieved_chunks_by_task[task["title"]] = task_chunks

        # Merge overlapping retrieval results and keep only the strongest evidence.
        deduplicated_chunks = _deduplicate_chunks(retrieved_chunks)
        return {
            "retrieved_chunks": deduplicated_chunks[:MAX_RETRIEVED_CHUNKS],
            "retrieved_chunks_by_task": retrieved_chunks_by_task,
            "errors": errors,
        }
    except Exception as error:
        # Retrieval depends on external embedding APIs and a local vector DB.
        # Record failures in state so the graph can continue instead of crashing.
        errors.append(f"retriever_error: {error}")
        return {"retrieved_chunks": [], "retrieved_chunks_by_task": {}, "errors": errors}
