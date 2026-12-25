# ArenaSpike: the programmer's learning spike

This folder holds a small Unreal Engine C++ project for the first phase of the [build plan](../docs/build-plan/01-plan.md), the learning spike. It is a throwaway project for learning and for testing network feel. It is not the game, and "ArenaSpike" is not the game's code name.

**The code has never been built into a game or run.** It was written in a cloud session that cannot run Unreal Engine. On 25 December 2026 it passed Unreal's header tool and a compiler front end (clang 20, syntax and type checking only) against the Unreal Engine 5.9.0 source on Linux, for the game target. It was not linked, not checked with the Windows compiler and not checked for the editor target. Expect some errors on the first real build, and report what you find so the next session can correct the source here.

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

All paths in the table are under `ArenaSpike/Source/ArenaSpike/`, except the CSV file.

The project contains no binary assets. The character is two engine shapes, the shot is an engine sphere, the input actions are created in code, and the level is an engine template level. It should run straight after compiling.

## How to run it

1. Install the engine version the team has pinned (the plan names 5.8.4, or 5.9 after its first hotfix) and Visual Studio or Rider with the C++ game workload.
2. Right-click `ArenaSpike/ArenaSpike.uproject`, choose **Generate Visual Studio project files**, and pick the engine version when asked.
3. Open the generated solution, build the **Development Editor** configuration, and start the editor.
4. Press **Play**. You should stand on a floor with a second character, the practice dummy, in front of you.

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
- **No guard, parry, close-range attack, walls, rounds, element select, bot behaviour or menus.** The practice dummy stands still.
- **No teams.** Every character can hit every other character.
- **The debug read-out is plain English text.** The real HUD is built in UMG with localised text.
- **Runtime CSV loading is for the spike only.** The real project should use a Data Table asset made from the same columns.

## After the first build

Please report back, in a new session on this repository:

1. The engine version used.
2. Every compile error and warning from the first build, copied as text.
3. Which lines of the test list passed and failed, in which net mode, at what simulated lag.
