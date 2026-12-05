# Architecture

## Rules

These are checked by `tests/test_architecture.py`; a change that breaks one does not merge.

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
| `app` | the station: session, hand control, program editor, runner | `domain`, `core`, `app` |
| `core` | the arm: command cycle, joints, motion, the bus port | `domain`, `core` |
| `domain` | pure calculations: kinematics, timing, envelope, steps, refusals | `domain` |
| `drivers` | bus implementations: simulation, moteus | `core.ports` only |

`zi_arm/__main__.py` is the composition root. It is the only module that knows which bus,
which store and which server are in use, and the only one allowed to import every layer.
`zi_arm/config.py` reads and checks the settings file and imports no layer.

`domain` does no I/O and reads no clock, so its tests need nothing but the functions.

## Ports

A port is an interface a layer defines for something it needs from outside.

| Port | Defined in | Implementations |
|---|---|---|
| `Bus` | `core/ports.py` | `drivers/sim.py` (SimBus), `drivers/moteus.py` (MoteusBus) |
| `Pushable` | `core/ports.py` | SimBus: a bus whose joints a hand can move |
| `Store` | `app/ports.py` | `adapters/jsonfile.py` (JsonFile); the tests' MemoryStore |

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
  a section in docs/PROTOCOL.md, a test in `tests/test_commands.py`.
- A step type: `domain/steps.py` (shape), `app/runner.py` (what it does), tests for both.
- A bus: a class in `drivers/` that satisfies `Bus`, a subclass of `BusContract` in the tests,
  one line in `build_bus` in `__main__.py`.
- An outside service: a port in `app/ports.py`, an implementation in `adapters/`, a fake in
  the tests.
