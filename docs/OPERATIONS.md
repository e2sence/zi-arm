# Operations

## Development machine

    ./run.sh --sim        # simulated arm; page at http://localhost:8080/
    ./test.sh             # all tests

Nothing to install: Python 3.8+ is enough. With no `arm.json`, the simulated arm runs from
`arm.example.json`. Programs go to `programs.json`; both files are local and not in git.

## Station (Raspberry Pi 4 + pi3hat)

Not yet done on hardware: docs/DEBT.md, item 1. The intended procedure:

    cp arm.example.json arm.json      # then edit: controller ids, bus_map, limits
    sudo ./run.sh                     # the pi3hat needs root; the first run installs the vendor driver into .venv
    ZI_HARDWARE=1 sudo ./test.sh -k MoteusBus     # the bus contract on the real controllers; the arm must be free to move

From the development machine: `./deploy.sh pi@<host>` copies the code and restarts the service.
The Pi's `arm.json` and `programs.json` are never overwritten.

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
| `tolerance_deg` | how close counts as arrived |
| `settle_s`, `rest_dps` | the arm is at rest after being slower than `rest_dps` deg/s for `settle_s` |
| `geometry` | `L1`, `L2` link lengths; `lift_bar` bar length; `lens_ahead` lens ahead of the bar end; `lens_height` lens height with the bars level; `elbow` -1 or 1 |
| `field` | the working square: `x0` near edge, `size` |
| `travel` | self-collision rule: `joint` lift index, `turn` head-turn index, `above` lift angle safe for any head turn, `clear` head turns safe at any lift |
| `joints[]` | `name`, `id`; `sign` 1/-1 and `zero` (turns) map the controller to the joint; `min`, `max` degrees; `velocity`, `accel` turns/s, turns/s^2; `torque` N*m limit; `hold` the joint carries weight; `park` its rest angle; `gravity_nm` holding torque with the bars level; `sim_start` where the simulated joint wakes up |

The numbers in `travel` come from a collision study of the CAD assembly (docs/DECISIONS.md, D5).
If the phone sled, the head bracket or link 2 change shape, the study must be repeated.

## Setting up the joints (once after assembly)

A controller reports turns from wherever its magnet happened to sit. Set-up tells the program
where each joint's zero is and which way it counts. On the page: "Joint set-up" in the side panel.

1. Start the process. The motors are off.
2. Direction first. Turn each joint by hand the way the page's model should turn and watch its
   angle: J1 and J2 counter-clockwise seen from above is positive, J3 the same, J4 positive is
   up. If a joint counts the other way, press its "↔".
3. Put the arm in the reference pose: links 1 and 2 in one straight line along the table's X
   axis, the phone's long side across it, the lift bars level (check them with a spirit level;
   with its motor off the lift rests on its stop, so switch the motors on and bring it level
   with the J4 slider first).
4. Press "Take this pose as the zeros of all joints", or "0° here" for one joint at a time.

The result is written to `zero` and `sign` in arm.json. Nothing moves during set-up, and it is
refused while the arm is moving. It must be repeated if a motor, a magnet or a controller is
remounted.

After set-up, check `gravity_nm` on the lift: with the motors on and the bars level, the lift
must hold without sagging; if it pushes down instead, the value has the wrong sign.

## Teaching a program

The program is the table under the 3D view; hand control stays in the side panel, so both are
in sight at once.

1. Create a program named exactly as the Zone Inspect recipe.
2. "Release motors": shoulder, elbow and head go free; the lift keeps holding.
3. Set the height with Z, lead the lens over the zone by hand.
4. "+ Point here" adds a move to where the lens is; "+ Shot" adds the frame of a zone.
   A new step goes after the selected row.
5. "Motors on", then run the program whole, from the selected row, or one step at a time.

Coordinates, labels, zones and pauses are edited in the table. "Here" on a move row overwrites
it with the lens's present place.

## When something goes wrong

| What the page shows | Meaning | Do |
|---|---|---|
| `fault`, `watchdog`, `no_answer` | a controller stopped; every motor is off | find the cause (power, cable, limit), then "Motors on" |
| `move_timeout` | the arm did not arrive: blocked, or the torque limit is too low | free it; check `torque` |
| `not_at_rest` | the arm keeps shaking after a move | raise `settle_s` or tune the controller gains |
| `head_in_link` | the phone would run into link 2 there | raise the lens |
| `inspection_unreachable` | Zone Inspect did not answer | check the network and `url` in inspect.json |
| `inspection_refused` | Zone Inspect said no; the page gives its reason | act on the reason: phone offline, code unreadable, wrong board, no such recipe |

With the power cut, the lift is not held. The mechanical stop carries it.
