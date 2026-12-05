"""Programs: for a recipe, the list of steps the arm does for one board.

The name of a program is the name of the Zone Inspect recipe it serves. Stored document:
    {"<name>": {"note": "...", "updated": "2026-12-05 09:40", "steps": [step, ...]}}
Steps are described in zi_arm/domain/steps.py.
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

    def _save(self, touched=None):
        if touched in self.data:
            self.data[touched]["updated"] = time.strftime("%Y-%m-%d %H:%M")
        self._store.save(self.data)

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
