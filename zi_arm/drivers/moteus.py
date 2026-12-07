"""moteus controllers on a pi3hat (Raspberry Pi).

Written against the vendor library as of mjbots/moteus dfd74db and mjbots/pi3hat dcd58f7
(December 2026; on the station moteus 1.1.3, moteus-pi3hat 1.1.0). Needs the vendor packages
moteus and moteus-pi3hat; they are imported here and nowhere else. What has and has not been
seen on hardware: docs/DEBT.md, item 1.

The vendor's transport waits for the answer of every controller it has asked, for ever. So
each controller is asked on its own and given REPLY_S to answer: a controller that is silent
costs that long and nothing else (docs/DECISIONS.md, D24).
"""
import asyncio

from ..core.ports import AxisState, MODE_POSITION, MODE_STOPPED

# An answer comes within 1 ms as a rule and within 4.5 ms at worst (measured on the station, 3000
# exchanges). The wait is also spent whenever the process itself is late to look, so it is several
# times that: with 5 ms, 3 answers in 100 were counted lost while the page was in use.
REPLY_S = 0.015


class MoteusBus:
    def __init__(self, bus_map, ids, watchdog_s=0.5):
        """bus_map: {pi3hat bus number: [controller ids]}; ids: every controller id of the arm.

        watchdog_s goes with every position command: a controller that hears nothing for that
        long leaves position mode by itself (its servo.timeout_mode decides how). The controller's
        own default is 0.1 s, five command cycles; a pause that long can happen when the process
        writes a file, so the default here is wider."""
        import moteus
        import moteus_pi3hat
        self._moteus = moteus
        self._watchdog = watchdog_s
        self._transport = moteus_pi3hat.Pi3HatRouter(servo_bus_map={int(b): list(v) for b, v in bus_map.items()})
        qr = moteus.QueryResolution()
        qr.mode = moteus.INT8
        qr.fault = moteus.INT8
        qr.position = moteus.F32
        qr.velocity = moteus.F32
        qr.torque = moteus.F32
        qr.voltage = moteus.F32
        qr.temperature = moteus.INT8
        qr.trajectory_complete = moteus.INT8
        self._ctrl = {i: moteus.Controller(id=i, query_resolution=qr, transport=self._transport) for i in ids}

    def _frame(self, cid, c):
        if c is None:
            return self._ctrl[cid].make_stop(query=True)
        return self._ctrl[cid].make_position(
            position=c.position, velocity=0.0, velocity_limit=c.velocity, accel_limit=c.accel,
            maximum_torque=c.torque, feedforward_torque=c.feedforward,
            watchdog_timeout=self._watchdog, query=True)

    def _state(self, values):
        reg = self._moteus.Register
        mode = int(values.get(reg.MODE, MODE_STOPPED))
        # the flag keeps its old value until the controller is actually in position mode
        # (the vendor library guards against the same thing): trust it only there
        done = mode == MODE_POSITION and bool(values.get(reg.TRAJECTORY_COMPLETE, 0))
        return AxisState(values.get(reg.POSITION), values.get(reg.VELOCITY) or 0.0, values.get(reg.TORQUE) or 0.0,
                         mode, int(values.get(reg.FAULT, 0)), done,
                         values.get(reg.VOLTAGE) or 0.0, values.get(reg.TEMPERATURE) or 0.0)

    async def exchange(self, commands, dt):
        out = {}
        for cid, c in commands.items():
            try:
                replies = await asyncio.wait_for(self._transport.cycle([self._frame(cid, c)]), REPLY_S)
            except asyncio.TimeoutError:
                continue                               # silent: the command went out, no state came back
            for r in replies:
                if r.id == cid and r.values.get(self._moteus.Register.POSITION) is not None:
                    out[cid] = self._state(r.values)
        return out

    async def close(self):
        pass
