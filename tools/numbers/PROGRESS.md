# Numbers tool: progress note

Rewritten after every step, because a session can be cut off at any moment. Read this first, then the brief (the constant `NUMBERS_BRIEF` in `docs/handoff/workflows/engineering-foundations-wf_75395441-2ad.js`).

Last updated: 25 December 2026, after step 1 of 5.

## Finished and checked

**Step 1, the validator. Done.**

- Command: `python3 tools/numbers/moves.py validate` (options `--csv FILE`, `--header FILE`, `--root DIR`, `--strict`). Exit code 0 with no errors, 1 with errors (or with warnings under `--strict`), 2 for a wrong command line.
- On the real table today: 0 errors, 1 warning (the dash rule of thumb), 0 notes.
- Tests: `cd tools/numbers && python3 -m pytest tests -q` gives 126 passed. They work on a frozen copy of the inputs (`tests/sample.py`); only `tests/test_real_project.py` reads the real files.
- Six ways of breaking a scratch copy of the table were tried by hand through the command (missing column, extra column, text in a number cell, duplicate row name, negative time, wrong first header cell). Each is reported with its line, row and column.

Files of step 1:

| File | What it does |
| --- | --- |
| `moves.py` | Launcher; works from any folder |
| `movenumbers/cli.py`, `__main__.py` | The command line (only `validate` so far) |
| `movenumbers/checks.py` | Runs every check and collects the findings |
| `movenumbers/schema.py` | Columns against the struct, values, row names, the built-in copy of the table |
| `movenumbers/rules.py` | Sanity warnings, each with its reason; the dash threshold and why |
| `movenumbers/game.py` | The floors and caps the C++ applies to a row's numbers |
| `tests/` | `sample.py` (frozen inputs), `conftest.py`, and tests for the two readers, the schema check, the rules and the command |

The reader modules of the first agent (`paths.py`, `cpptext.py`, `csvtext.py`, `loader.py`, `model.py`, `fmt.py`) were run for the first time and kept. Small additions: `loader.load` can read another copy of any input (`overrides`), one more engine default is read (`no_smooth_update_distance`), `model.py` has helpers that say what kind of move a row is.

## Next, in this order

2. Derived numbers: `movenumbers/derive.py` with tests. Formulas are listed below so that they need not be worked out again.
3. Report: `movenumbers/report.py`, the `report` command, and the generated `docs/design/numbers-report.md`.
4. `README.md` with the exact commands.
5. `metrics` command (movement numbers as JSON) and the comparison with `Art/Arena/movement_metrics.json` (which exists; do not edit it).

## Formulas for step 2 (checked by hand against today's numbers)

- Cycle = wind-up + recovery. Light 0.37 s, heavy 0.90 s.
- Damage per second = Damage / cycle. Light 18.92, heavy 21.11.
- Damage per energy = Damage / EnergyCost. Light 1.167, heavy 0.864.
- Shots from a full bar when firing without a pause: the n-th press (n from 0) can be paid when 100 - n x cost + regen x n x cycle >= cost. Light 61 shots (22.57 s), heavy 7 shots (6.3 s). Afterwards the rate is regen / cost: light 2 shots a second (14 damage a second), heavy 0.545 (10.36).
- Hits to bring 100 health to zero = ceil(100 / Damage): light 15, heavy 6. Time at point blank = wind-up + (hits - 1) x cycle: light 5.31 s, heavy 4.98 s.
- Travel time = distance / speed. Left for the defender = travel - reaction - one-way delay, best case 200 + 60 ms, worst case 250 + 75 ms.
- Drop = 0.5 x 980 x ProjectileGravityScale x (distance / speed)^2. Heavy: 42 cm at 20 m, 170 cm at 40 m.
- Dash speed = DashDistance / DashDuration = 2600 cm/s. Dashes per full bar = floor(100 / 25) = 4.
- Jump: gravity = 980 x GravityScale = 1960; height = v^2 / (2 g) = 147.35 cm; air time = 2 v / g = 0.776 s; double jump (second jump at the top) 294.7 cm; flat jump at 620 cm/s: 480.8 cm with one jump, 961.6 cm with the second jump made just before landing.

## Decisions already taken (so they are not argued again)

- Unreal's import rules were read in the Unreal Engine 5.9.0 source (`DataTableCSV.cpp`, `DataTable.cpp`, `DataTableUtils.cpp`, `PropertyNumeric.cpp`, `CsvParser.cpp`), not confirmed by running the engine:
  - the first column is always the row names, whatever its header cell says; Unreal's own export writes `---` there;
  - text in a number cell is read as 0 with no message; a row with more cells than the header is skipped; of two rows with one name the second is skipped; a missing column leaves the default.
- A first header cell that is not `---` is a warning (the table still loads). A first header cell that names a field is an error (the name column is missing).
- A negative number is a warning, as the brief says for sanity rules, except in the three muzzle columns, where negative means left, down or behind. `--strict` makes warnings fail.
- A difference between the table and the built-in copy in `SpikeMoveData.cpp` is a warning: the game reads the built-in copy only when the file gives it no rows.
- Light and heavy rows are recognised by their names (they begin with `Light` or `Heavy`).
- Dash rule of thumb: warn when the dash covers more than 256 cm (the engine's `NetworkMaxSmoothUpdateDistance`) in one 150 ms round trip. The current dash (2600 cm/s, 390 cm) is above it. The reasoning is in the docstring of `rules.dash_limit`.
- "Left for the defender" follows the brief: travel time minus 200 to 250 ms of reaction minus 60 to 75 ms of one-way delay.

## Known problems

- None in the finished parts.
- Not done yet: steps 2 to 5 above. There is no report and no README yet.
