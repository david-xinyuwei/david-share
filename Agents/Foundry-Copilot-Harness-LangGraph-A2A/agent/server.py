"""Expose the LangGraph FX desk over A2A 1.0 (JSON-RPC), following the server pattern of Microsoft's Ignite 2026
LAB667 Agent42 (a2a-sdk 1.3 route factories, public agent card, bearer-key check on every other path).
"""
from __future__ import annotations

import contextvars
import hmac
import json
import logging
import os
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    InternalError,
    TaskNotCancelableError,
)
from langchain_core.messages import AIMessage, HumanMessage
from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.middleware import Middleware
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from graph import build_graph

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("fxdesk")
CALLER: contextvars.ContextVar[dict] = contextvars.ContextVar("fxdesk_caller", default={})
PUBLIC_PATHS = ("/.well-known/", "/healthz")


class BearerKeyMiddleware:
    """Require `Authorization: Bearer <A2A_API_KEY>` except on the agent card and the health probe."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.key = os.environ["A2A_API_KEY"].encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        path = str(scope.get("path", ""))
        caller = {
            "request_id": str(uuid.uuid4()),
            "method": scope.get("method"),
            "path": path,
            "user_agent": headers.get("user-agent", ""),
            "a2a_version": headers.get("a2a-version", ""),
            "x_ms_client_request_id": headers.get("x-ms-client-request-id", ""),
            "traceparent": headers.get("traceparent", ""),
        }
        if path.startswith(PUBLIC_PATHS):
            log.info("public %s", json.dumps(caller))
            await self.app(scope, receive, send)
            return
        scheme, _, presented = headers.get("authorization", "").partition(" ")
        if scheme.casefold() != "bearer" or not hmac.compare_digest(presented.strip().encode(), self.key):
            log.warning("rejected %s", json.dumps(caller))
            await JSONResponse({"error": "A valid bearer key is required."}, status_code=401,
                               headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})(scope, receive, send)
            return
        token = CALLER.set(caller)
        try:
            await self.app(scope, receive, send)
        finally:
            CALLER.reset(token)


class LangGraphExecutor(AgentExecutor):
    """Bridges an A2A message to one LangGraph run; the A2A context id is the graph thread id."""

    def __init__(self) -> None:
        self.graph = build_graph()

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        query = context.get_user_input() or ""
        thread = context.context_id or str(uuid.uuid4())
        t0 = time.perf_counter()
        result = await self.graph.ainvoke({"messages": [HumanMessage(content=query)]},
                                          config={"configurable": {"thread_id": thread}})
        messages = result["messages"]
        answer = messages[-1].content if messages and isinstance(messages[-1], AIMessage) else ""
        last_human = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        new_ai = [m for m in messages[last_human:] if isinstance(m, AIMessage)]
        tool_calls = [{"name": c["name"], "args": c["args"]} for m in new_ai for c in (m.tool_calls or [])]
        record = {**CALLER.get(), "context_id": thread, "task_id": context.task_id, "query": query[:500],
                  "tool_calls": tool_calls, "answer_chars": len(answer), "answer": answer[:800],
                  "elapsed_ms": round((time.perf_counter() - t0) * 1000)}
        log.info("a2a_call %s", json.dumps(record, ensure_ascii=False))
        if not answer:
            raise InternalError("FX Desk returned an empty response.")
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise TaskNotCancelableError("FX Desk returns messages, not cancelable tasks.")


def build_agent_card(public_url: str) -> AgentCard:
    skill = AgentSkill(
        id="fx-reference-rates",
        name="FX reference rates and conversion",
        description=("Looks up the European Central Bank daily reference rates and converts amounts between "
                     "currencies, stating the rate date and source."),
        tags=["currency", "fx", "exchange-rate", "conversion", "ecb"],
        examples=["Convert EUR 1,200,000 to USD and CNY at today's reference rate.",
                  "What was the EUR/USD reference rate on 2026-11-02?"],
    )
    return AgentCard(
        name="LangGraph FX Desk",
        version="1.0.0",
        description="A LangGraph agent that answers currency questions with ECB reference rates.",
        supported_interfaces=[AgentInterface(url=public_url, protocol_binding="JSONRPC", protocol_version="1.0")],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )


def build_app() -> Starlette:
    port = int(os.environ.get("PORT", "8080"))
    public_url = os.environ.get("A2A_PUBLIC_URL") or f"http://localhost:{port}"
    card = build_agent_card(public_url)
    handler = DefaultRequestHandler(agent_executor=LangGraphExecutor(), task_store=InMemoryTaskStore(), agent_card=card)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await handler.aclose()

    async def healthz(request):
        return PlainTextResponse("ok")

    return Starlette(
        lifespan=lifespan,
        middleware=[Middleware(BearerKeyMiddleware)],
        routes=[
            Route("/healthz", healthz),
            *create_agent_card_routes(card),
            *create_jsonrpc_routes(handler, "/", enable_v0_3_compat=True),
        ],
    )


if __name__ == "__main__":
    uvicorn.run(build_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
