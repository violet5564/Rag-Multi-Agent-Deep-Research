from src.state import ResearchState, ReviewResult


def reviewer_node(state: ResearchState) -> dict:
    draft_report = state["draft_report"]

    review_result: ReviewResult = {
        "approved": True,
        "score": 80,
        "issues": [],
        "suggestions": ["下一阶段接入真实搜索结果，让报告有外部证据支撑。"],
    }

    return {
        "review_result": review_result,
        "final_report": draft_report,
    }
