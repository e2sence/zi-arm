"""Programs as the application keeps them, on an in-memory store."""
import unittest

from tests.helpers import MemoryStore
from zi_arm.app.programs import Programs
from zi_arm.domain.errors import Refusal

MOVE = {"type": "move", "x": 450, "y": 0, "z": 160}


class ProgramsTest(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.p = Programs(self.store)
        self.p.create("A")

    def refused(self, code, call, *args):
        with self.assertRaises(Refusal) as r:
            call(*args)
        self.assertEqual(r.exception.code, code)

    def test_every_change_is_saved(self):
        saves = self.store.saves
        self.p.add("A", MOVE)
        self.p.note("A", "fixture 2")
        self.assertEqual(self.store.saves, saves + 2)
        self.assertEqual(Programs(self.store).data, self.p.data)       # a fresh start reads the same
        self.assertIn("updated", self.store.data["A"])

    def test_steps_insert_replace_reorder_remove(self):
        self.assertEqual(self.p.add("A", MOVE), 0)
        self.assertEqual(self.p.add("A", {"type": "park"}), 1)
        self.assertEqual(self.p.add("A", {"type": "shot", "zone": "1"}, at=1), 1)
        self.assertEqual([s["type"] for s in self.p.steps("A")], ["move", "shot", "park"])
        self.p.replace("A", 1, {"type": "wait", "s": 2})
        self.p.reorder("A", 2, 0)
        self.assertEqual([s["type"] for s in self.p.steps("A")], ["park", "move", "wait"])
        self.p.remove("A", 0)
        self.assertEqual([s["type"] for s in self.p.steps("A")], ["move", "wait"])
        self.assertEqual(self.p.add("A", {"type": "park"}, at=99), 2)   # past the end means at the end

    def test_copy_is_independent(self):
        self.p.add("A", MOVE)
        self.p.note("A", "n")
        self.p.create("B", copy_of="A")
        self.p.replace("B", 0, dict(MOVE, x=500))
        self.assertEqual(self.p.steps("A")[0]["x"], 450.0)
        self.assertEqual(self.p.data["B"]["note"], "n")

    def test_refusals(self):
        self.refused("program_exists", self.p.create, "A")
        self.refused("no_program", self.p.create, "C", "nope")
        self.refused("no_program", self.p.steps, "nope")
        self.refused("no_program", self.p.delete, "nope")
        self.refused("no_step", self.p.remove, "A", 0)
        self.refused("no_step", self.p.replace, "A", -1, MOVE)
        self.refused("bad_step", self.p.add, "A", {"type": "fly"})
        self.assertEqual(self.p.steps("A"), [])         # nothing half-done

    def test_delete(self):
        self.p.delete("A")
        self.assertEqual(self.store.data, {})

    def test_note_is_cut(self):
        self.p.note("A", "x" * 500)
        self.assertEqual(len(self.p.data["A"]["note"]), 200)
