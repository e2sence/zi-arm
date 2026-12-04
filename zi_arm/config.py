"""The arm's settings file."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path=None, sim=False):
    """arm.json next to the package; in simulation the example file will do."""
    if path is None:
        path = os.path.join(ROOT, "arm.json")
        if not os.path.exists(path) and sim:
            path = os.path.join(ROOT, "arm.example.json")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except OSError:
        raise SystemExit("No %s: copy arm.example.json to arm.json and set the controller ids" % path)
    ids = [j["id"] for j in cfg["joints"]]
    if len(set(ids)) != len(ids):
        raise SystemExit("%s: two joints share a controller id" % path)
    for j in cfg["joints"]:
        if j.get("sign", 1) not in (1, -1):
            raise SystemExit("%s: %s sign must be 1 or -1" % (path, j["name"]))
        if not j["min"] < j["max"]:
            raise SystemExit("%s: %s min must be below max" % (path, j["name"]))
    cfg["_path"] = path
    return cfg
