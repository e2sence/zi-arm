# Debt

What is known to be missing or unproven. An item leaves this list only with a test or a
recorded hardware run.

1. **The moteus bus has not run the three-joint arm.** (The arm had four joints until D45,
   2026-12-18; what follows was written then.) On 2026-12-07 J1 and J2 held and moved from
   the page through it (42 moves in a row arrived, within 0.12 degrees; 65 700 exchanges with one
   answer late, D24), and the bus contract passed on the station twice
   (`sudo ZI_HARDWARE=1 ./test.sh -k MoteusBus`, three tests, J1 turned). Not tried: the lift,
   the watchdog, four controllers at once. Earlier: `drivers/moteus.py` has been checked against
   the vendor's sources (mjbots/moteus dfd74db, mjbots/pi3hat dcd58f7) for names, and on
   2026-12-07 for what a call does when a controller is silent (D24: the names were right, the
   behaviour was not what the driver assumed). On the station (Raspberry Pi OS trixie, Python
   3.13, moteus 1.1.3, moteus-pi3hat 1.1.0) the driver imports and the vendor's tool finds the
   controllers; the package `libraspberrypi-dev` no longer exists there and was not needed.
   First run: docs/FIRST_RUN.md, stages 3 and 5. Unknown until then: real cycle timing on the
   Pi (`cycle_ms`), behaviour at the watchdog.
2. **The Zone Inspect link has never met the real service or a phone.** `adapters/zoneinspect.py`
   is tested against a stand-in written from the service's source (branch `trial-publish`,
   commit `ec69b23`), not against the service. Unknown until a real run: timing of a frame
   taken through the phone, behaviour on a weak network, and whether the QR code drawn by
   `web/js/camera.js` scans (the page has only been shown an empty one).
3. **Joint set-up has been done on two joints only** (2026-12-07, J1 and J2: zeros and one
   reversed direction each, from the page). Before that: The commands and the page exist and are
   tested on the simulated arm; the procedure in docs/OPERATIONS.md is written from the
   mechanics, not from doing it.
4. Closed 2026-12-18 (D45): the arm has no lift. Was: the lift is not held without power.
5. Closed 2026-12-18 (D45): the rule these numbers fed is gone; what replaces the question is
   item 22. Was: **Collision numbers are from ideal CAD geometry.** At the field's near corner (280, -150)
   the clearance at a lens height of 121 mm is 2.8 mm (`tools/model/clash.py`, 2026-12-10),
   before any sag of printed links. To verify on the built arm. The assembly file the model
   and these numbers come from is kept by the owner, not in the repository (D34).
6. **The journal records what the process sees, 20 times a second.** It does not record
   controller-side data between samples (current, voltage, temperature, the controller's own
   fault history). If a first-power-on fault needs those, the moteus tools remain the way.
7. **The service is installed and runs on the Pi** (2026-12-07; `deploy.sh`, the installer and the
   vendor driver work there). Still unknown: opening the page in the Pi's browser at login.
   Before that: `station/zi_arm.service`, `station/install.sh`
   and `deploy.sh` are checked by tests as far as a development machine allows (the installer's
   dry run, the unit's settings). Unknown until done: the vendor driver's installation on the
   Pi's Python, and opening the page in the Pi's browser at login (not set up at all).
8. **The camera's field of view on the page is approximate** (69 by 42 degrees, `web/js/overlay.js`).
   To measure on a real frame at a known height.
9. **The page has been exercised only in headless Chromium.** Not yet seen on the Pi's own
   browser or in Safari; rendering speed on the Pi 4 is unmeasured.
10. **The browser and the command cycle share the Pi.** In a test with a software-rendered
    browser on the same machine the longest command gap reached 226 ms (20 ms when idle). The
    watchdog is 500 ms. To measure on the station: "Cycle" on the Controllers tab while the
    model is being turned. If it comes near, run the command cycle at a higher priority or
    lighten the model.
    Seen on the station on 2026-12-07 with the Pi's own browser open: load average 3 to 4, the
    longest command gap 91 ms, fields of the page answering late (D32 is the page's half of the
    cure; whether the fields still lag after it is not yet known).
11. **Controller settings are in arm.json since 2026-12-07 (D27); reading them has run on the
    station's controllers (D28), writing has run on the simulated arm only until the station's
    first "Write to the controller".** Before that:
    controller settings lived only in the controllers. Travel limits, current limit and
    timeout mode are set by hand in the vendor's console (docs/FIRST_RUN.md, stage 4) and are
    not recorded in this repository. Planned: docs/DECISIONS.md, D21.
12. **Whether the motors are calibrated is not recorded.** A controller that was never calibrated
    for its motor faults on the first position command, and calibration needs a full turn, which
    no assembled joint can make (docs/FIRST_RUN.md, stage 2). To find out before the first run:
    `conf get motor.poles` on each controller.
13. **The split bus goes away with the last absent joint.** On 2026-12-07 it ran J1 and J2 next
    to stand-ins for J3 and J4 on the station. What it cannot show: anything about the real
    lift and head turn.
14. **The process was at times late by tens of milliseconds on the station.** Seen with the
    page open: the longest command gap 44 ms on 2026-12-06 and 91 ms on 2026-12-07 (period
    20 ms), with answers counted lost (D24). Two causes found and removed on the simulated arm:
    saving and loading a recording of the motion journal (D33). On the station on 2026-12-08, motors
    off, the Pi's browser open: a 486 KB recording read five times and recordings of 163 and
    260 KB saved, the longest gap unchanged through each (25 and 28 ms). Not yet seen: the same
    during moves, where a refusal saves a full recording. Known to
    remain: arm.json and programs.json are written and synced inside the event loop when a
    setting or a program changes; the control process takes a third to a half of one processor
    core at 50 Hz with four controllers, most of it in the vendor's transport, which is asked
    four times a cycle (D24); and the Pi's own browser competes for the processor (item 10).
15. Closed 2026-12-18 (D45): D30 is superseded, a timed-out move switches every motor off
    (`tests/test_arm.py`). Was: a timed-out move that leaves the lift holding had run on the
    simulated arm only.
16. **Nothing stops a joint's range on the page from lying outside its controller's limits.**
    The Controllers tab shows it once the settings are read (D31). A zero declared from the page
    no longer causes it (D35); limits typed apart by hand still can. D35 has run on the simulated
    arm and against a stand-in for the vendor's console, not on the station.
17. **A zero pose that is not the straight arm (D37) has run on the simulated arm only**, and no
    `zero_pose` is set on the station. Not known: how exactly a bent pose can be put by hand (the
    lens over a point of the table, the frame square), and what error in it does to the frames.
    J3's `min` and `max`, which alone keep the head from link 2 (item 22), are counted from the
    zero pose and must be moved by hand when `zero_pose` is set; nothing checks that.
18. **Pictures from the camera (D41) have run against stand-ins only.** The adapter is tested
    against a scripted server written from Zone Inspect's client and document (station API 2), the
    page against drawings of the simulated station. Not done: one request to the real service,
    with the station's key and the phone. Not known: how long `frame` takes on the phone (the
    service's author has not measured it either), whether a try of several seconds is bearable
    when teaching, how the pictures look in the Pi's browser. No live video: a frame is asked for
    by a button. `fit` is shown in words only; nothing moves the arm by it.
19. **The Chinese and English words of the page are unchecked.** Written by the assistant (D40);
    no native speaker and no one who works with robots in those languages has read them.
20. **Fitting a program by marks (D42) is unproven on the station.** It rests on three things
    nobody has measured: how steady the service's `fit.offset` is from try to try, whether it is
    linear in the lens's move over a few millimetres, and how well the arm repeats a point (direct
    drive, printed links). To do first on the station, before trusting a fit: ten tries of one
    zone standing still; a move of 5 mm along X and along Y against what the picture says; leaving
    and coming back. If the arm repeats worse than 1 mm the fit cannot give the owner's 1 mm, and
    no setting here will. Also open: a try takes seconds, a fit takes four or more per mark; the
    frame's own turn is not corrected; the simulated station's
    board never moves, so on it a fit always finds a shift of zero.
21. **The page's model is still the arm with the lift.** `web/meshes.json` comes from the CAD
    assembly `arm_assembly_6` (D34), which has the post, the bars and the old head. The page
    draws it with the bars at the angle that puts the lens at `geometry.lens_height` (the page
    works that one angle out itself, `barsAngle` in `web/js/logic.js`: it is of the drawing, not
    of the arm), and a test
    holds the example file to it: `lens_ahead` 197.4 is what that head gives at 130 mm
    (`tests/test_kin.py`). It is not the head the owner is building. To do when he has the new
    assembly file: the parts table and the frames of `tools/model/build.py` for an arm without a
    lift, the model built again, the example's `lens_ahead` from it.
22. **The three-joint arm (D45) has run on the simulated arm only.** Not driven on the station.
    Not measured: `lens_ahead` of the rebuilt head; whether the head and the phone clear link 2
    at every head turn at the fixed height. The rule that kept them apart (`travel`, D5) is gone
    with the lift, and until the clearance is measured J3's `min` and `max` are the only guard:
    they are to be set from what is found on the arm, by hand, with the motors off. Also not
    known: whether 130 mm suits every zone of the recipes in use (a frame from the phone is about
    1080 pixels across), and whether anything on the table or the fixture stands higher than the
    head passes.
