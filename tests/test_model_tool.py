"""tools/model: its table of parts agrees with the model the page draws, and, when the
assembly file and the CAD libraries are at hand, building again gives the same model.

    ZI_MODEL_STEP=path/to/assembly.step python -m unittest tests.test_model_tool
"""
import ast
import base64
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest

from tests.helpers import ROOT

TOOL = os.path.join(ROOT, "tools", "model")
STEP = os.environ.get("ZI_MODEL_STEP")
LIBRARIES = {"cadquery", "OCP", "numpy", "trimesh", "fast_simplification", "fcl"}


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return json.load(f)


def box(record):
    """(min x, y, z, max x, y, z) of a body of meshes.json."""
    raw = base64.b64decode(record["v"])
    v = struct.unpack("<%df" % (len(raw) // 4), raw)
    return [min(v[k::3]) for k in range(3)] + [max(v[k::3]) for k in range(3)]


def triangles(record):
    return len(base64.b64decode(record["i"])) // 12


class PartsTable(unittest.TestCase):
    def setUp(self):
        self.spec, self.kept = read("tools", "model", "parts.json"), read("tools", "model", "kept.json")
        model = read("web", "meshes.json")
        self.meta, self.bodies = model[0]["meta"], model[1:]

    def test_it_lists_the_bodies_of_the_model_in_order_with_their_groups_and_labels(self):
        self.assertEqual(list(self.spec["parts"]), [r["name"] for r in self.bodies])
        for r in self.bodies:
            self.assertEqual(self.spec["parts"][r["name"]],
                             {k: r[k] for k in ("group", "color", "printed", "label")}, r["name"])
        self.assertEqual(self.spec["meta"], self.meta)

    def test_bodies_that_are_not_in_the_assembly_file_are_kept_as_they_are(self):
        self.assertEqual([r["name"] for r in self.kept], self.spec["step"]["not_in_file"])
        for r in self.kept:
            self.assertIn(r, self.bodies)

    def test_the_frames_agree_with_the_arm_s_geometry(self):
        g = read("arm.example.json")["geometry"]
        self.assertEqual((self.meta["L1"], self.meta["L2"]), (g["L1"], g["L2"]))        # the model's lift: docs/DEBT.md, 21

    def test_the_tool_keeps_the_project_s_rules_where_it_can(self):
        with open(os.path.join(TOOL, "requirements.txt"), encoding="utf-8") as f:
            listed = f.read()
        for name in sorted(os.listdir(TOOL)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(TOOL, name), encoding="utf-8") as f:
                source = f.read()
            self.assertLessEqual(len(source.splitlines()), 200, name)
            for node in ast.walk(ast.parse(source)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) else []
                for top in {n.split(".")[0] for n in names}:
                    if top in sys.stdlib_module_names or top == "zi_arm" or os.path.exists(os.path.join(TOOL, top + ".py")):
                        continue
                    self.assertIn(top, LIBRARIES, "%s imports %s" % (name, top))
        for package in ("cadquery", "numpy", "trimesh", "fast_simplification", "python-fcl"):
            self.assertIn(package + "==", listed)


@unittest.skipUnless(STEP and importlib.util.find_spec("cadquery"),
                     "needs ZI_MODEL_STEP=<the assembly file> and the libraries of tools/model/requirements.txt")
class Rebuild(unittest.TestCase):
    def test_building_from_the_assembly_gives_the_model_in_the_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            out = os.path.join(folder, "meshes.json")
            done = subprocess.run([sys.executable, os.path.join(TOOL, "build.py"), STEP, out],
                                  capture_output=True, text=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            with open(out, encoding="utf-8") as f:
                built = json.load(f)
        kept = read("web", "meshes.json")
        self.assertEqual(built[0], kept[0])
        self.assertEqual([r["name"] for r in built[1:]], [r["name"] for r in kept[1:]])
        for new, old in zip(built[1:], kept[1:]):
            self.assertEqual({k: new[k] for k in ("group", "color", "printed", "label")},
                             {k: old[k] for k in ("group", "color", "printed", "label")})
            for a, b in zip(box(new), box(old)):
                self.assertAlmostEqual(a, b, delta=0.5, msg=new["name"])          # mm
        total, was = sum(map(triangles, built[1:])), sum(map(triangles, kept[1:]))
        self.assertLess(abs(total - was), 0.02 * was)
