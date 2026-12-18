# Protocol, version 7

HTTP on the station's port (8080 by default). JSON bodies, UTF-8. Local network only: there
is no authentication and no encryption.

## GET /api/hello

What does not change while the process runs.

    {"protocol": 7, "sim": true, "inspection": "live", "geometry": {...}, "field": {"x0": 280, "size": 300},
     "joints": [{"name": "J1", "min": -170, "max": 170, "id": 1, "port": 1}, ...],
     "rate_hz": 50, "watchdog_ms": 500,
     "zero": {"points": [[0, 0], [220, 0], [440, 0], [637.4, 0]], "turn": [0, 0, 0], "pose": [637.4, 0, 0]}}

`zero` describes the pose in which every joint reads zero (arm.json, `geometry.zero_pose`), for the
picture in joint set-up: `points` are the axes of J1, J2, J3 and the lens seen from above, mm;
`turn` the directions of link 1, link 2 and the head from the X axis, degrees; `pose` the lens,
`[x, y, yaw]`.

`id` is the joint's controller and `port` the pi3hat port it is wired to (arm.json, `bus_map`).
A joint may carry `"absent": true`: it is not installed yet and the process stands in for it; what
the state says of it (mode, voltage, answers) is the stand-in's.
The lens has one height over the table, `geometry.lens_height`, mm. `inspection` is `live` (Zone Inspect is set up), `fake` (a
simulated station with a stand-in that always passes) or `off`. A client must check `protocol`
and refuse to work with a version it was not written for.

Version 2 (2026-12-06): `hello` gained `id`, `port`, `rate_hz`, `watchdog_ms`; a state gained
`voltage`, `temperature`, `turns`, `heard` for each joint, `cycle_ms` and `asked`; the `recount`
command. The number changes whenever a client written for the old version would not work with
the new process, or the other way round.

Version 3 (2026-12-07): the page reads each joint's pace at start (`pace_read`); the commands
`pace_read` and `pace_set` and the controller settings commands (`conf_*`) are new.

Version 4 (2026-12-07): a recording of the motion journal is asked for with
`POST /api/recording`; the command `journal_load` is gone (docs/DECISIONS.md, D33).

Version 5 (2026-12-14): `hello` gained `zero`; joint angles everywhere are counted from the zero
pose of the settings, which need not be the straight arm (D37).

Version 6 (2026-12-14): pictures. The commands `frame` and `zone_try` and `POST /api/picture` are
new; the state's `board` gained `picture` (D41). A frame step may be a mark and a program may
carry a `fix`; the commands `mark_set`, `prog_fix` and `prog_unfix` are new (D42).

Version 7 (2026-12-18): three joints and one height of the lens (D45). A pose is `[x, y, yaw]`
and `q` has three angles, everywhere; `hello` has no range of heights; a move step and the commands
`plan`, `goto` and `tour` take no height; the commands to move the lift alone and to lower it, their
notes, the step that lowered it and the two refusals that only a lift could cause are gone.

## POST /api/command

Body: `{"op": "<name>", ...}`. Reply `200 {"ok": true, ...}`, or a refusal:

    409 {"ok": false, "error": {"code": "out_of_reach", "params": {"x": 900, "y": 0, "over": 222}}}

`400` is used for `bad_command` (the request itself is malformed), `409` for everything else.
A refused command changes nothing, the motion in progress included.

A motion command returns as soon as the motion has started. Its end shows in the state:
`busy` goes false and `note` says how it ended.

### Hand control

| op | fields | effect |
|---|---|---|
| `plan` | `x y [yaw]` | no motion; replies `{"q": [q1, q2, q3]}` or refuses. For previews. |
| `goto` | `x y [yaw]` | lens over the table point, the frame turned by `yaw` |
| `joints` | `q: [q1, q2, q3]`, `null` = leave | joint angles |
| `tour` | | corners and centre of the field |
| `stop` | | stop here and hold |
| `power` | | every motor on, holding here |
| `limp` | | every motor off, for leading by hand |
| `push` | `q: [..]`, `null` = leave | simulated arm only: a hand moves the joints that are off |

### Programs

A program is named after the Zone Inspect recipe it serves.

| op | fields | effect |
|---|---|---|
| `prog_create` | `name [copy_of]` | |
| `prog_delete` | `name` | |
| `prog_note` | `name text` | |
| `step_add` | `name step [at]` | replies `{"i": index}` |
| `step_set` | `name i step` | |
| `step_del` | `name i` | |
| `step_move` | `name i to` | |
| `prog_run` | `name [from] [single] [inspect]` | run from step `from` (0-based); `single` = that step only; `inspect` = as the inspection of one board |
| `camera` | `[new]` | the phone that is the station's camera: replies `{"url", "qr", "online"}`; `new` replaces the link |

Steps:

    {"type": "move", "x": 450, "y": 0, "yaw": 0, "label": "serial"}
    {"type": "shot", "zone": "serial"}        zone: "serial" or a number
    {"type": "shot", "zone": 3, "mark": {"offset": [0.02, -0.03], "rotation": -1.8}}     a mark
    {"type": "wait", "s": 1.5}                0..600

In `step_add` and `step_set` a move may carry `"here": true` instead of coordinates: the step
takes the lens's place at that moment. Every move is checked: a pose the arm cannot stand in
is refused and not stored.

### Inspecting a board

`prog_run` with `"inspect": true` runs the whole program (no `from`, no `single`) as one board:

- the recipe named as the program is loaded from Zone Inspect before the arm moves;
- at a `shot` of zone `serial` the service reads the board's code from the phone's frame;
- at a `shot` of zone N the service checks zone N from the phone's frame;
- after the last step the service saves the board and gives the verdict.

If a step fails or the operator stops, the service is told to drop the board. Without
`inspect` the run is dry: the arm moves, a `shot` only pauses, nothing is sent anywhere.

`camera` replies with the link the phone must open and its QR code as rows of `0` and `1`
(`1` is a dark module).

### Looking through the camera

For teaching a program's points. Both commands are refused with `busy` while the arm moves, with
`inspection_off` when no service is set up, and with the service's own refusals. Neither starts
a board or writes anything anywhere. A picture is named by a number and fetched with
`POST /api/picture`; the process keeps the newest 12.

| op | fields | effect |
|---|---|---|
| `frame` | | what the phone sees now, a small frame: replies `{"picture": n}` |
| `zone_try` | `name zone` | the frame checked against zone `zone` of the recipe named as program `name`: replies `{"zone", "label", "status", "verdict", "fit", "picture", "zone_picture", "reference"}` |

In the reply of `zone_try`, `status` and `verdict` are those of a real check of the zone.
`picture` is the frame with the zone outlined, `zone_picture` the zone cut out of it and laid as
the reference is (null when the frame did not match), `reference` the same zone of the recipe's
reference. `fit` says how the frame sits on the zone, as Zone Inspect gives it (its station API,
version 2), or is null when the service cannot tell:

    {"aligned": true, "coverage": 0.97, "center": [0.52, 0.47], "offset": [0.02, -0.03],
     "size": [0.61, 0.44], "rotation_deg": -1.8, "view_deviation_deg": 4.0 | null,
     "quad": [[0.21, 0.25], [0.82, 0.24], [0.83, 0.69], [0.22, 0.70]]}

Coordinates are fractions of the frame, x to the right, y down. `aligned` false: the board was
not found in the frame and the other fields are null. `coverage` is the share of the zone that
is in the frame; `offset` the zone's centre minus the frame's; `rotation_deg` how the zone is
turned against the reference, clockwise plus; `quad` the zone's corners in the frame, clockwise
from the reference's top left.

### Fitting a program to the board by marks

A mark is a frame step of a numbered zone that remembers how the zone lay in the frame when the
mark was set (`offset`, `rotation`: the `fit` of `zone_try`). `step_add` and `step_set` cannot
set a mark; `step_set` keeps the one the step has while its zone stays the same.

| op | fields | effect |
|---|---|---|
| `mark_set` | `name i [on]` | make frame step `i` a mark from the frame as it is now; `on: false` makes it an ordinary step |
| `prog_fix` | `name` | a motion: the arm goes round the marks and the program is fitted to where they are |
| `prog_unfix` | `name` | forget the fit |

`mark_set` is refused with `not_at_point` unless the lens stands within 2 mm of the point of the
move before the step, with `mark_not_found` when the service does not find the zone in the frame,
and like `zone_try` otherwise. `prog_fix` is refused with `no_marks` for a program without marks.
At each mark the arm makes two moves of 3 mm, which show how the picture follows the lens, then
moves until the zone lies as recorded, within 0.3 mm; it ends with the note `fitted` or one of
the refusals `mark_not_found`, `mark_not_reached`, `fit_unsound`. The result is kept in the
programs document:

    "fix": {"a": [[a11, a12], [a21, a22]], "b": [bx, by], "turn": 0.4, "shift": 3.2, "marks": 3,
            "when": "2026-12-14 21:40", "of": [...]}

A taught point (x, y) is then stood at `a * (x, y) + b`, the frame turned by `turn` degrees more;
the steps keep the points as taught, and a move with `"here": true` takes the lens's place back
through the fit. `shift` is the farthest any mark was found from its taught point, mm. One mark
gives a shift; two a shift, a turn and a scale; three or more not on one line the whole linear
map. The fit goes by itself when a mark, or the point of the move before one, changes, and for
every program when a joint's zero is declared or a joint is flipped. `prog_run` with `inspect`
fits a program that has marks and no fit before the first step; any other run uses the fit that
is there.

### Setting up the joints

Done once after assembly (docs/OPERATIONS.md). Neither command moves the arm; both are refused
with `busy` while it is moving. `zero` and `flip` also make the joint's controller count from
the joint's zero and keep it (D35), so they are refused with `motor_on` for a joint whose motor
is on, and with `no_answer` or `bad_answer` when its controller does not take it. Both reply `{"joints": [{"name", "id", "zero", "sign"}],
"saved": true | false}`; `saved` is false when the process runs from the example settings.

| op | fields | effect |
|---|---|---|
| `zero` | `at: [a1..a4]`, `null` = leave | declare that joint i stands at `at[i]` degrees now |
| `flip` | `joint` (0-based) | reverse the direction in which the joint counts; its present angle stays |
| `recount` | | start the controllers' statistics afresh: `asked`, `heard`, `cycle_ms`; nothing moves |

### The controllers' own settings

Gains, limits and current are kept in each controller. What they should be is in arm.json, a
joint's `controller`: `{name: value}` by the controller's own names; the process keeps only the
names it knows (`zi_arm/app/tuning.py`, SETTINGS). None of these commands moves the arm. A
controller entry is `{"name": "J1", "absent": false, "settings": [{"name", "want", "have"}]}`:
`want` from arm.json or `null`, `have` from the controller or `null` when it is unset there.
An installed joint's entry also has `"reach": {"from", "to", "min", "max", "inside"}`: the
controller's limits of travel in the joint's degrees (`null` for a limit that is not set), the
range the page uses, and whether that range lies inside the limits (D31).

| op | fields | effect |
|---|---|---|
| `conf_read` | | replies `{"controllers": [...]}`, one entry per joint; an absent joint has no settings |
| `conf_want` | `joint` (0-based), `name`, `value` | change one wanted value in arm.json; replies `{"saved", "controller"}` |
| `conf_apply` | `joint` | write the wanted values into the controller, to be kept there; refused with `motor_on` while that joint's motor is on; replies `{"controller"}` |
| `conf_take` | `joint` | take what the controller holds as the wanted values; replies `{"saved", "controller"}` |

### Speed and acceleration of the joints

Each joint has its own speed limit and acceleration limit (arm.json: `velocity`, `accel`, kept
there in turns). Here they are in the joint's degrees/s and degrees/s^2. A reply is
`{"travel", "pace": [{"name", "velocity", "accel", "time", "ramp", "peak"}]}`: for a move of
`travel` degrees by that joint alone, from rest to rest, `time` is how long it takes, `ramp` how
long it speeds up (it slows down as long) and `peak` the highest speed, below `velocity` when the
move is too short to reach it. Joints that move together are held back to arrive together.

| op | fields | effect |
|---|---|---|
| `pace_read` | `[travel]` (degrees, 1..340, default 45) | replies the table; nothing changes |
| `pace_set` | `joint` (0-based), `velocity` (1..360), `accel` (1..3600), `[travel]` | the joint's limits from the next move on, saved in arm.json; refused with `busy` while the arm moves; replies the table and `saved` |

### The motion journal

The process keeps the last two minutes of the arm's state in memory, twenty samples a second,
and saves them as a recording by itself one second after a controller fault or a motion that
ends in a refusal. The newest 50 recordings are kept.

| op | fields | effect |
|---|---|---|
| `journal_save` | `[label]` | save what is in memory, up to this moment (a sample is taken first, D46); replies `{"name"}` |
| `journal_list` | | replies `{"names": [...]}`, newest first |

A recording:

    {"name", "reason", "saved": "2026-12-05 11:40:02", "period": 0.05,
     "columns": ["t", "q", "target", "pose", "torque", "mode", "voltage", "temperature"],
     "rows": [[-119.95, [..3], [..3 or null], [x, y, yaw], [..3], ["position", ..], [..3], [..3]], ...],
     "events": [{"t": -3.2, "kind": "note" | "fault" | "run", "value": {...}}]}

`t` is seconds before the moment of saving; the last row is at 0. `reason` is the label, or
the code of the failure that caused the saving. A name is the time of saving and the reason.

## POST /api/recording

The body is `{"name": ...}`, a name from `journal_list`. The reply is the recording itself, as
it was written (the document above, with no `ok` beside it): the process passes the file on
and does not read into it. A name that is not there is refused with status 409 and
`{"ok": false, "error": {"code": "no_recording", ...}}`; a body without a name with 400.

## POST /api/picture

The body is `{"picture": n}`, a number from `frame`, `zone_try` or the state's `board`. The reply
is the picture itself, `image/jpeg` (`image/png` from the simulated station's stand-in). A
picture the service named in an answer is fetched from it when first asked for here, so the
reply may take a second. A number no longer kept, or a picture the service has dropped
(it keeps them for ten minutes), is refused with status 409 and `no_picture` or
`inspection_refused`; a body without a whole number with 400.

## GET /api/events

Server-Sent Events. Two event types.

`programs`: the whole programs document, on connect and after every change.

`state`: on connect, on every change (at most 20 times a second), and once a second otherwise.

    {"q": [..3], "target": [..3, null = motor off], "pose": [x, y, yaw],
     "target_pose": null | [x, y, yaw],
     "joints": [{"name", "mode": "off|position|fault|timeout", "fault": 0, "torque": 0.0,
                 "voltage": 48.0, "temperature": 25, "turns": 0.1667, "heard": 1200}],
     "cycle_ms": 21, "asked": 1200,
     "busy": false, "powered": true, "fault": null | {"code", "params"},
     "note": null | {"kind": "done|info|refused", "code", "params"},
     "run": null | {"name", "step", "active"}, "seq": 12,
     "board": null | {"recipe", "serial", "zones": {"1": {"status", "verdict", "label"}},
                      "verdict": null | "pass" | "fail", "reason", "url", "active",
                      "picture": null | n}}

`seq` counts accepted commands. `run` is the program step in hand, or the last one done.
`target_pose` is where the commanded angles put the lens; null while any motor is off.
`voltage` is the supply at each controller, `temperature` its board's, in degrees C.
`fault` is the controller's own code: 32 to 52 are faults, 96 and up only say what limits the
output at the moment. `turns` is the controller's raw position. `asked` counts command
exchanges and `heard` the answers of each controller since the start or the last `recount`.
`cycle_ms` is the longest time between two command exchanges since the start; if it nears
`watchdog_s` in arm.json the controllers will time out.
`board` is the board in work or the last one inspected; a zone's `status` is `ok`, `warn`,
`defect` or `not_matched`; `picture` is the number of the last frame the service looked at
for this board, also a frame it refused (a code not read), for `POST /api/picture`.

## Codes

Refusals (`error.code`, `fault.code`, `note.code` with kind `refused`):

| code | params | meaning |
|---|---|---|
| `bad_command` | `field` | the request is malformed |
| `out_of_reach` | `x y over` | the point is `over` mm beyond full reach |
| `too_close` | `x y` | the point is too near the J1 axis |
| `joint_limit` | `joint angle min max` | a joint would leave its limits |
| `bad_step` | `field` | a step is malformed |
| `no_program` | `name` | |
| `program_exists` | `name` | |
| `empty_program` | `name` | |
| `no_step` | `step` (1-based) | |
| `no_recording` | `name` | |
| `busy` | | the arm is moving; stop it first |
| `sim_only` | | only a simulated arm can do this |
| `motor_on` | `joint` | the joint's motor is on; its controller's settings and zero are written only with it off |
| `no_controller` | `joint` | the joint is not installed, or the bus cannot reach controller settings |
| `no_answer` | `joints` | controllers do not answer |
| `bad_answer` | `joint`, `said` | the controller answered a question about its settings with something else: `said` is the setting and the controller's words; nothing was taken from it |
| `fault` | `joint fault` | a controller reports a fault |
| `watchdog` | `joint` | a controller timed out |
| `move_timeout` | `seconds` | the arm did not arrive; every motor is off |
| `not_at_rest` | `seconds` | the arm did not stop shaking |
| `inspection_off` | | no inspection service is set up (no inspect.json) |
| `inspection_unreachable` | `url` | Zone Inspect did not answer after retries |
| `inspection_refused` | `reason text` | Zone Inspect said no; `reason` is its own code (`code_not_found`, `wrong_board`, `camera_offline`, `recipe_not_found`, `no_board`, ...; `api_old` is the process's own: the service has no pictures and no try), `text` its message |
| `no_marks` | `name` | the program has no marks to be fitted by |
| `not_at_point` | `step` | a mark is set with the lens at the point of the move before the step (1-based) |
| `mark_not_found` | `zone` | the service does not find the mark's zone in the frame, or the picture does not follow the lens |
| `mark_not_reached` | `zone off` | the zone could not be brought to where it was recorded; `off` mm were left |
| `fit_unsound` | `shift turn` | the marks were found more than 60 mm or 10 degrees away, or stretched by more than a tenth: nothing is kept |
| `no_picture` | | the picture asked for is not kept any more, or is not this service's |

Notes of kind `done`: `arrived`, `stopped`, `powered`, `limp`,
`tour_done`, `program_done` (`name`), `board_done` (`serial verdict`). Of kind `info`:
`tour_point` (`x y`), `shot` (`zone`), `board_started` (`serial previous`),
`zone_checked` (`zone status`), `mark_found` (`zone off`). `fitted` (`name marks shift turn`) is of kind `done`.
