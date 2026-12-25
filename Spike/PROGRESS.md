# Spike progress note

Updated after every step, because a session can be cut off at any moment. If this note and the code disagree, build first: `tools/unreal/unreal.ps1 build` on a Windows PC with Unreal, `tools/compile-check/check.sh` in a cloud session.

On 25 December 2026 the project with feature 1 was built for real on Windows (no errors, no warnings) and its 4 automation tests passed in the engine. Nobody has played it. In the table of feature 1, "checked" means: the compile check passed (Unreal's header tool and a compiler front end, no linking), and the engine behaviour relied on was read in the Unreal Engine 5.9.0 source.

## Gameplay batch 1, feature 2: the practice bot

**Stopped by the owner, 25 December 2026, about 15:00 UTC. Written, not finished.** In one match of about 90 seconds with no window, on Hard, against a host who stood still, it left its start, got round the cover, first saw the host after 5 seconds, fired 112 light and 10 heavy shots, knocked the host out 8 times and never got stuck. The engine reported no crash or error. The build has no errors or warnings.

| Step | State |
| --- | --- |
| 1. Bot controller (`Bot/SpikeBotController`): target, sight, aim, walking by feelers, dash, shots through the same ability inputs as a player | Written. Works on Hard against a standing target. Being stunned or knocked out was never tried. |
| 2. Difficulty levels (`Bot/SpikeBotSkill`, `Content/Data/SpikeBotLevels.csv`) | Written. |
| 3. Pure helpers (`Bot/SpikeBotRules`) and five automation tests (`Bot/SpikeBotRulesTests.cpp`) | Done. All five passed in the engine. |
| 4. Choice of opponent in `Game/SpikeGameMode`: `?Opponent=None`, `Dummy` or `Bot`, `?BotLevel=Easy`, `Normal` or `Hard`, `?OpponentCount=`; also in `Config/DefaultGame.ini`. The default is the dummy, as before | Written. Only `?Opponent=Bot?BotLevel=Hard` was run. |
| 5. Play every level in the engine and read the log | Hard only. **To do:** Easy, Normal, Dummy, None, two bots against each other, a server with a separate client. At the edge of cover the bot loses and regains sight several times a second; look at `SightMemorySeconds`. |
| 6. Update `README.md`. It still names the old switch `bSpawnPracticeDummy`, which is gone | **Not started,** except a warning at the top. |

## Gameplay batch 1, feature 1: the arena built from data

Brief: play in the grey-box arena `Art/Arena/layouts/Arena_Greybox_01.json` instead of on the flat template level.

**State: finished and checked on 25 December 2026.** The compile check passes: header tool no errors, 24 translation units, 0 errors, 0 warnings. `python3 Spike/ArenaSpike/Scripts/sync_arena_layout.py --check` reports that the project's copy of the layout equals the art side's file.

| Step | State |
| --- | --- |
| 1. Layout copied into the project (`Content/Data/Arena_Greybox_01.json`) by `Scripts/sync_arena_layout.py`, with `--check` | Done. Script run in all modes (copy, check same, check missing, missing source). |
| 2. Layout reader (`Arena/SpikeArenaLayout`) and its automation tests (`Arena/SpikeArenaLayoutTests.cpp`) | Done. The tests compile; on 25 December 2026 all 4 were run in the editor on Windows and passed. A script confirmed that each of the 24 text changes the broken-input test makes hits the good text exactly once. |
| 3. The pieces: one replicated actor per placement (`Arena/SpikeArenaPiece`) | Done. |
| 4. Spawns from the layout (`Arena/SpikeArenaStart`), practice dummy on the other side, fallback for a third player | Done. |
| 5. Game mode: builds the arena in `InitGame`, switch `bUseArena` (code, `Config/DefaultGame.ini`, or `?Arena=0`), falls back when the file is missing or broken | Done. |
| 6. Use the imported kit mesh when it exists (`ASpikeArenaPiece::FindKitMesh`, folder `/Game/Arena/Kit`) | Done. No mesh has been imported, so this path is untested. |
| 7. Debug drawing: console command `spike.Arena.Draw` (`Arena/SpikeArenaDebug.cpp`) | Done. |
| 8. `Spike/README.md`: table, console commands, the section "The arena" with the engine source behind each network choice, the arena test list, known gaps | Done. |

## What the next feature (the practice bot) should know

- The arena is lifted 10 m: the layout's origin is at `ArenaOrigin` (0, 0, 1000) on the game mode. Layout coordinates are not world coordinates.
- Start points are `ASpikeArenaStart` actors. A controller's `StartSpot` says which one it holds; the game mode reads that to keep sides apart. The dummy's controller gets its `StartSpot` set in `ASpikeGameMode::SpawnPracticeDummy`.
- The dummy is spawned in `StartPlay`, the arena in `InitGame`.
- Arena pieces are set not to affect navigation (`SetCanEverAffectNavigation(false)` in the piece's constructor), and the project has no navigation mesh. A bot that walks by navigation needs both changed.
- Pieces are Static and dormant. Anything that should move or change later (a rising wall, a breakable wall) must not be an `ASpikeArenaPiece`.
- A folder called `Tests` at the root of the module is not compiled into game targets with the current build settings, so the compile check skips it. Keep tests in another folder.

## Known problems

- None found by the compile check.
- Not verified, because nothing can be run here: everything in "Arena checks" in `Spike/README.md`. The risks thought most likely are listed under "Known gaps" there (the first second after joining, seams between the 84 floor tiles, the colour input of the engine's basic-shape material, the kit mesh swap).
