"""What is installed on the station: the service unit and its installer. No Pi is needed:
the installer has a dry mode, and the unit is checked for what the process relies on."""
import os
import re
import subprocess
import unittest

from tests.helpers import ROOT
from zi_arm.__main__ import EXIT_CANNOT_START

UNIT = os.path.join(ROOT, "station", "zi_arm.service")
INSTALL = os.path.join(ROOT, "station", "install.sh")


def unit():
    with open(UNIT, encoding="utf-8") as f:
        text = f.read()
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line and not line.startswith("#"))


class Service(unittest.TestCase):
    def test_the_unit_stops_the_process_the_way_it_expects(self):
        u = unit()
        self.assertEqual(u["KillSignal"], "SIGTERM")               # the process switches the motors off on SIGTERM
        self.assertGreaterEqual(int(u["TimeoutStopSec"]), 20)      # stopping the motion and closing the bus
        self.assertEqual(u["User"], "root")                        # the pi3hat needs it
        self.assertEqual(u["ExecStart"], "@DIR@/run.sh")
        self.assertEqual(u["WorkingDirectory"], "@DIR@")

    def test_a_start_that_cannot_work_is_not_retried(self):
        u = unit()
        self.assertEqual(u["Restart"], "on-failure")
        self.assertEqual(int(u["RestartPreventExitStatus"]), EXIT_CANNOT_START)

    def test_scripts_are_valid_shell_and_executable(self):
        for name in ("run.sh", "test.sh", "deploy.sh", os.path.join("station", "install.sh")):
            path = os.path.join(ROOT, name)
            self.assertEqual(subprocess.run(["sh", "-n", path]).returncode, 0, name)
            self.assertTrue(os.access(path, os.X_OK), name + " is not executable")

    def test_the_hardware_run_uses_the_python_that_has_the_vendor_driver(self):
        def python(**env):
            clean = {k: v for k, v in os.environ.items() if k != "ZI_HARDWARE"}
            done = subprocess.run(["sh", os.path.join(ROOT, "test.sh")], env=dict(clean, ZI_DRY="1", **env),
                                  capture_output=True, text=True)
            return done.stdout.strip()
        self.assertEqual(python(), "would run: python3")
        self.assertEqual(python(ZI_HARDWARE="1"), "would run: .venv/bin/python")

    def test_the_installer_dry_run_renders_the_unit_and_changes_nothing(self):
        done = subprocess.run(["sh", INSTALL], env=dict(os.environ, ZI_DRY="1"), capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        out = done.stdout
        self.assertNotIn("@DIR@", out)
        self.assertIn("ExecStart=%s/run.sh" % ROOT, out)
        for step in ("apt-get install -y libraspberrypi-dev", "pip install -q moteus moteus-pi3hat", "systemctl daemon-reload",
                     "systemctl enable zi_arm.service", "systemctl restart zi_arm.service"):
            self.assertIn(step, out)

    def test_deploy_never_copies_the_stations_own_files(self):
        with open(os.path.join(ROOT, "deploy.sh"), encoding="utf-8") as f:
            text = f.read()
        for name in ("arm.json", "programs.json", "inspect.json", "journal", "CLAUDE.local.md", ".venv", ".git"):
            self.assertTrue(re.search(r"--exclude %s\b" % re.escape(name), text), name)
        self.assertIn("--exclude '*.log'", text)                    # the vendor tool's calibration reports
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as f:
            ignored = f.read().split()
        for name in ("arm.json", "programs.json", "inspect.json"):
            self.assertIn(name, ignored)
