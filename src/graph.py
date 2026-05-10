from langgraph.graph import END, START, StateGraph

from src.nodes.chunker import chunker_node
from src.nodes.planner import planner_node
from src.nodes.researcher import researcher_node
from src.nodes.retriever import retriever_node
from src.nodes.reviewer import reviewer_node
from src.nodes.summarizer import summarizer_node
from src.nodes.writer import writer_node
from src.state import ResearchState


def build_graph(checkpointer=None):
    graph_builder = StateGraph(ResearchState)

    graph_builder.add_node("planner", planner_node)
    graph_builder.add_node("researcher", researcher_node)
    graph_builder.add_node("chunker", chunker_node)
    graph_builder.add_node("retriever", retriever_node)
    graph_builder.add_node("summarizer", summarizer_node)
    graph_builder.add_node("writer", writer_node)
    graph_builder.add_node("reviewer", reviewer_node)

    graph_builder.add_edge(START, "planner")
    graph_builder.add_edge("planner", "researcher")
    graph_builder.add_edge("researcher", "chunker")
    graph_builder.add_edge("chunker", "retriever")
    graph_builder.add_edge("retriever", "summarizer")
    graph_builder.add_edge("summarizer", "writer")
    graph_builder.add_edge("writer", "reviewer")

    def route_after_review(state: ResearchState) -> str:
        review_result = state.get("review_result", {})
        iteration = state.get("iteration", 0)
        max_iterations = state.get("max_iterations", 2)

        if review_result.get("approved", False):
            return END
        if iteration >= max_iterations:
            return END
        return "writer"

    graph_builder.add_conditional_edges("reviewer", route_after_review)

    return graph_builder.compile(checkpointer=checkpointer)
