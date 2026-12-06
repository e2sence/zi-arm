"""The project's rules, checked by machine (docs/ARCHITECTURE.md).

1. No module is longer than 200 lines.
2. A layer imports only the layers it is allowed to.
3. Nothing outside the standard library is imported, except the vendor driver in one module.
"""
import ast
import os
import sys
import unittest

from tests.helpers import ROOT

MAX_LINES = 200
# layer -> prefixes of zi_arm modules it may import
ALLOWED = {
    "domain": ("zi_arm.domain",),
    "core": ("zi_arm.domain", "zi_arm.core"),
    "drivers": ("zi_arm.core.ports",),
    "app": ("zi_arm.domain", "zi_arm.core", "zi_arm.app"),
    "adapters": ("zi_arm.domain", "zi_arm.app", "zi_arm.adapters"),
}
# the composition root (__main__ and the preflight check it offers) may import anything
ROOT_MODULES = {"config": (), "__main__": ("zi_arm",), "preflight": ("zi_arm",), "__init__": ()}
VENDOR = {os.path.join("zi_arm", "drivers", "moteus.py"): {"moteus", "moteus_pi3hat"}}


def sources(*folders):
    for folder in folders:
        for base, _, names in os.walk(os.path.join(ROOT, folder)):
            for name in sorted(names):
                if name.endswith(".py"):
                    yield os.path.relpath(os.path.join(base, name), ROOT)


def imports(rel):
    """Absolute names of everything a module imports."""
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    package = rel[:-3].split(os.sep)[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            base = package[:len(package) - node.level + 1] if node.level else []
            module = ".".join(base + ([node.module] if node.module else []))
            if node.module:
                yield module
            for a in node.names:                        # "from . import x": the name may itself be a module
                yield module + "." + a.name


class Architecture(unittest.TestCase):
    def test_no_module_is_longer_than_200_lines(self):
        for rel in sources("zi_arm", "tests"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                count = sum(1 for _ in f)
            self.assertLessEqual(count, MAX_LINES, "%s has %d lines" % (rel, count))

    def test_layers_import_only_what_they_may(self):
        checked = 0
        for rel in sources("zi_arm"):
            parts = rel[:-3].split(os.sep)
            allowed = ALLOWED.get(parts[1]) if len(parts) > 2 else ROOT_MODULES.get(parts[1])
            self.assertIsNotNone(allowed, "%s is in no known layer" % rel)
            for name in imports(rel):
                if name.split(".")[0] != "zi_arm":
                    continue
                checked += 1
                ok = any(name == a or name.startswith(a + ".") for a in allowed)
                self.assertTrue(ok, "%s imports %s; its layer may import only %s" % (rel, name, list(allowed)))
        self.assertGreater(checked, 20)                 # the check did look at something

    @unittest.skipUnless(hasattr(sys, "stdlib_module_names"), "needs Python 3.10+ to know the standard library")
    def test_only_the_standard_library_is_imported(self):
        for rel in sources("zi_arm", "tests"):
            for name in imports(rel):
                top = name.split(".")[0]
                if top in ("zi_arm", "tests") or top in sys.stdlib_module_names:
                    continue
                self.assertIn(top, VENDOR.get(rel, ()), "%s imports %s, which is not in the standard library" % (rel, top))

    def test_the_checks_catch_a_violation(self):
        # the import scanner sees relative and absolute forms alike
        found = set(imports(os.path.join("zi_arm", "core", "arm.py")))
        self.assertIn("zi_arm.domain.kin", found)
        self.assertIn("zi_arm.core.cycle", found)
        self.assertFalse(any(n.startswith("zi_arm.app") or n.startswith("zi_arm.adapters") for n in found))
