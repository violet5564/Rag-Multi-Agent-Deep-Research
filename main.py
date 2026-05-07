import sys
from datetime import date

from src.graph import build_graph


DEFAULT_QUERY = "帮我写一份2026年全球 AI Agent 行业发展报告，重点对比各大公司的开源框架。"


def build_initial_state(user_query: str) -> dict:
    return {
        "user_query": user_query,
        "current_date": date.today().isoformat(),
        "search_queries": [],
        "plan_items": [],
        "search_results": [],
        "documents": [],
        "retrieved_chunks": [],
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

    print("\n=== Search Queries ===")
    for query in final_state["search_queries"]:
        print(f"- {query}")

    print("\n=== Plan Items ===")
    for item in final_state["plan_items"]:
        print(f"- {item['title']}")
        print(f"  intent: {item['intent']}")
        print(f"  query: {item['query']}")

    print("\n=== Review Result ===")
    print(final_state["review_result"])

    print("\n=== Final Report ===")
    print(final_state["final_report"])


if __name__ == "__main__":
    main()
