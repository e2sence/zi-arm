"""Programs: for a recipe, the list of things the arm does for one board.

File: programs.json next to the package, kept on the station.
    {"<name>": {"note": "...", "updated": "2026-12-04 17:40", "steps": [step, ...]}}
A step is one action:
    {"type": "move", "x": .., "y": .., "z": .., "yaw": 0, "label": ".."}    lens over a table point
    {"type": "shot", "zone": "serial" | 1 | 2 ...}                          take the frame of a zone
    {"type": "wait", "s": 1.5}                                              stand still
    {"type": "park"}                                                        lower the lift
The name of a program is the name of the Zone Inspect recipe it serves.
"""
import json
import os
import time

TYPES = ("move", "shot", "wait", "park")


def clean(step):
    """A step as it is stored: known fields only, numbers as numbers. ValueError if it makes no sense."""
    t = step.get("type")
    if t == "move":
        out = {"type": t, "x": round(float(step["x"]), 1), "y": round(float(step["y"]), 1),
               "z": round(float(step["z"]), 1), "yaw": round(float(step.get("yaw", 0.0)), 1)}
        if str(step.get("label", "")).strip():
            out["label"] = str(step["label"]).strip()[:40]
        return out
    if t == "shot":
        zone = str(step.get("zone", "")).strip()
        if not zone:
            raise ValueError("a shot needs its zone: serial, 1, 2 ...")
        return {"type": t, "zone": int(zone) if zone.isdigit() else zone[:20]}
    if t == "wait":
        s = float(step.get("s", 1.0))
        if not 0 <= s <= 600:
            raise ValueError("a wait is 0 to 600 seconds")
        return {"type": t, "s": round(s, 2)}
    if t == "park":
        return {"type": t}
    raise ValueError("unknown step type: %s" % t)


class Programs:
    def __init__(self, path):
        self.path = path
        self.data = {}
        try:
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)
        except OSError:
            pass

    def _save(self, name=None):
        if name in self.data:
            self.data[name]["updated"] = time.strftime("%Y-%m-%d %H:%M")
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, sort_keys=True, ensure_ascii=False)
        os.replace(tmp, self.path)

    def steps(self, name):
        if name not in self.data:
            raise KeyError("no program '%s'" % name)
        return self.data[name]["steps"]

    def create(self, name, copy_of=None):
        name = str(name).strip()
        if not name:
            raise ValueError("a program needs a name")
        if name in self.data:
            raise ValueError("program '%s' exists already" % name)
        src = self.data.get(copy_of) if copy_of else None
        self.data[name] = {"note": src["note"] if src else "", "steps": json.loads(json.dumps(src["steps"])) if src else []}
        self._save(name)

    def delete(self, name):
        if name in self.data:
            del self.data[name]
            self._save()

    def note(self, name, text):
        self.steps(name)
        self.data[name]["note"] = str(text)[:200]
        self._save(name)

    def add(self, name, step, at=None):
        s = self.steps(name)
        s.insert(len(s) if at is None else max(0, min(len(s), int(at))), clean(step))
        self._save(name)

    def set(self, name, i, step):
        s = self.steps(name)
        s[self._index(s, i)] = clean(step)
        self._save(name)

    def remove(self, name, i):
        s = self.steps(name)
        del s[self._index(s, i)]
        self._save(name)

    def move(self, name, i, to):
        s = self.steps(name)
        step = s.pop(self._index(s, i))
        s.insert(max(0, min(len(s), int(to))), step)
        self._save(name)

    @staticmethod
    def _index(s, i):
        i = int(i)
        if not 0 <= i < len(s):
            raise ValueError("no step %d" % (i + 1))
        return i
