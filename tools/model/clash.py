"""Where the arm can hit itself: the study behind the `travel` numbers in arm.json
(docs/DECISIONS.md, D5). Run it again whenever the sled, the head bracket, the phone or
link 2 change shape, and put its findings into `travel`.

    python3 tools/model/clash.py <assembly.step> [arm.json, default arm.example.json]

It meshes every body finely and, with a collision library, tries the head and the lift bars
against the links and the base: over the field at a set of lens heights, then at every head
turn and elbow angle for a set of lift angles. Every pose is also put to the rule the arm
itself uses (zi_arm/domain/envelope.py with `travel`): a hit in a pose the rule allows is
what must never be printed. Takes a few minutes."""
import base64
import json
import os
import sys

import cadquery as cq
import fcl
import numpy as np
from OCP.TopLoc import TopLoc_Location

import build

sys.path.insert(0, build.REPO)
from zi_arm.domain import kin                                # noqa: E402  the one kinematics of the project
from zi_arm.domain.envelope import Envelope                  # noqa: E402  and the one rule
from zi_arm.domain.errors import Refusal                     # noqa: E402

LIFTS = (-30, -28, -27, -26, -25, -20, 0, 30)               # degrees; the lift's range is -30..30
ELBOWS = range(-165, 1, 15)
HEIGHTS = 7                                                  # lens heights tried over the field, evenly spaced
GRID = 13                                                    # field points along each side


def matrix(trsf):
    return np.array([[trsf.Value(r, c) for c in (1, 2, 3, 4)] for r in (1, 2, 3)] + [[0, 0, 0, 1]], dtype=float)


def solid(vertices, faces):
    model = fcl.BVHModel()
    model.beginModel(len(vertices), len(faces))
    model.addSubModel(np.asarray(vertices, dtype=float), np.asarray(faces, dtype=np.int32))
    model.endModel()
    return fcl.CollisionObject(model, fcl.Transform())


def load(step_path, spec, kept):
    """name -> (group, collision object), each body meshed finely in the frame of its group.
    Bodies that are not in the assembly file (the phone) come from kept.json as they are."""
    found, home = build.bodies(step_path, spec["step"]), build.frames(spec["meta"], spec["home"])
    out = {}
    for name, part in spec["parts"].items():
        if name in found:
            local = cq.Shape.cast(found[name].Moved(TopLoc_Location(home[part["group"]].Inverted())))
            vertices, faces = local.tessellate(0.15, 0.3)
            out[name] = (part["group"], solid([(p.x, p.y, p.z) for p in vertices], faces))
    for r in kept:
        out[r["name"]] = (r["group"], solid(np.frombuffer(base64.b64decode(r["v"]), "<f4").reshape(-1, 3),
                                            np.frombuffer(base64.b64decode(r["i"]), "<u4").reshape(-1, 3)))
    return out


class Study:
    def __init__(self, objects, meta):
        self.objects, self.meta = objects, meta
        group = lambda *names: [n for n, (g, _) in objects.items() if g in names]      # noqa: E731
        self.moving, self.post = group("head", "drive", "follow"), group("g3")
        self.arm, self.low = group("base", "g1", "g2"), group("base", "g1")

    def place(self, q):
        frames = {g: matrix(t) for g, t in build.frames(self.meta, q).items()}
        for g, obj in self.objects.values():
            obj.setTransform(fcl.Transform(frames[g][:3, :3], frames[g][:3, 3]))

    def hits(self, q, these, those, gap=False):
        """(pairs that touch at joint angles q, the smallest distance between the rest)."""
        self.place(q)
        touching, least = [], (float("inf"), None)
        for a in these:
            for b in those:
                one, other = self.objects[a][1], self.objects[b][1]
                if fcl.collide(one, other, fcl.CollisionRequest(), fcl.CollisionResult()):
                    touching.append((a, b))
                elif gap:
                    d = fcl.distance(one, other, fcl.DistanceRequest(), fcl.DistanceResult())
                    least = min(least, (d, (a, b)))
        return touching, least


def runs(angles):
    out = []
    for a in sorted(angles):
        if out and a == out[-1][1] + 1:
            out[-1][1] = a
        else:
            out.append([a, a])
    return ", ".join("%d..%d" % tuple(r) for r in out)


def allowed(rule, q):
    try:
        rule.check(q)
        return True
    except Refusal:
        return False


def sweep(study, rule):
    """Returns the number of hits in poses the rule allows."""
    print("head and lift bars against links and base, head turn in 1 degree steps, every elbow angle:")
    wrong = 0
    for lift in LIFTS:
        bad, missed, who = set(), set(), set()
        for elbow in ELBOWS:
            for turn in range(-170, 171):
                q = (0, elbow, turn, lift)
                touching, _ = study.hits(q, study.moving, study.arm)
                if touching:
                    bad.add(turn)
                    who |= set(touching)
                    if allowed(rule, q):
                        missed.add(turn)
        wrong += len(missed)
        print("  lift %4d: %s%s" % (lift, ("hits at head turn %s  %s" % (runs(bad), sorted(who))) if bad else "clear",
                                    ("   ALLOWED BY THE RULE at %s" % runs(missed)) if missed else ""), flush=True)
    return wrong


def field(study, rule, cfg):
    """Returns the number of hits in poses the rule allows."""
    g, f = cfg["geometry"], cfg["field"]
    lo, hi = kin.lens_z(g, cfg["joints"][3]["min"]), kin.lens_z(g, cfg["joints"][3]["max"])
    least, count, refused, wrong = (float("inf"), None, None), 0, 0, 0
    heights = [lo + 1.0 + (hi - lo - 2.0) * k / (HEIGHTS - 1) for k in range(HEIGHTS)]
    if rule.on:                                              # and the lowest lift at which the rule allows every head turn
        heights.append(kin.lens_z(g, rule.above - rule.tol + 0.01))
    for z in sorted(heights):
        for i in range(GRID):
            for j in range(GRID):
                x, y = f["x0"] + f["size"] * i / (GRID - 1), f["size"] * (j / (GRID - 1) - 0.5)
                q = kin.ik(x, y, z, 0.0, g)
                count += 1
                if not allowed(rule, q):
                    refused += 1                             # the arm will not stand here: nothing to check
                    continue
                a, gap = study.hits(q, study.moving, study.arm, gap=True)
                b, _ = study.hits(q, study.post, study.low)
                if a or b:
                    wrong += 1
                    print("  HIT IN A POSE THE RULE ALLOWS (%.0f, %.0f, %.0f): %s" % (x, y, z, a + b), flush=True)
                least = min(least, (gap[0], gap[1], (round(x), round(y), round(z))))
    print("field, frame square to the table: %d poses, %d refused by the rule, %d hits in the rest;\n"
          "  smallest clearance %.1f mm between %s at %s" % (count, refused, wrong, least[0], least[1], least[2]))
    return wrong


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    with open(os.path.join(build.HERE, "parts.json"), encoding="utf-8") as fh:
        SPEC = json.load(fh)
    with open(os.path.join(build.HERE, "kept.json"), encoding="utf-8") as fh:
        KEPT = json.load(fh)
    with open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(build.REPO, "arm.example.json"), encoding="utf-8") as fh:
        CFG = json.load(fh)
    STUDY, RULE = Study(load(sys.argv[1], SPEC, KEPT), SPEC["meta"]), Envelope(CFG.get("travel"))
    print("travel in the settings:", CFG.get("travel"))
    WRONG = field(STUDY, RULE, CFG) + sweep(STUDY, RULE)
    print("the rule covers every hit found" if not WRONG else "THE RULE ALLOWS %d POSES THAT HIT: change `travel`" % WRONG)
    sys.exit(1 if WRONG else 0)
