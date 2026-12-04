"""python3 -m zi_arm [--sim] [--port 8080] [--host 0.0.0.0] [--config arm.json]"""
import argparse
import asyncio

from . import config
from .bus import SimBus, MoteusBus
from .server import serve


def main():
    p = argparse.ArgumentParser(prog="zi_arm", description="Control process of the Zone Inspect station arm")
    p.add_argument("--sim", action="store_true", help="simulated arm, no hardware")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--config", default=None, help="settings file (default: arm.json next to the package)")
    a = p.parse_args()
    cfg = config.load(a.config, sim=a.sim)
    bus = SimBus(cfg) if a.sim else MoteusBus(cfg)
    try:
        asyncio.run(serve(cfg, bus, a.host, a.port, a.sim))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
