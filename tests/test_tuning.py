"""The controllers' own settings: read, compared with arm.json, written, taken (D27)."""
import asyncio
import sys
import types
import unittest

from tests.helpers import MemoryStore, settings
from tests.test_moteus_driver import Controller, Register, Router
from tests.test_setup import station
from zi_arm import config
from zi_arm.app import commands
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.app.tuning import SETTINGS
from zi_arm.core.arm import Arm
from zi_arm.core.ports import Tunable
from zi_arm.domain.errors import Refusal
from zi_arm.drivers.sim import SimBus
from zi_arm.drivers.split import SplitBus

KP, AMPS = "servo.pid_position.kp", "servo.max_current_A"


def by_name(controller):
    return {s["name"]: (s["want"], s["have"]) for s in controller["settings"]}


class Tuning(unittest.TestCase):
    def test_reading_lists_every_kept_setting_of_every_controller(self):
        async def body(s, do):
            await s.arm.cycle.bus.write_settings(2, {KP: 40.0})
            return await do(op="conf_read")
        got = station(body)["controllers"]
        self.assertEqual([c["name"] for c in got], ["J1", "J2", "J3", "J4"])
        self.assertEqual([s["name"] for s in got[0]["settings"]], list(SETTINGS))
        self.assertEqual(by_name(got[1])[KP], (None, 40.0))             # arm.json says nothing yet

    def test_a_wanted_value_goes_into_the_file_and_reaches_the_controller_only_when_applied(self):
        store = MemoryStore(settings(fast=False))

        async def body(s, do):
            wanted = await do(op="conf_want", joint=0, name=KP, value=250)
            before = (await s.arm.cycle.bus.read_settings(1, [KP]))[KP]
            applied = await do(op="conf_apply", joint=0)
            return wanted, before, applied
        wanted, before, applied = station(body, store)
        self.assertTrue(wanted["saved"])
        self.assertEqual(by_name(wanted["controller"])[KP], (250.0, 0.0))
        self.assertEqual(before, 0.0)
        self.assertEqual(by_name(applied["controller"])[KP], (250.0, 250.0))
        self.assertEqual(store.data["joints"][0]["controller"], {KP: 250.0})
        self.assertNotIn("controller", store.data["joints"][1])

    def test_taking_makes_the_file_say_what_the_controller_holds(self):
        store = MemoryStore(settings(fast=False))

        async def body(s, do):
            await s.arm.cycle.bus.write_settings(2, {KP: 40.0, AMPS: 6.0})
            return await do(op="conf_take", joint=1)
        taken = station(body, store)
        self.assertTrue(taken["saved"])
        self.assertEqual(by_name(taken["controller"])[AMPS], (6.0, 6.0))
        self.assertEqual(store.data["joints"][1]["controller"][KP], 40.0)
        self.assertEqual(sorted(store.data["joints"][1]["controller"]), sorted(SETTINGS))

    def test_refusals_change_nothing(self):
        async def body(s, do):
            out = []
            for msg in ({"op": "conf_want", "joint": 0, "name": "id.id", "value": 3},      # not a setting we keep
                        {"op": "conf_want", "joint": 9, "name": KP, "value": 1},
                        {"op": "conf_want", "joint": 0, "name": KP, "value": "stiff"},
                        {"op": "conf_apply", "joint": 2}):                                  # nothing wanted for it
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, msg)
                out.append(r.exception.code)
            await do(op="conf_want", joint=0, name=KP, value=250)
            await do(op="power")
            with self.assertRaises(Refusal) as r:
                await commands.execute(s, {"op": "conf_apply", "joint": 0})
            return out, r.exception.code, (await s.arm.cycle.bus.read_settings(1, [KP]))[KP]
        out, powered, held = station(body)
        self.assertEqual(out, ["bad_command"] * 4)
        self.assertEqual((powered, held), ("motor_on", 0.0))

    def test_a_joint_that_is_not_installed_has_no_controller(self):
        async def go():
            cfg = settings()
            cfg["joints"][3]["absent"] = True
            start = config.sim_start(cfg)
            bus = SplitBus(SimBus({i: start[i] for i in (1, 2, 3)}), SimBus({4: start[4]}), [4])
            arm = Arm(cfg, bus)
            await arm.start()
            try:
                s = Session(arm, Programs(MemoryStore()), False)
                read = await commands.execute(s, {"op": "conf_read"})
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, {"op": "conf_take", "joint": 3})
                return read["controllers"][3], r.exception.code
            finally:
                await arm.cycle.stop()
        row, code = asyncio.run(go())
        self.assertEqual((row["absent"], row["settings"], code), (True, [], "no_controller"))

    def test_settings_in_the_file_must_be_numbers_by_name(self):
        cfg = settings()
        cfg["joints"][0]["controller"] = {KP: 250}
        config.check(cfg)
        cfg["joints"][0]["controller"] = {KP: "stiff"}
        self.assertRaises(config.ConfigError, config.check, cfg)


class CommandError(RuntimeError):
    """The vendor's: the controller answered a command with ERR."""


class Console:
    """Like the vendor's Stream: one line in, the controller's answer out."""
    kept, said, silent = {"servo.pid_position.kp": "4", "servopos.position_min": "nan"}, [], False

    def __init__(self, controller):
        self.id, self.unread = controller.id, [b"left by the program before"]

    async def flush_read(self):
        self.unread = []

    async def command(self, line, allow_any_response=False):
        if Console.silent:
            await asyncio.Event().wait()
        words = line.decode().split()
        Console.said.append((self.id, line.decode()))
        if words[:2] == ["conf", "get"]:
            self.unread.append(Console.kept.get(words[2], "ERR error reading").encode())
            return self.unread.pop(0)                  # the oldest unread line, as the controller gives it
        if words[:2] == ["conf", "set"]:
            if words[2] not in Console.kept:
                raise CommandError("ERR error setting")
            Console.kept[words[2]] = words[3]
        return b""


class MoteusSettings(unittest.TestCase):
    def setUp(self):
        vendor = types.SimpleNamespace(Register=Register, INT8=0, F32=3, Controller=Controller, Stream=Console,
                                       CommandError=CommandError,
                                       QueryResolution=lambda: types.SimpleNamespace())
        sys.modules["moteus"], sys.modules["moteus_pi3hat"] = vendor, types.SimpleNamespace(Pi3HatRouter=Router)
        self.addCleanup(lambda: [sys.modules.pop(name) for name in ("moteus", "moteus_pi3hat")])
        Console.said, Console.silent = [], False
        from zi_arm.drivers import moteus
        self.module = moteus
        self.bus = moteus.MoteusBus({"1": [1, 2]}, [1, 2])

    def test_the_real_bus_talks_to_the_controllers_console(self):
        self.assertIsInstance(self.bus, Tunable)
        got = asyncio.run(self.bus.read_settings(2, ["servo.pid_position.kp", "servopos.position_min"]))
        self.assertEqual(got, {"servo.pid_position.kp": 4.0, "servopos.position_min": None})      # nan: unset
        asyncio.run(self.bus.write_settings(2, {"servo.pid_position.kp": 250}))
        self.assertEqual(Console.said[-2:], [(2, "conf set servo.pid_position.kp 250.0"), (2, "conf write")])

    def test_a_line_left_unread_by_another_program_is_not_taken_for_the_answer(self):
        """Seen on the station: without clearing the console first, every answer was the one before."""
        first = asyncio.run(self.bus.read_settings(1, ["servo.pid_position.kp"]))
        again = asyncio.run(self.bus.read_settings(1, ["servo.pid_position.kp"]))
        self.assertEqual((first, again), ({"servo.pid_position.kp": 4.0}, {"servo.pid_position.kp": 4.0}))

    def test_an_answer_that_is_not_a_number_is_a_refusal(self):
        arm = Arm(settings(), self.bus)                 # not started: only the settings path is used
        with self.assertRaises(Refusal) as r:
            asyncio.run(arm.bench.tuning(0, ["servo.no_such_setting"]))
        self.assertEqual((r.exception.code, r.exception.params["joint"]), ("bad_answer", "J1"))
        self.assertIn("servo.no_such_setting", r.exception.params["said"])
        with self.assertRaises(Refusal) as r:
            asyncio.run(arm.bench.tune(0, {"servo.no_such_setting": 1}))
        self.assertEqual(r.exception.code, "bad_answer")

    def test_a_controller_that_does_not_answer_is_a_refusal_not_a_wait(self):
        Console.silent, self.module.CONF_S = True, 0.02
        self.addCleanup(setattr, self.module, "CONF_S", 2.0)

        async def go():
            cfg = settings()
            arm = Arm(cfg, self.bus)                    # not started: only the settings path is used
            return await arm.bench.tuning(0, ["servo.pid_position.kp"])
        with self.assertRaises(Refusal) as r:
            asyncio.run(go())
        self.assertEqual(r.exception.code, "no_answer")
