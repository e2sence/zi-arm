"""An arm that is not complete yet: joints marked "absent" in the settings are stood in for by
simulated ones, the installed controllers are real (docs/DECISIONS.md, D25)."""
import asyncio
import sys
import types
import unittest

from tests.helpers import MemoryStore, settings
from tests.test_bus_contract import BusContract
from tests.test_moteus_driver import Controller, Register, Router
from zi_arm import config, preflight
from zi_arm.__main__ import build_bus
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.core.arm import Arm
from zi_arm.core.ports import Command
from zi_arm.drivers.sim import SimBus
from zi_arm.drivers.split import SplitBus


def incomplete():
    """The example arm with only the shoulder and the elbow installed."""
    cfg = settings()
    for j in cfg["joints"][2:]:
        j["absent"] = True
    return cfg


class Recording(SimBus):
    def __init__(self, start):
        super().__init__(start)
        self.asked = []

    async def exchange(self, commands, dt):
        self.asked.append(sorted(commands))
        return await super().exchange(commands, dt)


def split(cfg):
    start, missing = config.sim_start(cfg), config.absent(cfg)
    installed = Recording({i: t for i, t in start.items() if i not in missing})
    stand_in = Recording({i: start[i] for i in missing})
    return SplitBus(installed, stand_in, missing), installed, stand_in


class SplitBusContract(BusContract, unittest.TestCase):
    def setUp(self):
        self.cfg = incomplete()
        self.ids = [j["id"] for j in self.cfg["joints"]]

    def make_bus(self):
        return split(self.cfg)[0]


class Absent(unittest.TestCase):
    def test_the_settings_name_the_absent_joints_and_the_wiring_of_the_rest(self):
        cfg = incomplete()
        self.assertEqual(config.absent(cfg), [3, 4])
        self.assertEqual(config.wiring(cfg), ({"1": [1, 2], "2": []}, [1, 2]))
        self.assertEqual(config.wiring(settings()), ({"1": [1, 2], "2": [3, 4]}, [1, 2, 3, 4]))
        cfg["joints"][3]["absent"] = "yes"
        self.assertRaises(config.ConfigError, config.check, cfg)

    def test_each_command_goes_to_the_bus_that_has_its_joint(self):
        bus, installed, stand_in = split(incomplete())
        got = asyncio.run(bus.exchange({1: None, 2: Command(0.1, 0.2, 0.3, 0.5), 3: None, 4: None}, 0.02))
        self.assertEqual((installed.asked, stand_in.asked), ([[1, 2]], [[3, 4]]))
        self.assertEqual(sorted(got), [1, 2, 3, 4])

    def test_the_whole_arm_runs_on_it(self):
        async def go():
            cfg = incomplete()
            arm = Arm(cfg, split(cfg)[0])
            await arm.start()
            try:
                arm.grip()
                await arm.move([70.0, -110.0, 50.0, -20.0])
                hello = Session(arm, Programs(MemoryStore()), False).hello()
                return arm.angles(), [j["absent"] for j in hello["joints"]]
            finally:
                arm.cycle.targets = None
                await arm.cycle.stop()
        angles, absent = asyncio.run(go())
        for got, want in zip(angles, [70.0, -110.0, 50.0, -20.0]):
            self.assertAlmostEqual(got, want, delta=0.5)
        self.assertEqual(absent, [False, False, True, True])

    def test_the_check_asks_and_judges_only_what_is_installed(self):
        cfg = incomplete()
        bus, installed, stand_in = split(cfg)
        lines = []
        ok = asyncio.run(preflight.check(bus, cfg, out=lines.append, period=0.0))
        self.assertTrue(ok)
        self.assertEqual(stand_in.asked, [])
        self.assertIn("not installed", lines[3])
        self.assertIn("not installed", lines[4])
        self.assertIn("all 2 controllers answer; nothing was commanded; 2 not installed", lines[-1])

    def test_the_composition_root_gives_the_real_bus_only_the_installed_controllers(self):
        vendor = types.SimpleNamespace(Register=Register, INT8=0, F32=3, Controller=Controller,
                                       QueryResolution=lambda: types.SimpleNamespace())
        sys.modules["moteus"], sys.modules["moteus_pi3hat"] = vendor, types.SimpleNamespace(Pi3HatRouter=Router)
        self.addCleanup(lambda: [sys.modules.pop(name) for name in ("moteus", "moteus_pi3hat")])
        bus = build_bus(incomplete(), sim=False)
        self.assertIsInstance(bus, SplitBus)
        self.assertEqual(sorted(bus._installed._ctrl), [1, 2])
        self.assertEqual(bus._installed._transport.bus_map, {1: [1, 2], 2: []})
        self.assertEqual(type(build_bus(settings(), sim=False)).__name__, "MoteusBus")
        self.assertIsInstance(build_bus(incomplete(), sim=True), SimBus)        # a simulated arm is whole
