import json
import re
import sys
from datetime import date

from src.llm.gemini import generate_text
from src.state import PlanItem, ResearchState

# 把llm返回str解析为固定dict格式
def _parse_plan_items(raw_text: str) -> list[PlanItem]:
    """Parse and validate the LLM response into structured plan items.

    The model is expected to return a raw JSON array. This helper strips
    optional Markdown code fences, parses the JSON, and validates the schema.
    """
    cleaned_text = raw_text.strip()
    code_block_match = re.search(r"```(?:json)?\s*(.*?)```", cleaned_text, re.DOTALL | re.IGNORECASE)
    if code_block_match:
        cleaned_text = code_block_match.group(1).strip()

    data = json.loads(cleaned_text)
    if not isinstance(data, list):
        raise ValueError("Planner output must be a JSON list")

    plan_items: list[PlanItem] = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("Each plan item must be a JSON object")

        title = str(item.get("title", "")).strip()
        intent = str(item.get("intent", "")).strip()
        query = str(item.get("query", "")).strip()
        if not title or not intent or not query:
            raise ValueError("Each plan item must contain title, intent, and query")

        plan_items.append({"title": title, "intent": intent, "query": query})

    if not 3 <= len(plan_items) <= 5:
        raise ValueError("Planner must return 3 to 5 plan items")

    return plan_items


def _fallback_plan_items(user_query: str, current_date: str) -> list[PlanItem]:
    """Return a deterministic fallback plan when the LLM call fails.

    This keeps the workflow runnable during local development, offline work,
    or temporary API/network failures. It is not the final production behavior.
    """
    if "agent" in user_query.lower() or "智能体" in user_query:
        return [
            {
                "title": "AI agent industry landscape",
                "intent": "Understand the current market landscape, major players, and recent developments in AI agents.",
                "query": f"global AI agent industry landscape major companies {current_date}",
            },
            {
                "title": "Open-source agent framework comparison",
                "intent": "Compare mainstream open-source AI agent frameworks by features, architecture, and use cases.",
                "query": f"LangGraph CrewAI AutoGen OpenAI Agents SDK open source framework comparison {current_date}",
            },
            {
                "title": "Enterprise adoption and applications",
                "intent": "Research how companies apply AI agents in enterprise workflows and real products.",
                "query": f"enterprise AI agents use cases workflow automation applications {current_date}",
            },
            {
                "title": "Technology trends and future outlook",
                "intent": "Identify technical trends, limitations, risks, and future directions of AI agent systems.",
                "query": f"AI agent technology trends limitations future outlook {current_date}",
            },
        ]

    return [
        {
            "title": "Background and scope",
            "intent": "Understand the basic concept, scope, and background of the research topic.",
            "query": f"{user_query} background overview {current_date}",
        },
        {
            "title": "Key solutions and frameworks",
            "intent": "Identify important companies, tools, open-source projects, and representative solutions.",
            "query": f"{user_query} open source frameworks comparison {current_date}",
        },
        {
            "title": "Current status and trends",
            "intent": "Research the current state, applications, and future trends of the topic.",
            "query": f"{user_query} market trends applications {current_date}",
        },
    ]


def _build_planning_prompt(user_query: str, current_date: str) -> str:
    """Build the prompt used by the planning model.

    The prompt tells the model to produce 3-5 focused subtasks in JSON format.
    We keep it explicit because downstream nodes depend on a stable schema.
    """
    return f"""You are a research planning agent.
Your job is to break a research topic into 3 to 5 focused subtasks.

Research topic: {user_query}
Current date: {current_date}

Return only a JSON array. Each item must contain exactly these fields:
- title: a short and clear task title
- intent: what this subtask is trying to investigate
- query: a concise search engine query, preferably in English when the topic is technical or global

Planning requirements:
1. Cover the topic comprehensively with clear logic.
2. Usually include background, current technology status, practical applications, competitive landscape, and future trends.
3. If the topic involves multiple companies, products, or frameworks, include a comparison-oriented subtask.
4. Keep the number of subtasks between 3 and 5.
5. Search queries should use 4 to 10 keywords, not full sentences.
6. Prefer concrete entities and keywords such as LangGraph, CrewAI, AutoGen, agent frameworks, agentic AI, open source.
7. Do not force every query to include a year; use latest, current, or recent when that improves recall.
8. Avoid vague report-style phrases such as market impact, future outlook, and global landscape unless necessary.
9. Do not include explanations, markdown, or comments. Return only valid JSON.

Example output format:
[
  {{
    "title": "Basic background",
    "intent": "Understand the definition, scope, and recent development of the topic.",
    "query": "agentic AI overview latest developments"
  }}
]
"""


def planner_node(state: ResearchState) -> dict:
    """Planner node for the workflow.

    Input:
        - user_query: the original user request
        - current_date: used to make search queries current

    Output:
        - plan_items: structured subtasks for the research stage
        - search_queries: extracted query strings for convenience
        - errors: any LLM / parsing errors encountered during planning
    """
    user_query = state["user_query"]
    current_date = state["current_date"]
    prompt = _build_planning_prompt(user_query, current_date)
    errors = list(state.get("errors", []))

    try:
        # Prefer the LLM-generated plan when the API call succeeds.
        raw_text = generate_text(prompt)
        plan_items = _parse_plan_items(raw_text)
    except Exception as error:
        # Fall back to a deterministic plan so the rest of the workflow can still run.
        errors.append(f"planner_llm_error: {error}")
        plan_items = _fallback_plan_items(user_query, current_date)

    search_queries = [item["query"] for item in plan_items]
    return {"plan_items": plan_items, "search_queries": search_queries, "errors": errors}


def main():
    user_query = " ".join(sys.argv[1:]).strip()
    if not user_query:
        user_query = "帮我写一份2026年全球 AI Agent 行业发展报告，重点对比各大公司的开源框架。"

    result = planner_node(
        {
            "user_query": user_query,
            "current_date": date.today().isoformat(),
            "search_queries": [],
            "plan_items": [],
            "search_results": [],
            "documents": [],
            "retrieved_chunks": [],
            "draft_report": "",
            "review_result": {"approved": False, "score": 0, "issues": [], "suggestions": []},
            "final_report": "",
            "iteration": 0,
            "max_iterations": 2,
            "errors": [],
        }
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
