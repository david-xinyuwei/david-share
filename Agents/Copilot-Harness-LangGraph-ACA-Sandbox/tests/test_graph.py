"""The LangGraph agent (agent/graph.py) with a scripted model, a fake rates API and fake sandbox calls: the graph runs
the tools the model asks for, in order, keeps the thread, and records every model call and tool call."""
import importlib.util
import os
import sys
from pathlib import Path

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

_MISSING = [m for m in ("httpx", "langchain_core", "langgraph") if importlib.util.find_spec(m) is None]
if _MISSING:
    if os.environ.get("PYTEST_VERSION") or any("pytest" in a.lower() for a in sys.argv[:2]):
        import pytest
        pytest.skip(f"optional test deps missing: {', '.join(_MISSING)}", allow_module_level=True)
else:
    import httpx
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver

    import graph

    RATES = {"base": "EUR", "date": "2026-11-30", "rates": {"USD": 1.0894, "CNY": 7.7166}}
    CSV = "currency,rate,amount,rate_date\nUSD,1.0894,1307280.00,2026-11-30\nCNY,7.7166,9259920.00,2026-11-30\n"


    class Scripted(GenericFakeChatModel):
        """Answers with the next scripted message; bind_tools keeps the script."""

        def bind_tools(self, tools, **kwargs):
            return self


    def call(tool_name, /, **args):
        return AIMessage(content="", tool_calls=[{"name": tool_name, "args": args, "id": f"call_{tool_name}"}])


    def rates_api(monkeypatch, seen):
        def fake_get(url, params=None, timeout=None):
            seen.append((url, params))
            return httpx.Response(200, json=RATES, request=httpx.Request("GET", url))
        monkeypatch.setattr(graph.httpx, "get", fake_get)


    def test_one_turn_runs_rates_harness_and_file_in_order(monkeypatch):
        seen, tasks, reads = [], [], []
        rates_api(monkeypatch, seen)
        model = Scripted(messages=iter([
            call("convert_amount", amount=1200000, base="EUR", quotes=["USD", "CNY"]),
            call("ask_harness", task="Write mdf_fx.csv with the rows USD,1.0894,1307280.00,2026-11-30 and CNY,7.7166,9259920.00,2026-11-30, then print it."),
            call("read_sandbox_file", name="mdf_fx.csv"),
            AIMessage(content="USD 1,307,280.00 and CNY 9,259,920.00 at the ECB reference rates of 2026-11-30."),
        ]))
        g = graph.build_graph(model, lambda task: tasks.append(task) or "Wrote mdf_fx.csv and printed it.",
                              lambda name: reads.append(name) or CSV, checkpointer=InMemorySaver())
        record = graph.run_turn(g, "Convert EUR 1,200,000 into USD and CNY and have the harness write mdf_fx.csv.", "t1")

        assert record["errors"] == [] and record["answer"].startswith("USD 1,307,280.00")
        assert [c["name"] for c in record["tool_calls"]] == ["convert_amount", "ask_harness", "read_sandbox_file"]
        assert all(c["success"] and c["seconds"] is not None for c in record["tool_calls"])
        converted = record["tool_calls"][0]["result"]
        assert converted["date"] == "2026-11-30" and converted["converted"] == {"USD": 1307280.0, "CNY": 9259920.0}
        assert seen[0][0].endswith("/latest") and seen[0][1] == {"base": "EUR", "symbols": "USD,CNY"}
        assert tasks == [record["tool_calls"][1]["arguments"]["task"]] and reads == ["mdf_fx.csv"]
        assert record["tool_calls"][2]["result"] == CSV
        assert record["usage"]["model_calls"] == 4
        # the question, four answers of the model and three tool results
        assert (record["messages_before"], record["messages_after"]) == (0, 8)


    def test_the_thread_goes_on_and_a_failed_harness_call_is_recorded(monkeypatch):
        rates_api(monkeypatch, [])
        model = Scripted(messages=iter([
            AIMessage(content="First answer."),
            call("ask_harness", task="What did you write?"),
            AIMessage(content="The harness could not be reached."),
        ]))

        def unreachable(task):
            raise RuntimeError("the harness service answered HTTP 500")

        g = graph.build_graph(model, unreachable, lambda name: "", checkpointer=InMemorySaver())
        first = graph.run_turn(g, "Hello", "t2")
        second = graph.run_turn(g, "Ask the harness what it wrote.", "t2")
        assert (first["messages_after"], second["messages_before"]) == (2, 2)
        failed = second["tool_calls"][0]
        assert failed["name"] == "ask_harness" and failed["success"] is False and "HTTP 500" in str(failed["result"])
        assert second["errors"] == [] and second["answer"] == "The harness could not be reached."


    def test_tool_results_become_data_again():
        assert graph.as_data('{"date": "2026-11-30"}') == {"date": "2026-11-30"}
        assert graph.as_data("plain text") == "plain text" and graph.as_data({"a": 1}) == {"a": 1}
