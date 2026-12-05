"""moteus controllers on a pi3hat (Raspberry Pi).

NOT YET RUN ON HARDWARE (docs/DEBT.md, item 1). Needs the vendor packages moteus and
moteus-pi3hat; they are imported here and nowhere else."""
from ..core.ports import AxisState, MODE_STOPPED


class MoteusBus:
    def __init__(self, bus_map, ids):
        """bus_map: {pi3hat bus number: [controller ids]}; ids: every controller id of the arm."""
        import moteus
        import moteus_pi3hat
        self._moteus = moteus
        self._transport = moteus_pi3hat.Pi3HatRouter(servo_bus_map={int(b): list(v) for b, v in bus_map.items()})
        qr = moteus.QueryResolution()
        qr.mode = moteus.INT8
        qr.fault = moteus.INT8
        qr.position = moteus.F32
        qr.velocity = moteus.F32
        qr.torque = moteus.F32
        qr.trajectory_complete = moteus.INT8
        self._ctrl = {i: moteus.Controller(id=i, query_resolution=qr, transport=self._transport) for i in ids}

    async def exchange(self, commands, dt):
        reg = self._moteus.Register
        frames = []
        for cid, c in commands.items():
            if c is None:
                frames.append(self._ctrl[cid].make_stop(query=True))
            else:
                frames.append(self._ctrl[cid].make_position(
                    position=c.position, velocity=0.0, velocity_limit=c.velocity, accel_limit=c.accel,
                    maximum_torque=c.torque, feedforward_torque=c.feedforward, query=True))
        out = {}
        for r in await self._transport.cycle(frames):
            v = r.values
            if v.get(reg.POSITION) is None:
                continue
            out[r.id] = AxisState(v.get(reg.POSITION), v.get(reg.VELOCITY) or 0.0, v.get(reg.TORQUE) or 0.0,
                                  int(v.get(reg.MODE, MODE_STOPPED)), int(v.get(reg.FAULT, 0)),
                                  bool(v.get(reg.TRAJECTORY_COMPLETE, 0)))
        return out

    async def close(self):
        pass
