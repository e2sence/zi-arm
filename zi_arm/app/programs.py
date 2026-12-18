"""Programs: for a recipe, the list of steps the arm does for one board.

The name of a program is the name of the Zone Inspect recipe it serves. Stored document:
    {"<name>": {"note": "...", "updated": "2026-12-05 09:40", "steps": [step, ...], "fix": {...}}}
Steps are described in zi_arm/domain/steps.py. "fix" is the program fitted to where the board is
(app/register.py); it holds for the marks it was found by ("of") and goes when they change.
"""
import copy
import time

from ..domain import steps as step_model
from ..domain.errors import Refusal

MAX_NOTE = 200


class Programs:
    def __init__(self, store):
        self._store = store
        self.data = store.load()
        for program in self.data.values():              # kept by the arm with a lift: no height, no parking now (D45)
            program["steps"] = [step_model.clean(s) for s in program["steps"] if s.get("type") in step_model.TYPES]
        self.version = 0                                # counts the changes: whoever shows the programs watches it

    def _save(self, touched=None):
        if touched in self.data:
            self.data[touched]["updated"] = time.strftime("%Y-%m-%d %H:%M")
        for program in self.data.values():              # a fit is of its marks: other marks, no fit
            if "fix" in program and program["fix"]["of"] != self._marks(program["steps"]):
                del program["fix"]
        self._store.save(self.data)
        self.version += 1

    @staticmethod
    def _marks(steps):
        return [[m["zone"], m["seen"], m["at"]] for m in step_model.marks(steps)]

    def fix(self, name):
        """The program's fit to the board, or None."""
        self.steps(name)
        return self.data[name].get("fix")

    def fixed(self, name, fit):
        self.data[name]["fix"] = dict(fit, of=self._marks(self.steps(name)), when=time.strftime("%Y-%m-%d %H:%M"))
        self._save()

    def unfix(self, name=None):
        """Forget the fit of one program, or of all: the arm or the fixture is not where it was."""
        if name is not None:
            self.steps(name)
        for key in list(self.data) if name is None else [name]:
            self.data[key].pop("fix", None)
        self._save()

    def steps(self, name):
        if name not in self.data:
            raise Refusal("no_program", name=name)
        return self.data[name]["steps"]

    def create(self, name, copy_of=None):
        if name in self.data:
            raise Refusal("program_exists", name=name)
        if copy_of is not None and copy_of not in self.data:
            raise Refusal("no_program", name=copy_of)
        source = self.data.get(copy_of)
        self.data[name] = {"note": source["note"] if source else "",
                           "steps": copy.deepcopy(source["steps"]) if source else []}
        self._save(name)

    def delete(self, name):
        self.steps(name)
        del self.data[name]
        self._save()

    def note(self, name, text):
        self.steps(name)
        self.data[name]["note"] = str(text)[:MAX_NOTE]
        self._save(name)

    def add(self, name, step, at=None):
        steps = self.steps(name)
        index = len(steps) if at is None else max(0, min(len(steps), at))
        steps.insert(index, step_model.clean(step))
        self._save(name)
        return index

    def replace(self, name, index, step):
        steps = self.steps(name)
        steps[self._index(steps, index)] = step_model.clean(step)
        self._save(name)

    def remove(self, name, index):
        steps = self.steps(name)
        del steps[self._index(steps, index)]
        self._save(name)

    def reorder(self, name, index, to):
        steps = self.steps(name)
        step = steps.pop(self._index(steps, index))
        steps.insert(max(0, min(len(steps), to)), step)
        self._save(name)

    @staticmethod
    def _index(steps, index):
        if not 0 <= index < len(steps):
            raise Refusal("no_step", step=index + 1)
        return index
