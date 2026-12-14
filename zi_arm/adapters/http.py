"""A small HTTP server on the standard library, for a station on a local network.

It serves three things: JSON routes, event streams (Server-Sent Events) and static files.
One request per connection. It is not hardened for the open internet and must not be exposed
to it. If it stops fitting in this one module, replace it with a library (docs/DECISIONS.md, D2).

    routes   {("GET" | "POST", "/path"): async handler(body: bytes) -> (status, dict)}, or
             (status, bytes, content type) for an answer that is not JSON
    streams  {"/path": async handler(send)}, where `await send(event, dict)` writes one event;
             the handler runs until it returns or the client goes away
"""
import asyncio
import json
import os

MAX_HEAD = 16 * 1024
MAX_BODY = 64 * 1024
SWALLOW_S = 1.0                                         # how long a refused body is waited for
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon"}
REASONS = {200: "OK", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed",
           409: "Conflict", 413: "Payload Too Large", 500: "Internal Server Error"}


def _read(path):
    with open(path, "rb") as f:
        return f.read()


class Server:
    def __init__(self, routes, streams, static_dir):
        self.routes = routes
        self.streams = streams
        self.static_dir = os.path.realpath(static_dir)
        self._server = None
        self._open = set()

    async def start(self, host, port):
        self._server = await asyncio.start_server(self._client, host, port, limit=MAX_HEAD)
        return self._server.sockets[0].getsockname()[1]

    async def close(self):
        if self._server:
            self._server.close()
            for task in list(self._open):              # event streams never end by themselves
                task.cancel()
            await asyncio.gather(*self._open, return_exceptions=True)
            await self._server.wait_closed()

    async def _client(self, reader, writer):
        task = asyncio.current_task()
        self._open.add(task)
        try:
            await self._serve(reader, writer)
        except (ConnectionError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.CancelledError):
            pass
        finally:
            self._open.discard(task)
            writer.close()

    async def _serve(self, reader, writer):
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        parts = head[0].split(" ")
        if len(parts) != 3:
            return await self._json(writer, 400, {"ok": False})
        method, path = parts[0], parts[1].split("?", 1)[0]
        headers = dict((k.strip().lower(), v.strip()) for k, v in (h.split(":", 1) for h in head[1:] if ":" in h))
        if method == "GET" and path in self.streams:
            return await self._stream(writer, self.streams[path])
        handler = self.routes.get((method, path))
        if handler is None:
            if any(p == path for _, p in self.routes):
                return await self._json(writer, 405, {"ok": False})
            if method != "GET":
                return await self._json(writer, 404, {"ok": False})
            return await self._file(writer, path)
        try:
            length = int(headers.get("content-length", "0"))
        except ValueError:
            return await self._json(writer, 400, {"ok": False})
        if length > MAX_BODY:
            await self._json(writer, 413, {"ok": False})
            return await self._swallow(reader, length)
        body = await reader.readexactly(length) if length else b""
        status, reply, *kind = await handler(body)
        if kind:
            return await self._send(writer, status, kind[0], reply)
        await self._json(writer, status, reply)

    async def _swallow(self, reader, length):
        """Read and drop a body that was refused. Closing with it unread makes the system reset the
        connection, and the sender may then never see the refusal."""
        try:
            while length > 0:
                piece = await asyncio.wait_for(reader.read(min(length, 65536)), SWALLOW_S)
                if not piece:
                    return
                length -= len(piece)
        except asyncio.TimeoutError:
            pass

    async def _send(self, writer, status, content_type, body, extra=""):
        writer.write(("HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
                      "Connection: close\r\n%s\r\n" % (status, REASONS.get(status, ""), content_type, len(body), extra)
                      ).encode("latin-1") + body)
        await writer.drain()

    async def _json(self, writer, status, data):
        ready = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")       # bytes: JSON already
        await self._send(writer, status, "application/json", ready)

    async def _file(self, writer, path):
        name = "index.html" if path == "/" else path.lstrip("/")
        full = os.path.realpath(os.path.join(self.static_dir, name))
        inside = os.path.commonpath([full, self.static_dir]) == self.static_dir
        if not inside or not os.path.isfile(full):
            return await self._json(writer, 404, {"ok": False})
        body = await asyncio.get_running_loop().run_in_executor(None, _read, full)      # the loop never waits for a disk
        await self._send(writer, 200, TYPES.get(os.path.splitext(full)[1], "application/octet-stream"), body)

    async def _stream(self, writer, handler):
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\n"
                     b"Connection: close\r\n\r\n")
        await writer.drain()

        async def send(event, data):
            writer.write(("event: %s\ndata: %s\n\n" % (event, json.dumps(data))).encode("utf-8"))
            await writer.drain()

        await handler(send)
