from __future__ import annotations

from contextlib import contextmanager

import src.runtime.research_runner as research_runner


def test_build_initial_state_sets_required_fields():
    state = research_runner.build_initial_state("hello", thread_id="thread-1", run_id="run-1")

    assert state["thread_id"] == "thread-1"
    assert state["run_id"] == "run-1"
    assert state["user_query"] == "hello"
    assert state["plan_items"] == []
    assert state["review_result"]["approved"] is False
    assert state["max_iterations"] == 2


def test_build_report_display_prefers_final_report_when_approved():
    state = research_runner.build_initial_state("hello", thread_id="thread-1", run_id="run-1")
    state["draft_report"] = "draft"
    state["final_report"] = "final"
    state["review_result"] = {"approved": True, "score": 90, "issues": [], "suggestions": []}

    display = research_runner.build_report_display(state)

    assert display["content"] == "final"
    assert display["approved"] is True
    assert display["warning"] == ""


def test_run_research_wires_graph_and_checkpoint_config(monkeypatch):
    captured: dict[str, object] = {}

    class FakeApp:
        def invoke(self, initial_state, config):
            captured["initial_state"] = initial_state
            captured["config"] = config
            return initial_state

    @contextmanager
    def fake_checkpointer():
        yield "fake-checkpointer"

    monkeypatch.setattr(research_runner, "open_postgres_checkpointer", fake_checkpointer)
    monkeypatch.setattr(research_runner, "build_graph", lambda checkpointer=None: FakeApp())

    final_state = research_runner.run_research("topic", thread_id="thread-1", run_id="run-1")

    assert final_state["thread_id"] == "thread-1"
    assert final_state["run_id"] == "run-1"
    assert captured["config"] == {
        "configurable": {
            "thread_id": "thread-1",
            "run_id": "run-1",
            "user_query": "topic",
        }
    }
