# The arm's model, from the CAD assembly

`web/meshes.json` is what the operator's page draws. It is made from the STEP file of the
assembly by `build.py`.

Since 2026-12-18 the arm has no lift (docs/DECISIONS.md, D45), and what is here is of the arm that
had one: the model in the repository, the parts table and the frames of `build.py` (a post, two
bars, a head on them), and `clash.py`, whose `travel` numbers the program no longer reads. The page
draws that model with its bars set for the lens's fixed height. All of it is to be made again from
the owner's new assembly file (docs/DEBT.md, 21); until then read the rest of this file as history
that still runs.

Run `build.py` whenever the mechanical design changes.

## What is needed

- The assembly as a STEP file. The current one is `arm_assembly_6.step`, exported from
  Shapr3D by the owner. It is not in this repository: it is 16 MB and contains the motor
  manufacturers' detailed models. Ask the owner for it.
- Python with the libraries of `requirements.txt`. This is the one place in the project
  where third-party libraries are used (docs/DECISIONS.md, D34): reading STEP needs a CAD
  kernel. They are needed on a development machine only.

      python3 -m venv .venv-model
      .venv-model/bin/pip install -r tools/model/requirements.txt

## The model for the page

    .venv-model/bin/python tools/model/build.py path/to/assembly.step

writes `web/meshes.json` (about 12 seconds). Then check it:

    ZI_MODEL_STEP=path/to/assembly.step .venv-model/bin/python -m unittest tests.test_model_tool
    ./run.sh --sim        # and look at the arm on the page, turn every joint

## The self-collision study (history: the arm with the lift)

Nothing in the program uses its result any more. With the rebuilt head a new study is wanted for
one question only: at which head turns the head meets link 2 at the fixed height (docs/DEBT.md, 22).

    .venv-model/bin/python tools/model/clash.py path/to/assembly.step [arm.json]

takes about six minutes. It tries the head, the phone and the lift bars against the links and
the base, and puts every pose to the rule the arm itself uses. Its last line is either
`the rule covers every hit found` or a count of poses that hit although the rule allows them;
then `travel` must change: `above` is the lowest lift angle with no hit at any head turn,
`clear` is the head turns with no hit at any lift, each taken in by a degree or two.

Result for `arm_assembly_6` (2026-12-10): hits only at lifts of -27 degrees and lower, at head
turns of 122 and more or -153 and less, always the phone or its sled against link 2; the
smallest clearance in an allowed pose is 2.8 mm, at the field's near corner (280, -150) with
the lens at 121 mm.

## How the assembly file must be made

`build.py` finds bodies by their names in the file and stops if the file and `parts.json`
disagree, naming the bodies.

- The assembly stands in the pose `home` of `parts.json` (joint angles in degrees: shoulder,
  elbow, head turn, lift), with the J1 axis at the origin and the table at z = 0.
- Every body has a name. `parts.json`, `parts`, says for each: the group it moves with
  (`base`, `g1` link 1, `g2` link 2, `g3` the lift's post, `drive` and `follow` the two lift
  bars, `head`), its colour, whether it is printed, and its Russian label on the page.
- Of each motor listed under `step.motors` only the bodies named in `step.motor_bodies` are
  kept: the outside. They become one body.
- Bodies the CAD program exported without names arrive as one compound; `step.unnamed_solids`
  names its solids in the order they come. This is fragile: after a new export check those
  four bodies on the page first.
- Bodies with no geometry are skipped (a hidden or replaced body keeps its name in the file).
- A body that is not in the file at all (`step.not_in_file`: the phone) is taken from
  `kept.json` as it is.
- `meta` holds the dimensions of the frames (mm): link lengths `L1`, `L2`, the height of the
  lift's post `Z_POST`, the lift axis `ZA`, the spacing of the bars `SP`, the bar length `LP`.
  They must agree with `geometry` in arm.json; `tests/test_model_tool.py` checks the link
  lengths and the bar.

Printed parts keep every triangle. Bought parts (`printed: false`) are meshed coarsely and
thinned (`tessellation`, `slim`): they are background.

## A new or renamed body

Add or rename its line in `parts.json`, run `build.py`, run the tests, look at the page.
A body in a new moving group needs code as well: `frames` in `build.py` and the same frame in
`web/js/armview.js`.
