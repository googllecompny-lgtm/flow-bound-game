# First run of Larch on a Windows PC: the work list

For the session on the PC with Unreal. The game was written in a cloud session that has no Unreal Engine, so every line below is a first. Tick a step only when you saw it pass, and write what you saw into the last column. Commit and push after every step.

**How to work here:** one command per step, all through `tools/larch/larch.ps1` (its head explains each word). Run it as `powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 <word>`. Logs are in `Game\Larch\Saved\ToolLogs`. An engine in an unusual place is given with `-Engine "D:\Epic\UE_5.9"`.

**Where the cloud session stopped** (26 December 2026, 10:01 UTC, at the owner's request): the code is complete and checked as far as that is possible without Unreal. Both art tracks were stopped a little before their end. The world is as good as finished. **The fighter's scripts had small changes in the last minutes that no full build has run through**; if step 3 fails there, read [Art/Larch/Fighter/PROGRESS.md](../../Art/Larch/Fighter/PROGRESS.md) first. Nothing is running any more.

## The steps

| | Step | Command | It is right when | Seen |
| --- | --- | --- | --- | --- |
| [x] | 1. Look first | `git status`, `git log -5` | On branch `claude/beautiful-pascal-2jm5li`, nothing changed, same commit as GitHub | 26 December: branch brought up to the default branch, clean |
| [x] | 2. Build the game | `build` | "exit code 0", no warnings from files under `Game/Larch/Source` | 26 December: exit code 0 at the first try, no warning from our files, 152 s (later builds 20 to 70 s) |
| [x] | 3. Make the art | `art` | Ends with "all there". Sounds and effects take seconds, the world about 6 minutes on 4 cores, the fighter an unknown time. The output of each part is in `Art/Export/Larch/<part>.log`. If the fighter fails, go on with step 4 without it (the import then reports the missing fighter as failed, and the game shows plain shapes for the fighters) and repair it after step 8 | 26 December: "all there". Sounds 1 s, effects 8 s, world about 5 min, fighter 7.4 min from nothing, 431 checks, 0 failed. Python 3.13 with `bpy` in `.venv/larch` of the project |
| [x] | 4. Import it | `import` | "0 failed" in the summary. The full list is `Game/Larch/Saved/LarchImport/result.json` | 26 December: 572 checks, 0 failed, 9 minutes the first time. Two corrections were needed: Unreal compiles materials only with a graphics device, and collision hulls are now read from the mesh itself |
| [x] | 5. Automatic tests | `test` | Every test "Success"; there are eight, `Larch.Rules.*` and `Larch.Bot.*` | 26 December: 8 of 8 Success, 143 s |
| [x] | 6. A match without a window | `smoke` | No crash and no ensure line; the bot's own lines in the log say that it flicks, throws, calls and guards | 26 December: Hard bot against the autopilot (it presses the player's keys), 100 s, 3 rounds, "Side 2 wins the match", no crash, no ensure |
| [x] | 7. Start it | `play` | The menu appears with both fighters behind it. Start a duel on Easy and play one match to its end, then a rematch, then back to the menu | 26 December: menu, countdown, three rounds, result and rematch seen in pictures and in the log. Played by the autopilot, not yet by a person |
| [x] | 8. Pictures | `shots` | Four pictures of 3840 x 2160 in `Game/Larch/Saved/LarchShots`. Look at every one | 26 December: at 1920 x 1080, many times, all looked at. Four at 3840 x 2160 as well |
| [ ] | 9. The other modes | `play -Options "?Play=1?Training=1?Opponent=Dummy"`; Low preset in the settings | Training has no clock; Low runs smoothly and still shows the marks and a shadow under the fighters | 26 December: training works, guided and free. **Low is still to be seen** |
| [ ] | 10. Two PCs | Menu, Duel, "Wait for a player on the network"; on the other PC "Join over the network" | Both can move, throw, call and guard; health and pieces agree on both screens | New and never run: `larch.ps1 net` does it on one PC with two autopilots |
| [ ] | 11. A version without Unreal | `package` | The program in `Game/Larch/Saved/Package` starts and plays a match | 26 December: built twice without errors, starts, menu seen, quits. **A match in it is still to be seen** |

Step 2 comes before step 3 on purpose: the import needs the built project, and the game also runs with plain shapes before the art is there.

## What nobody could check, so look here first

| Where | What may be wrong | How to tell, what to do |
| --- | --- | --- |
| Build | The Windows compiler is stricter in other places than the check on Linux (warnings as errors, name clashes with `windows.h`) | Fix the file; run `tools/compile-check` only on Linux |
| Import | `import_larch.py` has only run against a pretend `unreal` module. All names it uses exist in the 5.9.0 source, their behaviour is unproven: material wiring, collision hulls, texture settings, the shared skeleton of both fighters | Read `summary.txt`; open the parent materials in `/Game/Larch/Masters` and look for red nodes |
| Fighter | Seen on 26 December: faces the right way. Which way the mesh faces in the game. The code turns it by -90 degrees, as for a mesh that faces +Y | If the fighter runs sideways, correct the mesh's relative rotation in `LarchCharacter.cpp` and `LarchMenuScene.cpp`, not the art |
| Animation | It has no Animation Blueprint; `LarchAnimInstance.cpp` blends the clips itself | Sliding feet, frozen poses, a bent neck. "x of 42 animation clips found" in the log |
| Sun | Corrected on 26 December: `FRotator(-10, -118, 0)` in `World/LarchSky.cpp` | Look at both start places, neither fighter may look into the sun |
| Light | Sun 11 lux, exposure and haze in `World/LarchSky.cpp` were chosen by calculation | Too dark, too bright, too milky: change the numbers there. Compare with the pictures in `docs/art/previews/larch` |
| Ground | Parallax in `M_Larch_Ground` (`HeightCm`), repeat of the clay | Cracks that swim when the camera moves: lower `HeightCm` in `Art/Larch/World/catalogue.py` |
| Marks | Before the art is imported they may be grey: the engine's plain material may lack the use "Instanced Static Meshes" | The log says "BasicShapeMaterial missing usage flag". Harmless once step 4 has run |
| Hit flashes | `LarchBurst.cpp`, in candela, chosen by calculation | White-out on a heavy hit: lower them |
| First start | The benchmark that picks the graphics preset (`LarchUserSettings.cpp`); its limits are guesses | See which preset it chose in the log ("Graphics: benchmark") and whether it suits the card |
| Sounds | Made by formula, never heard by anybody | Listen. Loudness and length are at the top of each sound in `make_sounds.py` |

## After it runs: the rest of the work, in this order

1. **Finish the fighters:** the list "To do" in [Art/Larch/Fighter/PROGRESS.md](../../Art/Larch/Fighter/PROGRESS.md).
2. **Finish the world:** the list "Next" in [Art/Larch/World/PROGRESS.md](../../Art/Larch/World/PROGRESS.md).
3. **Make the picture in the engine as good as the pictures in [docs/art/previews/larch](../art/previews/larch/README.md),** then better: light, haze, exposure, bloom, material by material. Take pictures with `shots` before and after every change and look at them side by side.
4. **Effects:** throw, landing, call, point, line and triangle use simple shapes with one material (`Fx/LarchBurst.cpp`, `Fx/LarchMarks.cpp`). Look at each in slow motion (console command `slomo 0.2`), then make them richer; Niagara is not used yet.
5. **Sounds:** listen to all 17, replace the weak ones; there is no music.
6. **Play feel with a person:** speed, camera, how clear the marks are, how hard each bot is. Prompt "After you have played" in [START-HERE.md](../../START-HERE.md).
7. **Two PCs** over the network, also with added delay (console: `Net PktLag=100`).
8. **The owner's decisions:** the design "three pieces" and the name Larch are not confirmed.

## Measured on 26 December 2026

On a laptop with an RTX 3050 (6 GB) and an i5-13450HX, 1920 x 1080, preset Medium (what the game chose itself), in a match:

| | Frames per second | Graphics card |
| --- | --- | --- |
| First run | 49 | 18 ms |
| With the older smoothing (TAA) on Low and Medium | 60 | 15.4 ms, of which the clouds 6.7 ms |
| With a third of the steps through the clouds | 110 | 8 ms |
| Preset High, the same place | 65 | 14.4 ms |
| Preset Ultra at 3840 x 2160 | 2 to 5: not playable, the card has too little memory for it | about 1500 ms |

`larch.ps1 shots -Extra "-LarchProfile"` writes the table of the graphics card to `Saved/ToolLogs/shots.log`; the autopilot writes the frame times every ten seconds.

## Measure and write down

- Frames per second at 3840 x 2160 on Ultra and at 1920 x 1080 on High, with the card's name: console command `stat unit` during a duel. Target: 60 or more. The first things to lower if it is less: `r.ScreenPercentage` to 67, virtual shadow map resolution, Lumen quality, all in `Config/DefaultScalability.ini`.
- Length of a round against each bot level, for comparison with `tools/larch/duel-bench/README.md`.

## Rules that stay

- Original game only: nothing from any existing game, no footage of one as a model.
- No `.uasset` or `.umap` in Git; what is imported is made again by step 4.
- Move numbers are in `Game/Larch/Content/Data`, not in code.
- After a change to rules, numbers or the bot, the bench in `tools/larch/duel-bench` still helps, but it needs clang or g++; on Windows it is untested.
- Keep `docs/handoff/README.md` current and push after every step.
