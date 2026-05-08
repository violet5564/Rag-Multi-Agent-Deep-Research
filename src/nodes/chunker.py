from src.state import DocumentChunk, ResearchState
from src.tools.splitter import split_text


CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def chunker_node(state: ResearchState) -> dict:
    """Convert fetched documents into source-aware text chunks."""
    document_chunks: list[DocumentChunk] = []

    for document in state["documents"]:
        chunks = split_text(
            document["content"],
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )

        for chunk_index, chunk_text in enumerate(chunks):
            document_chunks.append(
                {
                    "text": chunk_text,
                    "source_title": document["title"],
                    "source_url": document["url"],
                    "source_query": document["source_query"],
                    "chunk_index": chunk_index,
                }
            )

    return {"document_chunks": document_chunks}
