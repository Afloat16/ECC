import asyncio
import contextvars
import sqlite3
import threading

from llm.core.types import ToolCall, ToolDefinition
from llm.tools import ToolExecutor, ToolRegistry


def executor_for(function, **options):
    registry = ToolRegistry()
    registry.register(ToolDefinition(name="lookup", description="", parameters={}), function)
    return ToolExecutor(registry, **options)


def test_sync_tool_keeps_event_loop_responsive_and_preserves_context():
    request_id = contextvars.ContextVar("request_id", default="missing")
    release = threading.Event()
    observed = []

    async def scenario():
        entered = asyncio.Event()
        loop = asyncio.get_running_loop()

        def lookup():
            observed.append(request_id.get())
            loop.call_soon_threadsafe(entered.set)
            return "released" if release.wait(timeout=2) else "event loop blocked"

        request_id.set("request-39")
        task = asyncio.create_task(executor_for(lookup, offload_sync_tools=True).execute_async(ToolCall("one", "lookup", {})))
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            release.set()
            return await asyncio.wait_for(task, timeout=5)
        finally:
            release.set()

    assert asyncio.run(scenario()).content == "released"
    assert observed == ["request-39"]


def test_async_tool_runs_on_the_callers_loop():
    async def scenario():
        caller = asyncio.get_running_loop()

        async def lookup():
            assert asyncio.get_running_loop() is caller
            return "async result"

        return await executor_for(lookup).execute_async(ToolCall("one", "lookup", {}))

    assert asyncio.run(scenario()).content == "async result"


def test_sync_factory_returning_a_coroutine_is_still_awaited():
    async def value():
        return "factory result"

    result = asyncio.run(executor_for(lambda: value(), offload_sync_tools=True).execute_async(ToolCall("one", "lookup", {})))
    assert result.content == "factory result"
    assert not result.is_error


def test_default_execution_preserves_sqlite_thread_affinity():
    connection = sqlite3.connect(":memory:")
    try:
        executor = executor_for(lambda: connection.execute("SELECT 39").fetchone()[0])
        result = asyncio.run(executor.execute_async(ToolCall("one", "lookup", {})))
        assert result.content == "39"
        assert not result.is_error
    finally:
        connection.close()


def test_default_execution_preserves_loop_bound_sync_factories():
    def lookup():
        future = asyncio.get_running_loop().create_future()
        future.set_result("loop result")
        return future

    result = asyncio.run(executor_for(lookup).execute_async(ToolCall("one", "lookup", {})))
    assert result.content == "loop result"
    assert not result.is_error


def test_async_callable_objects_do_not_enter_the_thread_pool(monkeypatch):
    async def reject_offload(*args, **kwargs):
        raise AssertionError("async callable must stay on the loop")

    monkeypatch.setattr(asyncio, "to_thread", reject_offload)

    class Lookup:
        async def __call__(self):
            return "callable result"

    result = asyncio.run(executor_for(Lookup(), offload_sync_tools=True).execute_async(ToolCall("one", "lookup", {})))
    assert result.content == "callable result"
    assert not result.is_error
