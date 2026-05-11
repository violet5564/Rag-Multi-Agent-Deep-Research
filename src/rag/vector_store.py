import hashlib
from pathlib import Path

import chromadb

from src.llm.gemini import PROJECT_ROOT
from src.rag.embeddings import embed_query, embed_texts
from src.state import DocumentChunk, RetrievedChunk

# 工作流
# documents
#   -> chunker 切成 document_chunks
#   -> add_chunks()
#       -> embed_texts()
#       -> 存入 ChromaDB
#   -> query_chunks(query)
#       -> embed_query()
#       -> Chroma 相似度检索
#       -> 返回 retrieved_chunks


CHROMA_DIR = PROJECT_ROOT / ".chroma"
COLLECTION_PREFIX = "deep_research_chunks"


def get_chroma_client() -> chromadb.PersistentClient:
    """Create a local persistent ChromaDB client."""
    # PersistentClient stores the vector DB on disk, so later nodes can query it.
    Path(CHROMA_DIR).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def _get_client() -> chromadb.PersistentClient:
    return get_chroma_client()


def build_collection_name(run_id: str) -> str:
    safe_run_id = "".join(char for char in run_id.strip().lower() if char.isalnum())
    if not safe_run_id:
        raise ValueError("run_id is required for Chroma collection isolation")
    return f"{COLLECTION_PREFIX}__{safe_run_id[:32]}"


def reset_collection(run_id: str):
    """Recreate only the Chroma collection for the current run."""
    client = _get_client()
    collection_name = build_collection_name(run_id)
    try:
        client.delete_collection(collection_name)
    except Exception:
        # Chroma raises if this run collection does not exist yet; first runs are fine.
        pass

    return client.create_collection(
        name=collection_name,
        # Chroma returns cosine distance, so smaller distance means higher similarity.
        metadata={"hnsw:space": "cosine"},
    )


def _chunk_id(chunk: DocumentChunk) -> str:
    # Use a stable ID so the same URL and chunk index map to the same vector record.
    url_hash = hashlib.sha1(chunk["source_url"].encode("utf-8")).hexdigest()[:16]
    return f"{url_hash}_{chunk['chunk_index']}"


def add_chunks(chunks: list[DocumentChunk], *, run_id: str) -> int:
    """Embed and store document chunks in ChromaDB."""
    if not chunks:
        reset_collection(run_id)
        return 0

    collection = reset_collection(run_id)
    texts = [chunk["text"] for chunk in chunks]

    # Convert chunk text into vectors with the configured Gemini embedding model.
    embeddings = embed_texts(texts)

    # Store text, vector, and source metadata together so retrieval can cite sources.
    collection.add(
        ids=[_chunk_id(chunk) for chunk in chunks],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "source_title": chunk["source_title"],
                "source_url": chunk["source_url"],
                "source_query": chunk["source_query"],
                "chunk_index": chunk["chunk_index"],
            }
            for chunk in chunks
        ],
    )
    return len(chunks)


def _distance_to_score(distance: float) -> float:
    # With cosine distance, 0 is most similar. Convert it to a friendlier 0-1 score.
    return max(0.0, min(1.0, 1.0 - distance))


def query_chunks(query: str, *, run_id: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Retrieve chunks related to a query from ChromaDB."""
    if not query.strip() or top_k <= 0:
        return []

    client = _get_client()
    collection = client.get_collection(build_collection_name(run_id))

    # Embed the query into the same vector space as the stored document chunks.
    results = collection.query(
        query_embeddings=[embed_query(query)],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    retrieved_chunks: list[RetrievedChunk] = []
    for text, metadata, distance in zip(documents, metadatas, distances):
        metadata = metadata or {}

        # Normalize Chroma's raw response into the ResearchState RetrievedChunk shape.
        retrieved_chunks.append(
            {
                "text": text,
                "source_title": str(metadata.get("source_title", "")),
                "source_url": str(metadata.get("source_url", "")),
                "source_query": str(metadata.get("source_query", "")),
                "chunk_index": int(metadata.get("chunk_index", 0)),
                "score": _distance_to_score(float(distance)),
            }
        )

    return retrieved_chunks
