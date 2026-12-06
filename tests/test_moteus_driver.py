"""The moteus bus against a stand-in for the vendor library: what it sends, how it reads the
answers, and that a controller which does not answer cannot stop the exchange with the others.
The real controllers are met by tests/test_bus_contract.py on the Pi."""
import asyncio
import enum
import sys
import types
import unittest

from zi_arm.core.ports import Command, MODE_POSITION, MODE_STOPPED


class Register(enum.IntEnum):
    MODE, POSITION, VELOCITY, TORQUE, TRAJECTORY_COMPLETE, VOLTAGE, TEMPERATURE, FAULT = 0, 1, 2, 3, 11, 13, 14, 15


class Reply:
    def __init__(self, cid, values):
        self.id, self.values = cid, values


class Controller:
    def __init__(self, id, query_resolution, transport):
        self.id = id

    def make_stop(self, query):
        return ("stop", self.id, {})

    def make_position(self, **kw):
        return ("position", self.id, kw)


class Router:
    """Like the vendor's transport: cycle() returns only when every controller asked has answered."""
    silent = set()
    complete = 0

    def __init__(self, servo_bus_map):
        self.bus_map, self.sent = servo_bus_map, []

    async def cycle(self, frames):
        self.sent.extend(frames)
        if any(cid in self.silent for _, cid, _ in frames):
            await asyncio.Event().wait()
        return [Reply(cid, {Register.MODE: MODE_POSITION if kind == "position" else MODE_STOPPED,
                            Register.POSITION: kw.get("position", 0.25), Register.VELOCITY: 0.0, Register.TORQUE: 0.1,
                            Register.TRAJECTORY_COMPLETE: self.complete, Register.VOLTAGE: 24.0,
                            Register.TEMPERATURE: 30, Register.FAULT: 0}) for kind, cid, kw in frames]


class MoteusDriver(unittest.TestCase):
    def setUp(self):
        vendor = types.SimpleNamespace(Register=Register, INT8=0, F32=3, Controller=Controller,
                                       QueryResolution=lambda: types.SimpleNamespace())
        sys.modules["moteus"], sys.modules["moteus_pi3hat"] = vendor, types.SimpleNamespace(Pi3HatRouter=Router)
        self.addCleanup(lambda: [sys.modules.pop(name) for name in ("moteus", "moteus_pi3hat")])
        Router.silent, Router.complete = set(), 0
        from zi_arm.drivers.moteus import MoteusBus
        self.bus = MoteusBus({"1": [1, 2], "2": [3, 4]}, [1, 2, 3, 4], watchdog_s=0.5)

    def exchange(self, commands):
        return asyncio.run(self.bus.exchange(commands, 0.02))

    def test_the_wiring_reaches_the_vendor_as_port_numbers(self):
        self.assertEqual(self.bus._transport.bus_map, {1: [1, 2], 2: [3, 4]})

    def test_off_is_a_stop_and_a_command_is_a_position_under_limits_with_the_watchdog(self):
        got = self.exchange({1: None, 2: Command(0.1, 0.2, 0.3, 0.8, 0.05)})
        (kind1, _, _), (kind2, _, kw) = self.bus._transport.sent
        self.assertEqual((kind1, kind2), ("stop", "position"))
        self.assertEqual(kw, {"position": 0.1, "velocity": 0.0, "velocity_limit": 0.2, "accel_limit": 0.3,
                              "maximum_torque": 0.8, "feedforward_torque": 0.05, "watchdog_timeout": 0.5, "query": True})
        self.assertEqual((got[1].mode, got[1].position, got[1].voltage, got[1].temperature), (MODE_STOPPED, 0.25, 24.0, 30))
        self.assertEqual((got[2].mode, got[2].position), (MODE_POSITION, 0.1))

    def test_done_is_believed_only_in_position_mode(self):
        Router.complete = 1
        got = self.exchange({1: None, 2: Command(0.1, 0.2, 0.3, 0.8)})
        self.assertEqual((got[1].done, got[2].done), (False, True))

    def test_a_silent_controller_costs_its_wait_and_the_others_still_answer(self):
        Router.silent = {2, 4}
        got = self.exchange({i: None for i in (1, 2, 3, 4)})
        self.assertEqual(sorted(got), [1, 3])
        self.assertEqual(len(self.bus._transport.sent), 4)             # every command went out all the same
