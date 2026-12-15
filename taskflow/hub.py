"""In-process WebSocket hub: fan out board events to clients watching a project."""
import asyncio
import json
from collections import defaultdict


class Hub:
    def __init__(self) -> None:
        self.rooms: dict[int, set] = defaultdict(set)
        self.loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def add(self, project: int, ws) -> None:
        self.rooms[project].add(ws)

    def remove(self, project: int, ws) -> None:
        self.rooms[project].discard(ws)
        if not self.rooms[project]:
            self.rooms.pop(project, None)

    def count(self, project: int) -> int:
        return len(self.rooms.get(project, ()))

    async def broadcast(self, project: int, event: dict) -> None:
        message = json.dumps(event)
        for ws in list(self.rooms.get(project, ())):
            try:
                await ws.send_text(message)
            except Exception:
                self.remove(project, ws)

    def publish(self, project: int, event: dict) -> None:
        """Thread-safe: called from sync service code running in a worker thread."""
        if self.loop and self.rooms.get(project):
            asyncio.run_coroutine_threadsafe(self.broadcast(project, event), self.loop)
