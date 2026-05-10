from src.llm.gemini import generate_text
from src.state import ResearchState, ReviewResult
from src.utils.json_utils import loads_llm_json


def _build_review_prompt(user_query: str, draft_report: str, task_summaries_text: str) -> str:
    return f"""You are a research report reviewer.
Your job is to evaluate whether the draft report is ready to publish.

Research topic: {user_query}

Task summaries:
{task_summaries_text}

Draft report:
{draft_report}

Review criteria:
1. Does the report answer the user query directly?
2. Is the structure clear and complete?
3. Is the report grounded in the task summaries?
4. Are there any obvious unsupported claims or weak transitions?
5. Does the report mention important evidence and references where needed?
6. Score the draft across these dimensions before making the final decision:
   - coverage
   - evidence grounding
   - unsupported inference risk
   - structure completeness
   - citation traceability

Return only valid JSON with this schema:
{{
  "approved": true or false,
  "score": 0-100,
  "issues": ["..."],
  "suggestions": ["..."]
}}

Rules:
1. Be strict but practical.
2. If the report is missing major sections, set approved to false.
3. If the report is usable but needs improvement, lower the score and list concrete suggestions.
4. If you reject the draft, put the main blocking reasons in issues.
5. If you approve the draft, still record any minor improvements in suggestions.
6. Do not output Markdown, code fences, or explanations.
"""


def _fallback_review_result() -> ReviewResult:
    return {
        "approved": False,
        "score": 0,
        "issues": ["Reviewer model call failed."],
        "suggestions": ["Try again after checking the Gemini response or prompt formatting."],
    }


def reviewer_node(state: ResearchState) -> dict:
    draft_report = state.get("draft_report", "")
    task_summaries = state.get("task_summaries", [])
    user_query = state["user_query"]

    task_summaries_text = "\n\n".join(
        f"## {summary['title']}\n\n{summary['summary']}" for summary in task_summaries
    ) or "No task summaries available."

    prompt = _build_review_prompt(user_query, draft_report, task_summaries_text)
    errors = list(state.get("errors", []))

    try:
        raw_text = generate_text(prompt, temperature=0.1, response_mime_type="application/json")
        review_data = loads_llm_json(raw_text)
        if not isinstance(review_data, dict):
            raise ValueError("Reviewer output must be a JSON object")

        approved = bool(review_data.get("approved", False))
        score = int(review_data.get("score", 0))
        issues = review_data.get("issues", [])
        suggestions = review_data.get("suggestions", [])

        if not isinstance(issues, list) or not all(isinstance(item, str) for item in issues):
            raise ValueError("Reviewer issues must be a list of strings")
        if not isinstance(suggestions, list) or not all(isinstance(item, str) for item in suggestions):
            raise ValueError("Reviewer suggestions must be a list of strings")

        review_result: ReviewResult = {
            "approved": approved,
            "score": max(0, min(100, score)),
            "issues": issues,
            "suggestions": suggestions,
        }
    except Exception as error:
        errors.append(f"reviewer_error: {error}")
        review_result = _fallback_review_result()

    if not review_result["approved"]:
        errors.append(
            f"review_rejected: score={review_result['score']}, issues={review_result['issues']}"
        )

    return {"review_result": review_result, "final_report": draft_report, "errors": errors}
