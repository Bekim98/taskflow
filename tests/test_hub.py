import asyncio
import json
import threading
from taskflow.hub import Hub


class FakeWS:
    def __init__(self, fail=False):
        self.msgs, self.fail = [], fail

    async def send_text(self, m):
        if self.fail:
            raise RuntimeError("closed")
        self.msgs.append(json.loads(m))


def test_broadcast_only_to_room_and_drops_dead():
    async def run():
        hub = Hub()
        a, b, dead = FakeWS(), FakeWS(), FakeWS(fail=True)
        hub.add(1, a); hub.add(1, dead); hub.add(2, b)
        await hub.broadcast(1, {"type": "x"})
        assert a.msgs == [{"type": "x"}] and b.msgs == []
        assert hub.count(1) == 1
    asyncio.run(run())


def test_publish_from_worker_thread():
    async def run():
        hub = Hub()
        hub.bind_loop(asyncio.get_running_loop())
        ws = FakeWS()
        hub.add(5, ws)
        t = threading.Thread(target=hub.publish, args=(5, {"type": "task.moved"}))
        t.start(); t.join()
        await asyncio.sleep(0.05)
        assert ws.msgs == [{"type": "task.moved"}]
    asyncio.run(run())
