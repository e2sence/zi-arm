"""The process as the operating system sees it: started from the command line, stopped by a signal."""
import asyncio
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import unittest

from tests.helpers import ROOT, http


def launch(tmp, *extra):
    return subprocess.Popen([sys.executable, "-m", "zi_arm", "--sim", "--host", "127.0.0.1",
                             "--programs", os.path.join(tmp, "programs.json")] + list(extra),
                            cwd=ROOT, stderr=subprocess.PIPE, text=True)


def port_of(process):
    """The port from the start-up line."""
    line = process.stderr.readline()
    found = re.search(r"http://[^:]+:(\d+)/", line)
    if not found:
        raise AssertionError("no start-up line: %r" % line)
    return int(found.group(1))


@unittest.skipIf(os.name == "nt", "signals as on Linux and macOS")
class Process(unittest.TestCase):
    def test_sigterm_and_sigint_stop_it_cleanly(self):
        for sig in (signal.SIGTERM, signal.SIGINT):
            with tempfile.TemporaryDirectory() as tmp:
                p = launch(tmp, "--port", "0")
                try:
                    port = port_of(p)
                    status, _, body = asyncio.run(http(port, "POST", "/api/command", {"op": "power"}))
                    self.assertEqual((status, json.loads(body)), (200, {"ok": True}))
                    p.send_signal(sig)
                    self.assertEqual(p.wait(timeout=20), 0)             # lowered the lift, motors off, then left
                    self.assertIn("stopped", p.stderr.read())
                finally:
                    p.kill()
                    p.stderr.close()

    def test_a_taken_port_is_a_message_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = launch(tmp, "--port", "0")
            try:
                second = launch(tmp, "--port", str(port_of(first)))
                err = second.stderr.read()
                self.assertEqual(second.wait(timeout=10), 2)        # "cannot start": the service does not retry it
                second.stderr.close()
                self.assertIn("cannot start: port", err)
                self.assertIn("--port", err)
                self.assertNotIn("Traceback", err)
            finally:
                first.send_signal(signal.SIGTERM)
                first.wait(timeout=20)
                first.stderr.close()

    def test_missing_settings_are_a_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = launch(tmp, "--config", os.path.join(tmp, "none.json"))
            err = p.stderr.read()
            self.assertEqual(p.wait(timeout=10), 2)
            p.stderr.close()
            self.assertIn("arm.example.json", err)
            self.assertNotIn("Traceback", err)
