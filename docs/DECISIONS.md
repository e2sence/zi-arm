# Decisions

Newest last. Each entry: what was decided, why, what lost, and what would reopen it.

## D1. Layered structure with checked rules (2026-12-05)

Five layers, dependencies downward only, 200 lines per module, enforced by tests.
Why: the project must be handed to an outside maintainer at any stage; rules that are only
written down erode. Lost: one flat package (how the two-day prototype was built).

## D2. HTTP server on the standard library (2026-12-05)

`adapters/http.py`: asyncio streams, JSON routes, Server-Sent Events, static files; one request
per connection. Why: the simulated arm then needs nothing installed (the prototype's first run
failed on `pip`), and a maintainer has no web framework to keep up to date.
Lost: aiohttp with a WebSocket (the prototype).
Reopen when: the server no longer fits one module, or the station needs authentication, file
upload or video through this server. Then put a library behind the same routes; nothing above
`adapters` changes.

## D3. Commands by POST, state by event stream (2026-12-05)

Why: works with any HTTP server, the browser reconnects the stream by itself, and both can be
exercised with `curl`. Lost: one WebSocket for both directions.

## D4. Kinematics only on the server (2026-12-05)

The page asks `plan` for a preview instead of computing joint angles itself. Why: one
implementation, and a preview reports the same refusals a move would. Lost: a second
implementation in JavaScript (the prototype), which already lacked the self-collision rule.

## D5. Self-collision as a sector rule, not geometry (2026-12-05)

Superseded by D45 (2026-12-18): the lift is gone, and `domain/envelope.py`, `travel` and `head_in_link` with it.

The arm can hit itself in one way only: with the lift low, the phone sled runs into link 2 when
the head turns far. `domain/envelope.py` holds this as two numbers: lift `above` -25 degrees is
safe at any head turn; head turns inside `clear` [-151, 120] are safe at any lift.
Evidence: mesh collision study of assembly `arm_assembly_6` (head turn in 1 degree steps at
eight lift angles and every elbow angle; 169 field points at seven heights). Collisions exist
only below -26 degrees of lift, at head turns of 122 and more or -153 and less; the result does
not depend on the elbow. Margin: 1 degree of lift, 2 degrees of head turn.
Lost: collision checking of meshes at run time (heavy, and a dependency).
Reopen when: the sled, head bracket, phone or link 2 change shape. The study is
`tools/model/clash.py` and can be run again on a new assembly file (D34).

## D6. Programs store poses, named after the recipe (2026-12-05)

Since D45 (2026-12-18) a pose is `(x, y, yaw)`: the lens has one height.

A step holds `(x, y, z, yaw)` over the table, not joint angles; the program's name is the
Zone Inspect recipe's name. Why: poses survive re-zeroing and can be corrected by typing a
number; the name is the only link needed to the recipe. Programs stay on the station for now;
the recipe stays on the server.

## D7. Refusals are codes; the page owns the words (2026-12-05)

Why: logic is testable without strings, and the operator's language changes in one file.

## D8. Motors start off; a refused command changes nothing (2026-12-05)

After start every motor is off until "Motors on" or a motion command. A command that is refused
leaves the motion in progress running. Why: no surprise motion on a real arm.

## D9. Moves are joint-space, paced to arrive together (2026-12-05)

Each controller runs its own speed/acceleration-limited profile; `domain/profile.py` scales the
limits so all joints take as long as the slowest. Why: no trajectory streaming is needed, and
between inspection points the path does not matter. Lost: Cartesian straight lines; ROS 2 with
MoveIt (far more than four axes with one known obstacle need).

## D10. Licence and third-party models (2026-12-05)

Proprietary licence, the same as zone-inspect, in a public repository. `web/meshes.json`
contains simplified geometry of the MAD 1005 and 8308 motors from their manufacturers' models,
kept as is by the owner's decision; to be replaced by plain shapes if a manufacturer objects.

## D11. The page is plain ES modules, no build step (2026-12-05)

Why: nothing to install, nothing to keep up to date, and what is in the repository is exactly
what the browser runs. Lost: a framework with a bundler. Reopen when: the panel grows past
what hand-written DOM code keeps readable.

## D12. The process stops on SIGTERM as on Ctrl+C (2026-12-05)

Both cancel the main task, so the lift is lowered and the motors are switched off before the
process leaves. Why: a service manager stops a service with SIGTERM, and without a handler the
process would die with the motors on. `kill -9` and a power cut still skip this; the mechanical
stop is what covers them.

## D13. Zone Inspect through a port, with our own small client (2026-12-05)

`app/ports.py` defines `Inspector`; `adapters/zoneinspect.py` speaks the service's station API
with urllib in a worker thread. The service takes each frame from the paired phone itself, so
no picture passes through this program.
Why not reuse Zone Inspect's `zi_station.py`: it is 303 lines with its own command line, it is
synchronous, and copying it would put a second project's file under this project's rules.
The adapter follows it request for request, and the stand-in service in
`tests/test_zoneinspect.py` is written from the service's source.
Reopen when: the station API changes; compare with `integrations/station/zi_station.py`.

## D14. A board is inspected by the whole program only; other runs are dry (2026-12-05)

`prog_run` with `inspect` loads the recipe, sends the shots to the service and finishes the
board. Without it, and for single steps or a run from the middle, a shot only pauses.
Why: a board has one start (the serial number) and one end; half a program cannot be a board,
and teaching must not create inspection records. A stop or a failed step tells the service to
drop the board, aside from the motion, so a slow service never delays a stop.

## D15. A simulated station inspects with a stand-in (2026-12-05)

With `--sim` and no inspect.json the composition root uses `FakeInspect`, which passes every
board. Why: the full cycle and its page can be rehearsed with no service, phone or network.
It cannot reach a real station: without inspect.json a real station has no inspector at all.

## D16. Joint zeros are declared, not searched for (2026-12-05)

The operator puts the arm in a reference pose and declares it (`zero`), and reverses a joint
that counts the wrong way (`flip`); the result is written to arm.json. Why: the drives are
direct, the encoders absolute within a turn, and there are no limit switches to home against.
Angles are read modulo 360 degrees, so the controller's turn count never matters; in return
every joint's limits must lie inside -180..180, which the settings check enforces.
A simulated arm on the example settings takes the declaration until restart and writes nothing.

## D17. One way onto the station: deploy.sh, then the installer (2026-12-05)

`deploy.sh` runs the tests, copies the code and runs `station/install.sh` on the Pi, which
installs the vendor driver, writes the systemd unit and restarts the service. The same two
scripts serve the first installation and every update. The unit relies on D12 (SIGTERM) and
on exit status 2 meaning "cannot start as set up", which is not retried.
Lost: a package or a container image (more machinery than one small Python program needs).

## D18. The journal is a flight recorder, not a log of everything (2026-12-05)

The last two minutes are kept in memory at 20 samples a second and written out only on a
failure or on request; 50 recordings are kept. Why: the question after a failure is "what led
up to it", and continuous logging on an SD card buys little more and wears the card.
The recorder only reads the session's state, so nothing else depends on it; recordings go
through the `Archive` port. A recording is replayed by the page with the same scene code that
shows the live arm.
Lost: recording every cycle to disk; a time-series database.

## D19. A 0.5 s command watchdog, and no disk writes in the command cycle (2026-12-06)

The controller's own default is to give up after 0.1 s without a command, five of our cycles.
Writing a recording (hundreds of kilobytes of JSON) can take that long on a Pi, and a lift that
times out stops holding. So every position command carries `watchdog_s` (0.5 s by default,
arm.json), and recordings are written in a worker thread. `cycle_ms` in the state shows the
longest gap that actually occurred, so the margin can be seen instead of assumed.
What the lift does on a timeout is the controller's `servo.timeout_mode` (docs/FIRST_RUN.md,
stage 4), not this program's choice.
Lost: keeping 0.1 s and trusting that nothing ever blocks.

## D20. A check that commands nothing (2026-12-06)

`--check` sends only stop commands and prints each controller's answers, mode, fault, supply
voltage, temperature and position. Why: on a newly wired arm the first question is whether the
controllers answer, and it must be answerable before anything can move.

## D21. A Controllers tab that only reads (2026-12-06)

The page shows what each controller and the pi3hat link report: wiring, answers out of
exchanges, mode, the controller's code in words, voltage, temperature, torque, raw position,
and the longest command gap against the watchdog. Why: the first questions on a real arm are
about the drives, and the answers should not need the vendor's console or a terminal.
Not in it, on purpose: writing controller settings (planned once the bus has run on hardware:
expected values in arm.json, the tab shows differences and applies them), assigning ids and
motor calibration (one-off jobs the vendor's tool does, and a mistake there is costly).

## D22. Each controller's zero sits in the middle of its joint's travel (2026-12-06)

Before the first motion, each joint is put at its reference position by hand and the controller
is told to read 0 there (`d cfg-set-output 0`, docs/FIRST_RUN.md, stage 4); the controller's
own limits are the joint's limits widened by 5 degrees. Why: a controller reports -0.5..0.5 turns
at power-on, and a seam inside the travel would make the same place read differently from one
power-on to the next, so the controller's limits could not describe the travel; and a new
controller's limits (-0.01..0.01 turns) refuse any start elsewhere (fault 39). The program itself
does not need this (D16: it reads angles modulo 360 and commands relative to the present
position); the controller's own protection does.
Lost: leaving the controller's limits unset (NaN) and trusting the program's: nothing would
then stop a runaway caused by the program. The exact zero is still declared on the page (D16)
and lands in arm.json as a small `zero`.
Source: mjbots/moteus dfd74db, `fw/bldc_servo_structs.h` (default limits), `fw/bldc_servo_control.h`
(start outside limit), `fw/board_debug.cc` (cfg-set-output). Not yet done on hardware.

## D23. The protocol number changes with every incompatible change (2026-12-06)

Version 2. The Controllers tab (D21) added fields to `hello` and to the state that the page
needs, and left the number at 1. A process started before that change kept serving the newer
page from disk, the page failed on the first state while drawing the panel and the 3D model
stood still with no word of why. Now the number is raised whenever a page of one version would
not work with a process of the other, and the page, on meeting another number, says so and
shows nothing live. Lost: making the page tolerate missing fields; that hides a stale process,
which on a station is a failed update.

## D24. Each controller is asked on its own and given 5 ms to answer (2026-12-07)

The vendor's transport (`Pi3HatRouter.cycle`, moteus-pi3hat 1.1.0) returns only when every
controller it has asked has answered, and a cancelled call returns nothing at all. Found on the
first power-on: `--check` with two controllers of four on the bus never ended. In motion the same
thing would stop the whole command cycle on one lost answer, and every controller would then
time out. So `drivers/moteus.py` makes one call per controller under `REPLY_S`; a silent
controller costs 5 ms of the period and is seen as silent by the cycle, as the design assumed.
Lost: one call for all under one time limit (a single silent controller would hide the answers
of the others); building the vendor's lower-level requests by hand (its internals, not its
interface). Cost: up to four exchanges with the pi3hat per period instead of one; to be measured
as "Cycle" on the Controllers tab.

## D25. An arm that is not complete runs with stand-ins for the joints not installed (2026-12-07)

Since D45 (2026-12-18) the arm has three joints; read "four" below as "all", and there is no envelope.

A joint with `"absent": true` in arm.json has no controller yet. The composition root gives the
real bus only the installed controllers and puts simulated joints in place of the others
(`drivers/split.py`); everything above the bus still has four joints. Why: the arm is powered
up joint by joint, and the page, the Controllers tab, joint set-up and hand control are needed
from the first two motors on, not only when all four answer. `--check` and the bus contract on
hardware ask and judge only what is installed; the page shows which joints are not.
Lost: a station that starts with fewer than four joints (kinematics, the envelope and programs
are written for four, and would need a second form); treating a silent controller as absent
(a broken cable would then pass for an unfinished arm: absence is declared, never guessed).
A stand-in moves as commanded and cannot be led by hand; where the lens is said to be is true
only for the installed joints. Programs taught this way are not valid for the complete arm.

Amended the same day (D24): the wait is 15 ms, not 5. Measured on the station: an answer takes
1 ms (median) and up to 4.5 ms, but with the page in use the process was at times late by more
than 5 ms itself, and 3 answers in 100 were then counted lost though they had arrived. A really
silent controller now costs 15 ms of the period; two of them stretch the period to about 35 ms,
still far inside the 500 ms watchdog, and the cycle stops the arm after 25 such periods anyway.

## D26. Rest is judged by position, not by the velocity a controller reports (2026-12-07)

After a move the arm waits until no joint has moved by more than `rest_dps` x `settle_s`
(0.15 degrees) within the last `settle_s`. It used to require the reported velocity of every
joint to stay under `rest_dps` for `settle_s`. On the station that velocity wanders: on a joint
standing with its motor off, 0.24 deg/s in the middle and up to 1.3 deg/s, one sample in five
over 0.5, while the position stays within 0.011 degrees (600 samples per joint). Eight moves in
a row ended in `not_at_rest` on a still arm. Lost: raising `rest_dps` above the noise (3 deg/s
is 20 mm/s at the lens: no longer rest for a photograph).

## D27. Controller settings are kept in arm.json and written from the page (2026-12-07)

Replaces the "only reads" of D21 for a fixed list of settings: position gains, the current
limit, the limits of travel, the derate beyond them and the timeout mode. arm.json holds what
each controller should have; the Controllers tab shows it beside what the controller has,
writes one into the other either way, and takes typed values. Why: after the first power-on
the gains and limits existed only inside the controllers, set by hand and by one-off scripts;
a replaced controller or a second arm could not be set up from the repository's records.
The bus reaches a controller's settings through the vendor's diagnostic channel on the same
transport (`Tunable` in `core/ports.py`), so no second program takes the pi3hat.
Rules: only the listed names are ever written (never the id, the calibration or the zero); a
controller is written only while its own motor is off; a refused command changes nothing.
Lost: starting the vendor's tview from the page (a Qt window on the Pi's screen, a second owner
of the pi3hat); applying the settings by itself at start (a controller would change under an
operator who did not ask). Still the vendor's tool: ids, motor calibration, the zero.

## D28. The controller's console is cleared before it is asked (2026-12-07)

On the station the first reading of settings through D27 took every answer for the answer to
the question before it, and the process dropped the request on a line that was not a number.
The cause: a controller keeps the console lines nobody read (a tool that was closed, a script
that ended early), and `conf get` answers with a bare value that says nothing about its
question. So before each reading and each writing the driver discards what is unread (the
vendor's `flush_read`, as its own tool does at start), and an answer that is not a number, or
an `ERR` to a write, is the refusal `bad_answer`: nothing is taken from that controller.
Measured on the station with the command cycle running at 50 Hz on the same controllers:
seven readings in a row the same, no answer of the cycle lost. The cost: a reading takes
0.2 s longer per controller. Lost: matching answers to questions by reading the whole
configuration (`conf enumerate`): hundreds of lines for nine values.

## D29. Speed and acceleration are changed from the page; the process draws the sums (2026-12-07)

On the first runs with three joints the arm swung at the end of a move, and the cure was partly
in the controllers (damping) and partly in how hard a move starts and stops. `velocity` and
`accel` of a joint could be changed only by editing arm.json and restarting. Now the
Controllers tab shows them in degrees and takes typed values (`pace_set`): saved in arm.json,
in force from the next move, refused while the arm moves. Beside them is the picture of a move
of a chosen length by that joint alone, speed against time: a trapezoid, or a triangle when the
move is too short to reach the speed limit. The page does not compute it: the reply carries
`time`, `ramp` and `peak` from `domain/profile.py`, the same function that paces joints moving
together, so the picture cannot drift from what the arm does (as with kinematics, D4).
Bounds: 1..360 degrees/s and 1..3600 degrees/s^2; outside them the command is refused.
What the picture is not: a measurement. The controller follows this profile only as well as
its gains let it; what the joint really did is in the motion journal.
Lost: a speed in percent for a whole program (still waiting for the owner's decision);
S-shaped ramps (the controller offers a speed and an acceleration limit, no jerk limit).

## D30. A move that does not arrive lets go of the arm, but not of the lift (2026-12-07)

Superseded by D45 (2026-12-18): no joint carries weight any more; a move that does not arrive switches every motor off.

On the first runs of J4 the lift stopped some degrees below every target (soft gains, no
feedforward yet), each move ended in `move_timeout`, and the timeout switched every motor off:
the lift fell onto its stop from wherever it was, each time. A timeout means "something is in
the way or too weak", so the joints stop pushing; it does not mean the weight may drop. Now the
joints marked `hold` that were powered keep holding where they are at that moment, exactly as
"Release motors" leaves them; the others go off. A controller fault, a watchdog or a silent
controller still switch everything off: there the process cannot trust what it commands.
Lost: nothing known. Unproven on the station (docs/DEBT.md, 15).

## D31. The controller's limits are shown in the joint's degrees (2026-12-07)

A zero declared from the page changes `zero` in arm.json and nothing in the controller, whose
limits of travel are counted from its own zero. On the station J1 was declared zero 88 degrees
away from where its controller had been zeroed: the controller then let it go from -183 to +7
degrees of the page, a move to +13 stopped at +7 and never ended, and switching on beyond +7 was
fault 39. Nothing on the page said why. Now every reading of a controller's settings carries
`reach`: its limits in the joint's degrees beside the range the page uses, and whether that
range lies inside; the Controllers tab shows it as a row and marks a joint whose range does not.
What it is not: a cure. Chosen against: moving the controller's limits when the page's zero
moves (a write to the controller hidden inside setting up, and a range that ends up near half a
turn from the controller's zero, where the count can jump by a turn after power-on). The cure
is the operator's: zero the controller itself where the joint's zero is, or set its limits.

## D32. The page draws the newest state once per frame, not every state (2026-12-07)

On the station the owner ran the page in the Pi's own browser and found a state in which the
fields answered late. Seen at that time: the browser's two busiest processes at 73 and 45
percent of a core, the control process at 64, load average 3 to 4 on four cores. The page
redrew its whole panel inside the arrival of every state, twenty times a second, and the 3D view
whenever a joint angle changed by a hundredth of a degree, which on real joints is every state.
A browser that needs longer than 50 ms for that falls behind, the states queue, and what the
page shows and answers to grows older. Now an arriving state is only kept; the panel and the
view are drawn with the next frame of the display from the newest one, and the 3D view is
redrawn when an angle changes by a tenth of a degree. A slow display now shows the newest state
late by one frame. Lost: nothing on a fast display. Not measured on the station: whether this
is all of the delay (docs/DEBT.md, 10); the load of the control process itself is item 14.

## D33. Nothing the journal does holds the command cycle (2026-12-07)

The process was at times late by tens of milliseconds on the station (44 ms on the first day,
91 ms on 2026-12-07; period 20 ms), and answers of controllers were then counted lost. Two
things the journal did were found to cause it, measured on the simulated arm with the longest
command gap reset before each (20 ms period, a development machine several times faster than
the Pi): saving a recording 34 ms, loading one 34 ms, idle 22 ms.

- Saving ran in a worker thread (D19), but the text was made by the slow form of the JSON
  encoder, which holds the interpreter for the whole recording, a fifth of a second on that
  machine for a recording of the Pi's size; the cycle got the interpreter only in turns.
  Now the worker makes the text a hundred rows at a time with the fast encoder and sleeps a
  millisecond after each piece.
- Loading read and parsed the file inside the event loop and wrote it out again as the reply:
  half a megabyte each way. Now the process does not read into a recording at all: the file's
  bytes are read in a worker thread and passed on (`POST /api/recording`; protocol 4). Listing
  the recordings and reading the page's own files go through a worker thread as well.

After the change both measure 22 ms, the same as idle. Not yet measured on the station
(docs/DEBT.md, 14). Still in the loop, and small: saving arm.json and programs.json, a few
kilobytes written and synced when a setting or a program changes (DEBT, 14).
Lost: the command `journal_load`; a recording can no longer be checked by the process before
it is sent, so a damaged file is the page's to refuse.

## D34. The model and the collision study are made by tools in the repository (2026-12-10)

Changed by D45 (2026-12-18): the collision study made the `travel` numbers, and `travel` is gone. `tools/model/clash.py`
is kept as it was and is used by nothing in the program; the model is still the arm with the lift (docs/DEBT.md, 21).

`tools/model/build.py` makes `web/meshes.json` from the STEP file of the assembly;
`tools/model/clash.py` repeats the self-collision study behind D5 and puts every pose to the
arm's own rule. Until now both had been done with one-off scripts that existed nowhere but in
the session that wrote them: a new assembly file could not have been applied by anyone else.
These tools use third-party libraries (a CAD kernel to read STEP, a mesh simplifier, a
collision library; `tools/model/requirements.txt`). That is an exception to the rule of the
standard library only, and it is kept narrow: `tools/` is not part of the program, nothing in
`zi_arm/` or on the station imports it, and the ordinary tests run without those libraries.
The rebuilt model is compared with the one in the repository only when the assembly file and
the libraries are at hand (`tests/test_model_tool.py`).
The assembly file itself stays outside the repository: 16 MB, and it contains the motor
manufacturers' detailed models (D10).
Checked on 2026-12-10: building from `arm_assembly_6.step` gives the model in the repository
(42 bodies, the same triangle count within two, boxes within 0.23 mm), and the study gives
the numbers of D5 again.
Lost: writing a STEP reader ourselves; keeping the model as a file nobody can remake.

## D35. Declaring a joint's zero zeroes its controller (2026-12-14)

A zero declared from the page changed `zero` in arm.json and nothing else. The controller went
on counting from its own zero, and its limits of travel are counted from there: after a zero
declared far from the controller's, the joint stood outside those limits, stopped short of
targets (J1 at +7 degrees, 2026-12-07) and refused to switch on with fault 39 (J1 and J3 after
the rebuild of 2026-12-14). The owner's word: accepting a zero in joint set-up must zero
everything.

So `zero` and `flip` tell the controller itself to count its present place as the joint's angle,
by the joint's sign, and to keep that: the three console lines the vendor's `moteus_tool
--set-offset` sends (`d cfg-set-output`, `conf write`, `d rezero`). After it `zero` in arm.json is
0 and the controller's limits lie about the joint's zero. A joint without a controller (`absent`)
keeps the difference in `zero` as before.

It is done only with the joint's motor off (`motor_on` otherwise, nothing changed): a count
that jumps under a running motor is a jump of the motor. All chosen joints are checked before
any is written. A controller that stops answering part of the way leaves the ones before it
zeroed; the file is then written to say what the controllers hold, and the refusal follows.

Set-up and the controllers' settings moved out of `core/arm.py` into `core/bench.py`
(`arm.bench`), for the 200 lines.

Lost: declaring a zero with the motors holding. The lift cannot be brought level with its own
motor for set-up any more: it is propped level, motor off (docs/DEBT.md, 16).
Not seen on the station yet: the command itself. The same three lines were sent there by the
vendor's tool on 2026-12-14 for J1 and J3, and the limits then lay about the new zeros.

## D36. Joint set-up shows the zero pose and each joint's range from it (2026-12-14)

The zero of a joint is the reference pose (links in one line along X), because the kinematics
counts from it; the travel a joint needs is not even about that zero (to cover the 300 mm field
with the station's geometry: J1 and J3 from -4 to +132 degrees, J2 from -161 to -35). The owner
asked that set-up show how to stand the arm and what will count as zero. So the set-up panel
draws the pose from above with each turning joint's sector `min`..`max`, names the range beside
each joint, and while it is open the model's translucent arm stands in the zero pose instead of
the commanded one. Looked at in a browser on the simulated arm, with even and uneven ranges.
Lost: nothing; the zero stays where the kinematics has it rather than in the middle of the travel.

## D37. The joints' zero is a working pose named in the settings, not the straight arm (2026-12-14)

D36 kept every joint's zero at the straight arm and let the ranges be uneven about it. That was a
misreading of the owner: he wants each joint's zero inside its work, so that the travel either way
is small, and the set-up to show that pose. With the zero at the straight arm the field needs
J1 and J3 from -4 to +132 degrees and J2 from -161 to -35; counted from the pose with the lens
over the middle of the field (shoulder 59.7, elbow -119.4, head 59.7 degrees from the straight
arm) it needs J1 and J3 from -63 to +72 and J2 from -42 to +85.

So `geometry.zero_pose` names the pose in which every joint reads zero, as angles from the
straight arm with the bars level, and the kinematics adds it (`domain/kin.py`; still the one place,
D4). Every joint angle elsewhere is the joint's own reading: limits, park, the travel rule's
head turns and lift, programs' joint steps, the page. The controllers are zeroed in that pose
(D35), so their limits can be even about zero and stay far from half a turn, where a controller's
count can jump after power-on. The page is told the pose (`hello.zero`, protocol 5) and draws the
picture, the translucent arm and the model from it; the picture's geometry comes from the server.

Lost: a zero pose one can set with a straight edge alone. A bent pose is set against the table:
the lens over a named point, at a named height, the frame square. How well that can be done by
hand on the station is not known (docs/DEBT.md, 17).
When `zero_pose` is changed, everything counted in joint angles changes meaning with it: `min`,
`max`, `park`, `travel` in arm.json, joint steps in programs.json; the zeros are declared again.

## D38. The working screen is numbers and a log; the model is small (2026-12-14)

The owner: an engineer's view, minimal; the model should not have most of the screen while
working; more logs, more immediacy. So on the Work tab the model is a small view at the left of
a monitor: a table of every joint's angle, target, error, torque, mode, controller code, supply,
temperature and lost answers, drawn with every state; one line with the lens pose, the cycle
and its longest gap; and a log with the time of day to the millisecond. The log takes what the
state stream already carries (notes, refusals, faults, a joint changing mode, a lost answer, a new
longest gap of the cycle, a program's step) and what this page does (each command as it is sent,
its refusal, the link coming and going). The program has the rest of the height. "Model large"
gives the old proportions back and is remembered by the browser. Corners are square and spacing
tighter everywhere.

The log is the page's own: it starts empty when the page is loaded and holds 400 lines. What
happened before, or while no page was open, is in the motion journal and in `journalctl`.
Lost: the model as the first thing seen.
First version, shown to the owner on the simulated arm; not on the station.

## D39. Four tabs under a permanent bar, the log under all of them (2026-12-14)

D38 put everything on one working screen. The owner then asked for programs on a tab of their
own and for the screen to be looked at against what robot makers do. Read: Universal Robots'
PolyScope X overview in full; ABB OmniCore FlexPendant and Mecademic MecaPortal only as excerpts
(their manuals refused to be fetched). Common to the three: state, stop and speed belong to no
screen but to a bar that is always there; running a program and editing one are separate (UR's
operator screen, ABB's Code application); moving by hand is at hand beside the editor (UR's Move
panel is independent of the main screen); the 3D view is one panel among others; the log is
reached from every screen.

So: a bar at the top with the state, the cycle, the motor buttons and STOP; the event log at the
bottom, folding; and four tabs. Work is the operator's: choose, inspect, dry run, results; the
steps cannot be changed there. Move has the model, the live table and the sliders. Program is
teaching, with a small model and the same sliders at its right, so a point is taught without
leaving the tab. Controllers keeps what it had and takes joint set-up and the motion journal,
which need the model beside them. The right-hand panel as a permanent column is gone.

One block exists once in the page and the tab decides where it stands (`css/layout.css`), so the
sliders of Move and of Program are the same sliders. Lost: "Model large" of D38.
Added at the owner's word the same day: the Work tab has the small model at its right too, and
under it, in large, the step in hand and the board (number, verdict, zones). He also named a live
picture or the last frame there; the process never sees a frame (the phone sends it to Zone
Inspect, whose answer to the station carries no picture), so that waits (docs/DEBT.md, 18).
Looked at on the simulated arm in a desktop browser, all four tabs; not on the station, not in
the Pi's browser, not on a phone.

## D40. Three languages: Russian, English, Chinese (2026-12-14)

Asked for by the owner. The process already speaks in codes (D7), so languages are the page's
matter alone: nothing changed in the process or the protocol.

Every word is in `web/js/lang/`, three files per language: the protocol's and the controllers'
codes in words, what the modules put on the screen, and the standing words of index.html by keys
(`data-t`, `data-t-title` and the like). index.html itself stays written in Russian and is the
Russian dictionary of those keys: the page reads right before any script runs, and the two other
languages are laid over it. `texts.js` holds the chosen language; modules read it when they draw.

The language is chosen in the top bar and remembered by the browser; the first time it is the
browser's own if it is one of the three, else Russian. Choosing another reloads the page:
re-drawing every module in place would need each of them to know how, for something done once
per operator. The link to the process is cut for that second; the arm does not notice (commands
come from the process, not the page).

Numbers: a comma as the decimal mark in Russian, a dot in English and Chinese. Units are SI
letters in English and Chinese (mm, ms, V, N·m). Names of joints, programs, zones and what Zone
Inspect answers in its own words are shown as they come.

Tests hold the three together: same names and keys in every language, every key of index.html
translated, every protocol code worded in every language.
The same day, at his word, the page stopped stating the rate of the command cycle ("50 Hz",
"50 times a second"): it showed a constant; the longest gap and the lost answers stay.
Not proven: the Chinese was written by the assistant and read by no native speaker or anyone of
the trade; the English likewise by no native speaker. Looked at in a desktop browser on the
simulated arm in all three; not on the station.

## D41. The page sees what the camera saw; a zone is tried while a program is taught (2026-12-14, protocol 6)

The owner asked for the picture on the page, "also while a program is put together". Until now a
point was taught blind: whether the frame showed the zone was learnt at the inspection of a board.
Zone Inspect gained what was asked of it the same day (its station API 2: pictures in the answers,
a try of a zone without a board, the zone's reference, a small frame from the phone).

- The station's key stays in the process, so the page never asks the service: a picture is a
  number in a reply or in the state, and the page fetches it from the process
  (`POST /api/picture`, like a recording, D33). The process keeps the newest 12 in memory.
- A picture the service names in an answer is fetched when the page first asks for it. A board's
  inspection therefore takes no longer than before, with or without a page open.
- `frame` and `zone_try` are refused while the arm moves: the phone has one frame at a time, and
  a board in work must not wait for someone looking.
- A try is the service's own check of the zone, so "matched" on the page means what it will mean
  at the inspection. How the frame sits on the zone (`fit`) is passed on as the service gives it
  and said in words. Nothing corrects the arm by it: that is the operator's hand for now.
- The simulated station's stand-in draws its pictures (PNG, standard library), so the page can be
  looked at with no service; the type of a picture is told by its first bytes.
- A frame the service refused (a code not read) is kept as the board's picture: the reason is
  usually visible in it. Its address is taken out of the refusal before the page sees it.

Not live video: a frame comes when asked for. Proven against stand-ins only (docs/DEBT.md, 18).

## D42. A program is fitted to the board by marks (2026-12-14, protocol 6)

The owner: put the arm at zero roughly, then go to two or three special marks and tie the
program to them precisely, once. His answers: the boards lie in a fixture, the marks are zones of
the recipe, the tolerance is 1 mm.

- A mark is a frame step of the program whose zone's place in the frame is recorded when the
  program is taught. Nothing is printed or glued; the service's own try of a zone (D41) measures.
- At a mark the arm makes two moves of 3 mm and sees how the picture follows. So nothing is
  assumed about the camera: not its scale at that height, not how the phone is turned in its
  holder, not the sign of an axis. Then the lens is moved until the zone lies as recorded, within
  0.3 mm by the picture, in at most four corrections.
- The found points against the taught ones give a transform of the table plane: a shift from one
  mark, shift, turn and scale from two, the whole linear map from three. It takes in at once the
  fixture's place, the error of J1's zero (a turn about its axis) and, near the marks, the errors
  of the other zeros and the sag. It is not a calibration of the arm: far from the marks it says
  nothing, and it corrects no height.
- The steps stay as taught and the transform is kept beside them, with its date; a run goes where
  it puts the points. It is made by a button, and before the first inspection of a board when
  there is none: boards in a fixture need it once per setting-up, not per board.
- It goes by itself when its marks change and when a joint's zero is declared: a fit that
  silently no longer holds is worse than none. A fit found too far away (60 mm, 10 degrees, a
  tenth of stretch) is refused: that is a wrong zone or a wrong board, not a moved one.
- The frame is turned by the turn of the transform. What the pictures say about the frame's own
  turn (`rotation`) is recorded with a mark and not used.

Proven on the simulated arm against a scripted service whose board is moved and turned: the
unmarked point is reached within 0.5 mm. Nothing of it has met the real service or the real arm
(docs/DEBT.md, 20).

## D43. A preview that trails is shown; a drag that never pauses still has its ghost (2026-12-16)

While an X, Y or Z slider is dragged the page asks the process for the joint angles of each new
pose (kinematics exists once, D4) and the ghost stands in the answer. Answers that a newer request
had overtaken used to be dropped, so on the station's own browser, where a request takes longer
than the gap between two movements of the slider, the ghost appeared only when the hand stopped.
The owner saw it as "the ghost follows the joint sliders and not X, Y, Z". Now every answer is
shown: still one request in flight and only the newest of the waiting ones sent, so the ghost
trails the hand by one answer.

The same complaint had a second cause, in the station's settings and not in the page: a pose that
the joints' ranges do not reach is refused, and a refused pose has no ghost, only the words of the
refusal. With J2 kept within -90..90 degrees that was every point nearer than 519 mm.

## D44. The phone's link is asked for once; after that its state is read (2026-12-16)

On the first day with the real service the phone said "link not valid" within seconds of being
paired, every time. The service (app.py of Zone Inspect, `station_camera_pair`) writes a new record
for the station's link at every asking, also when the link stays the same, and the phone's waiting
request takes a changed record for a replaced link and gives up for good. The page asks for the
link every two seconds while the camera window is open, and a frame asked for after a restart of
the process asked for it too. The process now asks for the link when it has none, when a new one
is wanted and when the service no longer knows it; otherwise it reads the link's state with the
request the service has for that (`GET /api/v1/station/camera/<token>`, "changes nothing").

What stays until the service is changed: the first asking after a start of the process still
drops a phone that is waiting; the phone's page must then be loaded again (the link itself is
still good). Reported to the owner for the Zone Inspect thread.

## D45. Three joints; the lens at one height (2026-12-18, protocol 7)

At the owner's word the fourth joint, the parallelogram lift (J4), is given up. The arm is the
shoulder, the elbow and the head turn; the lens looks at the table from one height, 130 mm
(`geometry.lens_height`). A pose is `(x, y, yaw)`.

Why, from the station: J4 stood 2..4 degrees short of every target (recordings
`20261217-175959-move_timeout`, `20261217-180410-move_timeout`, `20261218-065838-move_timeout`).
With kp 20 and the integral term off, the load of about 0.2 N*m stayed as error; the feedforward
for the weight was 0.03 N*m and its sign had never been proven. Arrival is judged within 0.5
degrees, so every move ended in `move_timeout` after 30 s. On 2026-12-18 the station's service was
failing at start with `no_answer` for J4. And the inspection is better served by one height: every
zone is seen at one scale and from one viewpoint, on every board.

What went with the lift:

- `domain/envelope.py` and `travel` in arm.json (D5): the head could meet link 2 only with the lift
  low. A move is one leg, all joints together, then rest. Refusal `head_in_link` is gone.
- The weight: `gravity_nm`, `hold` and `park` of a joint, the feedforward torque of a command (the
  bus port's `Command` has four fields), parking at shutdown, and D30. "Release motors" and a move
  that does not arrive switch every motor off.
- Commands `lift` and `park`, notes `lift_done` and `parked`, refusal `height_out_of_range`, the
  step type `park`, `z` in a move step, in `plan`, `goto` and `tour`, and the range `z` in `hello`.
- In arm.json: exactly three joints (another number is refused at start), `geometry.lift_bar`
  refused, because in a file of the arm with the lift `lens_ahead` was counted from the end of the
  bars and would be read wrongly. `lens_ahead` is now the lens's distance ahead of the J3 axis.
  `travel`, `hold`, `park` and `gravity_nm` left in a file are ignored.

Programs stored before are read without their heights and without their `park` steps
(`app/programs.py`, at load), so the page can open them; their points belong to another geometry
and are to be taught again.

Lost: choosing the height per zone (a close look at a small zone, a wide one at a large zone);
lifting the head over something tall on the way; a self-collision rule of any kind: until the
head's clearance against link 2 is measured at the fixed height, J3's `min` and `max` are the only
guard (docs/DEBT.md, 22). The page's model is still the arm with the lift, drawn with its bars set
for `lens_height` (docs/DEBT.md, 21).
Reopen when: zones need different scales and a second height cannot be had by another lens or
phone; then a lift needs a drive that holds its weight without error (a gear or a screw, not a
direct-drive motor with soft gains).

## D46. A recording saved on request reaches the moment of the request (2026-12-18)

The journal samples the arm twenty times a second and a recording used to end at the last sample.
A recording asked for right after something happened (within 50 ms) did not hold it: the test
`test_the_journal_records_saves_lists_and_loads` saved the moment it saw "arrived" and failed
about one run in eight with no events in the recording. `journal_save` now takes a sample first,
so the recording's zero is the moment of the request and what happened just before is in it. The
rows are then not all 50 ms apart: the last one can follow its neighbour sooner.

Found because a commit of the station's state went to `main` on a failed run: the test's result
had been piped through `tail`, which hid it from `&&`. The result of `./test.sh` is never piped
when a commit hangs on it.

## D47. Every table keeps its columns (2026-12-18)

The owner: the tables twitch at every update, because the columns follow the numbers in them.
All five tables of the page (the joints' live table, the steps, the controllers, their settings,
speed and acceleration) have `table-layout: fixed` and widths set in the styles; a test checks
that a table without it cannot be added. What does not fit wraps (a joint's name, the answers,
the controller's code in words) or is cut with an ellipsis (the live table, a result of a step);
it never widens a column. The controllers' tables are at least 1000 px wide and the steps on the
Program tab at least 960 px: in a narrower window they scroll sideways.

Seen in a browser with the simulated arm moving, in three languages at 1440 px and in Russian at
1150 px: the widths of all columns stayed the same through four moves on every tab, and no cell
was cut. Not seen: the Pi's own browser, and a controller's fault in words in the narrow column.

