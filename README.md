# zi-arm

Control software for the camera arm of a [Zone Inspect](https://github.com/e2sence/zone-inspect)
station. A four-axis arm carries a phone over a board; this process moves the arm, keeps the
per-recipe programs of where to stand and when to shoot, and serves the operator's page.

One process, no build step. On a development machine it runs a simulated arm and needs only
Python 3.8+ (the tests are run on 3.11, 3.13 and 3.15). On the station (Raspberry Pi 4, pi3hat, four moteus controllers) it needs the
vendor driver as well.

    ./run.sh --sim        # then open http://localhost:8080/
    ./test.sh             # every test, nothing to install (the page's own tests run if Node is present)

## Status

| Part | State |
|---|---|
| Kinematics, self-collision rule, motion, programs | working, tested on the simulated arm |
| HTTP interface (docs/PROTOCOL.md) | working, tested |
| Operator's page, with a Controllers tab (reports, settings) | working; checked in headless Chromium only: docs/DEBT.md, item 9 |
| Controller check (`--check`), first-run procedure | written, tested on the simulated arm: docs/FIRST_RUN.md |
| moteus bus on the pi3hat | written, never run on hardware: docs/DEBT.md, item 1 |
| Zone Inspect link (inspecting a board) | written, tested against a stand-in, never run against the service: docs/DEBT.md, item 2 |

## Where to read

| Document | For |
|---|---|
| CLAUDE.md | for whoever picks the work up, person or AI assistant: rules, how a change is made, where things stand |
| docs/ARCHITECTURE.md | layers, ports, the rules every change must keep |
| docs/PROTOCOL.md | the HTTP interface: commands, events, refusal codes |
| docs/FIRST_RUN.md | the first power-on of a built arm, stage by stage |
| docs/OPERATIONS.md | settings, running on the Pi, deployment, teaching a program |
| docs/DECISIONS.md | why things are the way they are, with the options that lost |
| docs/DEBT.md | what is known to be missing or unproven |

## Layout

    zi_arm/domain     pure calculations: kinematics, timing, self-collision envelope, steps
    zi_arm/core       the arm: command cycle, joints, motion; the bus port
    zi_arm/drivers    the bus: simulation, moteus on pi3hat
    zi_arm/app        the station: hand control, program editor, runner
    zi_arm/adapters   files and HTTP
    web/              the operator's page (ES modules, no build step) and the arm's model
    station/          what is installed on the Pi: the systemd unit and its installer
    tools/model/      makes the arm's model and the self-collision numbers from the CAD assembly (development machine only)
    tests/            unit, contract, scenario, protocol and architecture tests

## Licence

Proprietary: see LICENSE. `web/three.min.js` is three.js under its own MIT licence
(`web/three.LICENSE`).
