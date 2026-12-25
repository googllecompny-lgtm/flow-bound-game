# Numbers tool: check the move table and see what its numbers mean

Designers tune the spike in one file, `Spike/ArenaSpike/Content/Data/SpikeMoves.csv`. This tool tells them at once when that table is broken, and writes a report on what the numbers mean in play.

It is plain Python 3 (written and run with 3.13) and needs nothing installed besides Python. It only reads the project; the one file it writes is the report. It does not build or run the game: everything it says is worked out from the table and from the code as written.

## The commands

Run them from the repository root. They also work from any other folder, with the path to `moves.py` adjusted.

**Check the table.** Do this before every play test.

```bash
python3 tools/numbers/moves.py validate
```

The exit code is 0 when the table has no errors and 1 when it has. Warnings do not change the exit code unless `--strict` is added:

```bash
python3 tools/numbers/moves.py validate --strict
```

**Write the report** to `docs/design/numbers-report.md`. Do this after changing a number.

```bash
python3 tools/numbers/moves.py report
```

The report is not written, and the exit code is 1, when the table has errors. To read the report on the screen without writing the file:

```bash
python3 tools/numbers/moves.py report --stdout
```

**Run the tool's own tests.**

```bash
cd tools/numbers && python3 -m pytest tests -q
```

**Print the movement numbers as JSON**, for other tools: body size, walking, jumping and the dash, each input with the file and line it was read from, and what follows from them with the formulas.

```bash
python3 tools/numbers/moves.py metrics
```

**Compare the arena's copy of the spike's numbers** with the spike as it is today. The arena tools work from `Art/Arena/movement_metrics.json`, which was copied from the spike by hand. This lists every number in that file next to the value read from the spike; the exit code is 1 when one differs. The tool never changes that file.

```bash
python3 tools/numbers/moves.py metrics --compare
```

### Options

| Option | Commands | What it does |
| --- | --- | --- |
| `--csv FILE` | all | Reads this copy of the table instead of the project's. Use it to try a change in a scratch copy. |
| `--header FILE` | all | Reads the row struct from this copy of `SpikeMoveData.h`. |
| `--root DIR` | all | Reads another checkout of the repository. |
| `--strict` | `validate` | Exit code 1 when there are warnings, not only errors. |
| `--output FILE` | `report` | Writes the report here instead of `docs/design/numbers-report.md`. |
| `--stdout` | `report` | Prints the report and writes no file. |
| `--date TEXT` | `report` | Prints this date in the report instead of today's. |
| `--compare [FILE]` | `metrics` | Compares instead of printing JSON. Without a file name it reads `Art/Arena/movement_metrics.json`. |

Exit codes of every command: 0 when all is well, 1 when the table has errors (or, for `metrics --compare`, a number differs), 2 when the command line is wrong or the file to compare with cannot be read.

## What the check looks at

**Errors** are things that would make the game read the table differently from what is written. Each message names the line, the row and the column.

- The columns must be the fields of the struct `FSpikeMoveRow` in `Spike/ArenaSpike/Source/ArenaSpike/Combat/SpikeMoveData.h`. The tool reads the field names from that file each time, so a field added in the code is expected in the table from then on. A missing column, an unknown column, a column that appears twice and a column without a name are errors. The order of the columns does not matter.
- Every value must be a plain number such as `0.13`, `-22` or `1e3`. An empty cell, text, a decimal comma (`0,13`) and a number with letters after it are errors.
- Row names must be unique (upper and lower case count as the same) and must not be empty or `None`.
- Every row must have as many cells as the header.
- The first column must hold the row names. If the first header cell is the name of a field, the name column is missing.
- Every row the code asks for by name must be in the table.

**Warnings** mean the table loads but a number may not be what was meant. Each one gives its reason.

| Warning | When |
| --- | --- |
| Timing outside the plan | A light attack's start-up is outside 100 to 170 ms or its recovery outside 200 to 300 ms; a heavy attack's start-up is outside 330 to 670 ms, or its recovery is not longer than the light attack's. The ranges are read from `docs/build-plan/01-plan.md`. |
| Negative number | Any negative value, except in `MuzzleForward`, `MuzzleRight` and `MuzzleUp`, where negative means behind, left of or below the middle of the body. |
| Shot removed before its range | The code removes a shot after `MaxRange / ProjectileSpeed` seconds, but never before 0.1 s and never after 10 s. A slow shot with a long range is gone before it gets there; a fast shot with a very short range flies past it. |
| Below what the code allows | A shot speed under 100 cm/s, a shot radius under 2 cm or a dash duration under 0.05 s: the code uses its own minimum instead. |
| Slide and stun | A pushback that lasts longer than the hit-stun (the code keeps the target stunned for the longer of the two); a pushback distance with a duration of 0.01 s or less (no slide happens); a stun that lasts until the next shot of the same kind can land (the target never gets free). |
| Dash too fast for the network | See below. |
| Cost above a full bar | An energy cost larger than the largest energy: the move could never be used. |
| First header cell | The first header cell is not `---`. Unreal ignores that cell, so the table still loads; `---` is what Unreal's own export writes. |
| Built-in copy differs | `AddBuiltInDefaults` in `SpikeMoveData.cpp` holds a copy of the table for the case that the file is missing. The two are meant to be equal. A difference does not change a normal play test, so it is a warning for a programmer to settle. |
| Number not found in the code | A constant the tool reads from the C++ is no longer where it was, or a file it reads is gone. The tool then uses the value it knew on 25 December 2026 and says so. It also warns when the energy regeneration is no longer written as rate x period, which its energy numbers rely on. |

**Notes** are for information: a column name spelled differently from the code (Unreal ignores case and spaces), a row that no ability reads, a field whose type is not a number.

### The dash rule of thumb

The brief asked for a warning when a dash is "faster than is sensible to predict over a network". There is no such limit in the engine, so the tool states its own:

> Warn when the dash covers more than 256 cm in one network round trip of 150 ms. That is a dash speed above 1707 cm/s.

Why these two numbers. Two machines can disagree about a dash for about one round trip: the server refuses a dash the player's machine has already started, or a position update arrives late. In that time the character moves dash speed x round trip. 150 ms is twice the largest one-way delay the plan designs for (75 ms), and it is the delay the spike is to be tested at. 256 cm is the engine's `NetworkMaxSmoothUpdateDistance`, the largest position error it still smooths on other players' screens; above it a correction shows as a jump. Both numbers are read from the project (`docs/build-plan/02-engineering-notes.md` and the character's constructor), so the rule follows them when they change.

Today's dash (520 cm in 0.2 s, 2600 cm/s) covers 390 cm in 150 ms and gets the warning. Only the test at 150 ms on the team's machines can say whether it really rubber-bands.

### How rows are recognised

The table has no column that says what kind of move a row is. The tool treats a row as a shot when it has a shot speed, a range or damage, and as a dash when it has a dash distance or a dash duration. A row is a light or a heavy attack when its name begins with `Light` or `Heavy`.

## What the report holds

`docs/design/numbers-report.md` is written for a designer who does not program. For each number it states the formula and what is assumed.

- Whether the table is sound, with every warning.
- Damage per second and per energy for each shot.
- How long a full energy bar pays for each move, and what happens once it is empty.
- Hits and time to bring 100 health to zero.
- Flight time at 5, 10, 20 and 40 m, and what is left for a defender after 200 to 250 ms of reaction and 60 to 75 ms of one-way delay. Both figures are the plan's assumptions.
- How far a shot with gravity drops.
- Dash speed and dashes per full bar.
- Jump height, air time, double-jump height and the longest flat jump.
- "What stands out": the tool's own observations, worked out from the numbers, so they change when the table changes.
- Where each number was read (file and line), and what the report cannot know.

## What was checked, and what was not

Checked on 25 December 2026:

- The tests pass: 228 of them. They work on a frozen copy of the inputs in `tests/sample.py`, so they keep passing when the team tunes the real table. The derived numbers are tested against arithmetic done by hand, which is written out in `tests/test_derive.py`.
- `tests/test_real_project.py` is the exception: it reads the real project and fails when the C++ changes shape or the real table has an error.
- Every command above was run on the real table. It has no errors and one warning, the dash rule of thumb.
- `metrics --compare` found no difference: all 32 numbers of `Art/Arena/movement_metrics.json` that this tool also reads are the same as in the spike. The five it does not read (three camera numbers and two engine defaults) were looked up by hand and agree. The arena tool's own jump, dash and shot formulas (`Art/Arena/arena_metrics.py`) were run next to this tool's on 18 numbers, with no difference.
- A scratch copy of the table was broken in six ways (missing column, extra column, text in a number cell, duplicate row name, negative time, wrong first header cell). Each was reported with its line.

Not checked:

- **Nothing was compared with the running game.** The spike has never been built or run.
- **How Unreal reads the file** was taken from the Unreal Engine 5.9.0 source (`DataTableCSV.cpp`, `DataTable.cpp`, `DataTableUtils.cpp`, `PropertyNumeric.cpp`, `CsvParser.cpp`), not from an import in the editor. From that source: the first column is always the row names; text in a number cell is read as 0 without any message; a row with more cells than the header is skipped; of two rows with the same name the second is skipped.
- **The C++ is read as text, not compiled.** The tool finds numbers with patterns. When a pattern stops matching, it says so and uses the last value it knew; it does not guess.

## When the code changes

- **A field is added to `FSpikeMoveRow`.** Nothing to do in the tool: `validate` reports the missing column until the table has it.
- **A file is moved or renamed.** Edit `movenumbers/paths.py`; it is the only place that holds paths.
- **A constant is rewritten** (for example the jump speed becomes an expression). `validate` warns that the number was not found. Update its pattern in `FACT_SPECS` in `movenumbers/loader.py`.
- **A sanity rule should change.** The rules are in `movenumbers/rules.py`, one function each.

## Files

| File | What it does |
| --- | --- |
| `moves.py` | The launcher. Works from any folder. |
| `movenumbers/cli.py` | The commands and their options |
| `movenumbers/paths.py` | Where the inputs are |
| `movenumbers/csvtext.py` | Reads CSV text by the rules of Unreal's own parser |
| `movenumbers/cpptext.py` | Reads the struct's fields, the built-in rows and single numbers out of C++ text |
| `movenumbers/loader.py` | Loads every input and records where each number came from |
| `movenumbers/schema.py` | Columns, values, row names, and the comparison with the built-in copy |
| `movenumbers/rules.py` | The sanity warnings |
| `movenumbers/game.py` | The floors and caps the C++ puts on a row's numbers |
| `movenumbers/checks.py` | Runs all checks |
| `movenumbers/derive.py` | The derived numbers and the wording of each formula |
| `movenumbers/report.py` | Builds the report |
| `movenumbers/metrics.py` | The movement numbers as JSON, and the comparison with the arena's copy |
| `movenumbers/model.py`, `movenumbers/fmt.py` | Shared types and number formatting |
| `tests/` | The tests; `sample.py` is the frozen copy of the inputs |
| `PROGRESS.md` | Where the work on this tool stands |
