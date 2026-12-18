# Operations

## Development machine

    ./run.sh --sim        # simulated arm; page at http://localhost:8080/
    ./test.sh             # all tests

Nothing to install: Python 3.8+ is enough. With no `arm.json`, the simulated arm runs from
`arm.example.json`. Programs go to `programs.json`; both files are local and not in git.

## Station (Raspberry Pi 4 + pi3hat)

None of this has been done on hardware yet: docs/DEBT.md, items 1 and 7. For the very first
power-on follow docs/FIRST_RUN.md, which goes stage by stage; this section is the reference.

`sudo ./run.sh --check` asks every controller for its state and commands nothing: run it
whenever the arm misbehaves. The page's "Controllers" tab shows the same live: for each
controller its id and pi3hat port, answers out of exchanges, mode, the controller's own code
in words, supply voltage, temperature, torque and raw position; and the longest gap between
command exchanges against the watchdog. The tab only reads.

First time, from the development machine:

    ./deploy.sh pi@<host>             # runs the tests, copies the code, installs and starts the service

It fails to start until the station has its settings. On the Pi:

    cd ~/zi_arm
    cp arm.example.json arm.json      # then edit: controller ids, bus_map, limits
    cp inspect.example.json inspect.json      # then edit: Zone Inspect address, key, station name
    sudo systemctl restart zi_arm

Then set up the joints (below) and run the bus contract on the real controllers, with the arm
free to move (the test turns the first joint by two degrees and back):

    sudo systemctl stop zi_arm
    sudo ZI_HARDWARE=1 ./test.sh -k MoteusBus
    sudo systemctl start zi_arm

Every later `./deploy.sh pi@<host>` updates the code and restarts the service. The station's
`arm.json`, `programs.json` and `inspect.json` are never overwritten.

| To | Do |
|---|---|
| see the log | `journalctl -u zi_arm -f` |
| stop (motors off) | `sudo systemctl stop zi_arm` |
| run by hand instead | `sudo systemctl stop zi_arm`, then `sudo ./run.sh` |
| not start at boot | `sudo systemctl disable zi_arm` |

The service runs as root (the pi3hat needs it), restarts after a crash with the motors off, and
does not retry a start that cannot work (bad settings, port taken: exit status 2).

The operator's page is http://localhost:8080/ in the Pi's browser, or http://<host>:8080/ from
another machine on the network. Opening it automatically at login is not set up.

## Zone Inspect: inspect.json

    cp inspect.example.json inspect.json      # then edit

| Field | Meaning |
|---|---|
| `url` | address of the Zone Inspect server, no trailing slash |
| `key` | a station key (`apk_...`) issued by the Zone Inspect administrator |
| `station` | this station's name; saved with every result. Two stations must not share one |

The file holds an access key: it is not in git and `deploy.sh` never copies it. Without it a
real station cannot inspect ("Inspect board" is disabled) and a simulated one uses a stand-in
that passes every board, so the cycle can be rehearsed.

The phone is the camera. "Camera" on the page shows a link and its QR code; open it on the
phone, press Start camera and leave the page open and the phone on power. The link belongs
to the station's name and survives restarts; "New link" replaces it.

"Frame" shows what the phone sees now, under the steps; nothing is checked. On the Program tab a
step that takes a zone's frame has "Try": the frame is checked against that zone of the recipe
as in a real inspection, and beside the frame stand the zone cut out of it and the same zone of
the recipe's reference, with how much of the zone is in the frame, where its centre is and how it
is turned. Move the lens, try again. No board is started and nothing is saved. While a board is
inspected the Work tab shows the last frame under the board's number. All of this needs Zone
Inspect with station API 2; after the service is updated, open the camera page on the phone again.

Fitting a program to the board. On the Program tab choose two or three frame steps of zones far
apart (corners of the board) as marks: bring the arm to the point before the step (the step's
"▶" of the move does it), look with "Try" that the zone is well in the frame, press "Mark". The
button stays dark while the step is a mark. "Fit" sends the arm round the marks: at each it makes
two small moves, then homes in on the zone, and the line beside the button says when the program
was fitted, by how many marks, and how far and by what angle the board was found from where it
was taught. From then on every run goes to the corrected points; the numbers in the steps stay as
taught. A program with marks and no fit is fitted by itself before the first board is inspected.
Fit again after the fixture is moved; "Reset" forgets the fit. Declaring a joint's zero forgets
the fits of all programs. With boards in a fixture this is done once per setting-up.

## Inspecting a board

A program must take the serial number first, then the zones: a `shot` of zone `serial`, then
`shot` steps with the zone numbers of the recipe. "Inspect board" runs the whole program: the
recipe named as the program is loaded, each shot is taken and judged by Zone Inspect, and
after the last step the board is saved and its verdict shown. "Dry run" moves the arm through
the same steps and sends nothing.

## Settings: arm.json

| Field | Meaning |
|---|---|
| `bus_map` | pi3hat bus number -> controller ids on it |
| `rate_hz` | command cycle rate |
| `watchdog_s` | sent with every command: a controller that hears nothing for this long leaves position mode by itself (default 0.5) |
| `tolerance_deg` | how close counts as arrived |
| `settle_s`, `rest_dps` | the arm is at rest when no joint has moved by more than `rest_dps` deg/s times `settle_s` within the last `settle_s` (0.15 degrees in 0.3 s by default); judged by position |
| `geometry` | `L1`, `L2` link lengths, mm; `lens_ahead` the lens ahead of the J3 axis, mm; `lens_height` the lens over the table, mm (no calculation uses it: the page draws it, and a recipe's pictures are taken from it); `elbow` -1 or 1; `zero_pose` [a1, a2, a3] the pose in which every joint reads zero, as angles from the straight arm (D37): all joint angles in this file (`min`, `max`, `sim_start`) and on the page are counted from it; without it the straight arm |
| `field` | the working square: `x0` near edge, `size` |
| `joints[]` | exactly three: shoulder, elbow, head turn (D45). `name`, `id`; `sign` 1/-1 and `zero` (turns) map the controller to the joint; `min`, `max` degrees; `velocity`, `accel` turns/s, turns/s^2; `torque` N*m limit; `sim_start` where the simulated joint wakes up; `absent` true while the joint is not installed: the process stands in for it at `sim_start` (D25); `controller` the settings its controller should hold, by the controller's own names (below) |

The arm has no lift (docs/DECISIONS.md, D45). The process does not start with another number of
joints than three, nor with `geometry.lift_bar` in the file. `travel` and a joint's `hold`, `park`
and `gravity_nm`, if left in a file, are ignored. Nothing in the program keeps the head from
link 2 any more: J3's `min` and `max` must do it (docs/DEBT.md, 22).

### A file of the arm with the lift

To make a station's arm.json of before 2026-12-18 one for the three-joint arm, service stopped:

1. Copy it first, outside the folder `deploy.sh` cleans: `cp ~/zi_arm/arm.json ~/arm.json.before-three-axes`.
2. Remove the joint `J4` from `joints`, and its controller id from `bus_map`.
3. Remove `geometry.lift_bar` and the whole of `travel`; if there is a `geometry.zero_pose`, drop
   its fourth angle.
4. Set `geometry.lens_height` to the lens's height over the table (130) and `geometry.lens_ahead`
   to the distance from the J3 axis to the lens, measured on the rebuilt head.
5. `sudo ./run.sh --check`, then start the service. Programs taught before are opened without
   their heights and without the steps that lowered the lift; their points are of the old head and
   are taught again.

## Setting up the joints (once after assembly)

A controller reports turns from wherever its magnet happened to sit. Set-up tells the program
where each joint's zero is and which way it counts. On the page: "Joint set-up" in the side panel.

1. Start the process. The motors are off.
2. Direction first. Turn each joint by hand the way the page's model should turn and watch its
   angle: J1 and J2 counter-clockwise seen from above is positive, J3 the same.
   If a joint counts the other way, press its "↔".
3. Put the arm in the zero pose. It is the one given in arm.json (`geometry.zero_pose`), a working
   pose from which every joint travels little either way; without it, links 1 and 2 in one
   straight line along the table's X axis, the phone's long side across it.
   While the panel is open the page shows the pose: a picture from above with the sector each
   joint may travel from its zero (`min` and `max` in arm.json), the translucent arm of the model
   standing in it, and in words the point of the table the lens is over and the turn
   of the frame, to check the arm against the table with a rule.
   The motors must be off.
4. Press "Take this pose as the zeros of all joints", or "0° here" for one joint at a time.

Each controller is told to count from its joint's zero and keeps that, so its limits of travel
lie about the same zero as the page's range (D35); `sign` goes to arm.json, where `zero` is then
0. Nothing moves during set-up. It is refused while the arm is moving and for a joint whose
motor is on. It must be repeated if a motor, a magnet or a controller is
remounted.

## The controllers' own settings

Position gains, the current limit, the limits of travel and what a controller does when commands
stop are kept inside each controller. arm.json says what they should be (a joint's `controller`),
and the page's "Controllers" tab shows both side by side, a difference marked:

- "Read from the controllers" asks every installed controller.
- A number typed into a field is saved to arm.json at once. It reaches the controller with
  "Write to the controller", which is refused while that joint's motor is on (a controller faults
  when its settings change under a running motor): release the motors first.
- "Take from the controller" makes arm.json say what the controller holds now, after tuning with
  the vendor's tools.
- The last row says where each controller lets its joint go, in the joint's degrees. A marked
  cell means the page's range for that joint (`min`..`max`) reaches outside it: the joint will
  stop there and a move will not end, and switching on beyond it is fault 39. Change the
  controller's limits of travel, or declare the joint's zero again in joint set-up: that zeroes
  the controller too.

Tuning a joint: release the motors, type the gain, write, switch the motors on, try. A
controller's id and motor calibration are not kept here: they belong to the unit and are set
with the vendor's tool (docs/FIRST_RUN.md). Its zero is set by joint set-up, above.

## Speed and acceleration of the joints

On the same tab, "Speed and acceleration of the joints": each joint's own limits in degrees/s and
degrees/s^2 (arm.json keeps them as `velocity` and `accel`, in turns). A typed number is saved at
once and used from the next move; while the arm moves the fields are locked. Beside each joint is
the picture of a move of the length set in the table's head (45 degrees to begin with), speed
against time: flat sides mean a gentle start and stop, and a triangle means the move is too short
to reach the speed limit, so only the acceleration matters for it. An arm that swings when it
stops wants less acceleration first, then more damping (`kd`) in the controller.
A replaced controller gets its settings back with one "Write to the controller" after its id,
calibration and zero are done.

## Teaching a program

The program is the table under the 3D view; hand control stays in the side panel, so both are
in sight at once.

1. Create a program named exactly as the Zone Inspect recipe.
2. "Release motors": every joint goes free.
3. Lead the lens over the zone by hand.
4. "+ Point here" adds a move to where the lens is; "+ Shot" adds the frame of a zone.
   A new step goes after the selected row.
5. "Motors on", then run the program whole, from the selected row, or one step at a time.

Coordinates, labels, zones and pauses are edited in the table. "Here" on a move row overwrites
it with the lens's present place.

## The motion journal

The process always keeps the last two minutes of the arm's state. One second after a
controller fault or a motion that ends in a refusal it saves them by itself, into the
`journal` folder next to the settings (the newest 50 recordings are kept). "Save the last
2 minutes" on the page does the same on request.

A recording is replayed on the page's model: open "Motion journal", pick a recording, drag
the slider or press play. The solid arm is where the arm was, the ghost where it was commanded;
the events near the moment are named under the slider. The live arm is not affected, and
STOP keeps working. A recording is a JSON file (docs/PROTOCOL.md) and can be copied off the
station and replayed on a development machine by putting it into that machine's `journal` folder.

## The page

The page speaks Russian, English or Chinese: the choice is in the top bar, is remembered by the
browser, and reloads the page. The first time it follows the browser's own language.

Always on the screen: the bar at the top (simulated or real arm, what the arm is doing and how the
last command ended, the longest gap of the command cycle and answers lost, the motor buttons and
STOP) and the event log at the bottom: every command sent and its refusal, the process's messages,
a joint changing mode, a lost answer, a new longest gap, each with the time of day. What went
wrong is in the accent colour. The log is this page's own: it begins when the page is loaded. Its
title folds it.

Between them, one tab:

- **Work**: choose a program, inspect a board or make a dry run, the camera link; the steps and
  the board's results. Nothing can be changed here. At the right a small model and under it, in
  large, the step the program is on, the board's number, its verdict and the count of zones.
- **Move**: the model, the joints as they are now (angle, target, error, torque, mode, controller
  code, supply, temperature, lost answers), the sliders of the lens and of each joint.
- **Program**: teaching: programs made, copied and deleted, steps added and changed, a step or
  the rest run without inspection; at the right a small model and the same sliders.
- **Controllers**: what the controllers report and keep; at the right joint set-up and the
  motion journal with a small model.

## When something goes wrong

| What the page shows | Meaning | Do |
|---|---|---|
| `fault`, `watchdog`, `no_answer` | a controller stopped; every motor is off | find the cause (power, cable, limit), then "Motors on" |
| `move_timeout` | the arm did not arrive: blocked, the torque limit is too low, or a joint settles short of its target; every motor is off | free it; check `torque` and the gains |
| `not_at_rest` | the arm keeps shaking after a move | raise `settle_s` or tune the controller gains |
| `inspection_unreachable` | Zone Inspect did not answer | check the network and `url` in inspect.json |
| `inspection_refused` | Zone Inspect said no; the page gives its reason | act on the reason: phone offline, code unreadable, wrong board, no such recipe |
