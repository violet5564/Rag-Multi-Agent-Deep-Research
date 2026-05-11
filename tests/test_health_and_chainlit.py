from __future__ import annotations

import importlib

from src.runtime import health


def test_startup_warnings_include_missing_api_keys(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setenv("SEARCH_API", "tavily")

    warnings = health.get_startup_warnings()

    assert "Missing optional API key: GEMINI_API_KEY" in warnings
    assert "Missing optional API key: TAVILY_API_KEY" in warnings


def test_chainlit_app_is_importable():
    module = importlib.import_module("chainlit_app")

    assert hasattr(module, "on_message")
    assert hasattr(module, "on_chat_start")
