# ArenaSpike: the programmer's learning spike

This folder holds a small Unreal Engine C++ project for the first phase of the [build plan](../docs/build-plan/01-plan.md), the learning spike. It is a throwaway project for learning and for testing network feel. It is not the game, and "ArenaSpike" is not the game's code name.

**It builds, its tests pass, and no person has played it yet.** On 25 December 2026 the project was built on Windows with Microsoft's compiler (Unreal Engine 5.9.0, editor target) without errors or warnings, and its automation tests passed in the engine. Before that it had only passed a compile check on Linux. One 90-second match with no window also ran without errors. How it feels to play, and everything over a network, is unchecked.

**A practice bot is being added and this document does not describe it yet.** The old switch `bSpawnPracticeDummy`, named in several places below, is gone. Use `Opponent=None`, `Dummy` or `Bot` in `Config/DefaultGame.ini`, or `?Opponent=Bot?BotLevel=Easy` in the options a match is started with. The state of that work is in [PROGRESS.md](PROGRESS.md).

## What is in it

| Piece | What it does | Main files |
| --- | --- | --- |
| Ability system on the PlayerState | Ability System Component in Mixed replication mode, with the attribute set beside it | `Player/SpikePlayerState`, `Abilities/SpikeAbilitySystemComponent` |
| Attributes | Health, MaxHealth, Energy, MaxEnergy, UltimateCharge, MoveSpeed, and a Damage meta attribute | `Abilities/SpikeAttributeSet` |
| Input bridge and buffer | Buttons reach abilities by input ID, press and release; a press is remembered for 0.18 s | `Character/SpikeCharacter`, `Abilities/SpikeAbilitySystemComponent` |
| Movement | Strafing that faces the camera, double jump, speed read from the MoveSpeed attribute, hit-stun that stops walking and jumping | `Character/SpikeCharacter`, `Character/SpikeCharacterMovementComponent` |
| Camera | Over-the-shoulder spring arm with shoulder swap | `Character/SpikeCharacter` |
| Dash | Predicted root-motion dash; the owning machine sends its direction to the server | `Abilities/SpikeAbility_Dash` |
| Aimed shots | Light and heavy shot with wind-up and recovery; aim sent as target data and checked by the server; cosmetic twin on the shooter's machine | `Abilities/SpikeAbility_ProjectileAttack`, `Combat/SpikeProjectile` |
| Hit reaction | Damage, pushback and hit-stun, decided by the server | `Abilities/SpikeAbility_HitReact`, `Combat/SpikeProjectile` |
| Move table | Every number of every move in one CSV file | `Content/Data/SpikeMoves.csv`, `Combat/SpikeMoveData` |
| Debug read-out | Crosshair, health, energy, ping | `Game/SpikeHUD` |
| Arena layout reader | Turns the arena's data file into C++ structures, or says in words what is wrong with it. Touches no world, so it can be tested alone | `Content/Data/Arena_Greybox_01.json`, `Arena/SpikeArenaLayout` |
| Arena pieces | One replicated actor per piece of the layout: an engine shape scaled to the kit's size, or the imported kit mesh when it exists | `Arena/SpikeArenaPiece` |
| Start points | The layout's spawn points, with spare places beside each; the game mode hands them out, one side per player | `Arena/SpikeArenaStart`, `Game/SpikeGameMode` |
| Arena debug drawing | Console command `spike.Arena.Draw`: every piece's box and every start point | `Arena/SpikeArenaDebug.cpp` |
| Arena tests | Four automation tests for the reader: the real file, a small good file, 29 broken inputs, the ramp geometry | `Arena/SpikeArenaLayoutTests.cpp` |
| Layout copy script | Copies the layout from the art folder into the project; `--check` fails when the two differ | `ArenaSpike/Scripts/sync_arena_layout.py` |

All paths in the table are under `ArenaSpike/Source/ArenaSpike/`, except the CSV file, the JSON file and the script.

The project contains no binary assets. The character is two engine shapes, the shot is an engine sphere, the input actions are created in code, the arena is built from a data file out of engine shapes, and the level underneath is an engine template level. It should run straight after compiling.

## How to run it

1. Install the engine version the team has pinned (the plan names 5.8.4, or 5.9 after its first hotfix) and Visual Studio or Rider with the C++ game workload.
2. Right-click `ArenaSpike/ArenaSpike.uproject`, choose **Generate Visual Studio project files**, and pick the engine version when asked.
3. Open the generated solution, build the **Development Editor** configuration, and start the editor.
4. Press **Play**. You should stand inside a grey walled arena, at one end, facing a low wall and behind it a tall slab. The practice dummy stands at the other end, 40 m away and hidden by the slab: walk around the slab to find it.

For quick hit tests with the dummy right in front of you, switch the arena off (see "The arena" below).

If the editor opens an empty level, the engine template level was not found. Make one with **File > New Level > Basic**, save it, and set it as the default map in Project Settings.

## Controls

| Action | Keyboard and mouse | Gamepad |
| --- | --- | --- |
| Move | W A S D | Left stick |
| Look | Mouse | Right stick |
| Jump, and jump again in the air | Space | Bottom face button |
| Light shot | Left mouse button | Right trigger |
| Heavy shot | Right mouse button | Left trigger |
| Dash | Left Shift | Right face button |
| Swap shoulder | C | Click right stick |

The dash goes where you are pushing, or forward with no input.

Console commands (open the console with the `` ` `` key, in the game window you are looking at):

| Command | What it does |
| --- | --- |
| `spike.Arena.Draw` | Draws the box of every arena piece and every start point on this machine for 30 seconds. `spike.Arena.Draw 300` draws for 300 seconds, `spike.Arena.Draw 0` removes the drawing. |
| `ToggleDebugCamera` | An engine command: detaches the camera so you can fly up and look down on the arena. The same command returns. |
| `p.NetShowCorrections 1` | An engine command: draws a marker each time the server corrects your character's position. Useful for the "no snapping back" tests. |

## The arena

The spike plays in the project's first grey-box arena, `Arena_Greybox_01`: a walled floor of 48 m by 28 m with a tall slab in the middle, a low terrace with a ramp and steps on each player's right, and a pillar and low walls on each player's left. The art side designed it and explains it in [docs/design/arena-greybox-01.md](../docs/design/arena-greybox-01.md). The map to compare against is [docs/art/previews/arena/arena_greybox_01_topdown.jpg](../docs/art/previews/arena/arena_greybox_01_topdown.jpg).

**None of this has been played.** It passes the compile check, and each engine behaviour it relies on was read in the engine source (listed below). Whether it feels right is for the first build to show.

### Where the data comes from

1. The art side owns the layout: `Art/Arena/layouts/Arena_Greybox_01.json`. Never edit the copy in the project.
2. `python3 Spike/ArenaSpike/Scripts/sync_arena_layout.py` copies it to `ArenaSpike/Content/Data/Arena_Greybox_01.json`. With `--check` it changes nothing and fails when the two differ. Run it after every change to the layout.
3. When play starts, the server reads the copy, checks it and builds the arena. Only the server reads the file. Clients receive the arena by replication, so a client's copy of the file plays no part.

If the file is missing, is not a version 1 layout, or has any mistake in it (an unknown piece type, a missing field, a size of zero), the server writes the reasons to the log as warnings that start with `Arena:`, builds nothing, and the game runs on the bare level as it did before the arena existed. Nothing is half-built.

### What each piece type becomes

The layout's kit table gives every piece type a box (`SizeX`, `SizeY`, `SizeZ`) and a `Shape`. Until the real kit meshes are imported, a piece is an engine basic shape chosen by its `Shape`:

| `Shape` in the file | Kit pieces today | What you see | What it collides as |
| --- | --- | --- | --- |
| `Box` | floor tile, boundary wall, low wall, low platform, tall block | A cube scaled to the piece's size | The same box |
| `Cylinder` | pillar | **A square block** of the pillar's bounding box, 200 x 200 x 260 cm. Not round | The same box |
| `Ramp` | ramp | A box tilted by 11.3 degrees, whose top face is the slope: 408 cm long, 200 wide, 82 thick | The same tilted box |
| `Steps` | steps | A box tilted by 21.8 degrees. A smooth slope, no visible steps | The same tilted box |
| `Pyramid` | side A marker | A cone, orange | Nothing: players and shots pass through |
| `Sphere` | side B marker | A ball, blue | Nothing |

What you see is always what you hit: the drawn shape and the collision box are the same box. That is why the pillar is drawn square.

A tilted box cannot be a true wedge. Under its high end it sticks out past the piece's footprint, by 16 cm for the ramp and 32 cm for the steps at floor level, shrinking to nothing at the top. In this layout both lead onto a platform, and the extra is inside the platform.

Colours follow the art side's table: the lighter the grey, the higher the piece; side A is orange, side B is blue.

### Where the arena sits in the level

The engine template level has its own floor and Player Start at the origin. The arena's floor would lie exactly in that floor. So the arena is lifted: the layout's (0, 0, 0) goes to `ArenaOrigin`, by default 10 m straight up, (0, 0, 1000). The arena's floor is then 10 m above the template floor, nothing overlaps, and the template's sky and light still work. The template's own Player Start is ignored while the arena is on, because the game mode hands out the arena's start points instead.

Seen from above in the engine with +X to the right, the arena looks like the art side's map: side A (orange) on the left, side B (blue) on the right.

### Start points

- Each player gets one side. The first player gets spawn A, facing the way the layout says.
- The practice dummy stands on the other side's spawn point, spawn B, facing spawn A. This is the same in every net mode.
- A second player goes to side B. While the dummy is there, the second player starts 1.2 m to the dummy's right. For a clean 1v1, turn the dummy off (`bSpawnPracticeDummy` on the game mode).
- A third player goes to the side with fewer players and starts 1.2 m to the right of the spawn point; a fourth 1.2 m to the left. After that, characters share a spawn point (characters do not block each other).
- A knocked-out character returns to its own start.

### Switches

| To do this | Change this |
| --- | --- |
| Play without the arena, as before | `bUseArena=False` under `[/Script/ArenaSpike.SpikeGameMode]` in `ArenaSpike/Config/DefaultGame.ini`. No rebuild needed |
| The same for one run only | Add `?Arena=0` (or `?Arena=1`) to the options the game is started with |
| Use another layout file | `ArenaLayoutFile=` in the same section; the file must be in `Content/Data` |
| Move the arena | `ArenaOrigin=(X=0,Y=0,Z=1000)` in the same section. Use whole centimetres |
| Keep basic shapes after the kit is imported | `bUseKitMeshes=False` under `[/Script/ArenaSpike.SpikeArenaPiece]` |
| No practice dummy | `bSpawnPracticeDummy` in `SpikeGameMode.h` (needs a rebuild) |

### Swapping in the real kit meshes later

The art side exports one FBX file per piece type to `Art/Export/Arena` (for example `SM_Arena_WallHalf.fbx`), each with its collision hull. To use them:

1. Import them into the content folder `/Game/Arena/Kit`, keeping the names, following the import steps in [Art/Arena/README.md](../Art/Arena/README.md).
2. Press Play. A piece whose mesh exists at `/Game/Arena/Kit/<piece name>` now uses that mesh, at scale 1, and collides with the mesh's own hull (a true wedge for the ramp, a round pillar). A piece whose mesh is missing keeps its basic shape. Nothing is logged for a missing mesh; that is the normal case today.
3. If a mesh was imported without its hull, the piece keeps the box collision and the log says so once per piece type.
4. For a packaged build, add `/Game/Arena/Kit` to **Additional Asset Directories to Cook** in the packaging settings. The code finds the meshes by name, and the cooker does not follow names.

The server and every client must have the same meshes, or they build different collision.

### Comparing the arena with the map

Type `spike.Arena.Draw 300` in the console, then `ToggleDebugCamera`, fly up and look straight down with side A on the left.

- Green boxes are solid pieces drawn as basic shapes, cyan boxes are solid pieces using imported meshes, grey boxes are decoration.
- A yellow capsule with an arrow is a spawn point and the way it faces; orange capsules are the spare places beside it.
- The log gets one line with the counts. For today's layout: 172 pieces, 146 solid, 26 decoration, 6 start places.

The command draws what that machine has. On a client it shows what replication delivered, so the picture on a client must be the same as on the host.

### The automation tests

`Arena/SpikeArenaLayoutTests.cpp` holds four tests named `ArenaSpike.Arena.Layout.*`. They are compiled by the compile check but have never been run. To run them: in the editor, **Tools > Session Frontend > Automation**, tick `ArenaSpike`, press **Start Tests**. They check that the real file loads, that each spawn has a solid piece under the feet, that the two spawns face each other, that 29 kinds of broken file are refused with the right reason, and that the tilted box for a ramp has its top face exactly on the slope.

A trap found while writing them: with current build settings the build tool does not compile a folder called `Tests` at the root of a module into game targets. That is why the test file sits in `Arena/`.

### How the arena is networked, and the engine source behind each choice

Paths are inside `Engine/Source/Runtime` of Unreal Engine 5.9.0. The spike uses the engine's standard replication; the newer Iris system is off by default (`Net/Iris/Private/Iris/IrisConfig.cpp`, line 16) and was not looked at.

| Choice | Why | Read in |
| --- | --- | --- |
| Each piece is a replicated actor, and the parts a character can stand on are components created in the piece's constructor | A character tells the other players what it stands on, as a reference to that component. A client that cannot find the component stops moving that character between network updates, so it jerks. A component of a replicated actor can be found by name if it was created in the constructor | `Engine/Private/Character.cpp` 2091-2092 and 2154 (the reference is always sent to other players); `Engine/Private/Components/CharacterMovementComponent.cpp` 2220-2228 (no movement while it cannot be found); `Engine/Private/Components/ActorComponent.cpp` 2973-2990 and `CoreUObject/Private/UObject/Obj.cpp` 6079-6083 (found by name); `Engine/Private/PackageMapClient.cpp` 3120-3170, 3375-3391, 2552-2584, 1174-1310, 3796-3850 (how the reference is written and found again) |
| Static mobility | A piece never moves, so the engine should treat it as fixed. On a Movable base a character's position travels relative to the base in both directions: the client sends the base with every move, the dash's replicated motion is relative to it, and a correction from the server is thrown away on a client that cannot find the base at that moment. On a Static base positions are in world space, the client does not send the base at all, and a correction is used even when the base cannot be found | `Engine/Private/Character.cpp` 815-818 and `Engine/Private/PrimitiveComponentPhysics.cpp` 1645-1648 (Movable is what decides); `CharacterMovementComponent.cpp` 9825-9843 (what the client sends), 10246-10258 (the server accepts a move with no base), 11289-11300 (corrections and a base that cannot be found); `Character.cpp` 2040-2051 (the dash's replicated motion) |
| Always relevant | A piece that is not relevant to a player does not exist on that player's machine: a hole in the floor | `Engine/Private/ActorReplication.cpp` 389-394 |
| Dormant after the first replication (`DORM_DormantAll`) | The server sends a piece once to a player, closes its channel and takes the piece off the list of actors it looks at. The client keeps the piece. This is what "costs almost nothing" means here | `Engine/Private/NetDriver.cpp` 5428-5456 and 5547-5562; `Engine/Private/DataChannel.cpp` 4596-4602 and 2723-2728; `PackageMapClient.cpp` 3024-3050 (the client still knows the piece by its identity afterwards) |
| A player who joins late gets every piece | A new connection has no record of the piece being dormant, and all fully dormant actors are put back on the server's list when a connection is added | `Engine/Private/NetworkObjectList.cpp` 547-558; `NetDriver.cpp` 6832 |
| No movement replication; the one replicated property is sent with the first message only | Position and rotation travel with the message that creates the actor. Whole centimetres and quarter turns arrive exactly (a tenth of a centimetre; 16 bits per angle) | `PackageMapClient.cpp` 663-743 and 769 |
| Size is sent as a property, and the actor's scale stays 1 | The engine applies a replicated spawn scale only after the actor's components are registered (line 779), and moving a registered Static component is refused. Sending the size ourselves avoids relying on either. Every machine builds its box from the same numbers with the same function | `PackageMapClient.cpp` 779-782; `Engine/Private/Components/SceneComponent.cpp` 3384-3410; `Engine/Private/Components/PrimitiveComponent.cpp` 3287-3288; `Engine/Private/Components/StaticMeshComponent.cpp` 2397-2406 |
| The piece is shaped when its setup arrives, not in BeginPlay, with its components taken out of the world while they change | On a client BeginPlay waits for the game state; the floor should not. A Static component may only be changed while it is not registered | `Engine/Private/ComponentReregisterContext.cpp` 7-51; `Engine/Private/Components/ActorComponent.cpp` 2514-2556 |
| `NetPriority` 64 | The server sends new actors in order of priority. A player's own character and controller count 3 x 4 = 12; a piece behind the camera counts its priority x 0.2. Above 60, every piece goes before the character, so the floor is there first | `NetDriver.cpp` 5080-5090 and 5598; `ActorReplication.cpp` 49-93; `Engine/Private/Pawn.cpp` 88; `Engine/Private/PlayerController.cpp` 261-267 |
| Update frequency left at the default | Lowering it would make a second player who joins within a second of the first wait for the floor | `NetDriver.cpp` 5246-5250 and 5346-5354 |
| The arena is built in `InitGame`, not `StartPlay` | The host of a listen server gets its character before `StartPlay` runs. `InitGame` runs earlier, and actors may be spawned from it | `Engine/Private/UnrealEngine.cpp` 15979, 16033, 16060, 16074; `Engine/Private/GameInstance.cpp` 531, 540, 568; `Engine/Private/World.cpp` 6023-6046 |
| Start points are chosen in `ChoosePlayerStart` and remembered by the engine on the controller | The knockout reset then returns a character to the same place without extra code | `Engine/Private/GameModeBase.cpp` 839-856, 1143-1146, 1150-1193, 1215-1224 |

Cost on the network, estimated and not measured: about 75 bytes per piece once per player, so about 13 KB for 172 pieces when a player joins, which the default 100 KB per second limit sends in under a quarter of a second. After that, nothing.

One cost remains while playing: the floor is 84 separate tiles, so "what I stand on" changes for a walking character about once or twice a second, and each change is sent to the other players as a few bytes.

## What to test, and what counts as passing

The plan's exit test for the programmer's part of the spike is one predicted projectile ability and one dash that hold up at 150 ms simulated round trip in both net modes.

Set these in the editor's Play settings (the arrow beside the Play button, **Advanced Settings**):

- **Number of Players:** 2
- **Net Mode:** test both **Play As Listen Server** and **Play As Client**. Play As Client starts a dedicated server behind the scenes.
- **Enable Network Emulation:** on, with the **Average** profile for everyday work and **Bad** as the stress test.

Then check each line on the host of a listen server, on a client of that host, and on a client of the dedicated server:

- [ ] Walking, strafing and both jumps feel the same on every machine.
- [ ] The dash ends where it started to go, with no snap back, at 150 ms round trip.
- [ ] A light shot appears on the shooter's screen in the frame the wind-up ends.
- [ ] The other player sees the shot leave the shooter and land where the shooter saw it land.
- [ ] A hit takes health off on every screen, slides the target back and holds it still for a moment.
- [ ] A stunned player cannot walk, jump, dash or shoot.
- [ ] Two hits in quick succession (a heavy shot, then a light shot landing just as the first stun ends) never leave a player unable to move on their own screen.
- [ ] Pressing the other attack button during a shot's wind-up or recovery does nothing until the first shot has finished; then the remembered press fires.
- [ ] A player who is hit during a heavy wind-up can start a new heavy shot as soon as the stun ends.
- [ ] Mouse look feels like the engine's third-person template.
- [ ] Holding the light-shot button down and clicking fast never drops a shot or fires two.
- [ ] Energy goes down on the button press, never jumps back up, and refills over time.
- [ ] Health at zero refills and returns the character to a start point.

Once a week, switch off **Run Under One Process** so the server and each player are separate programs.

### Arena checks

Do these with two players, in both net modes, with network emulation on. "Every machine" means the host of a listen server, a client of that host, and both clients of a dedicated server (Play As Client).

Where everyone starts:

- [ ] The server's log has one line `Arena: built Arena_Greybox_01 ... 172 pieces, 2 spawn points with 3 places each`, and no `Arena:` warnings.
- [ ] Listen server: the host starts on side A (orange markers on the wall behind), facing a low wall with the tall slab behind it. The practice dummy stands on spawn B at the far end, facing spawn A. The client starts on side B, 1.2 m to the right of the dummy, facing the slab.
- [ ] Dedicated server: the first client starts on spawn A, the second on side B beside the dummy.
- [ ] With three players, the third starts on side A, 1.2 m to the right of the first player's spawn point, on the floor and not inside anything.
- [ ] With `bSpawnPracticeDummy` off, two players start exactly on spawn A and spawn B, 40 m apart, facing each other with the slab between them.
- [ ] A knocked-out character, and a knocked-out dummy, return to their own start.

Standing and moving on the pieces, on every machine, with the **Average** profile and again with **Bad**:

- [ ] In the first second after joining, your character stands still on the floor. It does not sink, drop or shake.
- [ ] Walking the length of the floor is smooth. There is no hitch every 4 m, where one floor tile ends and the next begins.
- [ ] Walking up and down the ramp and the steps is smooth, and so is stepping from them onto the terrace and from one terrace platform to the next.
- [ ] One jump gets onto a low wall and onto the terrace. Only a double jump gets onto the centre slab, a tower or a pillar, also when starting from the terrace.
- [ ] With `p.NetShowCorrections 1`, no correction marker appears while you walk, jump, dash or stand on any piece.
- [ ] The other player's character moves smoothly on your screen on the floor, the ramp, the terrace and the top of the slab. If it moves in jerks, a few times a second, report it: that is the sign that your machine cannot find the piece it stands on.
- [ ] Nobody can get over or onto the boundary wall.
- [ ] Standing with your back against a wall or a tall block, the camera moves closer and does not pass through the piece.

Shots and aim, on every machine:

- [ ] A light and a heavy shot stop at the floor, a wall, the slab, a pillar, the ramp and the boundary, with the orange impact marker at that spot on every screen.
- [ ] Shots pass through the orange cones and blue balls on top of the boundary wall.
- [ ] Put the crosshair on a spot on a nearby wall and fire: the shot lands on that spot. Then aim just past the edge of the wall: the shot flies on.
- [ ] A player behind the low wall can be hit over it; a player behind the slab cannot be hit.

A player who joins late:

- [ ] Start with one player, then add a second one a minute later (if your editor's Play settings have a late-join option, use it; otherwise start a second copy of the game and type `open 127.0.0.1` in its console). The late player sees the whole arena and stands on the floor at once.
- [ ] `spike.Arena.Draw` on the late player's machine draws the same boxes as on the host, and its log line gives the same counts: 172 pieces, 146 solid, 26 decoration, 6 start places.

Cost on the network:

- [ ] On the server, `stat net` shows the number of actor channels rise by about 178 when a player joins and fall back within a few seconds, and stay there while nobody joins.

The switch and the fallback:

- [ ] With `bUseArena=False` in `Config/DefaultGame.ini` the game runs as it did before the arena: you stand on the template level's floor with the dummy 9 m in front of you, and there are no arena pieces (`spike.Arena.Draw` says there is nothing to draw).
- [ ] Rename `Content/Data/Arena_Greybox_01.json` and press Play: the log shows `Arena:` warnings that say the file could not be read, and the game runs on the template level as above. Rename it back.
- [ ] Change `"Version": 1` to `"Version": 2` in the project's copy: the warning says "Wrong version". Then run `python3 Spike/ArenaSpike/Scripts/sync_arena_layout.py` to restore the file.

The map:

- [ ] With `spike.Arena.Draw 300` and `ToggleDebugCamera`, looking straight down with side A on the left, the green boxes match [the art side's map](../docs/art/previews/arena/arena_greybox_01_topdown.jpg) piece for piece, and each yellow capsule stands on its spawn with its arrow pointing at the centre.
- [ ] Every green box hugs the grey shape you see.

The automation tests:

- [ ] The four tests under `ArenaSpike.Arena.Layout` pass in the editor's Session Frontend.

## Tuning without a programmer

**Moves.** Open `ArenaSpike/Content/Data/SpikeMoves.csv` in a spreadsheet or text editor, change a number, save, and press Play again. Times are in seconds and distances in centimetres.

| Column | Meaning |
| --- | --- |
| StartupTime, RecoveryTime | Wind-up before release; time after release before acting again |
| EnergyCost, Damage | Energy spent on use; health removed on hit |
| ProjectileSpeed, ProjectileRadius | Speed in cm/s; size of the shot |
| ProjectileGravityScale | 0 flies straight, 1 falls like a dropped object |
| MaxRange | The shot is removed after this distance |
| MuzzleForward, MuzzleRight, MuzzleUp | Where the shot leaves, measured from the middle of the character |
| PushbackDistance, PushbackDuration | How far and how long a hit slides the target |
| HitStunTime | How long the target cannot act |
| DashDistance, DashDuration | Length and time of the dash |

The numbers in the file are this project's own starting values. They sit inside the ranges the plan gives (a light attack starting in 100 to 170 ms, a heavy one in 330 to 670 ms) and are meant to be changed by playtest.

**Movement and jump.** These are set at the top of `SpikeCharacter.cpp` and need a rebuild: walk acceleration and braking, gravity scale, jump velocity, air control and the number of jumps. Walking speed is the MoveSpeed attribute, set in `SpikeAttributeSet.cpp`. Starting energy, health and energy regeneration are in `SpikeAttributeSet.cpp` and `SpikeGameplayEffects.cpp`. Mouse and stick look speed are properties on the character (`MouseLookScale`, `StickDegreesPerSecond`).

## Rules the code follows

These come from the [engineering notes](../docs/build-plan/02-engineering-notes.md).

- The server is the only machine that decides a hit, damage or a stun.
- Everything a player's machine reports (aim, dash direction) is a claim, and the server checks it. Where a claim fails, the server uses its own value.
- Nothing on the server reads a bone or a socket. Shots leave from a point measured from the capsule.
- A move's timing comes from the table, on each machine's own clock. No timing depends on an animation.
- Nothing that affects the fight is physics-simulated. Shots fly by the Projectile Movement Component; dashes and pushbacks are root-motion sources.
- Character capsules do not block each other.
- A new hit replaces a hit reaction in progress.
- The arena is data. No C++ knows a piece type by its name; the code reads sizes and shapes from the layout file.
- Level geometry never moves and is sent to each player once. Server and clients build its collision from the same numbers with the same function.

## Known gaps

These are left out on purpose, or are known weak points to look at when testing.

- **No animation, effects or sound.** There are no assets yet. The heavy shot's wind-up is not visible to the opponent until an animation or effect exists, so its readability cannot be judged yet.
- **No hit-stop, no gameplay cue assets.** The hit sends one cue tag, `GameplayCue.Hit.Impact`, which plays nothing until a cue asset is made. An orange debug sphere marks impacts in the meantime.
- **The cosmetic twin can disagree with the server.** The shooter may see an impact that the server does not confirm, or the other way round. The real shot is simply hidden for the shooter; the twin does not snap onto it.
- **A shot fired while touching the target can miss.** A shot that starts already inside a character may not register the overlap.
- **Dash and attack are not linked.** A dash does not cancel a shot's recovery and there are no cancel windows. A dash can start during a shot and a shot during a dash.
- **Triggers block shots.** The projectile channel blocks by default, so a trigger volume or an overlap-only object placed in a level stops shots until its collision is set to ignore that channel.
- **Replacing a character would double the key mappings.** The key mappings are created per character. Today a knocked-out character is moved, not replaced, so this cannot happen yet; it must be fixed before rounds respawn characters.
- **A charged move needs more input plumbing.** The server is not told when a button is released. No move needs that yet.
- **No guard, parry, close-range attack, element walls, rounds, element select, bot behaviour or menus.** The practice dummy stands still.
- **The arena has never been played.** Every arena check in the test list is open. The parts most likely to need work are listed in the next lines.
- **The pillar is square and the steps are a smooth slope** until the kit meshes are imported. A tilted box also sticks out a little under its high end (16 cm for the ramp, 32 cm for the steps), inside the platform it leads onto.
- **The floor is 84 separate boxes.** If characters or shots catch on the seams, the fix is one large box under the tiles; the art side's notes say the same.
- **The dummy is 40 m away behind the slab.** That is what the layout asks for, but it makes quick hit tests slow. Switch the arena off for those.
- **A second player shares side B with the dummy,** 1.2 m beside it. Turn the dummy off for a true 1v1 start.
- **The first second after joining is a risk.** A joining player is sent about 13 KB of arena (an estimate) before their character. On a bad connection some pieces can still arrive late, and a character with no floor under it on its own screen will sink and be corrected until the floor arrives. Watch for it with the Bad profile.
- **Nothing catches a character that leaves the arena.** The walls are 8 m high, so it should not happen. A character that does get out lands on the template level's floor 10 m below and cannot get back.
- **Colours may not show.** The greys and the two side colours are set through a colour input called "Color" on the engine's basic-shape material. That name was not confirmed, because engine content is not in the source checkout. If every piece has the same pale look, that is why.
- **Imported kit meshes are untested.** The swap is written but no mesh has been imported. In a packaged build the kit folder must be added to the folders that are always cooked. The first piece of each type loads its mesh on the spot, which can cause a short hitch when the arena appears.
- **The arena is not part of any navigation mesh.** The pieces are set not to affect navigation. A bot that walks will need that changed, and a navigation mesh that is built while the game runs.
- **Only the engine's standard replication was read.** If the project ever turns on Iris, the arena's network choices must be checked again.
- **No teams.** Every character can hit every other character.
- **The debug read-out is plain English text.** The real HUD is built in UMG with localised text.
- **Runtime CSV loading is for the spike only.** The real project should use a Data Table asset made from the same columns.

## After the first build

Please report back, in a new session on this repository:

1. The engine version used.
2. Every compile error and warning from the first build, copied as text.
3. Which lines of the test list passed and failed, in which net mode, at what simulated lag.
