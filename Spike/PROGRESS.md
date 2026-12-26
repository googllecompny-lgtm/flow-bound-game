# Spike progress note

Updated after every step, because a session can be cut off at any moment. If this note and the code disagree, build first: `tools/unreal/unreal.ps1 build` on a Windows PC with Unreal, `tools/compile-check/check.sh` in a cloud session.

On 25 December 2026 the project with feature 1 was built for real on Windows (no errors, no warnings) and its 4 automation tests passed in the engine. Nobody has played it. In the table of feature 1, "checked" means: the compile check passed (Unreal's header tool and a compiler front end, no linking), and the engine behaviour relied on was read in the Unreal Engine 5.9.0 source.

## Gameplay batch 1, feature 2: the practice bot

**State on 26 December 2026: written, reviewed and corrected in a cloud session. The corrected code passes the compile check and was tried in the bench ([tools/bot-bench](../tools/bot-bench/README.md)). It has not been built or run in Unreal since.**

The engine has seen one match, on 25 December, before the corrections: about 90 seconds with no window, on Hard, against a host who stood still. The bot got round the cover, fired 112 light and 10 heavy shots, knocked the host out 8 times and never got stuck. The engine reported no crash or error.

| Step | State |
| --- | --- |
| 1. Bot controller (`Bot/SpikeBotController`): target, sight, aim, walking by feelers, dash, shots through the same ability inputs as a player | Done; corrected on 26 December, see below. |
| 2. Difficulty levels (`Bot/SpikeBotSkill`, `Content/Data/SpikeBotLevels.csv`) | Done. In the bench each level beats the one below it. |
| 3. Pure helpers (`Bot/SpikeBotRules`) and five automation tests (`Bot/SpikeBotRulesTests.cpp`) | Done. All five passed in the engine on 25 December. |
| 4. Choice of opponent in `Game/SpikeGameMode` | Done. Only `?Opponent=Bot?BotLevel=Hard` was run in the engine. |
| 5. Play every level in the engine and read the log | Hard only, before the corrections. **To do on a Windows PC:** the list "Bot checks" in `README.md`. In the bench: all three levels against a person who stands, strafes, runs round the slab or holds a high place, and two bots against each other. |
| 6. Describe the bot in `README.md` | Done. |

### The logic review of 26 December 2026

Everything under `Source/ArenaSpike` was read, the arena code and the bot most closely, against the Unreal Engine 5.9.0 source. The reviewer had not written the code. The arena's reader, pieces, start points and debug drawing gave no findings. The bot and what it touches gave these; all are fixed:

| Weight | What was wrong | How it was shown |
| --- | --- | --- |
| High | Without a shot the bot walked straight at its target and slid round whatever was in the way. Below a target on a tall block, or opposite a second bot doing the same, it ran round the block for ever. The progress check did not notice, because the bot moved at full speed. Now it changes its plan (`ChangePlan`) | Bench: up to 88 of 90 seconds without a shot; now at most 11.5 |
| Medium | At the edge of cover the bot changed between strafing and coming closer from one tick to the next, and it strafed back into the cover it had just left. Now it looks ahead before strafing (`KeepsShot`) and walks clear of the corner first | Bench: 83 changes of movement a minute; now 22. The engine's log of 25 December showed the same trouble (19 losses of sight in 90 seconds), more strongly than the bench does, so look at it again in the engine |
| Medium | On the bare level (`?Arena=0`) nothing kept the bot from walking off the edge of the floor, where it falls for minutes. Now a feeler without floor counts as blocked (`HasFloorBelow`) | Bench: 22 to 51 of 60 matches; now none |
| Low | The bot led its shot by the target's present speed, also during a dash (2600 cm/s) or a push. The lead is now limited to the target's walking speed | Reading; the effect was not measured |
| Low | A second shot landing between a knockout and the reset counted as another knockout and started a second reset (`SpikeAttributeSet`) | Reading |
| Low | Without the arena, a knocked-out dummy or bot was sent to the level's only Player Start, which is the player's (`AGameModeBase::FindPlayerStart_Implementation`) | Reading |
| Low | The first dash of a bot was planned with the numbers of Normal, whatever its level; `&Arena=0` was ignored although `&Opponent=` is understood | Reading |

Checked and found right, so that nobody has to ask again: the view point of an AI controller is its pawn's eye with the control rotation (`Controller.cpp`, `Pawn.cpp`), so the shots' aim code works for a bot; a bot counts as locally controlled on the server (`FGameplayAbilityActorInfo::IsLocallyControlled`); the engine's own `UpdateControlRotation` would drop the pitch, so replacing it is needed; the direction given in one tick is what the dash reads in the next (`APawn::Internal_ConsumeMovementInputVector`); `?SpectatorOnly=1` works with this game mode (`AGameModeBase::InitNewPlayer`).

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
