"""
Broadcasts live log lines to every connected dashboard client, scoped by job_id.
This is the backbone of Component B (Live Execution & Token Feed).
"""
import asyncio
import json
from collections import defaultdict
from typing import Literal

from fastapi import WebSocket

Channel = Literal["stdout", "reasoning", "system"]


class WSManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._history: dict[str, list[dict]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def connect(self, job_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._connections[job_id].add(ws)
            backlog = self._history[job_id][-200:]
        for entry in backlog:
            await ws.send_text(json.dumps(entry))

    async def disconnect(self, job_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._connections[job_id].discard(ws)

    async def emit(self, job_id: str, channel: Channel, text: str) -> None:
        entry = {"channel": channel, "text": text}
        async with self._lock:
            self._history[job_id].append(entry)
            self._history[job_id] = self._history[job_id][-1000:]
            targets = list(self._connections.get(job_id, set()))
        dead = []
        payload = json.dumps(entry)
        for ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections[job_id].discard(ws)


ws_manager = WSManager()
