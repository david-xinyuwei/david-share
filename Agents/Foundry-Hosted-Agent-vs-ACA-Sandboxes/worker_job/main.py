"""The background job of the hosted agent: a resilient task that counts steps and keeps its progress in the Foundry state store.

POST {"steps": 90}  starts a job that takes one step per second and writes its progress to the state store after every step.
POST {"job": "<id>"} reads the progress. The job is named after its invocation, so GET and cancel of that invocation find it.
"""
import asyncio
import datetime as dt
import json
import os

from azure.ai.agentserver.core.storage import FoundryStateStore
from azure.ai.agentserver.core.tasks import TaskContext, set_resilient_tasks_enabled, task
from azure.ai.agentserver.invocations import InvocationAgentServerHost
from starlette.requests import Request
from starlette.responses import JSONResponse

STORE = "job-store"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


STARTED = now()
set_resilient_tasks_enabled(True)
app = InvocationAgentServerHost()
runs = {}


@task(name="count")
async def count(ctx: TaskContext[dict]) -> dict:
    store = await FoundryStateStore.get_or_create(STORE)
    item = await store.get_item(ctx.task_id)
    seen = item.value if item else {"done": 0, "lives": []}
    done, lives = seen["done"], [*seen["lives"], {"process_started": STARTED, "pid": os.getpid(), "entered_as": ctx.entry_mode, "from_step": seen["done"]}]
    while done < ctx.input["steps"]:
        if ctx.shutdown.is_set():
            return await ctx.exit_for_recovery()
        if ctx.cancel.is_set():  # set by cancel() below
            await store.set_item(ctx.task_id, {"done": done, "of": ctx.input["steps"], "cancelled": True, "lives": lives, "at": now()})
            return {"done": done, "cancelled": True}
        await asyncio.sleep(1)
        done += 1
        await store.set_item(ctx.task_id, {"done": done, "of": ctx.input["steps"], "lives": lives, "at": now()})
    return {"done": done}


async def progress(key: str) -> dict:
    store = await FoundryStateStore.get_or_create(STORE)
    item = await store.get_item(key)
    return {"job": key, "asked_process": STARTED, "pid": os.getpid(), "progress": item.value if item else None}


@app.invoke_handler
async def invoke(request: Request):
    body = json.loads(await request.body() or b"{}")
    key = body.get("job") or request.state.invocation_id
    if "steps" in body:
        runs[key] = await count.start(task_id=key, input={"steps": int(body["steps"])})
        return JSONResponse({"job": key, "pid": os.getpid()}, 202)
    return JSONResponse(await progress(key))


@app.get_invocation_handler
async def look(request: Request):
    return JSONResponse(await progress(request.state.invocation_id))


@app.cancel_invocation_handler
async def cancel(request: Request):
    key = request.state.invocation_id
    if key not in runs:
        return JSONResponse({"error": "not running in this process"}, 404)
    await runs[key].cancel()
    return JSONResponse({"job": key, "cancel": "requested"})


if __name__ == "__main__":
    app.run()
