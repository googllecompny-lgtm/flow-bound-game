# Engineering notes

These notes hold the set-up decisions and the common traps for each system in the plan. Feature labels are for Unreal Engine 5.9 as read on 24 December 2026; confirm each one for the version you install.

## Project set-up

- **Engine version.** Everyone, and the build machine, runs exactly the same version. Upgrades are one-way, because assets saved in a newer version do not open in an older one. Upgrade on a branch, between milestones, with a dedicated-server build and a two-machine online test as the acceptance check. After the vertical slice, take hotfixes only.
- **Base project.** Create the project from the C++ Third Person template, base variant. Do not build on its Combat variant: that melee code is single-player, not replicated and does not use GAS. Enable the Gameplay Abilities plugin and add `GameplayAbilities`, `GameplayTags` and `GameplayTasks` to the module's Build.cs.
- **Lyra as a reference.** Read these files in this order: `LyraPlayerState.cpp`, `LyraPawnExtensionComponent.cpp`, `LyraAbilitySystemComponent.cpp`, `LyraGameplayAbility_RangedWeapon.cpp`, `LyraDamageExecution.cpp` with `LyraHealthSet`, `LyraCharacterMovementComponent.cpp`, `LyraPlayerBotController.cpp`. Lyra's stand-alone plugins (CommonGame, CommonUser, GameSettings, GameplayMessageRouter) can be copied into your project without adopting the rest of Lyra.
- **Not for this project.** Mover (Experimental), Iris replication (Beta, off by default, aimed at large actor counts), the Online Services plugins (the planned replacement for the Online Subsystem) and the Unreal Animation Framework (Experimental). Build on the Character Movement Component, default replication, the Online Subsystem, and Animation Blueprints with montages.
- **Move data.** Move stats live in Data Tables or Data Assets, with timings in seconds, so designers tune without programmers.
- **Diagnosis.** Use the Gameplay Debugger. Epic's notes say `ShowDebug AbilitySystem` is no longer maintained.

## Two net modes from the first week

Version 1 ships on player-hosted (listen) servers, but nothing is developed on them alone.

- **Definition of done for a gameplay feature:** it works for the listen-server host, for a remote client of that host, and for a client of a dedicated server. The editor's Play As Client net mode starts a dedicated server behind the scenes, so no source build is needed to test this.
- **Network emulation on,** with at least two players: the built-in Average profile for everyday work, and Bad as a stress test before calling anything finished.
- **Once a week,** switch off Run Under One Process so the server and each player run as separate processes. Single-process play hides some problems, such as the dedicated server's real 30 Hz tick.
- **Nothing on the server may depend on rendering.** A dedicated server does not update bone or socket positions by default, and a listen-server host does not update them for characters it is not drawing.
- **Effects, sound, camera and UI never run on a dedicated server,** and gameplay code never assumes the server has a local player.
- If ranked play is still planned, build a real Linux dedicated server once before the vertical slice is signed off, then keep it compiling in the nightly build.

## Movement and camera

- **Base.** `ACharacter` with the Character Movement Component (CMC), which already gives client-side prediction and server correction. Double jump is built in (`JumpMaxCount`).
- **Strafing.** The character faces the camera's yaw (`bUseControllerRotationYaw` on, Orient Rotation to Movement off) and moves forward, backward, left and right. The Third Person template only runs forward, so the strafe set is extra work.
- **Dashes and short bursts** are gameplay abilities that move the character with root-motion-source tasks (constant force, move-to-force, jump force). These run through the CMC's prediction.
- **Sustained special movement** (sliding, gliding, riding a rock) is a custom movement mode in a C++ subclass of the CMC.
- **Effects that change movement go through the CMC.** Add a move-speed attribute and movement tags, and override `GetMaxSpeed()` (and `GetMaxAcceleration()` where needed) in the CMC subclass to read them from the ability system. Never set `MaxWalkSpeed` on one machine only. For speed changes the player triggers, such as sprint or guard-walk, carry the state in a custom saved move so prediction stays exact.
- **Camera.** Spring Arm plus Camera with a shoulder offset and a shoulder-swap input. Trace along the camera's view line starting at the character's depth, not at the camera, or cover behind the character can turn a shot backwards. With no hit, aim at a point at maximum range.
- **Body blocking.** Decide it now. Two predicted players colliding at speed rubber-band. Simplest for version 1: character capsules ignore each other and dashes pass through opponents.

## Gameplay Ability System set-up

Each item is a common first-project trap.

- **Where it lives.** Ability System Component on the PlayerState, replication mode Mixed. Raise the PlayerState's net update frequency: the default is once per second, and Lyra uses 100.
- **Initialise on every machine.** Owner is the PlayerState, avatar is the Character. Call `InitAbilityActorInfo(PlayerState, Character)` on the server in `PossessedBy` and on every client in `OnRep_PlayerState`, for other players' characters too.
- **Attributes** in C++: Health, MaxHealth, Energy, MaxEnergy, UltimateCharge and MoveSpeed, plus a Damage meta-attribute that is not replicated. Replicate with `REPNOTIFY_Always`.
- **Abilities** are Instanced Per Actor with no replicated variables inside them. Pass data with target data, gameplay events or RPCs.
- **Tags that other players must see** come from Gameplay Effects. Loose tags replicate only if you ask for it.
- **Bots** use the same code path, so their AI controller sets `bWantsPlayerState = true`.
- **Between rounds and on death,** cancel abilities and remove effects and cues before the next Character becomes the avatar.
- **Gameplay Cues.** Keep one cue per hit and raise `net.MaxRPCPerNetUpdate` (default 2; Lyra uses 10), or extra cue executions in one network update are dropped silently.
- **Input to abilities.** Enhanced Input does not feed GAS on its own. Give each granted ability an input ID and call the component's `AbilityLocalInputPressed` and `AbilityLocalInputReleased` from each Input Action's events. A bridge that only calls `TryActivateAbility` never tells the server the button was released, which breaks charged attacks.
- **What is predicted.** Ability activation, application of effects made of modifiers and tags (so energy cost and the start of a cooldown), cues and montages. Not predicted: removal of effects, periodic ticks such as burn, and executions, so damage is server-only.
- **Consequences.** A cooldown ends about one round trip late on the client, so gate light and heavy attacks by the ability being active and keep cooldown effects for specials and the ultimate. Use Local Predicted for moves the player triggers, and Server Initiated or Server Only for hit reactions and anything the server decides.
- **Input buffering.** GAS does not buffer input. Remember the last attack, guard or dash press for about 150 to 200 ms and retry when the blocking tag clears. Mark cancel windows in each montage with notify states.

## Aim and projectiles

- **Aim data.** The server has only an approximate, slightly late copy of a remote player's camera, so the owning client decides the aim and sends muzzle position and aim direction as GAS target data. The server checks that the muzzle is close to where it has the character, that the direction is plausible for the view rotation it holds, and that the data is not early. Lyra's own check is a stub, so this validation is yours to write.
- **Collision.** The collision sphere is the actor's root component, set to Query Only. The Projectile Movement Component sweeps its root on every move, so fast shots do not tunnel. Use object channels Projectile and ElementWall. Ignore the owner, and filter team-mates in the hit handler because channels cannot express teams.
- **Replication.** Straight and ballistic shots replicate the spawn (origin, direction, speed) and each machine flies them locally; only changes of course are replicated. Homing or steered shots keep movement replication on.
- **Hiding latency.** Left alone, a projectile appears on the shooter's own screen about one full round trip after the release frame, whatever its speed. The owning client spawns a local cosmetic twin at release. The server spawns the real projectile and advances it by the shooter's one-way latency, capped at about 60 to 75 ms. The real one is hidden for the shooter, or the twin snaps onto it. The twin never deals damage.
- **Cost.** GAS does not predict actor spawning, so this is custom C++ written once as a projectile base class: about one to two weeks for an experienced network programmer. The first prototype may skip it; the vertical slice should not.
- **Barrages** are one actor that sweeps several points, not many replicated actors.
- **Pooling.** Use Niagara's built-in pooling and pool the cosmetic twins first. Do not pool replicated projectiles in version 1.

## Close-range hits and the server pose

- **The problem.** A Character's mesh advances its animation but refreshes bone positions only while it is drawn. That is never on a dedicated server, and on a listen server only while the host can see that character. Socket-based spawn points and sweeps therefore fail intermittently.
- **Recommended.** Each move lists its hit shapes as spheres or capsules relative to the attacker's capsule (offset, size, start time, end time), shown in a debug view. No bones are needed.
- **Simple alternative.** On the server, set the mesh's Visibility Based Anim Tick Option to Always Tick Pose and Refresh Bones. The extra cost is small with six characters or fewer.
- **Sweeping.** Sweep each shape when the window opens, on every tick and when it closes, so a window shorter than one server tick still registers. Record each target once. The target's capsule is the hurtbox.
- **Notifies carry no state.** A notify is one object shared by every character playing that montage. Have it only send gameplay events, and keep sweep state in the ability or a combat component.
- **Notifies are tick-accurate, not frame-exact.** Allow a tick or two of tolerance and avoid timing windows tighter than about 100 ms.

## Latency policy

Decide these before building combat. The numbers are starting values to tune in playtests.

- **Close-range hits.** The attacker's own client runs the sweep and reports hits to the server as target data. The server confirms each one: the ability is active and inside its hit window, the target is within reach plus a tolerance, it was not already hit by this swing, and there is line of sight. This favours the attacker by up to the latency cap.
- **Projectiles** are resolved on the server in server time and never rewound.
- **Guard, parry and dodge** are decided on the server. A reaction that was on time on the defender's screen reaches the server a full round trip late, so version 1 uses generous parry windows of about 250 to 300 ms and no compensation.
- **Cap and visibility.** Compensate up to about 150 ms round trip and no further. Show ping in the lobby and the HUD.
- **Listen servers.** The host needs no compensation and always acts on the true state. That advantage is acceptable for friendly play, not for ranked.
- Everything a client reports (aim, hits, timing) is a claim to be checked.

## Knockback, hit-stun and hit-stop

- **Pushback** (most hits) is a fixed distance over a fixed time, from a root-motion source run by a hit-reaction ability that every character owns. The server triggers it with a gameplay event carrying direction, strength and duration. Its Net Execution Policy is Server Initiated, so the server and the victim's own client run the same source. Designers tune centimetres and seconds.
- **Launch** (pop-ups, ring-outs, ultimates) is a ballistic arc from `LaunchCharacter` on the server with both override flags set. Always include vertical lift: a flat launch on the ground lands at once and friction stops it within a few frames. While the launch tag is present, air control and falling braking are zero.
- **Being hit is never predicted.** The victim's client starts moving only when the server's message arrives, so a small snap on the victim's own screen at high ping is expected.
- **Hit-stun must stop movement as well as abilities.** The stun effect cancels the victim's active abilities and blocks activation by tag, and the CMC subclass reads the same tag: `GetMaxAcceleration` and `GetMaxSpeed` return zero and `CanAttemptJump` returns false. Jump is not an ability by default, so a tag that only blocks abilities leaves a stunned player free to walk and jump.
- **Write down** whether a new knockback replaces or adds to one in progress, what happens at a wall, whether guard shortens it, and which moves have armour.
- **Hit-stop** is cosmetic and local. When the hit cue arrives, each client saves a pose snapshot of the attacker's and the victim's mesh, has the Animation Blueprint show it for 0.05 to 0.10 seconds, then blends back over a frame or two. The montage underneath keeps running, so notifies, hit windows, root motion and replication stay in step with the server. Do not pause or slow ability montages, and do not use time dilation on any machine.
- **Hit reactions.** Additive flinch animations chosen by hit direction for light hits, and short montages for heavy hits, deliver most of the feel. Physics-driven secondary motion is optional, purely cosmetic and never run on a dedicated server.
- **Knockout ragdoll** starts on each client from the replicated knocked-out state. It is never replicated, so anything gameplay-related, such as the camera target or respawn, reads the capsule.

## Walls and solid objects

- **Placement** is checked on the server: range, ground slope, and the wall's final volume must not overlap a character capsule. Never let a blocking wall simply appear inside a capsule; the engine pushes the character out in an arbitrary direction, at a different moment on each machine.
- **Rising walls and ridden rocks** follow a curve of time since their replicated spawn time, worked out the same way on every machine. Their movement is not replicated. Blocking collision switches on at a fixed point of that curve.
- **Breakable walls, gameplay half (server):** one simple blocking shape separate from the visible mesh, health, and a replicated state (Rising, Intact, Broken) with the break's hit point and direction. Clients react to the state change, so a missed one-off message cannot leave anyone with the wrong wall.
- **Breakable walls, cosmetic half (each client):** the intact wall is an ordinary static mesh. On Broken it is hidden and replaced by Niagara mesh-particle debris with no rigid bodies (the default), or by a Geometry Collection of 20 to 40 pieces for ultimates. Cap live debris and leave Geometry Collection replication off.
- **Fracturing.** Use Unreal's Fracture Mode. Blender's Cell Fracture is no longer bundled with Blender; it is a separately installed extension.
- **Camera.** Projectiles and debris ignore the camera boom's collision probe. Decide whether an element wall between camera and player pushes the camera in or fades out.

## Match flow, UI and first-time players

- **Match flow:** waiting for players, element select, countdown, round, round end, match end, rematch. In version 1 these are all states inside the arena map, so no map travel happens while players are connected.
- **A client drops:** in the 1v1 alpha the match ends and the remaining player wins. A grace period and rejoin come with team modes and ranked play.
- **The host drops:** everyone returns to the menu with a clear message and the match is void. Build this host-left flow; do not attempt host migration.
- **Idle players:** a player idle in element select gets a default pick, and a player idle during a round is treated as a disconnect.
- **UI.** UMG with the CommonUI plugin, which gives building blocks, not finished menus. Set the Game Viewport Client Class to `CommonGameViewportClient`, turn on Enhanced Input support in the Common Input settings, and build every screen as an Activatable Widget on a widget stack.
- **Key rebinding.** Enhanced Input stores and applies remapped keys but has no rebinding screen. Turn on Enable User Settings, mark each mapping as player-mappable, and build a screen on `UEnhancedInputUserSettings`. As an estimate, menus, settings and rebinding with full gamepad navigation take two to three weeks.
- **Training room** with a bot and a move list showing each move's input and cost, built in the vertical slice. A guided first session of about five minutes follows in the alpha milestone.
- **Settings:** resolution, window mode, quality presets, frame-rate cap, field of view, sensitivity, invert Y, separate volume sliders, rebinding, and hold or toggle for guard.
- **Accessibility:** team and danger colours that survive the common colour-vision deficiencies and are backed by a shape or outline cue; sliders that take camera shake and hit flash down to zero; no full-screen flash faster than three times a second.
- **Localisation from the first widget:** all player-facing text in FText or String Tables, and no text baked into textures. English only at alpha is fine.
- **Ping** for every player is shown in the lobby and in the match.

## Bots

Bots use StateTree plus the Environment Query System for positioning. They run on the server only and use the same abilities as players through the ability system. Simple rules by distance, with adjustable reaction time and aim error, are enough. Bots are also the fastest way to test abilities alone, and they fill empty slots when few players are online.

## Rendering baseline for the minimum PC

Set these in week one, before any art is lit.

- **Turn off the heavy defaults.** In Project Settings, Rendering: Dynamic Global Illumination Method to None, Reflection Method to Screen Space or None, Shadow Map Method to Shadow Maps. No Nanite on the arena kit or characters; use ordinary LODs.
- **Lighting, choose one.** Baked: Allow Static Lighting on, static lights plus one Stationary directional light, lightmaps for the arena, and a lightmap UV channel on every arena mesh. Or no baking: one movable directional light with short cascaded shadows, a Sky Light and unshadowed fill lights.
- **Anti-aliasing.** TAA or FXAA on the lowest preset, with TSR and upscalers as higher options.
- **Frame budget.** 16.6 ms on the minimum PC in the worst-case scene, with about 12 ms GPU and 8 ms game thread as targets. Measure in a packaged Development build, never in the editor, with `stat unit`, `stat gpu` and Unreal Insights.
- **Drivers.** NVIDIA ended Game Ready drivers for the GTX 10 series in October 2025, so test on the last driver.

## Effects

- **Two layers per effect.** The gameplay layer (a solid core that matches the hit shape, the team colour, the wind-up tell, the ground marker) is identical on all settings and is never culled or scaled. The decoration layer (sparks, smoke, distortion, refraction, lights, debris) may scale down to nothing.
- **Do not let distortion or refraction carry an element.** Unreal's stock Low and Medium effects settings turn that pass off, and competitive players run Low. Give wind effects visible streak and ring meshes, and water effects foam, rim and solid shapes.
- **Budget.** Build effects mostly from opaque or masked meshes with erosion and panning textures. Effect materials are Unlit. At most one small, unshadowed light per effect, and none on basic attacks. No effect covers more than about a third of the screen with translucency for more than a few frames.
- **Fluids.** Real-time 3D fluid simulation is too expensive here. Bake it: simulate on a developer machine and write a flipbook with the Niagara Baker, or render a sequence from Blender's Mantaflow. Much stylised fire and water needs no simulation at all.
- **Acceptance test.** The worst-case scene (every player's largest effect at once, camera close) stays inside the frame budget on the minimum PC, checked with the Shader Complexity and Quad Overdraw view modes.

## No first-use hitches

- Everything an element needs (montages, Niagara systems, sounds, cue notifies, projectile and wall classes) is listed in that element's data asset and loaded during element select.
- Before the round starts, prime the Niagara pools and spawn each of the match's effects once in view, covered by the intro screen.
- Keep PSO precaching on. From the vertical slice onward, test a packaged build with the driver's shader cache cleared.
- Use a few master materials with many instances to keep the number of shader variants down.

## Audio

- Use MetaSounds for new sounds. Per move: cast, travel loop, impact and an element layer.
- Give each category its own Sound Concurrency asset, so that a wind-up tell is never the voice that gets dropped. An opponent's tell outranks your own impact.
- Put a limiter on the master submix, and trigger sounds from the same Gameplay Cue as the effect so a predicted local cast is not played twice.

## Dedicated servers

- Packaging a server executable needs a source build of the engine and a server target file. The 5.9 engine source is readable at github.com/UnrealEngine/UnrealEngine under the Unreal Engine EULA; earlier versions need an Epic account linked to GitHub.
- Only the build machine and the network programmer need the source engine. Package the client and the server from that same source build so their network versions match.
- Allow well over 100 GB of disk and a first compile of one to several hours. Linux servers need Epic's cross-compile toolchain.
- In the server config, set `NetServerMaxTickRate=60` (default 30) and enable the CMC's movement time-discrepancy detection, which is off by default.

## Cheating, stated honestly

- A dedicated server makes health, damage, cooldowns, energy and movement authoritative. It does not stop client-side automation such as auto-parry or aim scripts, and it trusts whatever you let clients report.
- Easy Anti-Cheat is free through Epic Online Services and works for Steam games. Integration is real work: the game starts through the anti-cheat launcher, each build needs integrity files, and Linux and Steam Deck support must be switched on.
- In a player-hosted match there is no trusted server.
- Add a player report button, keep server-side match statistics and be ready to ban by hand. Anti-cheat is not needed for friends-only play or closed playtests.

---

Part of the build plan: [Plan](01-plan.md) · [Engineering notes](02-engineering-notes.md) · [Animation pipeline](03-animation-pipeline.md) · [Online, release and legal](04-online-release-legal.md) · [Review findings](appendix-review-findings.md)
