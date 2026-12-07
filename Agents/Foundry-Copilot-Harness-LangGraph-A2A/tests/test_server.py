"""Offline tests of agent/server.py and agent/graph.py: the real Starlette app, a2a-sdk request handler, bearer-key
middleware and LangGraph graph, with a scripted chat model and a stubbed rates API instead of Azure OpenAI and the
network."""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import uuid
from pathlib import Path


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def _running_under_pytest() -> bool:
    return bool(os.environ.get("PYTEST_VERSION")) or any("pytest" in a.lower() for a in sys.argv[:2])


_AGENT_DEPS = (
    "pytest",
    "a2a",
    "langgraph",
    "langchain_core",
    "langchain_openai",
    "azure.identity",
    "httpx",
    "pydantic",
    "starlette",
)
_MISSING_DEPS = [m for m in _AGENT_DEPS if not _has_module(m)]

if _MISSING_DEPS:
    if _running_under_pytest():
        import pytest as _pytest

        _pytest.skip(
            f"agent server test dependencies not installed: {', '.join(_MISSING_DEPS)}",
            allow_module_level=True,
        )
else:
    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

    import graph  # noqa: E402
    import server  # noqa: E402
    from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # noqa: E402
    from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
    from pydantic import Field  # noqa: E402
    from starlette.testclient import TestClient  # noqa: E402

    KEY = "test-key"
    PUBLIC_URL = "https://fxdesk.example.invalid"
    RATES = {"amount": 1.0, "base": "EUR", "date": "2026-11-27", "rates": {"USD": 1.0957, "CNY": 7.2912}}
    ANSWER = ("EUR 1,200,000 converts to USD 1,314,840.00 and CNY 8,749,440.00 at the ECB reference rate. "
              "The rate date is 2026-11-27. Source: European Central Bank reference rate.")


    class ScriptedModel(BaseChatModel):
        """Returns the scripted replies in order and keeps the messages of every call."""

        replies: list = Field(default_factory=list)
        calls: list = Field(default_factory=list)

        @property
        def _llm_type(self) -> str:
            return "scripted"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
            self.calls.append(list(messages))
            return ChatResult(generations=[ChatGeneration(message=self.replies.pop(0))])


    def convert_then_answer() -> list[AIMessage]:
        call = {"name": "convert_amount", "args": {"amount": 1200000, "base": "EUR", "quotes": ["USD", "CNY"]},
                "id": f"call_{uuid.uuid4().hex[:8]}", "type": "tool_call"}
        return [AIMessage(content="", tool_calls=[call]), AIMessage(content=ANSWER)]


    class RatesResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return RATES


    @pytest.fixture
    def app(monkeypatch):
        requests: list[tuple[str, dict]] = []

        def fake_get(url, params=None, timeout=None):
            requests.append((url, params))
            return RatesResponse()

        model = ScriptedModel(replies=convert_then_answer() + convert_then_answer())
        monkeypatch.setenv("A2A_API_KEY", KEY)
        monkeypatch.setenv("A2A_PUBLIC_URL", PUBLIC_URL)
        monkeypatch.setattr(graph.httpx, "get", fake_get)
        monkeypatch.setattr(server, "build_graph", lambda: graph.build_graph(model=model))
        with TestClient(server.build_app()) as client:
            yield client, model, requests


    def send(client, text: str, context_id: str, key: str | None = KEY):
        headers = {"A2A-Version": "1.0"} | ({"Authorization": f"Bearer {key}"} if key else {})
        body = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "SendMessage",
                "params": {"message": {"messageId": str(uuid.uuid4()), "contextId": context_id, "role": "ROLE_USER",
                                       "parts": [{"text": text}]}}}
        return client.post("/", json=body, headers=headers)


    def test_agent_card_is_public(app):
        client, _, _ = app
        r = client.get("/.well-known/agent-card.json")
        assert r.status_code == 200
        card = r.json()
        assert card["name"] == "LangGraph FX Desk"
        assert card["supportedInterfaces"] == [{"url": PUBLIC_URL, "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}]
        assert card["skills"][0]["id"] == "fx-reference-rates"
        assert client.get("/healthz").text == "ok"


    @pytest.mark.parametrize("key", [None, "wrong-key"])
    def test_message_without_the_key_is_rejected(app, key):
        client, model, requests = app
        r = send(client, "Convert EUR 100 to USD.", str(uuid.uuid4()), key=key)
        assert r.status_code == 401
        assert r.headers["www-authenticate"] == "Bearer"
        assert model.calls == [] and requests == []


    def test_message_runs_the_graph_and_logs_the_call(app, caplog):
        client, model, requests = app
        caplog.set_level(logging.INFO, logger="fxdesk")
        context = str(uuid.uuid4())
        r = send(client, "Convert EUR 1,200,000 into USD and CNY.", context)
        assert r.status_code == 200, r.text
        message = r.json()["result"]["message"]
        assert message["role"] == "ROLE_AGENT"
        assert message["contextId"] == context
        assert message["parts"] == [{"text": ANSWER}]
        # The real convert_amount tool ran against the stubbed rates API and its result went back to the model.
        assert requests[0][0].endswith("/latest") and requests[0][1] == {"base": "EUR", "symbols": "USD,CNY"}
        tool_result = [m for m in model.calls[1] if isinstance(m, ToolMessage)][0]
        assert json.loads(tool_result.content)["converted"] == {"USD": 1314840.0, "CNY": 8749440.0}
        records = [json.loads(r.getMessage().split(" ", 1)[1]) for r in caplog.records if r.getMessage().startswith("a2a_call ")]
        assert len(records) == 1
        assert records[0]["context_id"] == context
        assert records[0]["a2a_version"] == "1.0"
        assert [c["name"] for c in records[0]["tool_calls"]] == ["convert_amount"]
        assert records[0]["answer"] == ANSWER


    def test_context_id_is_the_graph_thread(app):
        client, model, _ = app
        context = str(uuid.uuid4())
        assert send(client, "Convert EUR 1,200,000 into USD and CNY.", context).status_code == 200
        assert send(client, "And at the same rate date, EUR 500,000?", context).status_code == 200
        # The first model call of the second message sees the whole first exchange of the same thread.
        second = model.calls[2]
        humans = [m.content for m in second if isinstance(m, HumanMessage)]
        assert humans == ["Convert EUR 1,200,000 into USD and CNY.", "And at the same rate date, EUR 500,000?"]
        assert any(isinstance(m, ToolMessage) for m in second)
