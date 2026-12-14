# Architecture

## Rules

These are checked by `tests/test_architecture.py` and `tests/test_page.py`; a change that
breaks one does not merge.

1. No module is longer than 200 lines.
2. A layer imports only the layers listed for it below.
3. Only the Python standard library is imported. The single exception is the vendor driver
   (`moteus`, `moteus_pi3hat`) inside `zi_arm/drivers/moteus.py`.

And by review:

4. No workarounds. A shortcut that cannot be avoided is written into docs/DEBT.md with its
   reason before it is merged.
5. Code without a test is not done.
6. A decision that someone could reasonably reverse is written into docs/DECISIONS.md.
7. `main` always passes `./test.sh`.

## Layers

Dependencies point downward only.

| Layer | Holds | May import |
|---|---|---|
| `adapters` | HTTP server, the API, the JSON file store | `domain`, `app`, `adapters` |
| `app` | the station: session, hand control, program editor, runner, board inspection | `domain`, `core`, `app` |
| `core` | the arm: command cycle, joints, motion, the bus port | `domain`, `core` |
| `domain` | pure calculations: kinematics, timing, envelope, steps, refusals | `domain` |
| `drivers` | bus implementations: simulation, moteus | `core.ports` only |

`zi_arm/__main__.py` is the composition root. It is the only module that knows which bus,
which store and which server are in use, and the only one allowed to import every layer.
`zi_arm/preflight.py` (the `--check` mode) belongs to it and has the same freedom.
`zi_arm/config.py` reads and checks the settings file and imports no layer.

`tools/` is not part of the program. `tools/model` makes `web/meshes.json` and the `travel`
numbers from the CAD assembly on a development machine, and is the one place where third-party
libraries are allowed (docs/DECISIONS.md, D34). Nothing in `zi_arm/` may import it.

`domain` does no I/O and reads no clock, so its tests need nothing but the functions.

## Ports

A port is an interface a layer defines for something it needs from outside.

| Port | Defined in | Implementations |
|---|---|---|
| `Bus` | `core/ports.py` | `drivers/sim.py` (SimBus), `drivers/moteus.py` (MoteusBus), `drivers/split.py` (SplitBus: installed controllers plus stand-ins for joints not installed) |
| `Pushable` | `core/ports.py` | SimBus: a bus whose joints a hand can move |
| `Tunable` | `core/ports.py` | every bus: the controllers' own settings, read and written by name, and the controller's zero; used by `core/bench.py` |
| `Store` | `app/ports.py` | `adapters/jsonfile.py` (JsonFile); the tests' MemoryStore |
| `Archive` | `app/ports.py` | `adapters/journaldir.py` (JournalDir): recordings of the motion journal |
| `Inspector` | `app/ports.py` | `adapters/zoneinspect.py` (ZoneInspect), `adapters/fakeinspect.py` (FakeInspect, simulated stations only) |

The simulated arm is not a mode inside the program. It is another implementation of `Bus`,
chosen in the composition root. The same contract test (`tests/test_bus_contract.py`) runs
against every bus.

## How a command travels

    page -> POST /api/command -> adapters/api.py -> app/commands.py -> a handler in
    app/manual.py | app/editor.py | app/runner.py -> core/arm.py -> core/motion.py
    -> core/cycle.py -> the bus

1. `adapters/api.py` decodes JSON and maps a `Refusal` to an HTTP status. It decides nothing.
2. `app/commands.py` finds the handler by the command's name.
3. The handler checks the request and either answers at once or starts a motion through
   `Session.begin`. Only one motion exists at a time; a new one cancels the old one. A command
   that is refused changes nothing.
4. `core/motion.py` asks `domain/envelope.py` for the legs of the move, sets the targets and
   the pace for each leg, and waits for arrival and rest.
5. `core/cycle.py` sends a command to every controller in every period, whatever else is
   happening, and stops the whole arm if a controller faults, times out or falls silent.

State travels the other way as an event stream (`GET /api/events`).

## The page

`web/` is plain ES modules loaded by the browser as they are: no framework, no bundler, no npm
packages. three.js is vendored as one file. The same 200-line rule applies, checked by
`tests/test_page.py`.

| Module | Holds |
|---|---|
| `js/main.js` | the page's state `S` and the wiring |
| `js/link.js` | the protocol: hello, commands, a recording, the event stream |
| `js/logic.js` | everything derived from the state; pure, tested with Node |
| `js/events.js` | what the monitor shows: the event log's lines from one state to the next, the live table's rows; pure, tested with Node |
| `js/monitor.js` | the monitor: the live table of the joints (Move tab) and the event log under every tab |
| `js/now.js` | the Work tab's right side: the step in hand and the board, in large |
| `js/tabs.js` | the tabs (Work, Move, Program, Controllers) and the fold of the event log; what a tab shows is in `css/layout.css` |
| `js/texts.js` | the operator's language: chooses one of the dictionaries, words the page's standing text |
| `js/lang/` | every word shown, per language: `<lang>.js` codes in words, `<lang>.ui.js` what modules say, `<lang>.page.js` the standing words of index.html |
| `js/scene.js`, `js/armview.js`, `js/overlay.js` | the 3D view, the arm and its ghost, field and camera cone |
| `js/status.js`, `js/manual.js` | the side panel: status, stop, hand control |
| `js/programs.js`, `js/steps.js` | the program dock under the 3D view: toolbar and the table of steps |
| `js/camera.js` | pairing the phone that is the station's camera |
| `js/look.js` | what the camera sees: a frame on request, a zone tried, any picture by its number |
| `js/setup.js` | joint set-up: zeros and directions |
| `js/journal.js` | the motion journal: save, list, replay on the model |
| `js/controllers.js` | the tabs and the Controllers tab: what the drives report |
| `js/tuning.js` | on the same tab: the controllers' own settings against arm.json |
| `js/pace.js` | on the same tab: each joint's speed and acceleration, with the picture of a move |
| `js/dom.js` | element helpers |

The page computes no kinematics. It poses the model from the joint angles in the state, takes
the lens pose from the state, and asks the `plan` command when it needs joint angles for a point.
A module changes `S` and calls `app.render()`; nothing else is shared.

## Refusals

Every "cannot do this" is a `domain.errors.Refusal` with a machine code and parameters, never
display text. The page owns the wording and the language. The codes are part of the protocol.

## Coordinates and units

Origin on the table under the J1 axis; X along the straight arm, Y sideways, Z up; millimetres.
Joint angles in degrees. Controller positions in turns, and only inside `core` and `drivers`.
A pose is `(x, y, z, yaw)`: the table point under the lens, the lens height, the turn of the frame.
Programs store poses, not joint angles, so they survive re-zeroing a joint.

## Adding things

- A command: a handler in the fitting `app` module, its name in that module's `COMMANDS`,
  a row in docs/PROTOCOL.md, a test in `tests/test_commands.py`.
- A refusal or note code: `domain/errors.py` CODES or `app/session.py` NOTES, a row in
  docs/PROTOCOL.md, a line in each `web/js/lang/<lang>.js`. The tests fail until all three agree.
- Fitting a program to the board: `domain/fit.py` (the plane transform), `app/register.py` (going round the marks).
- A step type: `domain/steps.py` (shape), `app/runner.py` (what it does), tests for both.
- A bus: a class in `drivers/` that satisfies `Bus`, a subclass of `BusContract` in the tests,
  one line in `build_bus` in `__main__.py`.
- An outside service: a port in `app/ports.py`, an implementation in `adapters/`, a fake in
  the tests.
