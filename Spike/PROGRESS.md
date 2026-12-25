# Spike progress note

Updated after every step, because a session can be cut off at any moment. If this note and the code disagree, run `tools/compile-check/check.sh` first: it says whether the module still passes.

Nothing listed here has been built into a game or played. "Checked" means: the compile check passed (Unreal's header tool and a compiler front end, no linking), and the engine behaviour relied on was read in the Unreal Engine 5.9.0 source.

## Gameplay batch 1, feature 1: the arena built from data

Brief: play in the grey-box arena `Art/Arena/layouts/Arena_Greybox_01.json` instead of on the flat template level.

| Step | State |
| --- | --- |
| 1. Layout copied into the project (`Content/Data/Arena_Greybox_01.json`) by `Scripts/sync_arena_layout.py`, with `--check` | Done. Script run in all three modes (copy, check same, check missing source). |
| 2. Layout reader (`Arena/SpikeArenaLayout`) and its automation tests (`Arena/SpikeArenaLayoutTests.cpp`) | Written. Compile check in progress when this note was saved. |
| 3. The pieces: one replicated actor per placement (`Arena/SpikeArenaPiece`) | Next |
| 4. Spawns from the layout, practice dummy on the other side, fallback for a third player | Not started |
| 5. Game mode: build the arena at start of play, switch to turn it off, fall back when the file is missing or broken | Not started |
| 6. Use the imported kit mesh when it exists | Not started |
| 7. Debug drawing of piece boxes and spawns | Not started |
| 8. `Spike/README.md` | Not started |

## Known problems

None yet.
