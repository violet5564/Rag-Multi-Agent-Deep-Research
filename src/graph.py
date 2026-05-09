from langgraph.graph import END, START, StateGraph

from src.nodes.chunker import chunker_node
from src.nodes.planner import planner_node
from src.nodes.researcher import researcher_node
from src.nodes.retriever import retriever_node
from src.nodes.reviewer import reviewer_node
from src.nodes.summarizer import summarizer_node
from src.nodes.writer import writer_node
from src.state import ResearchState


def build_graph():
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
    graph_builder.add_edge("reviewer", END)

    return graph_builder.compile()
