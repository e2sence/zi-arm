"""The Zone Inspect adapter against a stand-in for the service, over real HTTP."""
import asyncio
import gc
import json
import threading
import unittest
import warnings
from http.server import BaseHTTPRequestHandler, HTTPServer

from zi_arm.adapters.zoneinspect import ZoneInspect
from zi_arm.domain.errors import Refusal


class Service:
    """Answers like Zone Inspect's station API, from a script: {(method, path): [answers]};
    an answer is (status, dict). Every request is recorded with its key and body."""

    def __init__(self, script):
        self.script = {k: list(v) for k, v in script.items()}
        self.seen = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                outer.seen.append((self.command, self.path, self.headers.get("X-Auth-Key"), body))
                answers = outer.script.get((self.command, self.path))
                status, data = answers.pop(0) if len(answers) > 1 else answers[0] if answers else (404, {"error": "nope"})
                raw = json.dumps(data).encode() if isinstance(data, dict) else data
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = _serve

            def log_message(self, *args):
                pass
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


SESSION = (200, {"session": "S1", "zones": [{"n": 1, "label": "XP1", "box": [0, 0, 1, 1]}, {"n": 2, "label": "XP2"}]})
CAMERA = (200, {"token": "tok", "url": "https://zi/mobile/station?token=tok", "qr": ["10", "01"], "online": True})
BOARD = (200, {"serial": "SN9", "type": "QR", "previous": {"count": 3}})


class Adapter(unittest.TestCase):
    def talk(self, script, body, **options):
        service = Service(script)
        self.addCleanup(service.close)
        client = ZoneInspect(service.url + "/", "apk_test", "robot-1", pause=0.01, **options)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = asyncio.run(body(client))
            gc.collect()
        self.assertEqual([str(w.message) for w in caught if issubclass(w.category, ResourceWarning)], [])
        return result, service.seen

    def test_one_board(self):
        script = {("POST", "/api/v1/station/session"): [SESSION], ("POST", "/api/v1/station/camera"): [CAMERA],
                  ("POST", "/api/v1/station/S1/board"): [BOARD],
                  ("POST", "/api/v1/station/S1/zone/2"): [(200, {"zone": 2, "label": "XP2", "status": "defect", "verdict": "missing part"})],
                  ("POST", "/api/v1/station/S1/finish"): [(200, {"serial": "SN9", "verdict": "fail", "reason": "defect", "url": "https://zi/r/7"})]}

        async def body(c):
            return (await c.open("INT38(2)"), await c.board(), await c.zone(2), await c.finish())
        (zones, board, zone, result), seen = self.talk(script, body)
        self.assertEqual(zones, [{"n": 1, "label": "XP1"}, {"n": 2, "label": "XP2"}])
        self.assertEqual(board, {"serial": "SN9", "previous": 3})
        self.assertEqual(zone, {"zone": 2, "label": "XP2", "status": "defect", "verdict": "missing part"})
        self.assertEqual(result, {"serial": "SN9", "verdict": "fail", "reason": "defect", "url": "https://zi/r/7"})
        self.assertEqual([(m, p) for m, p, _, _ in seen],
                         [("POST", "/api/v1/station/session"), ("POST", "/api/v1/station/camera"),
                          ("POST", "/api/v1/station/S1/board"), ("POST", "/api/v1/station/S1/zone/2"),
                          ("POST", "/api/v1/station/S1/finish")])
        self.assertTrue(all(key == "apk_test" for _, _, key, _ in seen))
        self.assertEqual(json.loads(seen[0][3]), {"recipe": "INT38(2)", "station": "robot-1"})
        self.assertEqual(seen[2][3], "camera=tok")      # the service takes the phone's frame itself
        self.assertEqual(seen[3][3], "camera=tok")

    def test_camera_pairing(self):
        async def body(c):
            return await c.camera(), await c.camera(new=True)
        (first, second), seen = self.talk({("POST", "/api/v1/station/camera"): [CAMERA]}, body)
        self.assertEqual(first, {"url": "https://zi/mobile/station?token=tok", "qr": ["10", "01"], "online": True})
        self.assertEqual([json.loads(b)["new"] for _, _, _, b in seen], [False, True])

    def test_the_services_no_becomes_a_refusal_with_its_reason(self):
        script = {("POST", "/api/v1/station/session"): [(404, {"error": "recipe_not_found", "message": "No published recipe"})]}

        async def body(c):
            with self.assertRaises(Refusal) as r:
                await c.open("nope")
            return r.exception
        refusal, seen = self.talk(script, body)
        self.assertEqual((refusal.code, refusal.params), ("inspection_refused", {"reason": "recipe_not_found", "text": "No published recipe"}))
        self.assertEqual(len(seen), 1)                  # a plain no is not retried

    def test_a_leftover_board_is_dropped_and_a_lost_session_reopened(self):
        script = {("POST", "/api/v1/station/session"): [SESSION], ("POST", "/api/v1/station/camera"): [CAMERA],
                  ("POST", "/api/v1/station/S1/abort"): [(200, {"dropped": "OLD"})],
                  ("POST", "/api/v1/station/S1/board"): [(409, {"error": "board_open"}), BOARD,
                                                         (404, {"error": "session_not_found"}), BOARD]}

        async def body(c):
            await c.open("R")
            return await c.board(), await c.board()
        (first, second), seen = self.talk(script, body)
        self.assertEqual((first["serial"], second["serial"]), ("SN9", "SN9"))
        paths = [p.rsplit("/", 1)[-1] for _, p, _, _ in seen]
        self.assertEqual(paths, ["session", "camera", "board", "abort", "board", "board", "session", "board"])

    def test_server_errors_are_retried_then_reported_unreachable(self):
        script = {("POST", "/api/v1/station/session"): [(503, {"error": "unavailable"}), SESSION]}

        async def body(c):
            return await c.open("R")
        zones, seen = self.talk(script, body)
        self.assertEqual((len(zones), len(seen)), (2, 2))

        async def dead(c):
            with self.assertRaises(Refusal) as r:
                await c.open("R")
            return r.exception.code
        code, seen = self.talk({("POST", "/api/v1/station/session"): [(500, {})]}, dead, retries=2)
        self.assertEqual((code, len(seen)), ("inspection_unreachable", 2))

    def test_nobody_listening(self):
        async def body():
            c = ZoneInspect("http://127.0.0.1:9", "k", "robot-1", timeout=1.0, retries=2, pause=0.01)
            with self.assertRaises(Refusal) as r:
                await c.open("R")
            return r.exception
        refusal = asyncio.run(body())
        self.assertEqual((refusal.code, refusal.params), ("inspection_unreachable", {"url": "http://127.0.0.1:9"}))
