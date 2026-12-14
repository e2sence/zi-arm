"""python3 -m zi_arm --check [--sim]        ask every controller for its state and exit
python3 -m zi_arm [--sim] [--port 8080] [--host 0.0.0.0] [--config arm.json] [--programs programs.json]
                     [--inspect inspect.json] [--journal journal/]

The composition root: the only place that knows which bus, which store and which server are in use."""
import argparse
import asyncio
import errno
import logging
import os
import signal
import sys

from . import config, preflight
from .adapters.api import Api
from .adapters.http import Server
from .adapters.jsonfile import JsonFile
from .adapters.journaldir import JournalDir
from .app.journal import Recorder
from .app.programs import Programs
from .app.session import Session
from .core.arm import Arm
from .domain.errors import Refusal

log = logging.getLogger("zi_arm")


def build_inspector(settings, sim, arm):
    """(inspector, kind): Zone Inspect when inspect.json is there; a stand-in that always passes
    for a simulated station without one; nothing for a real station without one."""
    if settings:
        from .adapters.zoneinspect import ZoneInspect
        return ZoneInspect(settings["url"], settings["key"], settings["station"]), "live"
    if sim:
        from .adapters.fakeinspect import FakeInspect
        return FakeInspect(arm.pose), "fake"
    return None, "off"


def build_bus(cfg, sim):
    if sim:
        from .drivers.sim import SimBus
        return SimBus(config.sim_start(cfg))
    from .drivers.moteus import MoteusBus
    bus = MoteusBus(*config.wiring(cfg), cfg.get("watchdog_s", 0.5))
    missing = config.absent(cfg)
    if not missing:
        return bus
    from .drivers.sim import SimBus
    from .drivers.split import SplitBus
    start = config.sim_start(cfg)
    return SplitBus(bus, SimBus({i: start[i] for i in missing}), missing)


async def serve(cfg, sim, host, port, programs_path, started=None, inspection=None, settings_path=None,
                journal_dir=None):
    """Run the station until cancelled. started: a future that receives (session, port)."""
    arm = Arm(cfg, build_bus(cfg, sim))
    await arm.start()
    settings = JsonFile(settings_path) if settings_path else None
    session = Session(arm, Programs(JsonFile(programs_path)), sim, *build_inspector(inspection, sim, arm), settings=settings)
    if journal_dir:
        session.recorder = Recorder(session, JournalDir(journal_dir))
        session.recorder.start()
    api = Api(session)
    server = Server(api.routes(), api.streams(), os.path.join(config.ROOT, "web"))
    try:
        port = await server.start(host, port)
        log.info("%s, page at http://%s:%d/", "SIMULATED arm" if sim else "arm on pi3hat",
                 "localhost" if host in ("0.0.0.0", "") else host, port)
        if started:
            started.set_result((session, port))
        await asyncio.Event().wait()
    finally:
        await server.close()
        await session.close()                          # lowers the lift and switches the motors off


async def until_stopped(work):
    """Run until Ctrl+C or a service manager's SIGTERM; either way the work is cancelled, so its
    cleanup runs. Without this a SIGTERM would kill the process with the motors still on."""
    task = asyncio.ensure_future(work)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, task.cancel)
        except NotImplementedError:                    # Windows: Ctrl+C still arrives as KeyboardInterrupt
            pass
    try:
        await task
    except asyncio.CancelledError:
        log.info("stopped")


EXIT_CANNOT_START = 2                                  # station/zi_arm.service does not restart on this status


def cannot_start(why):
    print("zi_arm: cannot start: %s" % why, file=sys.stderr)
    return EXIT_CANNOT_START


def main():
    p = argparse.ArgumentParser(prog="zi_arm", description="Control process of the Zone Inspect station arm")
    p.add_argument("--sim", action="store_true", help="simulated arm, no hardware")
    p.add_argument("--check", action="store_true", help="ask every controller for its state, command nothing, exit")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--config", default=None, help="settings file (default: arm.json next to the package)")
    p.add_argument("--programs", default=os.path.join(config.ROOT, "programs.json"))
    p.add_argument("--inspect", default=None, help="Zone Inspect settings (default: inspect.json next to the package)")
    p.add_argument("--journal", default=os.path.join(config.ROOT, "journal"), help="folder for motion recordings")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    try:
        cfg = config.load(a.config, sim=a.sim)
        if a.check:
            sys.exit(0 if asyncio.run(preflight.check(build_bus(cfg, a.sim), cfg)) else 1)
        inspection = config.load_inspection(a.inspect)
        path = config.locate(a.config, a.sim)
        asyncio.run(until_stopped(serve(cfg, a.sim, a.host, a.port, a.programs, inspection=inspection,
                                        settings_path=path if config.writable(path) else None,
                                        journal_dir=a.journal)))
    except (config.ConfigError, Refusal) as e:
        sys.exit(cannot_start(str(e)))
    except OSError as e:
        if e.errno == errno.EADDRINUSE:
            sys.exit(cannot_start("port %d is taken, most likely by a zi_arm that is still running. "
                                  "Stop that one, or start this one with --port <another>" % a.port))
        sys.exit(cannot_start(str(e)))
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
