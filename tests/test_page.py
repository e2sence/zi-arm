"""The operator's page against the project's rules and the protocol."""
import os
import re
import shutil
import subprocess
import unittest

from tests.helpers import ROOT
from zi_arm.app.commands import COMMANDS
from zi_arm.app.session import NOTES, PROTOCOL
from zi_arm.domain.errors import CODES

WEB = os.path.join(ROOT, "web")
VENDORED = {"three.min.js", "three.LICENSE", "meshes.json"}      # third-party library and generated model data
MAX_LINES = 200


def page_files():
    for base, _, names in os.walk(WEB):
        for name in sorted(names):
            if name not in VENDORED:
                yield os.path.join(base, name)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class Page(unittest.TestCase):
    def test_no_file_is_longer_than_200_lines(self):
        seen = 0
        for path in page_files():
            seen += 1
            count = read(path).count("\n")
            self.assertLessEqual(count, MAX_LINES, "%s has %d lines" % (os.path.relpath(path, ROOT), count))
        self.assertGreater(seen, 10)

    def test_every_language_has_words_for_every_code(self):
        for language in ("ru", "en", "zh"):
            name = os.path.join("web", "js", "lang", language + ".js")
            texts = read(os.path.join(ROOT, name))
            for code in CODES + NOTES:
                self.assertTrue(re.search(r"\b%s: \(" % code, texts), "%s has no text for '%s'" % (name, code))

    def test_the_page_speaks_the_process_s_version_of_the_protocol(self):
        """Seen in a browser on 2026-12-18: the process went to 7, the page stayed at 6 and would not link."""
        self.assertIn("export const PROTOCOL = %d;" % PROTOCOL, read(os.path.join(WEB, "js", "link.js")))
        self.assertEqual(read(os.path.join(ROOT, "docs", "PROTOCOL.md")).split("\n")[0], "# Protocol, version %d" % PROTOCOL)

    def test_the_protocol_document_lists_every_code_and_command(self):
        doc = read(os.path.join(ROOT, "docs", "PROTOCOL.md"))
        for name in CODES + NOTES + tuple(COMMANDS):
            self.assertTrue("`%s`" % name in doc, "docs/PROTOCOL.md does not mention `%s`" % name)

    def test_the_page_only_sends_commands_that_exist(self):
        sent = set()
        for path in page_files():
            if path.endswith(".js"):
                sent |= set(re.findall(r"op: '([a-z_]+)'", read(path)))
                sent |= set(re.findall(r"send\('([a-z_]+)'", read(path)))
        self.assertGreater(len(sent), 12)
        self.assertEqual(sent - set(COMMANDS), set())

    def test_kinematics_stays_on_the_server(self):
        # docs/DECISIONS.md, D4: the page asks `plan`; an inverse solution needs acos or asin
        for path in page_files():
            if path.endswith(".js"):
                self.assertIsNone(re.search(r"Math\.(acos|asin)|WebSocket", read(path)), os.path.relpath(path, ROOT))

    def test_everything_the_page_loads_exists(self):
        html = read(os.path.join(WEB, "index.html"))
        loaded = re.findall(r'(?:src|href)="([^"]+)"', html)
        self.assertGreaterEqual(len(loaded), 5)
        for ref in loaded:
            self.assertTrue(os.path.isfile(os.path.join(WEB, ref)), ref)
        for path in page_files():
            if path.endswith(".js"):
                for ref in re.findall(r"from '(\./[^']+)'", read(path)):
                    self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(path), ref)), "%s imports %s" % (path, ref))

    def test_no_third_party_hosts(self):
        for path in page_files():
            if path.endswith((".html", ".js", ".css")):
                self.assertIsNone(re.search(r"https?://", read(path)), os.path.relpath(path, ROOT))

    @unittest.skipUnless(shutil.which("node"), "Node is not installed: the page's own tests are skipped")
    def test_every_table_keeps_its_columns(self):
        """A table whose columns follow its numbers twitches at every update (D47)."""
        css = "".join(read(p) for p in page_files() if p.endswith(".css"))
        fixed = {name for selectors in re.findall(r"([^{}]+)\{[^}]*table-layout: fixed", css)
                 for name in re.findall(r"\.([\w-]+)\s*(?:,|$)", selectors.strip(), re.M)}
        tables = re.findall(r"<table([^>]*)>", read(os.path.join(WEB, "index.html")))
        self.assertEqual(len(tables), 5)
        for attributes in tables:
            name = re.search(r'class="([\w-]+)"', attributes)
            self.assertTrue(name and name.group(1) in fixed, attributes)

    def test_the_pages_own_tests_pass(self):
        tests = sorted(os.path.join("web", "tests", n) for n in os.listdir(os.path.join(WEB, "tests")))
        done = subprocess.run(["node", "--test"] + tests, cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout[-3000:])
