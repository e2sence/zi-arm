# Debt

What is known to be missing or unproven. An item leaves this list only with a test or a
recorded hardware run.

1. **The moteus bus has never run on hardware.** `drivers/moteus.py` is written against the
   vendor library's documented interface and has only been read, not executed. First run:
   `ZI_HARDWARE=1 sudo ./test.sh -k MoteusBus` on the Pi with one joint free to move. Unknown
   until then: register names in query results, watchdog behaviour between cycles, the sign of
   `gravity_nm` on the lift.
2. **The "shot" step takes no picture.** It waits for rest and leaves an `info` note. To do:
   an `Inspector` port in `app/ports.py`, an adapter for the Zone Inspect station API, a fake
   for the tests.
3. **The operator's page still speaks the prototype's WebSocket protocol** and does not work
   with this server. To do: split `web/index.html` into modules of at most 200 lines, move it to
   docs/PROTOCOL.md, take its kinematics out (D4), give it the code-to-text table (D7), and
   extend `tests/test_architecture.py` to the `web` folder.
4. **No joint zeroing procedure.** `zero` in arm.json must be set by hand. To do: a command and
   a page for it, and a check that each joint's working range does not cross the encoder's
   turn boundary.
5. **The lift is not held without power.** By design the mechanical stop carries it; not yet
   verified on the built arm.
6. **Collision numbers are from ideal CAD geometry.** At the field's near corner (280, -150)
   the clearance at a lens height of 120 mm is 2 mm, before any sag of printed links. To verify
   on the built arm.
7. **No motion log.** Planned: record angles, torques and faults; replay on the page's model.
8. **No service unit for the Pi.** `deploy.sh` restarts a `zi_arm` service that is not defined
   in this repository yet.
