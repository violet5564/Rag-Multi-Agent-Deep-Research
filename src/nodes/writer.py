from src.state import ResearchState


def writer_node(state: ResearchState) -> dict:
    user_query = state["user_query"]
    search_queries = state["search_queries"]
    iteration = state.get("iteration", 0) + 1

    query_list = "\n".join(f"- {query}" for query in search_queries)
    draft_report = f"""# 调研报告初稿

## 用户问题

{user_query}

## Planner 生成的调研方向

{query_list}

## 初步结论

这是第 {iteration} 版模拟报告。当前阶段还没有接入真实搜索和 RAG，Writer 先根据 Planner 的搜索方向生成占位报告。
"""

    return {"draft_report": draft_report, "iteration": iteration}
