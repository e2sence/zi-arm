# First run on the built arm

A checklist for the first power-on. Each stage ends with what must be true before the next.
Stop at the first stage that fails: every later one depends on it.

Nothing here has been done yet (docs/DEBT.md, items 1, 3 and 7). Where a step rests on the
vendor's documentation rather than on experience, it says so.

## 0. The Pi

1. Raspberry Pi OS, 64-bit, written to the SSD with Raspberry Pi Imager. In the Imager's
   settings: host name, a user, SSH on, the Wi-Fi network.
2. Boot with no SD card in the slot. A Pi 4 whose bootloader is from September 2020 or later
   tries the SD card, then USB. An older bootloader does not look at USB at all and has to be
   updated once from an SD card (Imager: Misc utility images, Bootloader, USB Boot).
3. Power. The pi3hat feeds the Pi 5 V at up to 2.5 A (vendor's figure). An SSD on USB adds
   to the load. If the Pi reports undervoltage (`vcgencmd get_throttled` is not `0x0`) or the
   SSD drops out, power the Pi from its own USB-C supply instead. Whether the pi3hat's power
   input may stay connected at the same time is not stated in its documentation: do not
   connect both until that is settled.

Ready when: `ssh <user>@<host>` works and `vcgencmd get_throttled` prints `throttled=0x0`.

## 1. The code

From the development machine:

    ./deploy.sh <user>@<host>

It runs the tests, copies the code to `~/zi_arm`, installs the vendor driver into `.venv`
(needs the internet on the Pi) and installs the service. The service will fail to start:
there are no settings yet. On the Pi:

    cd ~/zi_arm
    sudo systemctl stop zi_arm
    cp arm.example.json arm.json

Ready when: `sudo .venv/bin/python -c "import moteus, moteus_pi3hat"` prints nothing.
If the import fails, read the error: the driver ships ready-built for 64-bit Python 3.7 and
later; a 32-bit OS is the likely cause.

## 2. Controller ids

Every moteus leaves the factory as id 1. Two with the same id on the arm cannot be told apart.
Connect ONE controller at a time to pi3hat port JC1 and give it its id (vendor's tool, from
its configuration guide):

    sudo .venv/bin/python -m moteus.moteus_tool --pi3hat-cfg '1=1' -t 1 --console
    conf set id.id 2
    conf write

Use 1 for J1 (shoulder), 2 for J2 (elbow), 3 for J3 (head turn), 4 for J4 (lift). Then wire
the arm and write the wiring into `bus_map` in arm.json: pi3hat port number -> the ids on it.
The example file expects ids 1 and 2 on JC1, 3 and 4 on JC2.

In the same console, ask whether the controller has been calibrated for its motor:

    conf get motor.poles

`0` means it has not, and every position command will end in fault 36 (motor not configured).
Calibration (`moteus_tool -t <id> --calibrate`, the vendor's calibration guide) spins the motor:
at least one full turn each way even with `--cal-force-kv <Kv>`, and fast without it. No joint
of the assembled arm can make a full turn, so an uncalibrated motor must be calibrated with its
joint uncoupled or the motor off the arm. Remounting the magnet or the controller afterwards
voids the calibration.

Ready when: every controller has its own id and a non-zero `motor.poles`.

## 3. Do the controllers answer?

If the arm is powered up before all four joints are installed, mark the missing ones in
arm.json with `"absent": true` first (docs/OPERATIONS.md): they are not asked, and from stage 6
on the process stands in for them.

Motor supply on, arm free, hands off:

    sudo ./run.sh --check

It sends only stop commands. Ready when it prints `all 4 controllers answer; nothing was
commanded`: every joint 50/50, mode `off`, fault 0, a plausible supply voltage.

| It prints | Look at |
|---|---|
| a joint with `0/50` | that controller's power, CAN cable, id, and `bus_map` |
| fewer than 50 answers | a loose connector, a missing CAN terminator, a duplicate id |
| a fault or a mode other than `off` | the fault code in the moteus documentation |
| under 10 V | the motor supply |

## 4. The controllers' zero and limits, before anything is commanded

A controller refuses a position command while its position is outside its own limits (fault 39,
start outside limit), and a new controller's limits are -0.01..0.01 turns (the vendor's firmware,
`servopos.position_min` / `position_max`). So this comes before the first motion of any kind.
The limits also stop a runaway if the program is wrong.

A controller knows its position within one turn: at power-on it reports between -0.5 and 0.5.
If that seam falls inside a joint's travel, the same place reads differently after the next
power-on and no pair of limits can describe the travel. So each controller's zero is put in the
middle of its joint's travel first (docs/DECISIONS.md, D22).

Motors off. For each joint, in the vendor's console (`-t <id> --console`):

1. Put the joint by hand at its zero as in the reference pose of docs/OPERATIONS.md ("Setting
   up the joints"): links straight along X, the phone across, the lift bars level (hold or prop
   the lift there; by eye is enough here, the exact zero is taken in stage 6).
2. `d cfg-set-output 0`: the controller now reads 0 here.
3. `conf set servopos.position_min` and `position_max`: the joint's `min` and `max` of arm.json
   widened by 5 degrees, in turns (degrees / 360). For the example file: J1 and J3 -0.486 and
   0.486, J2 -0.472 and 0.472, J4 -0.097 and 0.097. The margin keeps a joint that rests exactly
   at its limit (the lift on its stop) startable. Both must stay inside -0.5..0.5.
4. `conf set servo.max_current_A`: start low. The arm design needs about 6 A to hold the lift
   and about 10 A for a 1.5 s quarter turn of the shoulder.
5. On the lift (id 4), `servo.timeout_mode`: what it does when commands stop for longer than
   `watchdog_s` (0.5 s). `12` (zero velocity, the firmware's default) or `10` (hold position)
   keeps the phone up; `0` drops it onto its stop.
6. `conf write` to keep all of it.

Ready when: `sudo ./run.sh --check` shows every joint's `turns` inside its limits wherever the
joint is put by hand over its whole travel, the lift resting on its stop included, and the same
numbers after the motor supply has been switched off and on.

## 5. One joint moves

The bus contract on the real controllers: it turns the FIRST joint by two degrees and back.

    sudo ZI_HARDWARE=1 ./test.sh -k MoteusBus

Ready when three tests pass. A failure here is in `zi_arm/drivers/moteus.py` or in the
controller's tuning, not in the arm. Fault 39: the joint stands outside the limits of stage 4.
Fault 36: the motor is not calibrated (stage 2).

## 6. Directions and zeros

    sudo ./run.sh

Open http://<host>:8080/. Motors are off. Follow "Setting up the joints" in
docs/OPERATIONS.md: check each joint's direction by hand, put the arm in the reference pose,
take it as the zeros. The model on the page must now stand as the arm stands. Taking
the zeros moves each controller's own zero to the exact place too (D35), so the limits of stage 4
stay about it.

Ready when: moving each joint by hand moves the same joint of the model the same way.

## 7. The arm moves

Lower `velocity`, `accel` and `torque` in arm.json for the first moves if in doubt; the
example values are already slow. One hand on the supply's switch.

1. "Motors on". The arm must hold still. If the lift sags or pushes, fix `gravity_nm`
   (docs/OPERATIONS.md) before going on.
2. Raise Z by 20 mm with the slider. Then X and Y by small steps.
3. "Tour of the field" at a height of 200 mm.
4. Watch "Cycle" on the page's "Controllers" tab: the longest gap between two command
   exchanges so far. It must stay far below the watchdog (500 ms), with the page open on the
   Pi's own screen and the model being turned: the browser shares the Pi's processor with the
   command cycle. No answer may be lost either.

Ready when the tour completes and the lens stands where the page says, within a few mm.
Measure the near corner (280, -150) at low height by eye before trusting it: the computed
clearance there is 2 mm (docs/DEBT.md, item 5).

## 8. The service

    sudo systemctl start zi_arm
    sudo systemctl stop zi_arm        # must lower the lift, then switch the motors off

Then reboot the Pi and check that the page comes back by itself.

## 9. Zone Inspect

`inspect.json` (docs/OPERATIONS.md), "Camera" on the page, pair the phone, teach a program
named as a published recipe, "Inspect board".

## If something fails

Save the journal ("Motion journal", "Save the last 2 minutes") before restarting anything,
and note the stage. `journalctl -u zi_arm -n 200` has the process's own log.
