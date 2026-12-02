"""Deal Desk, the LangGraph agent of this sample. It is the application: it plans each turn, looks up exchange rates
with its own tools, and hands file and shell work to the Microsoft Copilot harness, which runs in the same process and
sends its shell commands to an Azure Container Apps sandbox.

A ReAct-style StateGraph with four tools:
- get_reference_rates, convert_amount: European Central Bank reference rates from the public Frankfurter API, called
  from your machine. The sandbox's egress policy does not allow that host.
- ask_harness: one turn of the harness's conversation (harness/harness.py, Harness.ask).
- read_sandbox_file: a file of the harness's workspace folder in the sandbox, read through the sandbox data plane.

build_graph() receives the harness and the file read as plain functions, so this file imports neither the Copilot SDK
nor Azure: tools/sbx.py passes the real ones, the offline tests pass fakes. Replace the rate tools with your own and
keep build_graph().
"""
from __future__ import annotations

import json
import os
import time
from datetime import date
from typing import Any, Callable

import httpx
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

FRANKFURTER = os.environ.get("FX_API_BASE", "https://api.frankfurter.dev/v1")
RATE_TOOLS = ("get_reference_rates", "convert_amount")

SYSTEM_PROMPT = """You are Deal Desk, an agent that converts budgets between currencies and prepares files about them.
- For every exchange rate or converted amount, call convert_amount or get_reference_rates. Never use a rate from memory.
- File and shell work is done by the Microsoft Copilot harness, whose shell runs in an isolated sandbox: call ask_harness with
  a complete task that contains every value it needs and every instruction the user gave for that work, such as file
  names, columns and which of its tools to use (for example its shell). The harness has no web access and no rate tool.
- After the harness wrote a file, call read_sandbox_file and check that its values are the ones the rate tools returned.
- State the rate date and that the source is the European Central Bank reference rate, and give amounts with two
  decimals and the currency code.
Answer in the language of the user, in at most eight short lines."""


def fetch_rates(base: str, quotes: list[str], on_date: str | None = None) -> dict:
    path = on_date or "latest"
    if on_date:
        date.fromisoformat(on_date)
    params = {"base": base.upper(), "symbols": ",".join(q.upper() for q in quotes)}
    r = httpx.get(f"{FRANKFURTER}/{path}", params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    return {"base": data["base"], "date": data["date"], "rates": data["rates"], "source": "ECB reference rates via Frankfurter"}


@tool
def get_reference_rates(base: str, quotes: list[str], on_date: str | None = None) -> dict:
    """ECB reference rates for one base currency against one or more quote currencies.

    Args:
        base: ISO 4217 code of the base currency, for example EUR.
        quotes: ISO 4217 codes of the quote currencies, for example ["USD", "CNY"].
        on_date: optional YYYY-MM-DD; the latest working day is used when omitted.
    """
    return fetch_rates(base, quotes, on_date)


@tool
def convert_amount(amount: float, base: str, quotes: list[str], on_date: str | None = None) -> dict:
    """Convert an amount from the base currency into each quote currency at the ECB reference rate.

    Args:
        amount: the amount in the base currency.
        base: ISO 4217 code of the base currency.
        quotes: ISO 4217 codes to convert into.
        on_date: optional YYYY-MM-DD; the latest working day is used when omitted.
    """
    ref = fetch_rates(base, quotes, on_date)  # a plain call: the record of the turn lists only the tools the model called
    return {**ref, "amount": amount, "converted": {q: round(amount * rate, 2) for q, rate in ref["rates"].items()}}


def build_graph(model, ask_harness: Callable[[str], str], read_file: Callable[[str], str], checkpointer=None):
    """Compile the graph around a LangChain chat model. ask_harness(task) returns the harness's answer; read_file(name)
    returns a file of the harness's workspace. The conversation of each thread_id is kept by the checkpointer."""

    @tool("ask_harness")
    def ask_harness_tool(task: str) -> str:
        """Send one task to the Microsoft Copilot harness, an agent with a shell tool whose commands run in an isolated
        Azure Container Apps sandbox, and return its answer. The harness keeps the conversation, so a later task can refer
        to an earlier one. It has no web access: put every value it needs into the task.

        Args:
            task: the complete task in plain language, with every value the harness needs and every instruction the
                user gave for the work, such as which of the harness's tools to use.
        """
        return ask_harness(task)

    @tool("read_sandbox_file")
    def read_sandbox_file(name: str) -> str:
        """Read a text file that the harness wrote in its workspace folder in the sandbox.

        Args:
            name: the file name inside the workspace folder, for example mdf_fx.csv.
        """
        return read_file(name)

    tools = [get_reference_rates, convert_amount, ask_harness_tool, read_sandbox_file]
    llm = model.bind_tools(tools, parallel_tool_calls=False)  # one tool at a time: the file is read after the harness wrote it

    def agent(state: MessagesState) -> dict:
        return {"messages": [llm.invoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])]}

    g = StateGraph(MessagesState)
    g.add_node("agent", agent)
    g.add_node("tools", ToolNode(tools, handle_tool_errors=True))
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", tools_condition)
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=checkpointer)


def as_data(content: Any) -> Any:
    """A tool result as the model saw it: JSON text becomes data again, other text stays text."""
    if isinstance(content, str):
        try:
            return json.loads(content)
        except ValueError:
            return content
    return content


class Recorder(BaseCallbackHandler):
    """Times every model call and tool call of one turn, for the record of the turn."""

    def __init__(self):
        self.model_calls: list[dict] = []
        self.tool_calls: list[dict] = []
        self._open: dict = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs) -> None:
        self._open[run_id] = time.perf_counter()

    def on_llm_end(self, response, *, run_id, **kwargs) -> None:
        began = self._open.pop(run_id, None)
        try:
            usage = response.generations[0][0].message.usage_metadata or {}
        except (AttributeError, IndexError):
            usage = {}
        self.model_calls.append({"ms": round((time.perf_counter() - began) * 1000) if began else None,
                                 "input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0),
                                 "cache_read_tokens": (usage.get("input_token_details") or {}).get("cache_read", 0)})

    def on_llm_error(self, error, *, run_id, **kwargs) -> None:
        began = self._open.pop(run_id, None)
        self.model_calls.append({"ms": round((time.perf_counter() - began) * 1000) if began else None, "error": f"{type(error).__name__}: {error}"[:400]})

    def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, **kwargs) -> None:
        self._open[run_id] = (time.perf_counter(), (serialized or {}).get("name") or kwargs.get("name"), inputs if inputs is not None else input_str)

    def _close(self, run_id, **fields) -> None:
        began, name, arguments = self._open.pop(run_id, (None, None, None))
        self.tool_calls.append({"name": name, "arguments": arguments,
                                "seconds": round(time.perf_counter() - began, 2) if began else None, **fields})

    def on_tool_end(self, output, *, run_id, **kwargs) -> None:
        self._close(run_id, success=getattr(output, "status", "success") != "error", result=as_data(getattr(output, "content", output)))

    def on_tool_error(self, error, *, run_id, **kwargs) -> None:
        self._close(run_id, success=False, result=f"{type(error).__name__}: {error}"[:1500])


def run_turn(graph, question: str, thread_id: str) -> dict:
    """One turn of the conversation thread_id: the question, the answer and what the agent called on the way."""
    rec = Recorder()
    config = {"configurable": {"thread_id": thread_id}, "callbacks": [rec]}
    before = len(graph.get_state(config).values.get("messages", [])) if graph.checkpointer else 0
    errors, answer, after = [], "", None
    began = time.perf_counter()
    try:
        state = graph.invoke({"messages": [("user", question)]}, config=config)
        answer, after = str(state["messages"][-1].content or ""), len(state["messages"])
    except Exception as exc:  # a failed model call belongs in the record of the turn
        errors.append(f"{type(exc).__name__}: {str(exc)[:600]}")
    calls = rec.model_calls
    return {
        "question": question, "answer": answer, "errors": errors, "turn_seconds": round(time.perf_counter() - began, 2),
        "thread_id": thread_id, "messages_before": before, "messages_after": after,
        "usage": {"model_calls": len(calls), "input_tokens": sum(c.get("input_tokens", 0) for c in calls),
                  "output_tokens": sum(c.get("output_tokens", 0) for c in calls),
                  "cache_read_tokens": sum(c.get("cache_read_tokens", 0) for c in calls), "per_call": calls},
        "tool_calls": rec.tool_calls,
    }
