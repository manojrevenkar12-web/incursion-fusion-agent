"""AG-UI events for the operator console: the run, each subagent, each tool call and the final assessment stream over
SSE as they happen. Events are also kept so a run can be replayed and audited."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

import ag_ui.core as ag
from ag_ui.encoder import EventEncoder


class EventSink:
    def __init__(self, run_id: str, thread_id: str = "ops") -> None:
        self.run_id, self.thread_id = run_id, thread_id
        self.events: list[ag.BaseEvent] = []
        self._queue: asyncio.Queue[ag.BaseEvent | None] = asyncio.Queue()

    def emit(self, ev: ag.BaseEvent) -> None:
        ev.timestamp = int(time.time() * 1000)
        self.events.append(ev)
        self._queue.put_nowait(ev)

    def close(self) -> None:
        self._queue.put_nowait(None)

    # convenience wrappers -------------------------------------------------
    def run_started(self) -> None:
        self.emit(ag.RunStartedEvent(thread_id=self.thread_id, run_id=self.run_id))

    def run_finished(self, result: Any) -> None:
        self.emit(ag.RunFinishedEvent(thread_id=self.thread_id, run_id=self.run_id, result=result))

    def run_error(self, message: str, code: str) -> None:
        self.emit(ag.RunErrorEvent(message=message, code=code))

    def step(self, name: str, started: bool) -> None:
        self.emit(ag.StepStartedEvent(step_name=name) if started else ag.StepFinishedEvent(step_name=name))

    def subagent(self, sub_id: str, name: str, started: bool, result: Any = None) -> None:
        if started:
            self.emit(ag.SubagentStartedEvent(subagent_run_id=sub_id, name=name))
        else:
            self.emit(ag.SubagentFinishedEvent(subagent_run_id=sub_id, result=result))

    def tool(self, name: str, args: dict[str, Any], result: str, sub_id: str | None = None) -> None:
        call_id = uuid.uuid4().hex[:12]
        self.emit(ag.ToolCallStartEvent(tool_call_id=call_id, tool_call_name=name, subagent_run_id=sub_id))
        self.emit(ag.ToolCallArgsEvent(tool_call_id=call_id, delta=_json(args), subagent_run_id=sub_id))
        self.emit(ag.ToolCallEndEvent(tool_call_id=call_id, subagent_run_id=sub_id))
        self.emit(ag.ToolCallResultEvent(message_id=uuid.uuid4().hex[:12], tool_call_id=call_id, content=result, role="tool", subagent_run_id=sub_id))

    def state(self, snapshot: Any) -> None:
        self.emit(ag.StateSnapshotEvent(snapshot=snapshot))

    def text(self, message: str) -> None:
        mid = uuid.uuid4().hex[:12]
        self.emit(ag.TextMessageStartEvent(message_id=mid, role="assistant"))
        self.emit(ag.TextMessageContentEvent(message_id=mid, delta=message))
        self.emit(ag.TextMessageEndEvent(message_id=mid))

    async def sse(self) -> AsyncIterator[str]:
        enc = EventEncoder()
        while (ev := await self._queue.get()) is not None:
            yield enc.encode(ev)


def _json(x: Any) -> str:
    import json

    return json.dumps(x, default=str, sort_keys=True)
