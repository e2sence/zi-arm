"""The settings files: arm.json for the arm, inspect.json for the link to Zone Inspect.
docs/OPERATIONS.md explains every field."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


JOINTS = 3                                             # shoulder, elbow, head turn (D45)


class ConfigError(Exception):
    pass


def locate(path=None, sim=False):
    """The settings file in use: arm.json next to the package; a simulated arm may run from the
    example file, which is never written to."""
    if path is None:
        path = os.path.join(ROOT, "arm.json")
        if sim and not os.path.exists(path):
            path = os.path.join(ROOT, "arm.example.json")
    return path


def writable(path):
    """Settings found by set-up (joint zeros) may be written back, except into the example."""
    return os.path.basename(path) != "arm.example.json"


def load(path=None, sim=False):
    path = locate(path, sim)
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        raise ConfigError("no %s: copy arm.example.json to arm.json and set the controller ids" % path)
    except ValueError as e:
        raise ConfigError("%s is not valid JSON: %s" % (path, e))
    check(cfg, path)
    return cfg


def check(cfg, path="settings"):
    for key in ("joints", "geometry"):
        if key not in cfg:
            raise ConfigError("%s: missing \"%s\"" % (path, key))
    if len(cfg["joints"]) != JOINTS:
        raise ConfigError("%s: the arm has %d joints (shoulder, elbow, head turn), the file has %d" % (path, JOINTS, len(cfg["joints"])))
    if "lift_bar" in cfg["geometry"]:
        # a file from the arm with a lift: there lens_ahead was counted from the end of the bars
        raise ConfigError("%s: geometry.lift_bar is of the arm with a lift; remove it and give lens_ahead "
                          "from the J3 axis and lens_height over the table (docs/OPERATIONS.md)" % path)
    for key in ("L1", "L2", "lens_ahead", "lens_height"):
        if not isinstance(cfg["geometry"].get(key), (int, float)) or isinstance(cfg["geometry"].get(key), bool):
            raise ConfigError("%s: geometry.%s must be a number" % (path, key))
    zero = cfg["geometry"].get("zero_pose")
    if zero is not None and not (isinstance(zero, list) and len(zero) == len(cfg["joints"])
                                 and all(isinstance(a, (int, float)) and not isinstance(a, bool) for a in zero)):
        raise ConfigError("%s: geometry.zero_pose must be an angle for each joint" % path)
    ids = [j.get("id") for j in cfg["joints"]]
    if len(set(ids)) != len(ids):
        raise ConfigError("%s: two joints share a controller id" % path)
    for j in cfg["joints"]:
        for key in ("name", "id", "min", "max"):
            if key not in j:
                raise ConfigError("%s: a joint lacks \"%s\"" % (path, key))
        kept = j.get("controller", {})
        if not isinstance(kept, dict) or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in kept.values()):
            raise ConfigError("%s: %s controller must be settings by name, each a number" % (path, j["name"]))
        if not isinstance(j.get("absent", False), bool):
            raise ConfigError("%s: %s absent must be true or false" % (path, j["name"]))
        for key in ("velocity", "accel"):
            if not (isinstance(j.get(key, 1.0), (int, float)) and not isinstance(j.get(key, 1.0), bool) and j.get(key, 1.0) > 0):
                raise ConfigError("%s: %s %s must be a number above zero" % (path, j["name"], key))
        if j.get("sign", 1) not in (1, -1):
            raise ConfigError("%s: %s sign must be 1 or -1" % (path, j["name"]))
        if not j["min"] < j["max"]:
            raise ConfigError("%s: %s min must be below max" % (path, j["name"]))
        # a controller knows its position within one turn only; angles are read modulo 360, so a
        # joint's range must stay inside half a turn each way for the reading to be unambiguous
        if j["min"] <= -180 or j["max"] >= 180:
            raise ConfigError("%s: %s limits must lie inside -180..180" % (path, j["name"]))


def absent(cfg):
    """Controller ids of the joints that are not installed yet ("absent": true): the process stands in for them."""
    return [j["id"] for j in cfg["joints"] if j.get("absent")]


def wiring(cfg):
    """(bus_map, ids) of the controllers that are installed: what the real bus is given."""
    missing = absent(cfg)
    ids = [j["id"] for j in cfg["joints"] if j["id"] not in missing]
    return {port: [i for i in on if i in ids] for port, on in cfg.get("bus_map", {}).items()}, ids


def sim_start(cfg):
    """{controller id: turns} where each simulated joint wakes up ("sim_start", degrees)."""
    return {j["id"]: j.get("zero", 0.0) + j.get("sign", 1) * j.get("sim_start", 0.0) / 360.0 for j in cfg["joints"]}


def load_inspection(path=None):
    """inspect.json: {"url", "key", "station"}, or None when the file is not there.
    It holds an access key: it is kept out of git and is never copied by deploy.sh."""
    path = path or os.path.join(ROOT, "inspect.json")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        return None
    except ValueError as e:
        raise ConfigError("%s is not valid JSON: %s" % (path, e))
    for key in ("url", "key", "station"):
        if not isinstance(cfg.get(key), str) or not cfg[key].strip():
            raise ConfigError("%s: \"%s\" is not set" % (path, key))
    return {key: cfg[key].strip() for key in ("url", "key", "station")}
