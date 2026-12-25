# Arena track: progress note

Updated 25 December 2026, about 13:20 UTC. Read this first if you are continuing the arena track.

## Finished and checked

- Layout data: `arena_kit.json`, `layouts/Arena_Greybox_01.half.json`, `generate_layout.py`, `layouts/Arena_Greybox_01.json` (172 placements, 10 piece types, 2 spawns). The low level was changed from 100 cm to 80 cm on 25 December because the checker showed that low-to-high was only 13 cm more than a single jump.
- `movement_metrics.json` (now with `ArenaRules`), `arena_metrics.py`, `sync_metrics.py --check` (33 numbers, all the same as the spike).
- `layouts/arena_layout.schema.json`, `check_layout.py`, `tests/test_check_layout.py` (52 tests pass; the checker reports PASS with one warning).
- `build_arena.py`: a full run (`-- --all`) worked: five previews in `docs/art/previews/arena/` (all looked at), ten FBX files and `export_report.json` in `Art/Export/Arena/` (no problems listed), `Art/Source/Arena/Arena_Greybox_01.blend`, and the re-import of two FBX files (sizes and names as expected).

## Next

1. Write `Art/Arena/README.md` and `docs/design/arena-greybox-01.md`. Nothing else is open.

## Known problems

- None open. Everything inside Unreal Engine is untested (import, collision, jump heights in play).
