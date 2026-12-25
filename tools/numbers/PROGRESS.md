# Numbers tool: progress note

Rewritten after every step, because a session can be cut off at any moment. Read this first, then the brief (the constant `NUMBERS_BRIEF` in `docs/handoff/workflows/engineering-foundations-wf_75395441-2ad.js`).

Last updated: 25 December 2026, after step 5 of 5. The brief is finished.

## Finished and checked

**Step 1, the validator. Done.**

- Command: `python3 tools/numbers/moves.py validate` (options `--csv FILE`, `--header FILE`, `--root DIR`, `--strict`). Exit code 0 with no errors, 1 with errors (or with warnings under `--strict`), 2 for a wrong command line.
- On the real table today: 0 errors, 1 warning (the dash rule of thumb), 0 notes.
- Tests: `cd tools/numbers && python3 -m pytest tests -q` (126 passed at the end of this step, 228 now). They work on a frozen copy of the inputs (`tests/sample.py`); only `tests/test_real_project.py` reads the real files.
- Six ways of breaking a scratch copy of the table were tried by hand through the command (missing column, extra column, text in a number cell, duplicate row name, negative time, wrong first header cell). Each is reported with its line, row and column.

Files of step 1:

| File | What it does |
| --- | --- |
| `moves.py` | Launcher; works from any folder |
| `movenumbers/cli.py`, `__main__.py` | The command line |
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

**Step 5, the movement numbers as JSON and the comparison with the arena's file. Done.**

- Commands: `python3 tools/numbers/moves.py metrics` prints the JSON. `python3 tools/numbers/moves.py metrics --compare` lists every number of `Art/Arena/movement_metrics.json` next to the spike's value; exit code 1 when one differs, 2 when the file cannot be read. The arena's file is only read, never changed.
- `movenumbers/metrics.py` holds both; `tests/test_metrics.py` tests them. All tests together: 228 passed.
- Result on 25 December 2026: 32 numbers compared, 32 the same, none different. Five numbers in the arena's file are not read by this tool. They were looked up by hand: the three camera numbers (arm length 330, shoulder 55 right and 62 up) are in `SpikeCharacter.cpp` and `SpikeCharacter.h` as the arena has them; the engine's field of view of 90 and walkable floor angle of 44.765 degrees (the engine sets a floor Z of 0.71) match the Unreal Engine 5.9.0 source.
- The arena tool's own formulas (`Art/Arena/arena_metrics.py`) were run next to this tool's on 18 derived numbers (jump height and times, flat jumps, dash speed, flight times, the heavy shot's drop and landing distance). Largest difference: 1e-13.
- `README.md` documents the two commands; both were run as written.

## Next

Nothing is left of the brief. What a later session could do, none of it started:

- An independent check of the tool, as the workflow script planned (`verifyNumbersPrompt` in `docs/handoff/workflows/engineering-foundations-wf_75395441-2ad.js`): recompute eight numbers of the report by hand, break the table in six ways, read the report as a designer would.
- Re-run `python3 tools/numbers/moves.py report` whenever the table or the spike's constants change. The report lists a fingerprint for each input, so a stale report can be recognised.
- When gameplay is added to the spike (guard, a close-range attack, a rising wall), new columns appear in `FSpikeMoveRow`. The schema check follows by itself; sanity rules and derived numbers for the new columns have to be written (`rules.py`, `derive.py`, `report.py`).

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

- None found in what was tested. Limits that are by design are listed in `README.md` under "Not checked" and in section 12 of the report.
- Things the tool found in the spike while reading it, reported to the main session and not changed here (the spike is outside this tool's paths):
  - The comment beside `BrakingDecelerationWalking` in `SpikeCharacter.cpp` says the character "stops in about 0.18 s". That leaves out the engine's braking friction (`GroundFriction` 9 x `BrakingFrictionFactor` 2). With it the stop takes about 0.08 s over about 19 cm.
  - A heavy hit from beyond 22.6 m guarantees a following light hit: the light shot is faster, so it arrives while the target is still stunned. Section 10 of the report explains it.
  - The dash (2600 cm/s) is above the tool's rule of thumb for network play.
