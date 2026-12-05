"""python3 -m zi_arm [--sim] [--port 8080] [--host 0.0.0.0] [--config arm.json] [--programs programs.json]

The composition root: the only place that knows which bus, which store and which server are in use."""
import argparse
import asyncio
import logging
import os
import sys

from . import config
from .adapters.api import Api
from .adapters.http import Server
from .adapters.jsonfile import JsonFile
from .app.programs import Programs
from .app.session import Session
from .core.arm import Arm
from .domain.errors import Refusal

log = logging.getLogger("zi_arm")


def build_bus(cfg, sim):
    if sim:
        from .drivers.sim import SimBus
        return SimBus(config.sim_start(cfg))
    from .drivers.moteus import MoteusBus
    return MoteusBus(cfg["bus_map"], [j["id"] for j in cfg["joints"]])


async def serve(cfg, sim, host, port, programs_path, started=None):
    """Run the station until cancelled. started: a future that receives (session, port)."""
    arm = Arm(cfg, build_bus(cfg, sim))
    await arm.start()
    session = Session(arm, Programs(JsonFile(programs_path)), sim)
    api = Api(session)
    server = Server(api.routes(), api.streams(), os.path.join(config.ROOT, "web"))
    port = await server.start(host, port)
    log.info("%s, page at http://%s:%d/", "SIMULATED arm" if sim else "arm on pi3hat",
             "localhost" if host in ("0.0.0.0", "") else host, port)
    if started:
        started.set_result((session, port))
    try:
        await asyncio.Event().wait()
    finally:
        await server.close()
        await session.close()                          # lowers the lift and switches the motors off


def main():
    p = argparse.ArgumentParser(prog="zi_arm", description="Control process of the Zone Inspect station arm")
    p.add_argument("--sim", action="store_true", help="simulated arm, no hardware")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--config", default=None, help="settings file (default: arm.json next to the package)")
    p.add_argument("--programs", default=os.path.join(config.ROOT, "programs.json"))
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    try:
        cfg = config.load(a.config, sim=a.sim)
        asyncio.run(serve(cfg, a.sim, a.host, a.port, a.programs))
    except (config.ConfigError, Refusal) as e:
        sys.exit("zi_arm: %s" % e)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
