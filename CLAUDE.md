# Working on zi-arm

For an AI assistant or a new maintainer picking this project up. Read README.md first, then
docs/ARCHITECTURE.md (the rules), docs/DECISIONS.md (why) and docs/DEBT.md (what is unproven).

## Rules of the project

Set by the owner (referred to as "dyy" in documents) on 2026-12-05. They are not negotiable.

1. Work in git. `main` always passes `./test.sh`.
2. Keep the project's records in the repository: a decision goes into docs/DECISIONS.md, a
   shortcut or an unproven part into docs/DEBT.md, in the same commit as the code.
3. No module is longer than 200 lines (Python, JavaScript, CSS, HTML). Checked by tests.
4. The layered architecture is followed strictly. Checked by tests.
5. No workarounds.
6. No third-party libraries unless unavoidable; each one justified in writing. Checked by tests.
   The one exception is `tools/model` (the model from the CAD assembly; D34).
7. At any stage the project can be handed to an outside maintainer: nothing lives only in
   someone's head or chat.
8. Tests, and more tests. Code without a test is not done.

Conventions:

- Code, comments and documents are in English. Russian appears only in what the operator
  reads: `web/index.html` and `web/js/lang/ru*.js`; English and Chinese words of the page are in
  `web/js/lang/` too (D40). A word added to the page is added in all three languages; tests check.
- The repository is public. No keys, no personal e-mail addresses, no host passwords.
  The Zone Inspect station key lives only in `inspect.json` on the station (git-ignored).
- `arm.json`, `programs.json`, `inspect.json` and `journal/` belong to the machine they are
  on. They are git-ignored and `deploy.sh` never overwrites them.

## How a change is made

1. A branch off `main`.
2. Code and its tests together. For the page: pure logic goes into `web/js/logic.js`, `events.js` or
   `lang/` and is tested in `web/tests/`; then look at the page in a real browser.
3. `./test.sh` on every Python at hand (the suite is kept clean on 3.11, 3.13 and 3.15, with
   ResourceWarning as an error) and `node --test web/tests/*.test.mjs`.
   Commit only after they pass: chain with `&&`, never `;`, and never pipe `./test.sh` in that chain
   (a pipe hides its result; D46).
4. Update docs/PROTOCOL.md for any change of the HTTP interface (a test checks that every
   command and code is mentioned), docs/OPERATIONS.md for anything an operator or installer
   does differently.
5. Fast-forward `main`, push.

Things learned the hard way:

- The command cycle must never wait: no file or network work in the event loop (D19).
- A refused command changes nothing (D8). Refusals are codes; words are the page's (D7).
- Kinematics exists once, on the server (D4).
- The vendor's API is checked against its source, not remembered: mjbots/moteus and
  mjbots/pi3hat. Controller fault codes 32..52 are faults; 96 and up are limits in effect.

## The station

Raspberry Pi 4 with a pi3hat, three moteus controllers in use (ids 1..3; the fourth, the lift's, is
given up since 2026-12-18, D45), booted from a USB SSD.
`./deploy.sh <user>@<host>` tests, copies and installs. On the Pi the code is in `~/zi_arm`;
hardware access needs root (`sudo ./run.sh ...`); the service is `zi_arm`
(`journalctl -u zi_arm`). `sudo ./run.sh --check` asks the controllers and moves nothing.

Around a powered arm: never start motion on the real arm without the owner at the supply
switch and his explicit go-ahead for that run. Reading (`--check`, the Controllers tab,
journals, logs) is always fine.

## State on 2026-12-07

First power-on done with two joints of four. On the station (Raspberry Pi OS trixie, Python
3.13): J1 and J2 (ids 1, 2, both on pi3hat port JC5) are calibrated, zeroed, hold and move
from the page, within -45..45 degrees; J3 and J4 are not installed and are marked `absent`
in the station's arm.json, so the process stands in for them (D25). The service runs.
Found and fixed on the day: D24 (a silent controller stopped the exchange), D26 (rest judged
by position), the order of docs/FIRST_RUN.md, the hardware test's Python.
The station also has the vendor's tview in `~/moteus-gui` (not part of this project) and a
sheet of commands on its desktop. Gains and limits in the controllers were set by hand and by
one-off scripts; they are recorded nowhere but in the controllers (docs/DEBT.md, 11).

Later the same day: J3 (id 3) installed, calibrated and zeroed, on port JC5 with J1 and J2,
within -45..45 degrees, its gains still the factory ones (kp 4: soft); only J4 is `absent`.
The settings of all three controllers are in the station's arm.json, taken from the controllers
(D27); reading them on the station found D28. All three move from the page, within -90..90
degrees (controllers: 95). After the first runs the arm swung at the end of a move: damping was
raised (kd 3, 1 and 0.5; the owner then made J1 and J2 alike by hand), J1 and J2 accelerate at
0.12 and 0.15 turns/s^2, and speed and acceleration are changed from the page (D29). Not done on
purpose: the integral term (ilimit is 0 in all three, so a joint stops up to 0.6 degrees short
and a move can end without "arrived"). J2 and J3 are bare rotors: retune with their links.

Evening, after the owner's runs within -90..90 degrees (journals of 16:58..17:00 on the station):

- J4 (id 4) is connected and answers, on port JC5 with the other three (arm.json still says port 2
  and `absent`). It is calibrated (40 poles, Kv 101) and nothing else: no zero, no travel limits,
  max current 120 A, default velocity and acceleration limits 25. It must not be powered as it is.
  Later, at the owner's word: J4 is in the station's arm.json on port 5 without `absent` (copy of
  the file before that: `~/arm.json.before-j4` on the station); the process reads it, motors off.
  The owner sets zero, limits and current from the page. Until then the page shows it at 101 degrees.
  After his first runs of J4 (zero declared from the page, 0.4369 turn): it stopped 8..11 degrees
  below every target, holding 0.17..0.25 N*m with kp 8 and no feedforward; moves ended in
  `move_timeout`, which switches the arm off and drops the lift onto its stop. Set at his word:
  `gravity_nm` 0.21 (the mean holding torque over -40..20 degrees, reduced to level), kp 20, kd 0.5,
  max current 10 A, controller limits 0.2702..0.5341 turn (-60..35 degrees of the page). Not yet
  driven with these. Open: the lower stop is at about -49..-56 degrees and the page's range is
  -30..30, so nothing moves from the page while the lift lies on its stop; the range reaches past
  0.5 turn of the controller, where the count can jump by a turn after power-on.
- J1 was declared zero from the page at what had been 88 degrees (`zero` in arm.json is now
  -0.2446 turn). The controller's limits stayed about the controller's own zero, so J1 is stopped
  by its controller at +7 degrees of the page and refuses to switch on beyond that (fault 39, four
  times). Nothing in the process ties the page's range to the controller's limits: not decided how.
- J2 ran into something at about +58..61 degrees with J3 at +8 (0.8 N*m for 2.5 s, J3 pushed 6
  degrees); with J3 at -68 it reaches +90. The page does not know of this interference.
- J3 stops 0.6..1.4 degrees short (kp 20, no integral): its moves end without "arrived".
- `deploy.sh` removes from the station's folder every file the repository does not have: the copy
  `arm.json.before-j3` was lost that way.

Made after that and deployed to the station the same evening: a move that does not arrive leaves the lift holding (D30); the Controllers
tab shows where each controller lets its joint go, in the joint's degrees (D31).
The owner works in the Pi's own browser, which loads the Pi heavily; the page now draws the
newest state once per frame (D32). Whether its fields still answer late is to be heard from him.
DEBT 14 (the process late by tens of milliseconds): saving and loading a recording of the motion
journal held the command cycle; both changed (D33, protocol 4). Deployed on 2026-12-08: at rest,
reading and saving recordings left the longest gap where it was (25..28 ms); to be watched during
the owner's moves. Before that deploy the old version had reached 90 ms again. Right after the D32 deploy the station showed a longest gap of 28 ms and
2 answers lost in 26 000 over nine minutes of moves (before: 91 ms, about 36 in 60 000).

2026-12-08, the arm "like jelly" in motion. The journals show stiffness equal to the kp set (J1 0.83,
J2 0.29 N*m per degree), so kp does reach the motors. Found instead: J1 at its torque ceiling (1.0 N*m
at 10 A) through a move at 200 deg/s^2, then 3.9 degrees past the target and swinging at about 1.3 Hz;
from that move the inertia on J1 is about 0.3 kg*m^2, for which kd 5 is a tenth of what kp 300 needs.
Set at the owner's word, written into the controllers: J1 and J2 accelerate at 60 deg/s^2; J1 kd 40;
the integral term is on, sized to the load seen at rest and slow (kp/ki about 1 s): ki 300, 100, 20
and ilimit 0.3, 0.3, 0.15 N*m for J1..J3. J4's ki 20 and ilimit 0.15 are in arm.json and not yet in its
controller (it holds; the write needs its motor off). Not yet driven with any of this. The integral is
as in the vendor's fw/pid.h: it adds error * ki * dt every cycle, also during a move, and is cut at
ilimit. Not curable by settings: direct drive (2 N at the end of the arm turns J1 by a degree) and
the links' own sag, which the journal cannot see. Copies of arm.json on the station before these:
`~/arm.json.before-damping`, `~/arm.json.before-integral`.

2026-12-14, after the owner rebuilt part of the arm: J4's controller answers on no pi3hat port and
under no id from 1 to 8 (J1..J3 answer on JC5), so the service would not start (`no_answer`). Its wiring
is to be checked by the owner. Until then J4 is `absent` in the station's arm.json at his word (copy
before: `~/arm.json.before-j4-absent`) and the service runs with three joints. The rebuild moved the
zeros: J1 reads 137 and J3 -112 degrees of the page, both outside the page's range and J1 outside its
controller's limits. Zeros of J1 and J3 are to be declared again.

The same day: the controllers of J1 and J3 were zeroed where the owner had declared the zeros (vendor's
tool, service stopped; `zero` of both is 0 in the station's arm.json; copy before: `~/arm.json.before-rezero`).
At his word joint set-up now zeroes the controller with the joint (D35): on `main`, not on the station.

Also on `main` and not on the station: joint set-up shows the zero pose and each joint's range (D36),
and the zero pose is a working pose named in arm.json, `geometry.zero_pose` (D37, protocol 5): the
owner wants every joint's zero inside its work and small travel either way; D36's "zero at the
straight arm, uneven ranges" was a misreading of him. The station was not reachable from the
development machine that evening, so D35..D37 wait for a deploy. To do on the station with him:
choose the pose (proposed: the lens over the middle of the field, zero_pose 59.7, -119.4, 59.7, 0;
the field then needs J1 and J3 -63..72 and J2 -42..85 degrees), set `min`, `max`, `travel.clear`
and the controllers' limits to it, declare the zeros in that pose. Not known: whether the elbow
folds to the 161 degrees from straight that the near edge of the field needs.

2026-12-15: at the owner's word `main` took D38..D42 (four tabs and the event log, three languages,
the compact settings table, pictures from the camera, fitting a program by marks; protocol 6) and
was deployed to the station. J3 and J4 are out for service: J3 did not answer (the service had
failed with `no_answer` since the evening before), so J3 is `absent` in the station's arm.json
beside J4 (copy before: `~/arm.json.before-j3-absent`), and the process stands in for both. J1 and
J2 answer (48 V, motors off, longest gap 22 ms at start). Not on the station: `inspect.json` (so
the page says inspection is off: no "Frame", "Try" or fit there yet), `programs.json`, a
`zero_pose`. Nothing was moved. Still unproven there: D35..D37 in use, the pictures against the
real service (docs/DEBT.md, 18), the fit by marks (20), the settings of 2026-12-08 in motion.
When J3 and J4 return: remove `absent`, check them with `sudo ./run.sh --check` (service stopped).

The same day, first drive with the integral term of 2026-12-08: J2, a bare rotor that day, beat
about its target while holding (about 1.7 degrees either way, torque 0.58 N*m changing sign at
almost every sample, against 0.03..0.18 in the recordings of 12-07, 08 and 14), and every move
ended in `not_at_rest`. Nothing that commands the motors had changed in the deploy. At the owner's
word J2's `ilimit` is 0, in the controller and in arm.json (copy before:
`~/arm.json.before-j2-no-integral`); after that J2 holds with 0.06 N*m within 0.011 degrees and
moves end in `arrived` (recording `20261215-152635-j2_without_integral` on the station). So the
integral term as sized on 12-08 does not suit an unloaded joint; with the link on, size it again
and try it before trusting it. The owner had by then set from the page: J1 kd 10 and ilimit 0
(were 40 and 0.3), J2 kp 50, ki 50, kd 1 (were 100, 100, 3). The integral is off on both.

Later that day J3 is back: it answers (`--check`, 50 of 50), is not `absent` any more (copy before:
`~/arm.json.before-j3-back`), and its `ilimit` is 0 in the controller and in arm.json. Its zero is
wrong and it must not be switched on as it is: while it was `absent` a zero was declared from the
page for the stand-in (`zero` 0.330556 in arm.json), and the real controller reads 0.3607 turn,
past its own limit of 0.264 (fault 39 on switching on). The owner declares J3's zero in joint
set-up, which also zeroes the controller (D35). Only J4 is `absent`.

The owner then declared J3's zero; the ghost stood at zero on every tab while set-up was left
open, which was the page's fault and is fixed (on the station). His complaint that the joints are
slack was read from the journals: stiffness equals the kp set (J1 0.83, J2 0.15, J3 0.06..0.09 N*m
per degree) and J1 stood at its ceiling of 1.0 N*m; the supply's half an ampere at stall is what
10 A in the windings costs.

2026-12-16, at his word, written to the controllers and read back, motors off (copy of arm.json
before: `~/arm.json.before-current30`): J1 and J2 `servo.max_current_A` 30 (was 10); J2 kp 100, kd
3; J3 kp 60, kd 1.5. The process's own torque cap (`torque` in arm.json) would have hidden the
current: J1 3.0 (was 1.5), J2 2.4 (was 0.8) N*m, my choice, told to him. All four controllers
answer and none is `absent`. J4: its controller counts from near level now (reads -0.037 turn; who
zeroed it is not known), its old limits 0.27..0.53 turn would have refused switching on, so they
are -0.0972..0.0972 turn (35 degrees either way of the controller's zero), my choice, told to him;
`zero` -0.028697 in arm.json was declared for the stand-in and means nothing: he declares J4's
zero in set-up. J4's ki in the controller was 80 (not from here), now 20; the integral term is off
on all four (`ilimit` 0). Not driven with any of this. Not known: what current a MAD 1005 bears
for long; where J4's stops are after the rebuild; the sign of `gravity_nm`.

Later on 2026-12-16, from the owner's runs with four joints (recordings `20261216-145*` on the station)
and at his word "limits that let the arm go round the 300 x 300 field with a small margin" (copy of
arm.json before: `~/arm.json.before-field-limits`); `main` with D43 is on the station:

- The zeros of J1..J3 are the straight arm (no `zero_pose`), and from there the field needs J1 and J3
  -4..132 and J2 -161..-35 degrees. With -90..90 every point nearer than x 519 mm was refused, which is
  also why the ghost did not follow the X, Y, Z sliders there. Now, in arm.json and in the controllers
  (written with motors off, read back): J1 and J3 -90..138, J2 -166..90 degrees of the page; controllers
  5 degrees wider (J1 -0.3972..0.264, J2 -0.264..0.475, J3 -0.264..0.3972 turn). The whole field plans at
  z 125 mm and above; lower, the collision rule (`travel`) refuses a corner of about 40 x 30 mm at
  x 280, y -150. Not driven. Not known: whether the elbow folds to 161 degrees and the head turns to 132
  without the parts or the cables meeting; J2's limit is 9 degrees from the half turn of its controller.
- J4 stood 2.3..3.5 degrees above every target with 0.00..0.05 N*m, so every program step ended in
  `move_timeout`, and each switching on took the lift 2.5 degrees higher, up to 38 (page's range: 30).
  `gravity_nm` 0.21 was pushing it up against kp: the lift now needs about 0.03 N*m. It is 0.03 in
  arm.json, my choice, told to him. J4's zero is still the stand-in's (-0.028697): its controller lets it
  go -24.7..45.3 degrees of the page against the page's -30..30. He declares it in joint set-up.
- "Fault 33 on J4" (motor driver fault in the vendor's fw/error.h) was the supply giving up: with J1 at
  3.0, J2 at 2.4 and J3 at 0.5 N*m against his hand, the voltage on all four controllers fell from 48 to
  11..18 V within 0.15 s. The supply does not feed 30 A in two motors at stall. Not decided: its current
  limit or `servo.max_current_A`.
- The longest gap of the command cycle read 67..69 ms, before and after the restart (docs/DEBT.md, 10).

After his first run round the field's corners with these (recording `20261216-151329-move_timeout`: all
four corners reached, the elbow at -133 and the head at 125 degrees): he found J3 counting the wrong way.
J3's `sign` is -1 in arm.json, its zero untouched (the straight head), its controller's limits mirrored
(-0.3972..0.264 turn), written and read back, motors off (copy before: `~/arm.json.before-j3-flip`).
Points taught by hand before that carry a wrong place and turn of the lens: the program `inn` is to be
taught again. In that run J3 stopped 0.8 degrees short of a joint target (kp 20, no integral): `move_timeout`.

Then J4 at his word: it counted the wrong way too. `sign` -1, `gravity_nm` -0.03 (the same torque at the
motor as before the flip), copy before: `~/arm.json.before-j4-flip`. I restarted the service for it while
the arm was holding at zero: I had checked `busy` and not that the motors were off; the restart let the
arm go. To be checked before any restart: `target` is all null, or his word. J4 then read 0.1128 turn,
past its controller's 0.0972 (it will refuse to switch on, fault 39) and -51 degrees of the page: its
zero is to be declared with the bars level. The page has no way to switch the lift's motor off (releasing
keeps it holding, and set-up refuses a joint whose motor is on), so J4's zero can be declared only right
after a start of the service: to be made.

Evening of 2026-12-16: the owner declared J4's zero and made `inspect.json` on the station (the real
service; station name `robot-1`, the example's). First meeting with the real service: the phone lost
its link within seconds of pairing, every time. Cause and cure are D44 (on `main` and on the station):
the service drops a waiting phone whenever the link is asked for again, and the page asked every two
seconds. Seen on the station after the deploy: the link is asked once, its state read after that, the
service answers both. Not yet seen: the phone staying online, a frame, a try, a fit, a board. The
service's own fault is reported to the owner for the Zone Inspect thread; until it is cured the first
asking after a start of the process drops a connected phone once (reload the phone's page).

2026-12-18: the lift is given up (D45, protocol 7). The owner's complaint: J4 never reaches its place
and the motors go off after 30 seconds. Read from the station's recordings (`20261217-175959`,
`20261217-180410`, `20261218-065838`, all `move_timeout`): at rest J4 stood 2..4 degrees short of
every target, always the same way, holding about 0.2 N*m of its 1.2, at 35..40 degrees C and a steady
48 V, in position mode with no fault. kp 20 N*m per turn with the integral off (`ilimit` 0) leaves
exactly that load as that error; the feedforward was 0.03 N*m at the motor and its sign was never
proven. The 30 seconds are the process's own: arrival is judged within 0.5 degrees, and a move that
does not arrive ends in `move_timeout`. Nothing was overheating and nothing was short of torque. I
offered a larger `gravity_nm`, the integral on J4 or a higher kp; he chose to drop the fourth axis
and keep the lens at one height, 130 mm, and said he will change the head's geometry.
Made on branch `three-axes`, not on `main` and not on the station: three joints, a pose is
`(x, y, yaw)`, no envelope, no `travel`, no `hold`, `park` or `gravity_nm`, no lift or park commands
and no park step; a timed-out move and "Release motors" switch every motor off. The example file's
`lens_ahead` 197.4 is what the old head gives with its bars set for 130 mm: my choice, so that the
page's old model and the kinematics agree (docs/DEBT.md, 21); it is not a measurement of his new head.
On the station that day: arm.json still has J4, and the service fails at start with `no_answer` for
J4. A script of mine that only asks one controller and writes what it says is in the station's home
folder (`~/j4_log.py`, not part of this project); it was not run.
To do on the station with him, service stopped: convert arm.json (docs/OPERATIONS.md, "A file of the
arm with the lift"; copy first as `~/arm.json.before-three-axes`), measure `lens_ahead` on the
rebuilt head, find where the head meets link 2 and set J3's `min` and `max` inside that
(docs/DEBT.md, 22), teach `inn` again.

Later on 2026-12-18, at his word "update the station": the branch `three-axes` is on the
station (and on `main` since that evening), and its arm.json is converted (copy before: `~/arm.json.before-three-axes`): J4 out of
`joints` and `bus_map`, no `lift_bar`, no `travel`, `lens_height` 130, `lens_ahead` 197.4. The last is
my choice, told to him: what the old head gives with its bars set for 130 mm, not a measurement. The
service runs: protocol 7, J1..J3 answer on port 5, 48 V, motors off, longest gap 22 ms. Nothing was
moved. J3 read -135 degrees of the page: outside the page's -90..138 and past its controller's limit
(it will refuse to switch on, fault 39) until the head is turned back by hand or its zero is declared
again. He had arm.json open in an editor on the station while it was converted: saving from there
would bring the four-joint file back. Still to do with him: `lens_ahead` measured, J3's `min` and
`max` against link 2 (docs/DEBT.md, 22), `inn` taught again, the bus contract with three joints.

The same afternoon, read from the station at his word after he declared J3's zero (nothing moved by me):
J3's zero is declared and its controller zeroed (D35); before that one switching on ended in fault 39
(recording `20261218-143759-fault`, J3 at -110 degrees). His first drive with three joints, about two
minutes of moves from the page (recording `20261218-144309-move_timeout`): J1 went -90..138, J2
-166..-39, J3 -90..128 degrees, about 25 moves ended in `arrived`, 48 V throughout, 34..38 degrees C,
no fault, torque at most 2.1, 1.1 and 0.06 N*m. The last move ended in `move_timeout` and the motors
went off: J3 stood 0.55 degrees from its target with 0.02..0.05 N*m (kp 20, no integral, arrival is
within 0.5), the old complaint of J3. At his word, motors off, J3 is kp 60, kd 1.5 (were 20, 0.5), in
arm.json and in the controller, written through the process and read back (copy before:
`~/arm.json.before-j3-kp60`). His drive with them (nine recordings `20261218-1501*`..`150203-not_at_rest`):
J3 beat about every target, 1.1 degrees either way, its torque at the process's cap of 0.5 N*m and
changing sign at about every second sample; every move ended in `not_at_rest`. J1 and J2 held within
0.03 degrees. So kp 60 with kd 1.5 does not suit J3: my advice was wrong. At his word, motors off, J3
is kp 25, kd 1, written through the process and read back (copy before: `~/arm.json.before-j3-kp25`).
He then set from the page, in the controllers and in arm.json: J3 kd 0.5 (kp stays 25), and
`servo.max_current_A` 133 on J1 and 60 on J2 and J3 (were 30, 30 and 10). At 15:29 J3 refused to
switch on twice (fault 39): the head stood at -109.5 degrees, past its controller's -95. No recording
after that, so no move of his later drive ended badly. At his word "let the current go up to 50" the
process's torque cap (`torque` in arm.json) is 5.0 N*m on J1 and J2 (were 3.0 and 2.4): 50 A at the
0.1 N*m per ampere seen on J1 on 2026-12-08; J3's stays 0.5, my choice, told to him. Copy before:
`~/arm.json.before-torque50`; the service was restarted for it with the motors off. Not driven with
it. Then at his word `servo.max_current_A` is 50 in all three controllers and in arm.json, written
through the process with the motors off and read back (copy before: `~/arm.json.before-current50`).
On 2026-12-16 the supply gave up at 30 A in two motors at stall: with 50 it will sooner. D46 (a
recording saved on request reaches the moment of the request) is on `main` and not on the station.
Read at 16:45 at his word: he had driven again; one recording, `20261218-154731-fault`: on a move
with J2 going from -30 to 90 degrees J1 took 4.5 and J2 2.4 N*m, the supply fell from 48 to 26.6 V
on all three and J3 ended in fault 33, as on 2026-12-16. After that he set from the page:
`servo.max_current_A` wanted 300 on all three (the controllers hold 133, their own ceiling, so the
50 of mine is gone), velocity 1.0 turn/s on all, J1's acceleration 0.694. The motors were on and
holding, no fault. D47 (every table keeps its columns) is on `main` and not on the station. The longest
gap of the command cycle read 47 ms with his browser open (docs/DEBT.md, 10). arm.json was written
by the process at 14:46; what changed then is not known. mousepad is closed. Not done: `lens_ahead`
measured, J3's limits against link 2, `inn` taught again, the bus contract with three joints.

Next, in order:

1. The three-joint arm on the station (the paragraph of 2026-12-18 above), then the rest of
   docs/FIRST_RUN.md: full limits in arm.json and in the controllers, retune J2 with its link.
   The bus contract passed on the station with two joints
   (`sudo ZI_HARDWARE=1 ./test.sh -k MoteusBus`, service stopped); run it again with three.
2. On the station, watch the longest command gap with the browser open (docs/DEBT.md, 10).
3. Done 2026-12-07 (D27): controller settings are kept in arm.json and read, written and
   taken on the Controllers tab. Not done from the page, on purpose: ids, calibration, zero.
   Asked for by the owner on 2026-12-06 and put off until after the first run: motor
   calibration and what the vendor's tview is used for, reachable from the page. The form is
   not decided. Known constraints: tview is a Qt window (it opens on the Pi's own screen, not
   in a browser, and needs the `moteus-gui` package); the pi3hat cannot be shared, so the
   process must park, switch off and give up the bus while a vendor tool runs; calibration
   needs a full turn of the motor, which no assembled joint can make. Proposed instead of
   tview: reading and writing controller settings through the process's own bus.
4. First board inspected through Zone Inspect with the phone (docs/DEBT.md, 2).

Waiting for the owner's decision — additions to programs, none started: a board offset
(shift a whole program), speed in percent per program, a draft/working status, a retry when a
frame is bad, a "wait for the operator" step.

Housekeeping: the branch `restructure` (local and on GitHub) is merged and can be deleted.
