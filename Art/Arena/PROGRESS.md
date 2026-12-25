# Arena track: progress note

Updated 25 December 2026, about 13:25 UTC. Read this first if you are continuing the arena track.

## State: everything in the brief is finished

- Layout data: `arena_kit.json`, `layouts/Arena_Greybox_01.half.json`, `generate_layout.py`, `layouts/Arena_Greybox_01.json` (172 placements, 10 piece types, 2 spawns). The low level was changed from 100 cm to 80 cm on 25 December because the checker showed that low-to-high was only 13 cm more than a single jump.
- `movement_metrics.json` (with `ArenaRules`), `arena_metrics.py`, `sync_metrics.py --check` (33 numbers, all the same as the spike).
- `layouts/arena_layout.schema.json`, `check_layout.py`, `tests/test_check_layout.py` (52 tests pass; the checker reports PASS with one warning).
- `build_arena.py -- --all` ran to the end with RESULT: OK: five previews in `docs/art/previews/arena/` (all looked at), ten FBX files and `export_report.json` in `Art/Export/Arena/`, `Art/Source/Arena/Arena_Greybox_01.blend` (four scenes), and the re-import of two FBX files.
- `Art/Arena/README.md` and `docs/design/arena-greybox-01.md` are written.

## Not done, and not possible in a cloud session

- Anything inside Unreal Engine: importing the kit, collision, jump heights in play. The steps are in the README under "Import into Unreal Engine 5.9".
- `build_arena.py` was not run with a normal Blender program (only with the `bpy` module).

## Good next steps

- An Unreal-side loader (C++ or an editor script) that reads `layouts/Arena_Greybox_01.json` and places the pieces.
- After the first play test: adjust `arena_kit.json` heights or the half file, then run generate, check, build again.
