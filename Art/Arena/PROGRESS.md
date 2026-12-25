# Arena track: progress note

Updated 25 December 2026. Read this first if you are continuing the arena track.

## Finished and checked

- `arena_kit.json`, `layouts/Arena_Greybox_01.half.json`, `generate_layout.py`, `layouts/Arena_Greybox_01.json` (172 placements, 10 piece types, 2 spawns). `python3 Art/Arena/generate_layout.py --check` says the full file is current.
- `movement_metrics.json` and `arena_metrics.py` (prints the metrics table). The metrics file now also holds `ArenaRules`, the limits the checker tests against.
- `layouts/arena_layout.schema.json` (JSON Schema of the full layout file).
- `check_layout.py` (layout checker, plain Python) and `tests/test_check_layout.py`. `python3 -m unittest discover -s Art/Arena/tests` runs 52 tests, all pass. `python3 Art/Arena/check_layout.py` reports PASS with 0 errors and 1 warning (a high piece is only 13 cm above a single jump from a low piece; a play-test item, see the design document when it exists).

## Next, in this order

1. `build_arena.py`: Blender script that builds the kit meshes (UV, lightmap UV, `UCX_` collision hulls), assembles the arena from the JSON, renders the overview and the top-down map.
2. The spawn-camera render and the kit contact sheet.
3. FBX export per piece to `Art/Export/Arena/`, the `.blend` to `Art/Source/Arena/`, re-import check of two FBX files.
4. `Art/Arena/README.md` and `docs/design/arena-greybox-01.md`.

## Known problems

- `movement_metrics.json` mentions `sync_metrics.py --check`; that script does not exist yet.
