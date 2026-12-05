"""The HTTP server on its own: routes, files, limits, event streams."""
import asyncio
import json
import os
import tempfile
import unittest

from tests.helpers import events, http
from zi_arm.adapters.http import MAX_BODY, Server


class HttpServer(unittest.TestCase):
    def serve(self, body):
        async def echo(data):
            return 200, {"got": json.loads(data.decode() or "null")}

        async def ticks(send):
            for i in range(3):
                await send("tick", {"i": i})
            await asyncio.sleep(60)

        async def go():
            with tempfile.TemporaryDirectory() as web:
                with open(os.path.join(web, "index.html"), "w") as f:
                    f.write("<p>home</p>")
                os.mkdir(os.path.join(web, "js"))
                with open(os.path.join(web, "js", "a.js"), "w") as f:
                    f.write("let a;")
                with open(os.path.join(os.path.dirname(web), "secret.txt"), "w") as f:
                    f.write("no")
                server = Server({("POST", "/api/echo"): echo, ("GET", "/api/one"): echo}, {"/api/ticks": ticks}, web)
                port = await server.start("127.0.0.1", 0)
                try:
                    return await body(port, server)
                finally:
                    await server.close()
                    os.remove(os.path.join(os.path.dirname(web), "secret.txt"))
        return asyncio.run(go())

    def test_json_route(self):
        async def body(port, server):
            return await http(port, "POST", "/api/echo", {"a": 1})
        status, headers, data = self.serve(body)
        self.assertEqual((status, json.loads(data)), (200, {"got": {"a": 1}}))
        self.assertEqual(headers["content-type"], "application/json")
        self.assertEqual(headers["cache-control"], "no-store")

    def test_static_files_and_types(self):
        async def body(port, server):
            return (await http(port, "GET", "/"), await http(port, "GET", "/js/a.js?v=2"),
                    await http(port, "GET", "/missing.css"))
        home, script, missing = self.serve(body)
        self.assertEqual((home[0], home[2], home[1]["content-type"]), (200, b"<p>home</p>", "text/html; charset=utf-8"))
        self.assertEqual((script[0], script[2], script[1]["content-type"]), (200, b"let a;", "text/javascript; charset=utf-8"))
        self.assertEqual(missing[0], 404)

    def test_no_way_out_of_the_web_folder(self):
        async def body(port, server):
            return [(await http(port, "GET", p))[0] for p in ("/../secret.txt", "/js/../../secret.txt", "//etc/passwd")]
        self.assertEqual(self.serve(body), [404, 404, 404])

    def test_wrong_method_unknown_path_bad_requests(self):
        async def body(port, server):
            return ((await http(port, "GET", "/api/echo"))[0], (await http(port, "POST", "/nowhere"))[0],
                    (await http(port, "POST", "/api/echo", raw=b"x" * (MAX_BODY + 1)))[0])
        self.assertEqual(self.serve(body), (405, 404, 413))

    def test_garbage_does_not_take_the_server_down(self):
        async def body(port, server):
            for junk in (b"\x00\x01\x02\r\n\r\n", b"GET\r\n\r\n", b"POST /api/echo HTTP/1.1\r\nContent-Length: zz\r\n\r\n"):
                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                writer.write(junk)
                await writer.drain()
                await reader.read()
                writer.close()
            reader, writer = await asyncio.open_connection("127.0.0.1", port)     # hangs up mid-request
            writer.write(b"POST /api/echo HTTP/1.1\r\nContent-Length: 50\r\n\r\nabc")
            writer.close()
            return (await http(port, "POST", "/api/echo", {"still": "up"}))[0]
        self.assertEqual(self.serve(body), 200)

    def test_event_stream(self):
        async def body(port, server):
            seen = []
            await events(port, "/api/ticks", lambda e, d: seen.append((e, d["i"])) or d["i"] == 2)
            return seen
        self.assertEqual(self.serve(body), [("tick", 0), ("tick", 1), ("tick", 2)])

    def test_close_ends_open_streams(self):
        async def body(port, server):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"GET /api/ticks HTTP/1.1\r\n\r\n")
            await writer.drain()
            await reader.readuntil(b"\r\n\r\n")
            await asyncio.wait_for(server.close(), 2.0)    # must not wait for the stream, which never ends
            rest = await asyncio.wait_for(reader.read(), 2.0)
            writer.close()
            return rest.count(b"event: tick")
        self.assertEqual(self.serve(body), 3)
