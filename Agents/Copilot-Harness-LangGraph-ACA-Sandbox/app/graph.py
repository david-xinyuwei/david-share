"""FX Desk: a LangGraph agent that answers currency questions with European Central Bank reference rates.

A ReAct-style StateGraph with two tools of its own. Rates come from the public Frankfurter API, which republishes
the European Central Bank's daily reference rates. harness.py builds the model and registers the compiled graph as
the tool ask_fx_desk of the harness; replace this file with your own graph and keep build_graph(model).
"""
from __future__ import annotations

import logging
import os
from datetime import date

import httpx
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

log = logging.getLogger("fxdesk.graph")
FRANKFURTER = os.environ.get("FX_API_BASE", "https://api.frankfurter.dev/v1")

SYSTEM_PROMPT = """You are FX Desk, a currency specialist that other agents consult.
Always call get_reference_rates or convert_amount for any rate or amount: never quote a rate from memory.
State the rate date returned by the tool and that the source is the European Central Bank reference rate
(published once per working day around 16:00 CET), and give amounts with two decimals and the currency code.
Answer in the language of the question, in at most six short lines."""


@tool
def get_reference_rates(base: str, quotes: list[str], on_date: str | None = None) -> dict:
    """ECB reference rates for one base currency against one or more quote currencies.

    Args:
        base: ISO 4217 code of the base currency, for example EUR.
        quotes: ISO 4217 codes of the quote currencies, for example ["USD", "CNY"].
        on_date: optional YYYY-MM-DD; the latest working day is used when omitted.
    """
    path = on_date or "latest"
    if on_date:
        date.fromisoformat(on_date)
    params = {"base": base.upper(), "symbols": ",".join(q.upper() for q in quotes)}
    r = httpx.get(f"{FRANKFURTER}/{path}", params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    log.info("tool get_reference_rates base=%s quotes=%s date=%s -> %s", base, quotes, data.get("date"), data.get("rates"))
    return {"base": data["base"], "date": data["date"], "rates": data["rates"], "source": "ECB reference rates via Frankfurter"}


@tool
def convert_amount(amount: float, base: str, quotes: list[str], on_date: str | None = None) -> dict:
    """Convert an amount from the base currency into each quote currency at the ECB reference rate.

    Args:
        amount: the amount in the base currency.
        base: ISO 4217 code of the base currency.
        quotes: ISO 4217 codes to convert into.
        on_date: optional YYYY-MM-DD; the latest working day is used when omitted.
    """
    ref = get_reference_rates.invoke({"base": base, "quotes": quotes, "on_date": on_date})
    converted = {q: round(amount * rate, 2) for q, rate in ref["rates"].items()}
    log.info("tool convert_amount amount=%s %s -> %s", amount, base, converted)
    return {**ref, "amount": amount, "converted": converted}


TOOLS = [get_reference_rates, convert_amount]


def build_graph(model):
    """Compile the graph around a LangChain chat model; the conversation of each thread_id is kept in memory."""
    llm = model.bind_tools(TOOLS)

    def agent(state: MessagesState) -> dict:
        return {"messages": [llm.invoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])]}

    g = StateGraph(MessagesState)
    g.add_node("agent", agent)
    g.add_node("tools", ToolNode(TOOLS))
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", tools_condition)
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=InMemorySaver())
