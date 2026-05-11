from __future__ import annotations

from contextlib import contextmanager

from src.runtime import checkpointing


def test_build_checkpoint_config_includes_optional_metadata():
    config = checkpointing.build_checkpoint_config("thread-1", run_id="run-1", user_query="topic")

    assert config == {
        "configurable": {
            "thread_id": "thread-1",
            "run_id": "run-1",
            "user_query": "topic",
        }
    }


def test_load_run_state_reads_channel_values(monkeypatch):
    class FakeCheckpointTuple:
        def __init__(self):
            self.checkpoint = {"channel_values": {"thread_id": "thread-1", "run_id": "run-1"}}

    class FakeCheckpointer:
        def get_tuple(self, *_args, **_kwargs):
            return FakeCheckpointTuple()

    @contextmanager
    def fake_open():
        yield FakeCheckpointer()

    monkeypatch.setattr(checkpointing, "open_postgres_checkpointer", fake_open)

    state = checkpointing.load_run_state("thread-1", "checkpoint-1")

    assert state == {"thread_id": "thread-1", "run_id": "run-1"}
