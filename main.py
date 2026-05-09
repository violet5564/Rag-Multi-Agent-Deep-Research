import sys
from datetime import date

from src.graph import build_graph


DEFAULT_QUERY = "Write a 2026 global AI agent industry report, focusing on open-source framework comparison."


def build_initial_state(user_query: str) -> dict:
    return {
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


def main():
    user_query = " ".join(sys.argv[1:]).strip() or DEFAULT_QUERY
    app = build_graph()
    final_state = app.invoke(build_initial_state(user_query))

    print("\n=== Plan Items ===")
    for item in final_state["plan_items"]:
        print(f"- {item['title']}")
        print(f"  intent: {item['intent']}")
        print(f"  query: {item['query']}")

    print("\n=== Search Results ===")
    for index, result in enumerate(final_state["search_results"], start=1):
        print(f"{index}. {result['title']}")
        print(f"   url: {result['url']}")
        print(f"   query: {result['source_query']}")

    print("\n=== Documents ===")
    print(f"Fetched documents: {len(final_state['documents'])}")
    for index, document in enumerate(final_state["documents"][:5], start=1):
        print(f"{index}. {document['title']}")
        print(f"   url: {document['url']}")
        print(f"   chars: {len(document['content'])}")

    print("\n=== Document Chunks ===")
    print(f"Generated chunks: {len(final_state['document_chunks'])}")
    for index, chunk in enumerate(final_state["document_chunks"][:5], start=1):
        print(f"{index}. {chunk['source_title']}")
        print(f"   url: {chunk['source_url']}")
        print(f"   chunk_index: {chunk['chunk_index']}")
        print(f"   chars: {len(chunk['text'])}")

    print("\n=== Retrieved Chunks ===")
    print(f"Retrieved chunks: {len(final_state['retrieved_chunks'])}")
    for index, chunk in enumerate(final_state["retrieved_chunks"][:5], start=1):
        preview = chunk["text"].replace("\n", " ")[:120]
        print(f"{index}. {chunk['source_title']}")
        print(f"   url: {chunk['source_url']}")
        print(f"   score: {chunk['score']:.3f}")
        print(f"   chunk_index: {chunk['chunk_index']}")
        print(f"   preview: {preview}...")

    if final_state.get("retrieved_chunks_by_task"):
        print("\n=== Retrieved Chunks by Task ===")
        for task_title, chunks in final_state["retrieved_chunks_by_task"].items():
            print(f"- {task_title}: {len(chunks)} chunks")

    print("\n=== Task Summaries ===")
    print(f"Task summaries: {len(final_state['task_summaries'])}")
    for index, summary in enumerate(final_state["task_summaries"][:5], start=1):
        preview = summary["summary"].replace("\n", " ")[:200]
        print(f"{index}. {summary['title']}")
        print(f"   query: {summary['query']}")
        print(f"   preview: {preview}...")

    if final_state["errors"]:
        print("\n=== Errors ===")
        for error in final_state["errors"]:
            print(f"- {error}")

    print("\n=== Review Result ===")
    print(final_state["review_result"])

    print("\n=== Iteration ===")
    print(f"{final_state['iteration']} / {final_state['max_iterations']}")

    print("\n=== Final Report ===")
    print(final_state["final_report"])


if __name__ == "__main__":
    main()
