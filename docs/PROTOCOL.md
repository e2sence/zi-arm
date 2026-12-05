# Protocol, version 1

HTTP on the station's port (8080 by default). JSON bodies, UTF-8. Local network only: there
is no authentication and no encryption.

## GET /api/hello

What does not change while the process runs.

    {"protocol": 1, "sim": true, "geometry": {...}, "field": {"x0": 280, "size": 300},
     "joints": [{"name": "J1", "min": -170, "max": 170}, ...], "z": [110.4, 260.4]}

`z` is the range of lens heights. A client must check `protocol`.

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
| `plan` | `x y z [yaw]` | no motion; replies `{"q": [q1..q4]}` or refuses. For previews. |
| `goto` | `x y z [yaw]` | lens over the table point at height z |
| `joints` | `q: [q1..q4]`, `null` = leave | joint angles |
| `lift` | `z` | only the lift moves |
| `park` | | lower the lift to its park angle |
| `tour` | `[z]` | corners and centre of the field |
| `stop` | | stop here and hold |
| `power` | | every motor on, holding here |
| `limp` | | motors off for leading by hand; the lift keeps holding |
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
| `prog_run` | `name [from] [single]` | run from step `from` (0-based); `single` = that step only |

Steps:

    {"type": "move", "x": 450, "y": 0, "z": 160, "yaw": 0, "label": "serial"}
    {"type": "shot", "zone": "serial"}        zone: "serial" or a number
    {"type": "wait", "s": 1.5}                0..600
    {"type": "park"}

In `step_add` and `step_set` a move may carry `"here": true` instead of coordinates: the step
takes the lens's place at that moment. Every move is checked: a pose the arm cannot stand in
is refused and not stored.

## GET /api/events

Server-Sent Events. Two event types.

`programs`: the whole programs document, on connect and after every change.

`state`: on connect, on every change (at most 20 times a second), and once a second otherwise.

    {"q": [..4], "target": [..4, null = motor off], "pose": [x, y, z, yaw],
     "target_pose": null | [x, y, z, yaw],
     "joints": [{"name", "mode": "off|position|fault|timeout", "fault": 0, "torque": 0.0}],
     "busy": false, "powered": true, "fault": null | {"code", "params"},
     "note": null | {"kind": "done|info|refused", "code", "params"},
     "run": null | {"name", "step", "active"}, "seq": 12}

`seq` counts accepted commands. `run` is the program step in hand, or the last one done.
`target_pose` is where the commanded angles put the lens; null while any motor is off.

## Codes

Refusals (`error.code`, `fault.code`, `note.code` with kind `refused`):

| code | params | meaning |
|---|---|---|
| `bad_command` | `field` | the request is malformed |
| `out_of_reach` | `x y over` | the point is `over` mm beyond full reach |
| `too_close` | `x y` | the point is too near the J1 axis |
| `height_out_of_range` | `z` | beyond the lift |
| `joint_limit` | `joint angle min max` | a joint would leave its limits |
| `head_in_link` | `min_lift` | the phone would sit in link 2; needs the lift at `min_lift` degrees or higher |
| `bad_step` | `field` | a step is malformed |
| `no_program` | `name` | |
| `program_exists` | `name` | |
| `empty_program` | `name` | |
| `no_step` | `step` (1-based) | |
| `sim_only` | | only a simulated arm can do this |
| `no_answer` | `joints` | controllers do not answer |
| `fault` | `joint fault` | a controller reports a fault |
| `watchdog` | `joint` | a controller timed out |
| `move_timeout` | `seconds` | the arm did not arrive |
| `not_at_rest` | `seconds` | the arm did not stop shaking |

Notes of kind `done`: `arrived`, `lift_done`, `parked`, `stopped`, `powered`, `limp`,
`tour_done`, `program_done` (`name`). Of kind `info`: `tour_point` (`x y`), `shot` (`zone`).
