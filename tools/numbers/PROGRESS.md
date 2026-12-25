# Numbers tool: progress note

Rewritten after every step, because a session can be cut off at any moment. Read this first, then the brief (the constant `NUMBERS_BRIEF` in `docs/handoff/workflows/engineering-foundations-wf_75395441-2ad.js`).

Last updated: 25 December 2026, start of the finishing session.

## Finished and checked

- The reader modules written by the first agent were run on the real project for the first time. They work as they are:
  - `movenumbers/paths.py`: the list of input files.
  - `movenumbers/cpptext.py`: reads the row struct, the built-in rows and single numbers out of C++ text.
  - `movenumbers/csvtext.py`: reads CSV text by the rules of Unreal's own parser.
  - `movenumbers/loader.py`: loads everything into one `Inputs` object and records where each number came from.
  - `movenumbers/model.py`, `movenumbers/fmt.py`: small shared types and number formatting.
- On the real files the loader finds all 16 fields of `FSpikeMoveRow`, the 3 rows of the table, the 3 built-in rows, and every single number from the code (none had to fall back to a remembered value).

## Next, in this order

1. Validator: `movenumbers/schema.py` (columns, values, row names, built-in copy), `movenumbers/rules.py` (sanity warnings), `movenumbers/cli.py` with the `validate` command, the launcher `moves.py`, and tests.
2. Derived numbers: `movenumbers/derive.py` with tests.
3. Report: `movenumbers/report.py`, the `report` command, and the generated `docs/design/numbers-report.md`.
4. `README.md` with the exact commands.
5. `metrics` command (movement numbers as JSON) and the comparison with `Art/Arena/movement_metrics.json`.

## Decisions already taken (so they are not argued again)

- Unreal's import rules were read in the Unreal Engine 5.9.0 source (`DataTableCSV.cpp`, `DataTable.cpp`, `DataTableUtils.cpp`, `PropertyNumeric.cpp`, `CsvParser.cpp`), not confirmed by running the engine:
  - the first column is always the row names, whatever its header cell says; Unreal's own export writes `---` there;
  - text in a number cell is read as 0 with no message; a row with more cells than the header is skipped; of two rows with one name the second is skipped; a missing column leaves the default.
- A first header cell that is not `---` is a warning (the table still loads). A first header cell that names a field is an error (the name column is missing).
- Light and heavy rows are recognised by their names (they begin with `Light` or `Heavy`).
- Dash rule of thumb: warn when the dash covers more than 256 cm (the engine's `NetworkMaxSmoothUpdateDistance`) in one 150 ms round trip. The current dash (2600 cm/s, 390 cm) is above it.
- "Left for the defender" follows the brief: travel time minus 200 to 250 ms of reaction minus 60 to 75 ms of one-way delay.

## Known problems

- None yet.
