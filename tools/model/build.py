"""The arm's model for the operator's page, from the STEP file of the assembly.

    python3 tools/model/build.py <assembly.step> [out, default web/meshes.json]

The assembly stands in one known pose ("home" in parts.json). Every body is assigned to the
link it rides on and taken back to that link's own frame, so the page can pose the arm.
Needs third-party libraries (README.md here); nothing on the station or in the tests does."""
import base64
import json
import math
import os
import sys

import cadquery as cq
import numpy as np
from OCP.BRep import BRep_Builder
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound

from read_step import leaves
from slim import slim

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


def _turn(axis, degrees, x=0.0, z=0.0):
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(x, 0, z), gp_Dir(*axis)), math.radians(degrees))
    return t


def _shift(x, y, z):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(x, y, z))
    return t


def _chain(*steps):
    """One transform that applies steps[0] first."""
    out = gp_Trsf()
    for step in steps:
        out = step.Multiplied(out)
    return out


def frames(meta, q):
    """group -> the transform from that group's own frame to the table's, at joint angles q
    (degrees: shoulder, elbow, head turn, lift). The same frames web/js/armview.js poses."""
    up, right = (0, 0, 1), (0, 1, 0)
    q1, q2, q3, lift = q
    head = [_shift(0, 0, meta["Z_POST"]), _turn(up, q3), _shift(meta["L2"], 0, 0), _turn(up, q2),
            _shift(meta["L1"], 0, 0), _turn(up, q1)]
    swing = math.radians(lift)
    return {
        "base": gp_Trsf(),
        "g1": _turn(up, q1),
        "g2": _chain(_turn(up, q2), _shift(meta["L1"], 0, 0), _turn(up, q1)),
        "g3": _chain(*head),
        "drive": _chain(_turn(right, -lift, z=meta["ZA"]), *head),
        "follow": _chain(_turn(right, -lift, z=meta["ZA"] + meta["SP"]), *head),
        "head": _chain(_shift(meta["LP"] * (math.cos(swing) - 1), 0, meta["LP"] * math.sin(swing)), *head),
    }


def _compound(shapes):
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def bodies(step_path, rules):
    """name -> shape as it stands in the assembly. How bodies are named: README.md here."""
    out, motors = {}, {name: [] for name in rules["motors"].values()}
    for names, shape in leaves(step_path):
        owner = next((n for n in names if n in rules["motors"]), None)
        if owner:                                    # of a motor only the outside is kept
            if names[-1].split(":")[0] in rules["motor_bodies"]:
                motors[rules["motors"][owner]].append(shape)
        elif names[-1] == "COMPOUND":                # loose solids the CAD program exported unnamed
            solids, each = list(rules["unnamed_solids"]), TopExp_Explorer(shape, TopAbs_SOLID)
            while each.More():
                out[solids.pop(0)] = each.Current()
                each.Next()
        else:
            out[names[-1].replace(".step", "")] = shape
    out.update({name: _compound(shapes) for name, shapes in motors.items()})
    return out


def record(name, part, shape, spec):
    """One body of meshes.json: its triangles in the frame of its group."""
    linear, angular = spec["tessellation"]["printed" if part["printed"] else "bought"]
    vertices, faces = cq.Shape.cast(shape).tessellate(linear, angular)
    v = np.asarray([(p.x, p.y, p.z) for p in vertices], dtype="<f4")
    f = np.asarray(faces, dtype="<u4")
    rule = spec["slim"]
    if not part["printed"] and len(f) > rule["over_triangles"]:
        v, f = slim(v, f, rule["keep_boards"] if "board" in name else rule["keep"])
    return dict(name=name, label=part["label"], group=part["group"], color=part["color"], printed=part["printed"],
                v=base64.b64encode(v.tobytes()).decode(), i=base64.b64encode(f.tobytes()).decode()), len(f)


def build(step_path, out_path):
    with open(os.path.join(HERE, "parts.json"), encoding="utf-8") as f:
        spec = json.load(f)
    with open(os.path.join(HERE, "kept.json"), encoding="utf-8") as f:
        kept = {r["name"]: r for r in json.load(f)}
    found, parts = bodies(step_path, spec["step"]), spec["parts"]
    unknown = sorted(set(found) - set(parts))
    missing = sorted(set(parts) - set(found) - set(spec["step"]["not_in_file"]))
    if unknown or missing:
        raise SystemExit("the assembly and parts.json disagree.\n  in the file, not in parts.json: %s\n"
                         "  in parts.json, not in the file: %s" % (unknown or "-", missing or "-"))
    home = frames(spec["meta"], spec["home"])
    records, triangles = [], 0
    for name, part in parts.items():
        if name in kept:
            records.append(kept[name])
            continue
        local = found[name].Moved(TopLoc_Location(home[part["group"]].Inverted()))
        rec, count = record(name, part, local, spec)
        records.append(rec)
        triangles += count
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump([{"meta": spec["meta"]}] + records, f, ensure_ascii=False, separators=(",", ":"))
    print("%s: %d bodies, %d triangles, %d bytes" % (out_path, len(records), triangles, os.path.getsize(out_path)))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "web", "meshes.json"))
