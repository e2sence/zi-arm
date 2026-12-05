"""Recordings as JSON files in a folder: the Archive port (zi_arm/app/ports.py).
Only the newest `keep` recordings stay; older ones are deleted when a new one is saved."""
import json
import os

KEEP = 50


class JournalDir:
    def __init__(self, folder, keep=KEEP):
        self.folder = folder
        self.keep = keep

    def _path(self, name):
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in name):
            raise KeyError(name)                        # a name is never a path
        return os.path.join(self.folder, name + ".json")

    def save(self, name, document):
        os.makedirs(self.folder, exist_ok=True)
        path = self._path(name)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(document, f, separators=(",", ":"), ensure_ascii=False)
        os.replace(tmp, path)
        for old in self.names()[self.keep:]:
            os.remove(self._path(old))

    def names(self):
        try:
            found = [n[:-5] for n in os.listdir(self.folder) if n.endswith(".json")]
        except FileNotFoundError:
            return []
        return sorted(found, reverse=True)              # names begin with the time of saving

    def load(self, name):
        try:
            with open(self._path(name), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise KeyError(name)
