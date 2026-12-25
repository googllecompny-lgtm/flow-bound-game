# Numbers tool: progress note

Rewritten after every step, because a session can be cut off at any moment. Read this first, then the brief (the constant `NUMBERS_BRIEF` in `docs/handoff/workflows/engineering-foundations-wf_75395441-2ad.js`).

Last updated: 25 December 2026, after step 4 of 5.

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

**Step 2, the derived numbers. Done.**

- `movenumbers/derive.py`: `derive.derive(inputs, table)` returns every derived number (shots, dash, energy, movement); `derive.FORMULAS` holds the wording of each formula for the report.
- `tests/test_derive.py`: 27 tests against arithmetic done by hand (shown in the comments). All tests together: 153 passed.
- Today's numbers, as checked: light shot 18.92 damage a second, 1.17 damage per energy, 61 shots (22.57 s) from a full bar, 15 hits and 5.31 s to bring 100 health to zero; heavy shot 21.11, 0.86, 7 shots (6.3 s), 6 hits and 4.98 s; heavy drop 42 cm at 20 m and 170 cm at 40 m; dash 2600 cm/s, 4 from a full bar; jump 147.3 cm, 0.776 s in the air, double jump 294.7 cm, flat jump 4.81 m (9.62 m with the second jump just before landing).

**Step 3, the report. Done.**

- Command: `python3 tools/numbers/moves.py report` (options `--output FILE`, `--stdout`, `--date TEXT`, and the same `--csv`, `--header`, `--root` as `validate`). It writes nothing and exits with 1 when the table has errors or an input file is missing.
- `docs/design/numbers-report.md` was written by that command on 25 December 2026 (296 lines) and read through once. It lists its inputs with a fingerprint each, so a stale report can be recognised.
- `movenumbers/report.py` builds the text. "What stands out" is worked out from the numbers by the `_stands_out_...` functions, so it changes with the table.
- `derive.py` gained `follow_up`: one shot fired right after another has hit, with flight time counted. It found that a heavy hit beyond 22.6 m guarantees a light hit.
- Tests: 213 passed (`tests/test_report.py` and five more in `tests/test_cli.py` are new).

**Step 4, the README. Done.**

- `README.md` holds the commands, the options, every error and warning the check can give, the dash rule of thumb with its reason, what was checked and what was not, and what to change when the code changes.
- Every command and option in it was run as written on 25 December 2026.

## Next, in this order

5. `metrics` command (movement numbers as JSON) and the comparison with `Art/Arena/movement_metrics.json` (which exists; do not edit it). `Art/Arena/sync_metrics.py` appeared while this was being written; read it before deciding what to compare. Afterwards: add the command to `README.md` (which now says it is "not written yet") and to `tests/test_cli.py`.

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
- Not done yet: step 5 above. There is no `metrics` command yet, and `README.md` says so.
