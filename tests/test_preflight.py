"""The controller check: what it prints and when it says the arm is not ready."""
import asyncio
import subprocess
import sys
import unittest

from tests.helpers import ROOT, settings
from zi_arm import config, preflight
from zi_arm.core.ports import AxisState, MODE_FAULT
from zi_arm.drivers.sim import SimBus

CFG = settings()


def run_check(bus):
    lines = []
    ok = asyncio.run(preflight.check(bus, CFG, out=lines.append, period=0.0))
    return ok, lines


class Recording(SimBus):
    def __init__(self):
        super().__init__(config.sim_start(CFG))
        self.sent = []

    async def exchange(self, commands, dt):
        self.sent.append(dict(commands))
        return await super().exchange(commands, dt)


class Preflight(unittest.TestCase):
    def test_a_healthy_arm(self):
        bus = Recording()
        ok, lines = run_check(bus)
        self.assertTrue(ok)
        self.assertEqual(len(lines), 5)                 # header, three joints, verdict
        self.assertIn("50/50", lines[1])
        self.assertIn("60.0", lines[1])                 # the angle by the settings' zero and sign
        self.assertIn("nothing was commanded", lines[-1])
        self.assertTrue(all(c is None for sent in bus.sent for c in sent.values()))     # only stop commands went out

    def test_a_silent_controller(self):
        class Bus(SimBus):
            async def exchange(self, commands, dt):
                out = await super().exchange(commands, dt)
                out.pop(3)
                return out
        ok, lines = run_check(Bus(config.sim_start(CFG)))
        self.assertFalse(ok)
        self.assertIn("0/50", lines[3])
        self.assertTrue(lines[-1].startswith("J3: no answer"))

    def test_a_controller_that_answers_only_sometimes(self):
        class Bus(SimBus):
            n = 0

            async def exchange(self, commands, dt):
                out = await super().exchange(commands, dt)
                self.n += 1
                if self.n % 3 == 0:
                    out.pop(2)
                return out
        ok, lines = run_check(Bus(config.sim_start(CFG)))
        self.assertFalse(ok)
        self.assertIn("34/50", lines[2])
        self.assertTrue(lines[-1].startswith("J2: answers only sometimes"))

    def test_a_fault_and_a_dead_supply(self):
        class Bus(SimBus):
            async def exchange(self, commands, dt):
                out = await super().exchange(commands, dt)
                out[1] = AxisState(out[1].position, 0.0, 0.0, MODE_FAULT, 33, False, 48.0, 25.0)
                out[3] = out[3]._replace(voltage=3.1)
                return out
        ok, lines = run_check(Bus(config.sim_start(CFG)))
        self.assertFalse(ok)
        self.assertIn("fault", lines[1])
        self.assertEqual([line.split(":")[0] for line in lines[4:]], ["J1", "J3"])
        self.assertIn("supply voltage", lines[-1])

    def test_from_the_command_line(self):
        done = subprocess.run([sys.executable, "-m", "zi_arm", "--check", "--sim"], cwd=ROOT,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("all 3 controllers answer", done.stdout)
