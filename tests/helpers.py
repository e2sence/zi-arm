"""Shared by the tests: a fast simulated arm, an in-memory store, a minimal HTTP client."""
import asyncio
import json
import os

from zi_arm import config
from zi_arm.core.arm import Arm
from zi_arm.drivers.sim import SimBus

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def settings(fast=True):
    """The example settings; with fast=True the joints are quick enough for a test to take a moment."""
    with open(os.path.join(ROOT, "arm.example.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    if fast:
        cfg["rate_hz"] = 200
        cfg["settle_s"] = 0.02
        for j in cfg["joints"]:
            j["velocity"], j["accel"] = 4.0, 40.0
    return cfg


def run(body):
    """Run `await body(arm)` on a started simulated arm and return its result."""
    async def go():
        cfg = settings()
        arm = Arm(cfg, SimBus(config.sim_start(cfg)))
        await arm.start()
        try:
            return await body(arm)
        finally:
            arm.cycle.targets = None
            await arm.cycle.stop()
    return asyncio.run(go())


class MemoryStore:
    def __init__(self, data=None):
        self.data = data or {}
        self.saves = 0

    def load(self):
        return json.loads(json.dumps(self.data))

    def save(self, data):
        self.data = json.loads(json.dumps(data))
        self.saves += 1


async def http(port, method, path, body=None, raw=None):
    """One request -> (status, headers, body bytes)."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    payload = raw if raw is not None else (json.dumps(body).encode() if body is not None else b"")
    writer.write(("%s %s HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % (method, path, len(payload))).encode() + payload)
    await writer.drain()
    data = await reader.read()
    writer.close()
    head, _, rest = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = dict((k.lower(), v.strip()) for k, v in (ln.split(":", 1) for ln in lines[1:]))
    return int(lines[0].split(" ")[1]), headers, rest


async def events(port, path, want, timeout=10.0):
    """Read an event stream until want(event, data) is true; return that data."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(("GET %s HTTP/1.1\r\nHost: x\r\n\r\n" % path).encode())
    await writer.drain()

    async def pump():
        await reader.readuntil(b"\r\n\r\n")
        while True:
            block = (await reader.readuntil(b"\n\n")).decode("utf-8")
            event = block.split("\n")[0].split(": ", 1)[1]
            data = json.loads(block.split("\n")[1].split(": ", 1)[1])
            if want(event, data):
                return data
    try:
        return await asyncio.wait_for(pump(), timeout)
    finally:
        writer.close()
