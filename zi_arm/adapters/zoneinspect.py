"""Zone Inspect over its station API: the Inspector port (zi_arm/app/ports.py).

Six requests, as in Zone Inspect's own client (integrations/station/zi_station.py), on the
standard library. urllib blocks, so every request runs in a worker thread. The service takes
the frames from the paired phone itself ("camera=<token>"): nothing but JSON travels here.
"""
import asyncio
import json
import time
import urllib.error
import urllib.request

from ..domain.errors import Refusal

CLIENT = "zi-arm/1"
REOPEN = ("session_not_found", "recipe_changed")       # the service lost the session, or the recipe moved on


class ZoneInspect:
    def __init__(self, url, key, station, timeout=20.0, retries=3, pause=1.0):
        self.url, self.key, self.station = url.rstrip("/"), key, station
        self.timeout, self.retries, self.pause = timeout, retries, pause
        self.recipe = None
        self.session = None
        self.token = None                               # of the paired phone

    # ---- transport (worker thread) ---------------------------------------------
    def _send(self, method, path, body, content_type):
        request = urllib.request.Request(self.url + path, data=body, method=method)
        request.add_header("X-Auth-Key", self.key)
        request.add_header("User-Agent", CLIENT)
        if content_type:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as reply:
                return json.loads(reply.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            with e:                                     # the error carries the open reply: read it and close it
                try:
                    said = json.loads(e.read().decode("utf-8"))
                except ValueError:
                    said = {}
            if e.code >= 500:
                raise OSError("HTTP %d" % e.code)
            raise Refusal("inspection_refused", reason=said.get("error", "http_%d" % e.code),
                          text=said.get("message", ""))

    def _call(self, method, path, body=None, content_type=None):
        """A network failure or a 5xx is retried: every request is safe to repeat."""
        for attempt in range(self.retries):
            try:
                return self._send(method, path, body, content_type)
            except (urllib.error.URLError, OSError, ValueError):
                if attempt + 1 < self.retries:
                    time.sleep(self.pause * (1 + 2 * attempt))
        raise Refusal("inspection_unreachable", url=self.url)

    async def _ask(self, method, path, data=None, form=None):
        if data is not None:
            body, kind = json.dumps(data).encode("utf-8"), "application/json"
        elif form is not None:
            body, kind = form.encode("utf-8"), "application/x-www-form-urlencoded"
        else:
            body, kind = None, None
        return await asyncio.get_running_loop().run_in_executor(None, self._call, method, path, body, kind)

    # ---- the port --------------------------------------------------------------
    async def open(self, recipe):
        info = await self._ask("POST", "/api/v1/station/session", {"recipe": recipe, "station": self.station})
        self.recipe, self.session = recipe, info["session"]
        return [{"n": z["n"], "label": z.get("label", "")} for z in info["zones"]]

    async def camera(self, new=False):
        c = await self._ask("POST", "/api/v1/station/camera", {"station": self.station, "new": bool(new)})
        self.token = c["token"]
        return {"url": c["url"], "qr": c.get("qr", []), "online": bool(c.get("online"))}

    async def _frame(self, path):
        """A request the service answers from the phone's frame."""
        if self.token is None:
            await self.camera()
        return await self._ask("POST", path, form="camera=" + self.token)

    async def board(self):
        path = "/api/v1/station/%s/board"
        try:
            b = await self._frame(path % self.session)
        except Refusal as r:
            if r.params.get("reason") == "board_open":  # a board left over from a crash
                await self.abort()
            elif r.params.get("reason") in REOPEN:
                await self.open(self.recipe)
            else:
                raise
            b = await self._frame(path % self.session)
        return {"serial": b["serial"], "previous": (b.get("previous") or {}).get("count", 0)}

    async def zone(self, n):
        z = await self._frame("/api/v1/station/%s/zone/%d" % (self.session, n))
        return {"zone": z["zone"], "label": z.get("label", ""), "status": z["status"], "verdict": z.get("verdict") or ""}

    async def finish(self):
        r = await self._ask("POST", "/api/v1/station/%s/finish" % self.session)
        return {"serial": r["serial"], "verdict": r["verdict"], "reason": r.get("reason", ""), "url": r.get("url", "")}

    async def abort(self):
        await self._ask("POST", "/api/v1/station/%s/abort" % self.session)
