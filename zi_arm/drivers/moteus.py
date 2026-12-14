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

from ..core.ports import AxisState, Garbled, MODE_POSITION, MODE_STOPPED

# An answer comes within 1 ms as a rule and within 4.5 ms at worst (measured on the station, 3000
# exchanges). The wait is also spent whenever the process itself is late to look, so it is several
# times that: with 5 ms, 3 answers in 100 were counted lost while the page was in use.
REPLY_S = 0.015
CONF_S = 2.0                                           # for one line of the controller's console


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
        self._console = {}                             # {id: the vendor's Stream}, made when first needed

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

    async def _say(self, cid, line, any_answer=False):
        """One line to the controller's console (the vendor's diagnostic channel) and its answer.
        A controller that does not answer in CONF_S raises asyncio.TimeoutError."""
        answer = await asyncio.wait_for(
            self._console[cid].command(line.encode("latin1"), allow_any_response=any_answer), CONF_S)
        return answer.decode("latin1").strip()

    async def _fresh(self, cid):
        """Throw away what an earlier user of the console left unread in the controller: without
        this every answer is the answer to the question before it (seen on the station, D28)."""
        if cid not in self._console:
            self._console[cid] = self._moteus.Stream(self._ctrl[cid])
        await asyncio.wait_for(self._console[cid].flush_read(), CONF_S)

    async def read_settings(self, cid, names):
        await self._fresh(cid)
        out = {}
        for name in names:
            said = await self._say(cid, "conf get " + name, any_answer=True)
            try:
                value = float(said)
            except ValueError:
                raise Garbled("%s: %s" % (name, said))
            out[name] = None if value != value else value          # not-a-number: the setting is unset
        return out

    async def write_settings(self, cid, values):
        await self._fresh(cid)
        try:
            for name, value in values.items():
                await self._say(cid, "conf set %s %r" % (name, float(value)))
            await self._say(cid, "conf write")
        except self._moteus.CommandError as e:
            raise Garbled(str(e))

    async def set_output(self, cid, turns):
        """The three lines the vendor's moteus_tool sends for --set-offset (moteus_tool.py, do_set_offset)."""
        await self._fresh(cid)
        try:
            await self._say(cid, "d cfg-set-output %r" % float(turns))
            await self._say(cid, "conf write")
            await self._say(cid, "d rezero %r" % float(turns))
        except self._moteus.CommandError as e:
            raise Garbled(str(e))

    async def close(self):
        pass
