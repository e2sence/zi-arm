"""Recordings as JSON files in a folder: the Archive port (zi_arm/app/ports.py).
Only the newest `keep` recordings stay; older ones are deleted when a new one is saved."""
import json
import os
import time

KEEP = 50
PIECE = 100                                            # items of a list encoded in one go: about 20 KB of a recording
PAUSE_S = 0.001                                        # and the pause after each, in which other threads run
ENCODE = json.JSONEncoder(separators=(",", ":"), ensure_ascii=False).encode


class JournalDir:
    def __init__(self, folder, keep=KEEP):
        self.folder = folder
        self.keep = keep

    def _path(self, name):
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in name):
            raise KeyError(name)                        # a name is never a path
        return os.path.join(self.folder, name + ".json")

    def save(self, name, document):
        """Called from a worker thread. The text is made a piece at a time with a pause after each:
        encoding holds the interpreter, and the command cycle must get it back within a millisecond
        or two, not after the whole recording (docs/DECISIONS.md, D33)."""
        os.makedirs(self.folder, exist_ok=True)
        path = self._path(name)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("{")
            for n, (key, value) in enumerate(document.items()):
                f.write(("," if n else "") + ENCODE(key) + ":")
                if not isinstance(value, list):
                    f.write(ENCODE(value))
                    continue
                f.write("[")
                for i in range(0, len(value), PIECE):
                    f.write(("," if i else "") + ENCODE(value[i:i + PIECE])[1:-1])
                    time.sleep(PAUSE_S)
                f.write("]")
            f.write("}")
        os.replace(tmp, path)
        for old in self.names()[self.keep:]:
            os.remove(self._path(old))

    def names(self):
        try:
            found = [n[:-5] for n in os.listdir(self.folder) if n.endswith(".json")]
        except FileNotFoundError:
            return []
        return sorted(found, reverse=True)              # names begin with the time of saving

    def read(self, name):
        """The recording as it was written, not parsed: the page reads it, this process only passes it on."""
        try:
            with open(self._path(name), "rb") as f:
                return f.read()
        except FileNotFoundError:
            raise KeyError(name)
