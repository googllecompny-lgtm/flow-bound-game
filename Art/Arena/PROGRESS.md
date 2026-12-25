# Arena track: progress note

Updated 25 December 2026, about 13:15 UTC. Read this first if you are continuing the arena track.

## Finished and checked

- Layout data: `arena_kit.json`, `layouts/Arena_Greybox_01.half.json`, `generate_layout.py`, `layouts/Arena_Greybox_01.json` (172 placements, 10 piece types, 2 spawns). The low level was changed from 100 cm to 80 cm on 25 December because the checker showed that low-to-high was only 13 cm more than a single jump.
- `movement_metrics.json` (now with `ArenaRules`), `arena_metrics.py`, `sync_metrics.py --check` (33 numbers, all the same as the spike).
- `layouts/arena_layout.schema.json`, `check_layout.py`, `tests/test_check_layout.py` (52 tests pass; the checker reports PASS with one warning).
- `build_arena.py`: builds the kit and the arena in Blender, renders five previews, exports FBX, saves the `.blend`, re-imports two FBX files. Quick runs of every part worked.

## In progress when this note was written

- A full run of `build_arena.py -- --all` (all previews at full size, export, `.blend`, re-import check). If `Art/Export/Arena/export_report.json` exists and its `Problems` list is empty, it finished.

## Next

1. Look at the five previews in `docs/art/previews/arena/` after the full run.
2. Write `Art/Arena/README.md` and `docs/design/arena-greybox-01.md`.

## Known problems

- None open.
