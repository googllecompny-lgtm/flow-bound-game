# First run of Larch on a Windows PC: the work list

For the session on the PC with Unreal. The game was written in a cloud session that has no Unreal Engine, so every line below is a first. Tick a step only when you saw it pass, and write what you saw into the last column. Commit and push after every step.

**How to work here:** one command per step, all through `tools/larch/larch.ps1` (its head explains each word). Run it as `powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 <word>`. Logs are in `Game\Larch\Saved\ToolLogs`. An engine in an unusual place is given with `-Engine "D:\Epic\UE_5.9"`.

## The steps

| | Step | Command | It is right when | Seen |
| --- | --- | --- | --- | --- |
| [ ] | 1. Look first | `git status`, `git log -5` | On branch `claude/beautiful-pascal-2jm5li`, nothing changed, same commit as GitHub | |
| [ ] | 2. Build the game | `build` | "exit code 0", no warnings from files under `Game/Larch/Source` | |
| [ ] | 3. Make the art | `art` | Ends with "all there". Sounds and effects take under a minute, world and fighter many minutes | |
| [ ] | 4. Import it | `import` | "0 failed" in the summary. The full list is `Game/Larch/Saved/LarchImport/result.json` | |
| [ ] | 5. Automatic tests | `test` | Every test "Success"; there are eight, `Larch.Rules.*` and `Larch.Bot.*` | |
| [ ] | 6. A match without a window | `smoke` | No crash and no ensure line; the bot's own lines in the log say that it flicks, throws, calls and guards | |
| [ ] | 7. Start it | `play` | The menu appears with both fighters behind it. Start a duel on Easy and play one match to its end, then a rematch, then back to the menu | |
| [ ] | 8. Pictures | `shots` | Four pictures of 3840 x 2160 in `Game/Larch/Saved/LarchShots`. Look at every one | |
| [ ] | 9. The other modes | `play -Options "?Play=1?Training=1?Opponent=Dummy"`; Low preset in the settings | Training has no clock; Low runs smoothly and still shows the marks and a shadow under the fighters | |
| [ ] | 10. Two PCs | Menu, Duel, "Wait for a player on the network"; on the other PC "Join over the network" | Both can move, throw, call and guard; health and pieces agree on both screens | |
| [ ] | 11. A version without Unreal | `package` | The program in `Game/Larch/Saved/Package` starts and plays a match | |

Step 2 comes before step 3 on purpose: the import needs the built project, and the game also runs with plain shapes before the art is there.

## What nobody could check, so look here first

| Where | What may be wrong | How to tell, what to do |
| --- | --- | --- |
| Build | The Windows compiler is stricter in other places than the check on Linux (warnings as errors, name clashes with `windows.h`) | Fix the file; run `tools/compile-check` only on Linux |
| Import | `import_larch.py` has only run against a pretend `unreal` module. All names it uses exist in the 5.9.0 source, their behaviour is unproven: material wiring, collision hulls, texture settings, the shared skeleton of both fighters | Read `summary.txt`; open the parent materials in `/Game/Larch/Masters` and look for red nodes |
| Fighter | Which way the mesh faces in the game. The code turns it by -90 degrees, as for a mesh that faces +Y | If the fighter runs sideways, correct the mesh's relative rotation in `LarchCharacter.cpp` and `LarchMenuScene.cpp`, not the art |
| Animation | It has no Animation Blueprint; `LarchAnimInstance.cpp` blends the clips itself | Sliding feet, frozen poses, a bent neck. "x of 42 animation clips found" in the log |
| Light | Sun 11 lux, exposure and haze in `World/LarchSky.cpp` were chosen by calculation | Too dark, too bright, too milky: change the numbers there. Compare with the pictures in `docs/art/previews/larch` |
| Ground | Parallax in `M_Larch_Ground` (`HeightCm`), repeat of the clay | Cracks that swim when the camera moves: lower `HeightCm` in `Art/Larch/World/catalogue.py` |
| Marks | Before the art is imported they may be grey: the engine's plain material may lack the use "Instanced Static Meshes" | The log says "BasicShapeMaterial missing usage flag". Harmless once step 4 has run |
| Hit flashes | `LarchBurst.cpp`, in candela, chosen by calculation | White-out on a heavy hit: lower them |
| First start | The benchmark that picks the graphics preset (`LarchUserSettings.cpp`); its limits are guesses | See which preset it chose in the log ("Graphics: benchmark") and whether it suits the card |
| Sounds | Made by formula, never heard by anybody | Listen. Loudness and length are at the top of each sound in `make_sounds.py` |

## Measure and write down

- Frames per second at 3840 x 2160 on Ultra and at 1920 x 1080 on High, with the card's name: console command `stat unit` during a duel. Target: 60 or more. The first things to lower if it is less: `r.ScreenPercentage` to 67, virtual shadow map resolution, Lumen quality, all in `Config/DefaultScalability.ini`.
- Length of a round against each bot level, for comparison with `tools/larch/duel-bench/README.md`.

## Rules that stay

- Original game only: nothing from any existing game, no footage of one as a model.
- No `.uasset` or `.umap` in Git; what is imported is made again by step 4.
- Move numbers are in `Game/Larch/Content/Data`, not in code.
- After a change to rules, numbers or the bot, the bench in `tools/larch/duel-bench` still helps, but it needs clang or g++; on Windows it is untested.
- Keep `docs/handoff/README.md` current and push after every step.
