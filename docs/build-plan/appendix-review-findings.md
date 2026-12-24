# Appendix: review findings

As of 24 December 2026. A first draft of the build plan was read by five reviewers, one per subject, and a second pass tried to refute each proposed correction. All 77 findings were upheld in full or in part. The wording below is the checked wording; the plan files already carry most of it in shorter form.

Section numbers such as "4.3" refer to that first draft, kept in [archive/first-draft.md](archive/first-draft.md). Facts dated after mid-2026 were read through web search, so re-check versions, prices and store rules before relying on them.

## Unreal Engine gameplay framework

Through the engine-framework lens the draft's big calls are right and survive Unreal Engine 5.9 (released 10 December 2026): Character Movement Component over Mover (still Experimental in 5.9.0), GAS on the PlayerState in Mixed mode, the Third Person template with Lyra as reference, the default replication system rather than Iris (Beta, opt-in), and a source build to package dedicated servers. What it lacks is version currency (no named engine version; 5.9 made the engine source a public GitHub repository) and the set-up detail where first-time GAS and multiplayer teams lose weeks: initialising the ASC on both sides, the PlayerState's once-per-second default update rate, the Enhanced Input-to-ability bridge, client aim sent as target data, cooldown ends not being predicted, and a movement-speed path through the CMC. The one change that matters most: test every feature in both editor net modes from the first week — Play As Client runs a dedicated server with no source build — instead of discovering dedicated-server behaviour at milestone 5. Closely tied to it, the authority must not read hit and spawn positions from the skeleton: a Character's bones are refreshed only when rendered by default, so the draft's socket-based hit sweeps fail on a dedicated server and for off-screen fighters on a listen-server host. Two things I could not settle from primary sources: whether the Game Animation Sample has a 5.9 build (the latest announced update is 5.8), and Unreal Engine 6 timing (secondary reports only).

### engine-1 (high, upheld)

*About:* 4.7 Networking; 9 Milestones (2 and 5)

- **Two net modes from the first week.** Version 1 ships player-hosted, but every feature is tested in both editor net modes: Play As Listen Server and Play As Client. In Play As Client the editor starts a dedicated server behind the scenes, so no source build is needed. Use at least two players with network emulation on: the built-in Average profile (60–120 ms ping, 1% loss) for everyday work, and Bad (200–400 ms, 5% loss) as a stress test before calling anything finished.
- **Definition of done for a gameplay feature:** it works for (a) the listen-server host, (b) a remote client of that host and (c) a client of a dedicated server. "Works on the host" alone is not done.
- Once a week, switch off Run Under One Process so the server and each player run as separate processes; single-process play hides some problems (for example, a dedicated server is held to its real 30 Hz tick only when it runs as its own process).
- A source build of the engine is needed only to package a dedicated-server executable (milestone 5), not to develop and test against one.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Editor/UnrealEd/Classes/Settings/LevelEditorPlaySettings.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Editor/UnrealEd/Classes/Settings/LevelEditorPlayNetworkEmulationSettings.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Config/BaseEngine.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/GameEngine.cpp>

### engine-2 (high, upheld)

*About:* 4.3 Attacks; 5 (steps 5 and 6)

- **The authority must not depend on rendered animation.** By default a Character's mesh refreshes its bones only when it is rendered, so hand and foot sockets are stale on a dedicated server, and on a listen-server host for any fighter that is off-screen. Minimum fix: set each fighter's mesh to `EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones` (affordable for 2–6 characters).
- **Recommended for a competitive game:** take timing and geometry from move data, not from bones. The server runs each move's startup, active and recovery times on its own clock (ability tasks such as WaitDelay). Projectiles leave from a fixed muzzle offset relative to the capsule, along the aim direction. Close-range hits use hit volumes defined relative to the capsule (offset, radius and active window in the move's data), swept on the server during the active window. Animation notifies and sockets drive effects, sound and the local cosmetic projectile only.
- Set `NetServerMaxTickRate=60` for dedicated servers (default 30), write move timings in seconds rather than frames, and sweep at the start and end of a hit window as well as on each tick, so a short window can never be skipped.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/Character.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Classes/Components/SkinnedMeshComponent.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Config/BaseEngine.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/GameEngine.cpp>

### engine-3 (medium, upheld)

*About:* 4.1 Character, movement and camera

- **Movement framework: the Character Movement Component — decided.** Do not use Mover for this project. In Unreal Engine 5.9 it is still Experimental (Epic's own README: "Many features are incomplete or missing. APIs and data formats are subject to change at any time"), and the GAS root-motion tasks, Lyra and the Third Person template all assume the CMC. Reconsider Mover only for a later project, once Epic marks it at least Beta.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Experimental/Mover/Mover.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Experimental/Mover/README.md>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Public/Abilities/Tasks/AbilityTask_ApplyRootMotion_Base.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Character/LyraCharacter.cpp>, <https://dev.epicgames.com/documentation/unreal-engine/upgrade-to-mover-plugin-5-9-in-unreal-engine>, <https://forums.unrealengine.com/t/any-roadmap-updates-on-mover/2833898>

### engine-4 (medium, partly upheld)

*About:* 8 Team, tools and costs (Tools); 3 Decisions

**Engine version (decide in pre-production, then pin it).** On 24 December 2026 the newest release is Unreal Engine 5.9.0 (released 10 December 2026, no hotfix yet). The previous line, 5.8, has had four hotfixes; the latest is 5.8.4 (October 2026). Start on 5.8.4. Move once to 5.9.x after its first hotfix, and after checking that every Fab asset and plugin you rely on lists 5.9; make that move before the vertical slice. 5.9 comes with a new licence agreement (EULA, 10 December 2026), so read it before you install it. After the vertical slice, take hotfixes only. Everyone, and the build machine, runs exactly the same version. Never build on Preview releases. Upgrades are one-way (assets saved in a newer version do not open in an older one), so upgrade on a branch. Unreal Engine 6 is not a factor for this project: Epic's stated target is early access in late 2027, with the full release 12 to 18 months after that.

Sources: <https://github.com/UnrealEngine/UnrealEngine/tags>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Build/Build.version>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/README.md>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/LICENSE.md>, <https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274>, <https://forums.unrealengine.com/t/5-8-4-hotfix-released/2842775>

### engine-5 (medium, partly upheld)

*About:* 4.2 Combat framework: the Gameplay Ability System

Add under 4.2 (each item is a common first-project trap):
- **Initialise the ASC on every machine.** Owner = PlayerState, avatar = Character. Call `InitAbilityActorInfo(PlayerState, Character)` on the server in the Character's `PossessedBy` and on every client in the Character's `OnRep_PlayerState` — for other players' characters too, not only the locally controlled one. PlayerState and Character both implement `IAbilitySystemInterface`.
- **Raise the PlayerState's net update frequency.** The engine default is once per second; Lyra sets 100.
- **Attributes:** replicate with `REPNOTIFY_Always` and call `GAMEPLAYATTRIBUTE_REPNOTIFY` in each OnRep; do not replicate the Damage meta-attribute.
- **Bots** use the same code path, so their AI controller sets `bWantsPlayerState = true` (as Lyra's bot controller does).
- **Abilities:** Instanced Per Actor; no replicated variables inside abilities (deprecated since 5.5) — pass data with target data, gameplay events or RPCs.
- **Tags that other players must see** come from Gameplay Effects; loose tags replicate only if you ask for it (the replication-state argument of `AddLooseGameplayTag`).
- **Between rounds and on death,** cancel abilities and remove effects and cues before the next Character becomes the avatar (see `ULyraPawnExtensionComponent::UninitializeAbilitySystem`).
- **Gameplay Cues:** keep one cue per hit and raise `net.MaxRPCPerNetUpdate` (default 2; Lyra uses 10); otherwise more than two cue executions from the same fighter in one network update are silently dropped.
- **Project set-up:** enable the Gameplay Abilities plugin; add `GameplayAbilities`, `GameplayTags` and `GameplayTasks` to the module's Build.cs.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/PlayerState.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Player/LyraPlayerState.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/README.md>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Player/LyraPlayerBotController.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Character/LyraPawnExtensionComponent.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Private/DataReplication.cpp>

### engine-6 (medium, partly upheld)

*About:* 4.1 (Input); 4.2 (ability tasks)

- **Input to abilities.** Enhanced Input does not feed GAS on its own, and the ASC's built-in `BindAbilityActivationToInputComponent` only understands the old input system, so write a small bridge. Simplest: give each granted ability an input ID and, from each Input Action's pressed and released events, call the ASC's `AbilityLocalInputPressed(InputID)` and `AbilityLocalInputReleased(InputID)` (`PressInputID` / `ReleaseInputID` in Blueprint). These engine functions activate the ability and raise the input events that `WaitInputPress` and `WaitInputRelease` forward to the server, so charged attacks also work for remote clients. Lyra's `ULyraAbilitySystemComponent` shows a more flexible tag-based version; if you copy it, keep its `InvokeReplicatedEvent` calls. A bridge that only calls `TryActivateAbility` never tells the ability, or the server, that the button was released.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Public/AbilitySystemComponent.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Private/AbilitySystemComponent_Abilities.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Public/Abilities/Tasks/AbilityTask_WaitInputRelease.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Private/Abilities/Tasks/AbilityTask_WaitInputRelease.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/AbilitySystem/LyraAbilitySystemComponent.cpp>, <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>

### engine-7 (medium, upheld)

*About:* 4.1 (camera and aim); 4.3; 5 (step 5)

- **Aim data.** The server has only an approximate, slightly late copy of a remote player's camera, so the owning client decides the aim. At release, the client traces from its camera to get the aim point and sends muzzle position and aim direction to the server as GAS target data under the ability's prediction key (pattern: Lyra's `LyraGameplayAbility_RangedWeapon` — `CallServerSetReplicatedTargetData` on the client, `AbilityTargetDataSetDelegate` on the server). The server spawns the projectile once its own startup timer has elapsed and the data has arrived, after checking that the muzzle is within a small distance of where it has the character, that the direction is plausible for the view rotation it holds (allow for the camera-to-hand offset at close range), and that the data is not early. Lyra's own check is a stub, so this validation is yours to write. If nothing arrives within a short grace period, the server fires along the view rotation it holds or cancels the move.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Weapons/LyraGameplayAbility_RangedWeapon.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Source/Runtime/Engine/Classes/Camera/PlayerCameraManager.h>, <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>

### engine-8 (medium, upheld)

*About:* 4.2 Combat framework; 4.7 Networking (Prediction)

- GAS predicts on the owning client: ability activation, triggered events, application of Gameplay Effects made of attribute modifiers and tags (so energy cost and the start of a cooldown), Gameplay Cues and montages; movement is predicted by the CMC. It does not predict: removal of effects, periodic ticks (burn, regeneration) or Executions (so damage is server-only, as intended).
- Consequences: (1) light and heavy attack recovery is not a cooldown effect — a cooldown ends about one round trip late on the client, so attack speed would depend on ping; gate those moves by the ability being active (tags and move duration) and keep cooldown effects for specials and the ultimate. (2) The HUD shows replicated energy; regeneration is not predicted. (3) Net Execution Policy: Local Predicted for moves the player triggers; Server Initiated or Server Only for hit reactions, knockback and anything the server decides.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Public/GameplayPrediction.h>, <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>

### engine-9 (medium, upheld)

*About:* 4.2 Combat framework; 4.1 (movement)

- **Movement-changing effects go through the CMC.** Add a MoveSpeed (or speed-multiplier) attribute and movement tags, and in the CMC subclass override `GetMaxSpeed()` (and `GetMaxAcceleration()` / `GetDeltaRotation()` where needed) to read them from the ASC — Lyra's `ULyraCharacterMovementComponent::GetMaxSpeed` returns 0 while a movement-stopped tag is present. Never set `MaxWalkSpeed` on one machine only. A slow applied by the server reaches the victim's client slightly later, so one small correction at its start and end is expected. For speed changes the player triggers (sprint, guard-walk), carry the state in a custom saved move (`FSavedMove_Character`) so prediction stays exact.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/Character/LyraCharacterMovementComponent.cpp>, <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>

### engine-10 (medium, upheld)

*About:* 4.7 Networking (dedicated servers); 8 (Accounts)

**Dedicated servers for ranked play.** Fair and cheat-resistant, but they cost money to run. Packaging a server executable needs a source build of the engine (Launcher builds contain no server targets) and a `<Project>Server.Target.cs`. From 5.9 the source is public at github.com/UnrealEngine/UnrealEngine (branch `release`), still under the Unreal Engine EULA; for 5.8 and earlier it needs an Epic account linked to GitHub. Only the build machine and the network programmer need the source engine, at exactly the team's engine version; everyone else keeps the Launcher editor. Package the client and the server from that same source build so their network versions match. Allow well over 100 GB of disk and a first compile of one to several hours; Linux servers need Epic's cross-compile toolchain. In the server config, enable the CMC's movement time-discrepancy detection and resolution (`bMovementTimeDiscrepancyDetection` and `bMovementTimeDiscrepancyResolution` under `[/Script/Engine.GameNetworkManager]`, both off by default) so a sped-up client clock cannot move or animate faster, and set `NetServerMaxTickRate=60` (default 30).

**Accounts:** Epic Games account (Launcher, Fab, Epic Online Services developer portal) and Steamworks. No account is needed to read the 5.9 engine source.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Build/InstalledEngineBuild.xml>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Config/BaseGame.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Config/BaseEngine.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/README.md>, <https://github.com/UnrealEngine/UnrealEngine>, <https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274>

### engine-11 (medium, upheld)

*About:* 3 Decisions (item 5, Base project)

**Base project.** Create the project from the **C++** Third Person template, base variant. Do not build on its Combat variant: that melee code is single-player, not replicated and does not use GAS — read it for ideas only. Enable the Gameplay Abilities plugin and add GAS yourselves. Use Lyra as a reference by reading these files, in this order: `LyraPlayerState.cpp` (ASC on the PlayerState, Mixed mode, net update frequency), `LyraPawnExtensionComponent.cpp` (initialising and clearing the ASC for a pawn), `LyraAbilitySystemComponent.cpp` (input routed to abilities by tag), `LyraGameplayAbility_RangedWeapon.cpp` (client aim sent as target data), `LyraDamageExecution.cpp` with `LyraHealthSet` (damage through a meta-attribute), `LyraCharacterMovementComponent.cpp` (CMC reading GAS tags), `LyraPlayerBotController.cpp` (bots with a PlayerState). Lyra's stand-alone plugins (CommonGame, CommonUser, GameSettings, GameplayMessageRouter) can be copied into your project, together with the plugins they depend on, without adopting the rest of Lyra. Building directly on Lyra saves work only if someone on the team already understands it.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/Config/TemplateDefs.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/Source/TP_ThirdPerson/Variant_Combat/CombatCharacter.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/Source/TP_ThirdPerson/TP_ThirdPerson.Build.cs>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Plugins/CommonGame/CommonGame.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/AbilitySystem/Executions/LyraDamageExecution.cpp>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Source/LyraGame/AbilitySystem/Attributes/LyraHealthSet.cpp>

### engine-12 (medium, partly upheld)

*About:* 9 Milestones (milestone 2)

**1b. Framework spike, 3 to 4 weeks** (skip only if the programmer has shipped GAS multiplayer before). One deliverable, tested in Play As Client with network emulation on (Average, then Bad): one Local Predicted attack with an energy cost, a root-motion dash, one projectile aimed with client target data, one slow effect and one bot. If the spike overruns badly, re-plan the later milestones before going on.
**2. Networked combat prototype, a further 4 to 6 weeks.** One character, one element, light and heavy attack, guard, dash, one arena, two players in both net modes, placeholder animation. For a team new to GAS and Unreal networking that makes 7 to 10 weeks from the end of pre-production, not 4 to 6; add the difference to the overall total. These are planning estimates, not measured figures.

### engine-13 (low, upheld)

*About:* 8 Team, tools and costs (Free learning material)

**Free learning material from Epic (use the copy that matches your engine version):**
- *Lyra Starter Game* — GAS on the PlayerState, input routed to abilities, teams, bots, CommonUI. Get the full project through the Epic Games Launcher (Fab). From 5.9 its source can also be read in the public engine repository under `Samples/Games/Lyra` (content folders not included).
- *Game Animation Sample Project* — Motion Matching with more than 500 locomotion animations, free on Fab. Epic's latest announced update is for 5.8 (August 2026), so check the Fab listing before using it with 5.9. Use its Character Movement Component character and ignore its experimental Mover-based pawns.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/README.md>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Experimental/Mover/README.md>, <https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8>, <https://github.com/UnrealEngine/UnrealEngine/tree/release/Samples>

### engine-14 (low, upheld)

*About:* 4.1 (Input); 4.8 Match framework and UI

- **UI.** UMG with the CommonUI plugin, which gives building blocks, not finished menus: enable the plugin, set the Game Viewport Client Class to `CommonGameViewportClient`, turn on Enable Enhanced Input Support in the Common Input settings (off by default), and build every screen as an Activatable Widget on a widget stack. Write a small layer manager (HUD, menu, modal) or copy Lyra's CommonGame plugin; write the settings screens or adapt Lyra's GameSettings plugin.
- **Key rebinding.** Enhanced Input stores and applies remapped keys but has no rebinding screen. In Project Settings, Enhanced Input, turn on Enable User Settings; mark each mapping as player-mappable; register each mapping context with the user settings; build a rebinding screen that calls `MapPlayerKey` and `SaveSettings` on `UEnhancedInputUserSettings`.
- Budget roughly two to three weeks for menus, settings and rebinding with full gamepad navigation (an estimate).

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/CommonUI/CommonUI.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/CommonUI/Source/CommonUI/Public/CommonGameViewportClient.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/CommonUI/Source/CommonInput/Public/CommonInputSettings.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/EnhancedInput/Source/EnhancedInput/Public/EnhancedInputDeveloperSettings.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/EnhancedInput/Source/EnhancedInput/Public/UserSettings/EnhancedInputUserSettings.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/EnhancedInput/Source/EnhancedInput/Public/EnhancedInputSubsystemInterface.h>

### engine-15 (low, upheld)

*About:* 4.7 Networking

- Unreal's default replication system with the server as authority. Do not enable Iris: in 5.9 it is Beta and off by default, and it is aimed at large player and actor counts that this game does not have. Ignore the Iris sections in Lyra's config files.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Experimental/Iris/Iris.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Samples/Games/Lyra/Config/DefaultEngine.ini>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Config/BaseEngine.ini>, <https://dev.epicgames.com/documentation/unreal-engine/introduction-to-iris-in-unreal-engine>, <https://forums.unrealengine.com/t/5-7-iris-strategy/2699685.md>, <https://forums.unrealengine.com/t/unreal-engine-5-7-released/2673913>

### engine-16 (low, upheld)

*About:* 4.9 Bots and arenas

- Bots with StateTree plus the Environment Query System for positioning (the Third Person template's Combat variant is a current Epic example of this pairing). Bots run on the server only and use the same abilities as players through the ASC. Simple rules by distance, with adjustable reaction time and aim error. Bots are also the fastest way to test abilities alone.

Sources: <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/StateTree/StateTree.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Engine/Plugins/Runtime/GameplayStateTree/GameplayStateTree.uplugin>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/Source/TP_ThirdPerson/Variant_Combat/AI/CombatStateTreeUtility.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/Source/TP_ThirdPerson/Variant_Combat/AI/EnvQueryContext_Player.h>, <https://raw.githubusercontent.com/UnrealEngine/UnrealEngine/release/Templates/TP_ThirdPerson/TP_ThirdPerson.uproject>, <https://github.com/UnrealEngine/UnrealEngine/tree/release/Templates/TP_ThirdPerson/Source/TP_ThirdPerson/Variant_Combat/AI>

## Blender to Unreal animation pipeline and attack feel

Through the animation lens the draft's runtime design is sound and can stay: montages with notifies driven from abilities, root motion from montages only, an Animation Blueprint with layered blending and an aim offset, and cosmetic hit-stop. The weak part is the Blender-to-Unreal section. It treats a mannequin-compatible skeleton as effortless, treats Rigify as export-ready, and recommends "Epic's Send to Unreal", which Epic last released in 2023 and which now exists only as a lightly maintained community fork. It is also behind on 2026: Unreal Engine 5.9 (10 December) and Blender 5.3 (10 November) are current, Epic now ships a free markerless body-capture plugin, and the Unreal Animation Framework is still experimental. Several engine behaviours that decide whether attacks work and feel right online are missing: server bone refresh, vertical root motion being ignored, the 0.25-second default montage blend-in, aim pitch replication, and a hit-stop method that does not fight montage replication. The change that matters most is a pre-production pipeline proof: choose the skeleton route and rig tool, then export one mesh, one root-motion attack and one retargeted Epic clip and pass the five-point round-trip test before any production animation is made.

### animation-1 (high, upheld)

*About:* 7. Blender to Unreal pipeline (Rig)

- **Rig.** Build the control rig in Blender with Auto-Rig Pro (paid) or Rigify (free, bundled). They are not equivalent for game export. Auto-Rig Pro's game exporter writes a clean deform-only skeleton and has an Unreal preset (centimetre scale, root motion, optional mannequin bone names and axes; check its documentation for current option names); it is usually the lower-risk choice for a first project. A Rigify rig is an animation rig, not a game skeleton: its deform bones hang off mechanism bones, so the FBX option "Only Deform Bones" still exports mechanism bones and leaves broken chains, and its stretch and bendy-bone features do not carry over to Unreal. With Rigify, add a game-rig step: a separate deform-only skeleton with one clean parent-child hierarchy under a `root` bone, constrained to the Rigify rig and baked on export. Game Rig Tools (CGDive, pay-what-you-want) is the long-standing add-on for this; Rigify Exporter and Rig2U5 are newer alternatives. Test whichever you pick on your exact Blender and Unreal versions. Turn limb stretch off and keep bone scale at 1. Budget one to two weeks in pre-production for the first character's rig and a proven export, and freeze bone names and hierarchy before production animation starts: renaming or re-parenting a bone later means re-exporting every animation.

Sources: <https://raw.githubusercontent.com/blender/blender/main/scripts/addons_core/io_scene_fbx/__init__.py>, <https://raw.githubusercontent.com/blender/blender/main/scripts/addons_core/rigify/rigs/limbs/limb_rigs.py>, <https://raw.githubusercontent.com/blender/blender/main/scripts/addons_core/rigify/generate.py>, <https://superhivemarket.com/products/game-rig-tools-blender-addon-game-rigs>, <https://www.blenderkit.com/addons/ac766b5e-b730-4763-aba8-fe8f4bea7544>, <https://superhivemarket.com/products/rig2u5>

### animation-2 (medium, upheld)

*About:* 3. Decisions to make before writing code, item 6 (Skeleton); also section 7 (Rig)

6. **Skeleton.** Pick one of two routes in pre-production and prove it with a round-trip test before any production animation exists.
   (a) *Epic's skeleton.* Skin your character to the UE5 mannequin skeleton (`SK_Mannequin`: Manny and Quinn, used by the Third Person template and Lyra). Epic's template and Lyra animations and many Fab packs then play directly, and you can animate in the engine on the mannequin's Control Rig. The cost is in Blender: bones must keep Epic's exact names, hierarchy and orientations, which do not follow Blender's conventions. Start from the skeleton exported from Unreal, never rename or re-orient its bones, and drive it with a tool built for the job (Auto-Rig Pro's Unreal export, or the community-maintained UE to Rigify after testing it on your Blender version). Suits roughly human proportions.
   (b) *Your own skeleton.* Free proportions and Blender-native bones. Bring Epic's animations across with the IK Rig and IK Retargeter (set up automatically for common bipeds since UE 5.4) and bake them to new assets on your skeleton. Suits a stylised cast.
   Either way, the Game Animation Sample's animations are authored on the UEFN mannequin, a different skeleton from `SK_Mannequin`, so using them means a retarget.
   Round-trip test, all five must pass: Unreal shows the same bone count as Blender's deform skeleton; the root bone's scale is 1.0; a 1.8 m character measures 180 units; one Epic animation plays on your mesh without twisted limbs (directly on route a, retargeted on route b); a root-motion clip moves the capsule the authored distance.

Sources: <https://github.com/xavier150/Blender-For-UnrealEngine-Addons/wiki/UE-Bone-Structure-and-UE-Mannequin>, <https://forums.unrealengine.com/t/blender-to-ue-5-8-extra-root-bone-at-scale-100-is-renaming-the-armature-enough/2886290>, <https://github.com/poly-hammer/BlenderTools/releases>, <https://blenderartists.org/t/free-open-source-ue-to-rigify-blender-5-compatibility-repair/1655689>

### animation-3 (medium, upheld)

*About:* 7. Blender to Unreal pipeline (Add-ons)

- **Export add-ons.** "Send to Unreal" and "UE to Rigify" started as Epic's BlenderTools, but Epic's last release was in November 2023. They continue as a volunteer fork (poly-hammer/BlenderTools, not affiliated with Epic) whose latest release (November 2025) lists testing only on Blender 3.6/4.2 and UE 5.3/5.4, and which needs Unreal's legacy FBX importer switched back on from UE 5.5 (`Interchange.FeatureFlags.Import.FBX=False`). Do not plan around it without testing it on your exact Blender and Unreal versions. The actively maintained free option is "Blender for Unreal Engine" (xavier150, GPL-3.0): its December 2026 release lists Unreal 4.26 to 5.9, it added Blender 5.2 support in July 2026, and it rescales the rig to Unreal units and removes the extra armature root on export. Auto-Rig Pro's exporter does the same job for its own rigs. Whichever you use, keep a written manual FBX preset as a fallback and make export a one-click or scripted step so every animator produces identical files.

Sources: <https://github.com/EpicGames/BlenderTools/releases>, <https://github.com/poly-hammer/BlenderTools>, <https://github.com/poly-hammer/BlenderTools/releases>, <https://github.com/poly-hammer/BlenderTools/releases/tag/20250310000557>, <https://github.com/poly-hammer/BlenderTools/commits/main>, <https://github.com/xavier150/Blender-For-UnrealEngine-Addons/releases>

### animation-4 (medium, partly upheld)

*About:* 7. Blender to Unreal pipeline (Export pitfalls)

- **Export checklist** (manual FBX; an export add-on automates most of it).
  - *Units and the "Armature" name go together.* Unreal's importer drops a top-level node named `Armature` from Blender files, so the exported armature object must have exactly that name (Rigify calls its rig `rig` or `RIG-<name>`; rename it). That node also carries the metre-to-centimetre conversion, which is where scale-100 root bones and tiny animations come from. Either work in centimetres from day one (Scene > Units > Unit Scale 0.01, character about 180 units tall) or use an exporter that rescales the rig (Auto-Rig Pro, Blender for Unreal Engine). Do not patch scale with Unreal's import-scale setting.
  - *Transforms.* Armature and meshes at location 0, rotation 0, scale 1, applied before animating; applying scale afterwards does not rescale existing location keys.
  - *Root.* One real bone named `root` at the origin with no rotation, parent of all other bones. Key character travel on this bone, never on the armature object.
  - *FBX options that are wrong by default.* Add Leaf Bones off (default on). Only Deform Bones on (default off); it is clean only on a game skeleton and drops helper bones such as weapon or IK attach points unless they are marked Deform. Simplify 0 (default 1.0 thins keys). "NLA Strips" and "All Actions" are both on by default and export every action in the file: turn both off and export one action per file over its exact frame range, or let an add-on export per action. Leave "Apply Transform" off (Blender marks it as broken with armatures). Use the same bone-axis settings for every export.
  - *No bone-scale tricks.* No stretch, bendy bones or non-uniform scale keys: bendy-bone shapes are not exported, and Blender's bone-scale behaviour does not reproduce in Unreal.
  - *Frame rate.* Blender scenes default to 24 fps; set 30 or 60 before the first key and never change it.
  - *Unreal side.* Since UE 5.5, FBX imports through Interchange, so dialogs in older tutorials look different. Import the mesh once to create the Skeleton, then import every animation against that Skeleton without the mesh, and enable root motion on the clips that need it.
  - *Check every new rig* with the round-trip test in section 3.

Sources: <https://raw.githubusercontent.com/blender/blender/main/scripts/addons_core/io_scene_fbx/__init__.py>, <https://raw.githubusercontent.com/blender/blender/main/scripts/addons_core/rigify/generate.py>, <https://forums.unrealengine.com/t/blender-to-ue-5-8-extra-root-bone-at-scale-100-is-renaming-the-armature-enough/2886290>, <https://forums.unrealengine.com/t/solved-imported-animation-from-blender-are-really-tiny/413915>, <https://github.com/xavier150/Blender-For-UnrealEngine-Addons/wiki/Unit-Scale>, <https://github.com/xavier150/Blender-For-UnrealEngine-Addons/wiki/Skeleton-&-Root-bone>

### animation-5 (medium, upheld)

*About:* 4.3 Attacks (Projectiles, Close-range hits) and section 5 steps 4-5

Add to 4.3:
- **Server pose.** By default a Character's mesh advances its animation but refreshes bone and socket positions only when it was recently rendered (`VisibilityBasedAnimTickOption = AlwaysTickPose`). A dedicated server never renders, and a listen-server host does not render characters behind its camera, so socket positions there can be stale and socket-based spawn points and sweeps fail intermittently. Either set the character mesh to `AlwaysTickPoseAndRefreshBones` on the server (cheap for a handful of characters), or keep authoritative values pose-independent: spawn the server's projectile from a capsule-relative offset in the move's data (the hand socket is only for the visual on clients) and define melee shapes relative to the capsule and aim direction.
- **Notifies carry no state.** A notify or notify state is one object shared by every character playing that montage. Have it only send "window opened", "window closed" and "release" gameplay events to its owner. Keep the previous sweep position and the list of targets already hit in the ability or a combat component, and run the sweep only on the machine that decides hits (4.7).
- **Notifies are tick-accurate, not frame-exact.** They fire on the tick in which the montage passes them. A dedicated server ticks at 30 Hz by default and advances a remote player's animation as that player's movement updates arrive, so allow a tick or two of tolerance and avoid timing windows tighter than about 100 ms. Use Branching Point notifies where an event must be handled inside the montage update (combo jumps), and always clean up on the montage's interrupted and cancelled outputs.
In 4.5, change "notifies on exact frames" to "notifies placed on the frames that matter".

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/Source/GASDocumentation/Private/Characters/Heroes/GDHeroCharacter.cpp>

### animation-6 (medium, upheld)

*About:* 4.4 Hit resolution and game feel (Hit-stop)

- **Hit-stop** is cosmetic and local: on the hit cue each client holds the attacker's and the victim's pose for 0.05 to 0.12 seconds and adds a small mesh shake. Do not pause or re-rate the montage itself on clients, and do not use time dilation on networked characters: the ability system replicates montage position and play rate and re-applies them on other machines, and a stalled root-motion montage on the attacking client is snapped back by a movement correction. Two safe ways to hold a pose:
  1. *Pose hold* (works for every move): save a pose snapshot and have the Animation Blueprint show it for the hold, then blend back over a frame or two. The montage keeps advancing underneath, so notifies, root motion and replication are untouched.
  2. *Local slow-down*: set the mesh's `GlobalAnimRateScale` near zero, then restore it. It looks a little better because the swing resumes where it stopped, but that client's montage falls behind the server's by the hold time, so use it only for moves without root motion and keep the hold at or under about 0.1 seconds.
  If hit-stop should be a rule (recovery extended on hit, knockback starting after the freeze), make it server state instead: a short "HitStop" gameplay effect applied by the server, with the launch applied when it ends.

### animation-7 (medium, upheld)

*About:* 4.5 Animation system (root motion); also 4.1 dashes

- **Root motion.** Set the Animation Blueprint's Root Motion Mode to "Root Motion from Montages Only" and play root-motion montages through the ability (PlayMontageAndWait), so the owning client and the server both play them; the CMC keeps them in step and replicates the result.
- **Default rule.** Take gameplay displacement (dash distance, lunge reach, slam arc, knockback) from root-motion-source tasks or launch velocities driven by the move's data, with the animation authored in place, so designers can tune distance without a re-export. Use animation root motion only where foot contact must match the travel.
- **Vertical motion.** The CMC ignores the vertical part of animation root motion while Walking or Falling. For a jump-and-slam arc, either keep the root flat in the animation and drive the arc with a jump-force or move-to-force task, or have the ability switch the movement mode to Flying for the airborne part (on the server and the owning client, restored on every exit path).
- **Reaching the target.** To make a root-motion lunge reach or turn toward the aim point, use the Motion Warping plugin (check its status label for your engine version; set warp targets identically on the server and the owning client).
- A root-motion attack commits the whole body: play it in the full-body slot, not the upper-body layer.

### animation-8 (medium, upheld)

*About:* 4.5 Animation system (Aim Offset, Layered Blend Per Bone, locomotion)

- **Locomotion is strafing.** In an over-the-shoulder aiming game the character faces the camera's yaw (`bUseControllerRotationYaw` on, "Orient Rotation to Movement" off) and needs forward, backward, left and right movement in a 2D blend space. The Third Person template only runs forward and turns toward movement, so the strafe set is extra work: for the prototype, use or retarget the strafe animations from Lyra or the Game Animation Sample, and replace them later.
- **Aim Offset.** With the body turned to the camera it only has to cover pitch (three poses: up, level, down). Drive it from `GetBaseAimRotation()`, not from the controller: other players' controllers do not exist on your machine, and the engine replicates only their view pitch. Smooth the value; it arrives quantised.
- **Layered Blend Per Bone.** Blend from the first spine bone with "Mesh Space Rotation Blend" on, so the torso does not inherit hip sway. Use two montage slots: full-body for committed moves and anything with root motion, upper-body for casts the player can move during. Record the choice per move in the paper design (section 5, step 1).

### animation-9 (medium, partly upheld)

*About:* 5. How one attack is built (typical timings)

Store timings in the move data in seconds or milliseconds, not frames: Unreal's montages and notifies run on time, and frames are only a convenience for the animator. Starting values to tune by playtest (frames at 60 per second):
- Light attack: startup about 100 to 170 ms (6 to 10 frames), recovery about 200 to 300 ms. Too fast to react to, so keep its damage and knockback low.
- Heavy attack: startup about 330 to 670 ms (20 to 40 frames), with longer recovery. Anything close-range that the opponent is meant to block or parry on reaction needs roughly 400 ms or more of readable wind-up: a defender needs about 200 to 250 ms to react, plus the network delay between the two players. Projectile travel time adds to the defender's window, so ranged attacks can start faster.
Two settings decide whether these numbers survive in the engine. Montages blend in over 0.25 seconds by default, longer than a light attack's whole startup, so give attack montages a short blend-in (about 0.03 to 0.08 s). Start and end every attack near one shared combat-ready pose, so short blends look clean and moves can cancel into each other. Keep one authoring frame rate (30 or 60; Blender's default is 24); 60 gives finer control over fast attacks.

### animation-10 (medium, upheld)

*About:* 7. Blender to Unreal pipeline (Sources of motion)

- **Sources of motion.**
  - Hand keyframing, in Blender or on a Control Rig in Unreal, for attacks: readable game attacks rely on exaggerated anticipation and held poses that capture does not give you.
  - Video capture of your own performer. Epic's MetaHuman Animator Markerless Motion Capture plugin is free on Fab (commercial use included) and turns single-camera video into full-body animation on your own PC; the result can be retargeted to your skeleton. It arrived with UE 5.8 in June 2026 as Experimental and is labelled Beta in UE 5.9; current limits are one performer, a static camera and Windows only. Third-party services (Rokoko Vision, Move AI, DeepMotion and similar) are alternatives with their own prices and terms. Treat capture as a fast first pass for locomotion, reactions and blocking, and budget cleanup and retiming for every clip.
  - Mixamo for placeholders: free with an Adobe account and usable in a commercial game, but its files may not be redistributed on their own, and its skeleton has no root bone, so anything needing root motion must be retargeted onto your skeleton.
  - Epic's sample animation (Lyra, the Game Animation Sample) and Fab packs: Epic's samples may only be used in Unreal Engine projects; read each Fab listing's licence and target skeleton before it enters the project.

Sources: <https://www.cgchannel.com/2026/06/get-the-free-metahuman-animator-markerless-mocap-plugin/>, <https://digitalproduction.com/2026/06/23/metahuman-gets-markerless-mocap/>, <https://dev.epicgames.com/documentation/metahuman/metahuman-5-9-release-notes-in-unreal-engine>, <https://dev.epicgames.com/documentation/metahuman/metahuman-animation-from-mono-video-capture-in-unreal-engine>, <https://www.fab.com/listings/4095b8e0-3eff-44f1-acb4-cb40b99228b9>, <https://forums.unrealengine.com/t/metahuman-5-9-released/2880278>

### animation-11 (medium, upheld)

*About:* 7. Blender to Unreal pipeline (Sources of motion); ties to section 1

Add directly under "Sources of motion":
- **Whose footage.** Capture only performers you have filmed yourselves, with their written release, or footage you have licensed for this use. Do not feed gameplay footage of another game, film fight scenes or other people's videos into a capture tool, and do not key over another game's attacks frame by frame: that reproduces their animation and is the tracing ruled out in section 1. Studying several games for timing ranges and readability principles is fine; reproducing a specific move's poses and timing is not. Design each move from your own element concept and reference you shot yourselves.
- **Provenance sheet.** For every clip record the source, tool, performer and licence, so the team can answer store questionnaires and any later challenge accurately.

### animation-12 (medium, partly upheld)

*About:* 10. Main risks (Scope) and 9. Milestones

Add to section 10 (Scope):
- **Animation backlog.** Two lists, not one. Shared set, built once for every character: strafe locomotion, jump, double jump, fall and land, four dashes, guard in, loop, out and guard-hit, parry, flinches from four directions, heavy reactions, launched loop, knockdown, get-up, knockout, aim poses, select, win and lose; about 35 to 45 clips. Per element: light chain, heavy with charge start, loop and release, movement ability, two or three specials, ultimate; about 10 to 12 clips. Planning estimates, to adjust to your animator: two to four finished combat clips a week including revisions after playtests, so about a month per element, and roughly five to ten animator-months for four elements plus a hand-made shared set (about 75 to 95 clips). The milestone lengths in section 9 hold only if the shared set starts as retargeted Epic or licensed animation and is replaced gradually, and if the animator starts on day one of the prototype, not at the vertical slice.
Add to section 9, milestone 1: "Rig and export pipeline proven by the round-trip test in section 3 (one to two weeks; can overlap the paper work)."

### animation-13 (medium, partly upheld)

*About:* 4.5 Animation system (Locomotion / Motion Matching)

- Locomotion: blend spaces for the prototype. Decide by the end of the prototype milestone whether to adopt Motion Matching. It is production-ready and Epic's sample data is free for Unreal projects, but it replaces the locomotion part of the Animation Blueprint instead of adding to it, and its quality comes from a large, consistent motion-capture set. Epic's set is realistic movement authored on the UEFN mannequin (other characters receive it by retargeting), and a team with one animator is unlikely to author a comparable set in its own style. The main cost is data and rework, not memory or CPU. For a stylised cast, a hand-authored strafe set with orientation and stride warping, as in Lyra, is a legitimate final answer. Attacks stay montages either way. The sample was last updated for UE 5.8 (August 2026); check that it matches your engine version.

Sources: <https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8>, <https://www.arttechpost.com/blog/animgen-and-the-final-game-animation-sample-for-unreal-engine-5-8>, <https://www.unrealengine.com/tech-blog/explore-the-updates-to-the-game-animation-sample-project-in-ue-5-7>

### animation-14 (low, partly upheld)

*About:* 4.4 Hit resolution and game feel (Hit reactions)

- **Hit reactions.** Additive flinch animations for light hits (four directions) and short montages for heavy hits come first; they deliver most of the feel. Optionally blend a little simulated motion into the upper body with the Physical Animation Component (long-standing and simple) or the newer Physics Control plugin (check its status label for your engine version; pick one). Rules for both: purely cosmetic, never the source of a hit test or a socket position; never run it on a dedicated server; expect to hand-tune the Physics Asset. A knockout ragdoll is also client-side: the capsule stays the authoritative position.

Sources: <https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8>, <https://www.arttechpost.com/blog/animgen-and-the-final-game-animation-sample-for-unreal-engine-5-8>

### animation-15 (low, partly upheld)

*About:* 4.5 Animation system

Add to 4.5: "The Unreal Animation Framework (UAF) is Epic's planned successor to Animation Blueprints and features in the UE 5.9 release notes. It is still an Experimental plugin, and Epic staff advise against using it in projects yet (confirm the label for your engine version). Build on Animation Blueprints and montages; do not start on UAF."

Sources: <https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes>, <https://forums.unrealengine.com/t/knowledge-base-unreal-animation-framework-uaf-faq/2539385>, <https://forums.unrealengine.com/t/general-questions-on-uaf/2729521>, <https://www.unrealengine.com/tech-blog/explore-the-updates-to-the-game-animation-sample-project-in-ue-5-7>, <https://dev.epicgames.com/community/learning/knowledge-base/nWWx/unreal-engine-unreal-animation-framework-uaf-faq>, <https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274>

### animation-16 (low, upheld)

*About:* missing (belongs in 4.2 Combat framework and section 5 step 4)

- **Input buffering and cancel windows.** GAS does not buffer input: an activation attempted while a blocking tag is present fails and the press is lost. In the input layer, remember the last attack, guard or dash press for about 150 to 200 ms and retry when the blocking tag clears or a "combo window" event arrives. Mark cancel windows in each montage with notify states (for example, recovery cancellable into dash from a given point) and list them in the move's paper design. Tune the buffer per input: generous for attacks, short for guard.

### animation-17 (low, upheld)

*About:* 8. Team, tools and costs (Tools); also section 7

- **Versions.** Pin exact versions and move deliberately. As of 24 December 2026 the newest releases are Unreal Engine 5.9 (10 December 2026) and Blender 5.3 (10 November 2026), and export add-ons trail new releases. Choose the versions that your rig tool, export add-on and plugins explicitly list (UE 5.8.4 and Blender 5.2 LTS are reasonable fallbacks if 5.9 or 5.3 support is missing), keep the whole team on the same versions, and upgrade only between milestones after re-running the round-trip test. Older tutorials predate three changes: Blender 4.0 replaced bone layers with bone collections; Blender 4.4 introduced slotted Actions and Blender 5.0 changed the Action scripting API, which broke older add-ons; Unreal 5.5 made Interchange the default FBX importer, so older import dialogs and scripts differ.

Sources: <https://www.unrealengine.com/news/unreal-engine-5-9-is-now-available>, <https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274>, <https://projects.blender.org/blender/blender-developer-docs/raw/branch/main/docs/release_notes/5.3/index.md>, <https://phoronix.com/news/Blender-5.3-Released>, <https://github.com/xavier150/Blender-For-UnrealEngine-Addons/releases>, <https://github.com/poly-hammer/BlenderTools/releases>

## Gameplay physics, effects, audio and performance

Through this lens the draft's central rule holds: movement, projectiles and knockback should be kinematic and server-authoritative, Chaos should stay per-client and cosmetic, and fluids should be baked. What is missing is the engineering that makes the rule hold, and three gaps would each cost this team weeks. The change that matters most is to stop driving server-side hit detection and projectile origins from animated sockets: bones are not refreshed on a dedicated server, or on a listen server while the host is not drawing that character, so hit shapes and spawn offsets must be authored relative to the capsule; 1v1 listen-server testing mostly hides the fault until milestones 4-5. Next, set a minimum-PC rendering baseline in week 1 (the 5.9 Third Person template ships with Lumen and Virtual Shadow Maps on and static lighting disallowed, so 'prefer baked lighting' cannot be followed as written), and choose a knockback model, because LaunchCharacter and root-motion sources behave differently and a stun tag that only blocks abilities leaves the victim able to steer and jump. Checked against the 5.9 source: Low and Medium Effects quality switch refraction and distortion off, so Air and Water as drafted would be near-invisible on the minimum PC. Dated facts the plan lacks: UE 5.9 shipped on 10 December 2026, 5.8 made Lumen Lite (Beta) the Medium global-illumination level, Cell Fracture is no longer bundled with Blender, and GTX 10-series cards are on frozen drivers.

### physics-vfx-1 (high, partly upheld)

*About:* 3 (items 4-5), 4.9 Arenas, 8 Tools

**Rendering baseline for the minimum PC (set in week 1, before any art is lit).**
- Minimum PC: GTX 1060 6 GB or RX 580 8 GB, quad-core CPU, 1080p, 60 fps on the lowest preset. NVIDIA ended Game Ready drivers for the GTX 10 series in October 2025 (security fixes only since then), so test on the last driver.
- A new Unreal project starts with Lumen global illumination, Lumen reflections and Virtual Shadow Maps on; a GTX 1060 will not hold 60 fps at 1080p with those. In Project Settings > Rendering set Dynamic Global Illumination Method = None, Reflection Method = Screen Space (or None, with Reflection Capture actors) and Shadow Map Method = Shadow Maps. No Nanite on the arena kit or characters; use ordinary LODs.
- Lighting, choose one now. (a) Baked: check that Allow Static Lighting is on (recent templates ship with it off; changing it recompiles shaders); static lights plus one Stationary directional light; Lightmass lightmaps for the arena; the Volumetric Lightmap for characters and spawned objects. Each arena mesh needs a lightmap UV channel: Unreal generates one on import by default, so check them and unwrap by hand in Blender where the result is poor. CPU Lightmass runs on any PC; GPU Lightmass needs a ray-tracing-capable card. (b) No baking: one movable directional light with short cascaded shadows, a Sky Light and unshadowed fill lights. Flatter, but nothing to rebuild.
- Anti-aliasing: TAA or FXAA on the lowest preset; TSR (the engine default) and upscalers as higher options.
- No Lumen in version 1. Quality settings do not rescue a Lumen-lit arena: Low turns Lumen off, and Medium uses Lumen Lite, which was added in UE 5.8 and is still Beta. If you want it later, measure it on the minimum PC first.
- Frame budget: 16.6 ms on the minimum PC in the worst-case scene (every player firing their largest effect at once), with about 12 ms GPU and 8 ms game thread as targets. Measure in a packaged Development build, never in the editor, with `stat unit`, `stat gpu` and Unreal Insights.
- Run that scene on the minimum PC every week, not monthly.

Sources: <https://guru3d.com/story/unreal-engine-58-debuts-lumen-lite-and-productionready-megalights/>, <https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine>, <https://www.pcgamer.com/hardware/my-quick-test-of-lumen-lite-shows-that-its-probably-good-news-for-ray-traced-gaming-on-handheld-pcs-but-i-suspect-that-it-will-be-used-everywhere-because-of-the-pressure-developers-are-now-under/>, <https://en.wikipedia.org/wiki/Unreal_Engine_5>, <https://ludusengine.com/blog/unreal-engine-5-9-whats-new>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Templates/TP_ThirdPerson/Config/DefaultEngine.ini>

### physics-vfx-2 (high, partly upheld)

*About:* 4.3 Close-range hits (also 4.1 'attacks leave the hand socket' and section 5 step 5)

**Close-range hits.** The server decides hits, and by default it does not know where the hands and feet are: a Character's mesh is set to 'Always Tick Pose', which advances the animation and its notifies but refreshes bone positions only while the mesh is being drawn. That is never on a dedicated server, and on a listen server only while the host can see that character. Choose one approach in the prototype:
- *Simple:* on the server set the mesh's Visibility Based Anim Tick Option to 'Always Tick Pose and Refresh Bones' and leave update-rate optimisation off. Socket sweeps then work as drawn; the extra server cost is small with six characters or fewer.
- *More robust and easier to tune:* each move lists its hit shapes as spheres or capsules relative to the attacker's capsule (offset, size, start time, end time), shown in a debug view. The server sweeps them by time and needs no bones.

In both: sweep each shape from its previous to its current position when the window opens, on every tick and when it closes, so a window shorter than one server tick (33 ms at the default 30 Hz dedicated-server rate) still registers; record each target once; treat the target's capsule as the hurtbox, which is also all the server has to store for lag compensation. The same applies to 'spawn from the hand socket': the server needs refreshed bones or a per-move offset from the capsule, while the cosmetic projectile can start at the hand either way. Test with the attacker off the host's screen and on a dedicated server.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/Source/GASDocumentation/Private/Characters/Heroes/GDHeroCharacter.cpp>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Engine/Private/Character.cpp>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Engine/Classes/Components/SkinnedMeshComponent.h>, <https://github.com/tranek/GASDocumentation/blob/master/Source/GASDocumentation/Private/Characters/Heroes/GDHeroCharacter.cpp>, <https://forums.unrealengine.com/t/animation-on-dedicated-server-socket-location/116547>, <https://forums.unrealengine.com/t/get-socket-location-not-working-on-dedicated-server/218333>

### physics-vfx-3 (high, partly upheld)

*About:* 4.4 Knockback and hit-stun

**Knockback and hit-stun.**
- *Pushback* (most hits): a fixed distance over a fixed time, from a root-motion source (constant force, override, strength-over-time curve, gravity on) run by a hit-reaction Gameplay Ability that every character owns. The server triggers it with a gameplay event carrying direction, strength and duration; its Net Execution Policy is Server Initiated, so the server and the victim's own client run the same source. Designers tune centimetres and seconds; ground and air behave the same.
- *Launch* (pop-ups, ring-outs, ultimates): a ballistic arc from `LaunchCharacter` on the server with both override flags set. Always include vertical lift: a flat launch on the ground lands at once and walking friction stops it within a few frames. While the launch tag is present, air control is zero and so is falling braking (the Third Person template sets Braking Deceleration Falling to 1500, which otherwise cuts the arc short).
- Being hit is never predicted: the victim's client starts moving only when the server's message arrives, so a small snap on the victim's own screen at high ping is expected.
- *Hit-stun* must stop movement as well as abilities. The stun effect cancels the victim's active abilities, blocks ability activation by tag, and is read by the Character Movement Component subclass: `GetMaxAcceleration` and `GetMaxSpeed` return zero and `CanAttemptJump` returns false while the tag is present. Jump is not an ability by default, so a tag that only blocks abilities leaves a stunned player free to walk, steer and jump.
- Decide and write down: whether a new knockback replaces or adds to one in progress; what happens at a wall (stop, slide or bounce); whether guard shortens it; which moves have armour.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/Source/GASDocumentation/Private/Characters/GDCharacterMovementComponent.cpp>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Engine/Private/Components/CharacterMovementComponent.cpp>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Public/Abilities/Tasks/AbilityTask_ApplyRootMotionConstantForce.h>, <https://github.com/tranek/GASDocumentation>

### physics-vfx-4 (medium, partly upheld)

*About:* 6 "Physics": what is simulated and what is not

## 6. "Physics": what is simulated and what is not
- **Rule-driven, never rigid-body simulated:** character movement, projectile flight, knockback, and every object that can block, carry, push or damage a player: element walls, rising pillars, ridden rocks, rolling boulders, waves, pulls. They move by the Character Movement Component, the Projectile Movement Component, root-motion sources, or a position worked out from a replicated start time. They still use collision sweeps and overlaps; what they avoid is the rigid-body solver.
- This is server-authoritative with client prediction, not deterministic: machines agree closely and the server's correction settles the difference. Do not design features that need identical simulation on every machine.
- Never combine 'Simulate Physics' with 'Replicate Movement' on a gameplay object; clients get an unpredicted body that jitters under anyone touching it. A boulder is a bouncing projectile whose mesh is rotated by distance travelled; a rising wall or ridden rock follows a curve of time since its replicated start; a wave is a moving trigger volume that applies a root-motion push.
- **Simulated with Chaos, cosmetic, on each client separately:** debris, cloth, secondary motion, knockout ragdolls. Enforce it in the collision settings: simulated bodies use their own object channel, which character capsules, projectiles, element walls, gameplay traces and the camera boom ignore; the Character Movement Component's 'Enable Physics Interaction' is off; a dedicated server simulates none of it. Replicate the event or state, never the bodies.
- Unreal's networked physics prediction and the Mover plugin are not needed for this game. Mover is still experimental according to Epic's documentation, and its network data format changed again in 5.9.

Sources: <https://dev.epicgames.com/documentation/unreal-engine/mover-in-unreal-engine>, <https://dev.epicgames.com/documentation/unreal-engine/upgrade-to-mover-plugin-5-9-in-unreal-engine>, <https://forums.unrealengine.com/t/any-roadmap-updates-on-mover/2833898>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Plugins/Experimental/Mover/README.md>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Engine/Private/Components/CharacterMovementComponent.cpp>

### physics-vfx-5 (medium, partly upheld)

*About:* 4.3 Projectiles, Hiding latency, Pooling; 4.1 aim point

**Projectiles.**
- The collision sphere is the actor's root component, set to Query Only. The Projectile Movement Component sweeps its root on every move by default, so fast shots do not tunnel and nothing extra needs writing; a sphere attached under a plain scene root is not swept.
- Collision: object channels Projectile and ElementWall. The sphere blocks the static world and ElementWall and overlaps Pawn and Projectile; character capsules overlap Projectile. Ignore the owner (`IgnoreActorWhenMoving` both ways, plus an instigator check in the hit handler); filter team-mates in the handler, because channels cannot express teams.
- A blocking hit stops the projectile; an overlap does not. On the first valid overlap the server applies the result and deactivates the projectile; piercing shots keep an 'already hit' list.
- Aim: the firing client works out the aim point when the release notify fires and sends it to the server as target data; the server checks origin and angle against a tolerance. Trace along the camera's view line starting at the character's depth, not at the camera, or cover behind the character can turn the shot backwards; with no hit, aim at a point at maximum range.
- Replication: straight and ballistic shots replicate the spawn (origin, direction, speed) and each machine flies them locally, with only changes of course replicated (reflect, clash, destroy). Homing or steered shots keep movement replication on.
- Hiding latency (fast shots only): the firing client shows a local cosmetic projectile; the server moves its real projectile forward by that client's ping, capped at about 100 to 150 ms, and the replicated copy stays hidden on the firing client.
- A barrage of many small shots is one actor that sweeps several points, not many replicated actors.
- Pooling: use Niagara's built-in pooling and pool the local cosmetic projectiles first. Pool replicated projectile actors only if profiling shows spawn cost; resetting replicated state on every machine is fiddly.

Sources: <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Engine/Classes/GameFramework/ProjectileMovementComponent.h>, <https://github.com/tranek/GASDocumentation>

### physics-vfx-6 (medium, partly upheld)

*About:* 6 (breakable walls); 4.3 Walls and shields

**Breakable walls.**
- Gameplay half (server): one simple blocking shape separate from the visible mesh, health, and a replicated state (Rising, Intact, Broken) with the break's hit point and direction. Clients react to the state change, so a missed one-off message cannot leave anyone with the wrong wall.
- Cosmetic half (each client, never a dedicated server): the intact wall is an ordinary static mesh. On Broken it is hidden and replaced by one of: (1) Niagara mesh-particle debris (6 to 10 chunk meshes plus dust) with no rigid bodies, the default; (2) a Geometry Collection made in Unreal's Fracture Mode (20 to 40 clustered pieces), spawned at break time and removed after a few seconds, for ultimates; (3) a destruction simulated offline and played back.
- Debris collides with the static world only. Cap live debris, oldest removed first. Leave Geometry Collection replication off.
- Fracture in Unreal's Fracture Mode. Blender's Cell Fracture is no longer bundled (since Blender 4.2 it is a separately installed extension with limited support); use it only if you want to shape the chunks by hand.

Sources: <https://extensions.blender.org/add-ons/cell-fracture/>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Source/Runtime/Experimental/GeometryCollectionEngine/Public/GeometryCollection/GeometryCollectionComponent.h>

### physics-vfx-7 (medium, upheld)

*About:* 4.4 Hit-stop

**Hit-stop** is cosmetic and local, and it freezes the displayed pose, not the gameplay montage. When the hit cue arrives, each client saves a pose snapshot of the attacker's and victim's mesh, has the Animation Blueprint show that snapshot for 0.05 to 0.10 seconds, then blends back to the live pose over a frame or two; trails and effects pause locally for the same time. The montage underneath keeps running, so notifies, hit windows, root motion and replication stay in step with the server. Do not pause or slow ability montages (GAS re-applies the server's play rate on other clients and snaps a montage that drifts more than 0.1 seconds), and do not use global or per-actor time dilation on any machine.

Sources: <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Plugins/Runtime/GameplayAbilities/Source/GameplayAbilities/Private/AbilitySystemComponent_Abilities.cpp>

### physics-vfx-8 (medium, partly upheld)

*About:* 4.6 Effects

**Every attack reads the same on every quality setting.**
- Build each effect in two layers. The *gameplay layer* (a solid core that matches the hit shape, the team colour, the wind-up tell, the ground marker) is identical on all settings and is never culled or scaled. The *decoration layer* (sparks, smoke, distortion, refraction, lights, debris) may scale down to nothing.
- Do not let distortion carry Air or refraction carry Water: Unreal's stock Low and Medium Effects settings turn the refraction and distortion pass off (`r.RefractionQuality=0`), and competitive players run Low. Give Air visible streak and ring meshes and Water foam, rim and solid shapes; distortion and refraction go on top as decoration.
- Enforce it in Niagara: the gameplay layer is a system whose Effect Type has no culling or scaling; decoration is a separate system (or emitters with per-quality scalability) that may be culled by distance, count and quality level.
- Review every move on the lowest preset on the minimum PC before calling it finished.

Sources: <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Config/BaseScalability.ini>

### physics-vfx-9 (medium, upheld)

*About:* 4.6 Effects; 10 Main risks (Performance)

**Effects budget (minimum PC).**
- Build effects mostly from opaque or masked meshes with erosion and panning textures; soft translucent sprites are the garnish, not the body.
- Effect materials are Unlit; sprites use cut-out geometry to trim empty pixels.
- At most one small, unshadowed light per effect, and none on basic attacks.
- GPU emitters have fixed bounds; frequently fired systems use Niagara pooling.
- No effect covers more than about a third of the screen with translucency for more than a few frames; ultimates are the exception and are measured one by one.
- Acceptance test: the worst-case scene (every player's largest effect at once, camera close) stays inside the frame budget on the minimum PC. Check with the Shader Complexity and Quad Overdraw view modes and `stat gpu`.

### physics-vfx-10 (medium, partly upheld)

*About:* missing (belongs in 4.6 and section 10)

**No first-use hitches.**
- Everything an element needs (montages, Niagara systems, sounds, Gameplay Cue notifies, projectile and wall classes) is listed in that element's data asset and loaded during element select. Nothing loads on first use.
- Before the round starts, prime the Niagara pools and spawn each of the match's effects once in view, covered by the loading or intro screen. Effects played off-screen are not drawn and warm nothing on the GPU.
- Keep PSO precaching on (the default). From the vertical slice onward, test a packaged build with the driver's shader cache cleared (launch with `-clearPSODriverCache`) and add a bundled PSO cache for whatever precaching misses.
- Use a few master materials with many instances to keep the number of shader variants down.
- Hitch test: first use of every move in a fresh process on the minimum PC, recorded with `stat unit` and Unreal Insights.

### physics-vfx-11 (medium, partly upheld)

*About:* 4.3 Walls and shields; 4.1 Character, movement and camera

**Solid objects and characters: rules.**
- *Wall placement* is checked on the server: range, ground slope, and the wall's final volume must not overlap a character capsule. (Design alternative: the wall launches anyone in its footprint with a defined knock-up.) Never let a blocking wall simply appear inside a capsule; the engine pushes the character out in an arbitrary direction, at a different moment on each machine.
- *Rising walls and ridden rocks* follow a curve of time since their replicated spawn time, worked out the same way on every machine; their movement is not replicated. Blocking collision switches on at a fixed point of that curve.
- *Body blocking:* decide it now. Characters block each other by default, and two predicted players colliding at speed rubber-band. Simplest for version 1: character capsules ignore each other and dashes pass through opponents. If the design needs body blocking or soft separation, build it inside the movement component so client and server run the same rule, and test at 150 ms latency.
- *Camera:* projectiles and debris ignore the camera boom's collision probe; decide whether an element wall between camera and player pushes the camera in or fades out.

### physics-vfx-12 (low, partly upheld)

*About:* 4.6 Effects and audio

**Audio.** Use MetaSounds for new sounds (Epic's current system); Sound Cues still work and are fine for simple one-shots. Per move: cast, travel loop, impact, element layer.
- Give each category its own Sound Concurrency asset instead of one global cap, for example impacts 6 (stop quietest), travel loops 8 (stop farthest, then oldest), and ultimates and wind-up tells 2 at the highest priority, so a tell is never the voice that gets dropped. An opponent's tell outranks your own impact.
- Put a limiter on the master submix so stacked impacts do not clip.
- Travel loops are audio components on the projectile, faded out when it deactivates.
- Trigger sounds from the same Gameplay Cue as the effect, so a predicted local cast is not played twice.

Sources: <https://dev.epicgames.com/documentation/en-us/unreal-engine/audio-in-unreal-engine-5>, <https://dev.epicgames.com/documentation/en-us/unreal-engine/metasounds-the-next-generation-sound-sources-in-unreal-engine>

### physics-vfx-13 (low, upheld)

*About:* 4.4 Hit reactions; 6 (cloth, hair and ragdolls)

**Hit reactions, knockout, cloth and hair.**
- Flinch: additive hit-reaction animations chosen by hit direction. For secondary motion prefer the Rigid Body node in the Animation Blueprint (simulated in component space, so it stays stable while the character is thrown). If you use the Physical Animation Component, limit it to spine and arms for under half a second and switch it off during dashes and knockback, or the simulated body trails behind the capsule.
- All of it is local and cosmetic: hurtboxes stay on the capsule, and physics bodies ignore Pawns, projectiles and gameplay traces.
- Knockout ragdoll starts on each client from the replicated knocked-out state, with the final knockback as its starting velocity. It is never replicated and never simulated on a dedicated server, so it comes to rest in a different place on each machine; anything gameplay-related (camera target, respawn) reads the capsule. Stop simulating after a few seconds.
- Hair is cards or a sculpted mesh with a few physics-driven bones, not strand-based Groom hair, which is far too heavy for the minimum PC. Capes and sashes use bone chains or Chaos Cloth with a low-resolution simulation mesh; reset cloth on dashes and teleports so it does not stretch across the arena.

### physics-vfx-14 (low, upheld)

*About:* 4.6 Effects (fluid simulation)

Real-time 3D fluid simulation is too expensive here; bake it. In Unreal: simulate with the Niagara Fluids plugin (Beta, which is acceptable because no simulation ships) on a developer machine and use the Niagara Baker to write the flipbook texture. In Blender: simulate smoke or fire with Mantaflow, render a square image sequence with alpha, and pack it into a sheet with a free tool such as ImageMagick. Keep flipbooks to 2048 x 2048 with 36 to 64 frames and blend between frames. Much stylised fire and water needs no simulation at all: noise-driven shapes on meshes are cheaper and read better.

Sources: <https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-fluids-quick-start-guide-for-unreal-engine>, <https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-flipbook-baker-quick-start-guide-in-unreal-engine>, <https://github.com/UnrealEngine/UnrealEngine/blob/HEAD/Engine/Plugins/FX/NiagaraFluids/NiagaraFluids.uplugin>, <https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-fluids-in-unreal-engine>

## Networking, online services, shipping, costs and legal hygiene

Through the networking, online, cost and legal lens, the draft's architecture is sound in outline (server authority, CMC and GAS prediction, listen servers first, dedicated servers for ranked) and none of its headline numbers is wrong as of 24 December 2026. Its weakness is what it defers or omits: every online concern lands in one 6-10 week final milestone, no Unreal online layer, hosting provider or ranked backend is named, and the costs that dominate (Steam's 30% share, server cost per player-hour, the 3.5% royalty option) are missing. The change that matters most is to keep the dedicated-server path alive from week one (Play As Client in the editor, server-safe bone and socket use, a nightly Linux server build) and to split milestone 5 into early player-hosted Steam play with a playtest and a later ranked stack gated on having enough players. In my judgement the honest timeline for a team new to Unreal multiplayer is then 9-12 months, or 12-18 with ranked. Second priority is the latency policy: 'slow projectiles need no trick' is wrong, and the defender's side of parry and dodge timing is not addressed. On shipping and legal hygiene: hosting advice must reflect 2026 (Hathora's game hosting is gone and Unity no longer runs Multiplay), the name rule needs to be actionable (the working repository is still named after the reference game), a privacy policy must precede any telemetry or crash collection, and Steam's January 2026 AI disclosure rules need spelling out.

### online-1 (high, upheld)

*About:* 4.7 Networking; 9 Milestones (2 and 5)

**Keep both server types working from week one.** Version 1 ships on player-hosted (listen) servers, but nothing is developed on them alone. An ability counts as done only when it works in three Play-In-Editor set-ups: as the host of a listen server, as the second player on a listen server, and with Net Mode 'Play As Client', where the editor runs a dedicated server in the background (this works with the launcher build of the engine; no source build is needed). Run all three with network emulation on, at fixed profiles such as 60 ms and 150 ms round trip with 1 to 2% packet loss.

Two rules keep this cheap. (1) Nothing on the server may depend on rendering. A dedicated server does not update bone or socket positions by default, and neither does a listen server for a character the host is not looking at, so a projectile spawned from the hand socket or a sweep that follows a hand or foot socket silently uses the wrong position. Either set the character mesh's `VisibilityBasedAnimTickOption` to `AlwaysTickPoseAndRefreshBones` (affordable for six characters) or define spawn points and hit volumes relative to the character's root. (2) Effects, sound, camera and UI never run on a dedicated server, and gameplay code never assumes the server has a local player.

If ranked play on dedicated servers is still planned, build a real dedicated server once before the vertical slice is signed off: Linux target, cross-compiled from Windows, from a source build of the same engine version, with the client packaged from that same source build so the two match. Then keep it compiling in the nightly build. Daily editor work can stay on the launcher build as long as the engine itself is not modified.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/Source/GASDocumentation/Private/Characters/Heroes/GDHeroCharacter.cpp>, <https://github.com/tranek/GASDocumentation>

### online-2 (high, partly upheld)

*About:* 9 Milestones (5) and the closing estimate; 10 Main risks

Replace milestone 5 with:

5a. **Online with friends (begins in milestone 2; roughly 4 to 6 weeks of work spread across milestones 2 and 3).** Steamworks account and app ID, lobbies and invites over the Steam relay on player-hosted matches, a 'host left' flow that returns everyone to the lobby, and a first closed test with friends on separate home networks.

5b. **First external playtest (allow about 4 to 6 weeks elapsed after the vertical slice, less if the store page was approved earlier).** Store page approved, Steam Playtest with a limited number of invitations, crash reporting, telemetry, privacy policy, bots that fill empty slots.

5c. **Ranked play (optional; roughly 3 to 5 months for a team doing it for the first time).** Linux dedicated servers at a hosting provider, a matchmaking queue, an authenticated results-and-ratings backend, anti-cheat, regions. Start only when playtests show enough players to fill a queue. Rough guide: about 100 players in matches at the same time in one region, which with eight-minute matches puts a player into the queue about every five seconds. Below that, unranked lobbies with bots serve players better.

Replace the closing estimate with: All durations here are estimates, not measurements. A team that has not shipped an Unreal multiplayer game should plan on roughly 9 to 12 months to a playtest-ready alpha on player-hosted matches, and 12 to 18 months if ranked play on dedicated servers must be included. Re-estimate after milestone 2, when the team's real speed is known.

Add to section 3: **Business model.** Decide paid or free-to-play before starting 5c. Free-to-play brings more players but also more cheaters (a banned account costs nothing to replace), and every server-hour is a cost with no sale behind it.

Add to section 10: **Player population.** A PvP-only game has nothing to offer when nobody is online. Bots that can fill any slot, private lobbies with invites from day one, scheduled play sessions, and not splitting players across modes, regions and ranked and unranked queues matter more than ranked infrastructure.

Sources: <https://godisageek.com/2026/11/steam-game-review-12-business-days/>

### online-3 (high, upheld)

*About:* 4.10 Online services and backend

**Online layer.** Unreal has two online layers. Use the older Online Subsystem: Steam support, Lyra's default set-up and the community plugins are built on it. Epic describes the newer Online Services plugins as its eventual replacement; re-check their status at each engine upgrade rather than start on them. Write session code once against the Online Subsystem (or the CommonUser plugin from Lyra, which wraps it) so the provider is a configuration choice.
- *Steam only (simplest):* OnlineSubsystemSteam, with the Steam Sockets plugin as the net driver so that player-hosted matches run over Steam Datagram Relay: no port forwarding, and players do not see each other's IP addresses. Check the plugin's status label in your engine version. The free, MIT-licensed Advanced Sessions / Advanced Steam Sessions plugin exposes sessions, invites and friends to Blueprints (updated for UE 5.9 in December 2026). Limit: Steam lobbies and relay connect Steam accounts only.
- *More than one PC store, or cross-play later:* Epic Online Services for lobbies, sessions and peer-to-peer connections (NAT punch-through with relay fallback), through OnlineSubsystemEOS or a maintained third-party plugin such as Redpoint's EOS Online Framework or the MIT-licensed EOS Integration Kit. Players sign in with their Steam identity through EOS Connect; no Epic account is needed for game services. Set EOS to relay-only for public matches so opponents do not see each other's IP addresses.
- *Decide before the online milestone.* The Epic Games Store requires multiplayer games to support cross-play between PC stores, so a Steam-only network layer cannot ship there, and launching there no later than on Steam is the condition for the 3.5% engine royalty rate (see Costs). Check Epic's current store requirements.
- *Host leaving:* Steam and EOS lobbies can pass ownership to another member, but the Unreal match itself still ends. Build a 'host left' flow that returns players to the lobby to re-host; do not attempt host migration.
- *Testing:* Steam features do not work in ordinary Play-In-Editor. Test in Standalone or packaged builds with two Steam accounts on two machines. Valve's shared test app ID 480 is fine for first experiments, but its lobbies are shared with every other developer; use your own app ID before any external test.

Sources: <https://github.com/mordentral/AdvancedSessionsPlugin/commits/master>, <https://github.com/mordentral/AdvancedSessionsPlugin>, <https://github.com/betidestudio/EOSIntegrationKit>, <https://github.com/RedpointGames>, <https://dev.epicgames.com/documentation/unreal-engine/online-subsystems-and-services-in-unreal-engine>, <https://store.epicgames.com/news/epic-games-store-launches-self-publishing-tools-for-game-developers-and-publishers>

### online-4 (medium, upheld)

*About:* 4.3 Attacks: projectiles (Hiding latency)

**Hiding latency (every projectile the local player fires, fast or slow).** Left alone, a projectile appears on the shooter's own screen about one full round trip after their release frame, whatever its speed: the activation takes half a round trip to reach the server, and the spawned projectile takes the other half to come back. At 100 ms that is six frames of an empty hand at 60 frames per second.
1. At the release notify, the owning client spawns a local, non-replicated cosmetic twin and sends its aim (camera origin and direction) to the server as GAS target data.
2. The server checks the claim (the ability is active, its startup time has elapsed, the origin is near the character), spawns the real replicated projectile and advances it by the shooter's one-way latency (half the round-trip ping), capped at about 60 to 75 ms. Above the cap, the client delays its twin by the excess. Opponents therefore see the shot appear slightly along its path; the cap limits how far.
3. When the real projectile reaches the shooter's machine, hide it for that player or snap the twin onto it, and destroy the twin when the real one ends. Other players only ever see the real one.
4. The twin never deals damage. The shooter may show impact effects against the world at once; hits on players are shown when the server confirms them.

GAS does not predict actor spawning, so this is custom C++ written once as a projectile base class: about one to two weeks for an experienced network programmer, longer on a first attempt. The first prototype may skip it and accept the delay; the vertical slice should not. Pool cosmetic twins and effects if needed, but do not pool replicated projectiles in version 1.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>, <https://github.com/tranek/GASDocumentation>

### online-5 (medium, upheld)

*About:* 4.7 Networking (lag compensation); 4.3 (close-range hits, guard and parry)

**Latency policy (decide before building combat and write it into the design).** The numbers below are starting values to tune in playtests.
- *Close-range hits:* the attacker's own client runs the sweep and reports hits to the server through GAS target data. The server confirms each one (ability active and inside its hit window, target within reach plus a tolerance sized for the latency cap, not already hit by this swing, line of sight) and then applies damage. This favours the attacker by up to the cap. Server-side rewind of a short history of simple capsules is the alternative for later; animation cannot be rewound cheaply.
- *Projectiles:* resolved on the server in server time and never rewound; only the shooter's own projectiles are advanced, as in 4.3.
- *Guard, parry, dodge:* decided on the server. A defender sees an attack one-way latency late and their input takes as long again to arrive, so a reaction that was on time on their screen reaches the server a full round trip late. Version 1: no compensation and generous parry windows of about 250 to 300 ms. If tighter windows are wanted later, hold each hit as pending for the defender's round-trip time (capped at about 100 to 150 ms) and let a guard or parry input that arrives in that time cancel it, at the price of slightly later hit confirmation for the attacker.
- *Cap and visibility:* compensate up to about 150 ms round trip and no further; show ping in the lobby and the HUD.
- *Listen servers:* the host needs no compensation and always acts on the true state. That advantage cannot be designed away; it is acceptable for friendly play, not for ranked.
- Everything a client reports (aim, hits, timing) is a claim to be checked, on a dedicated server as much as on a player-hosted one.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>, <https://github.com/tranek/GASDocumentation>

### online-6 (medium, partly upheld)

*About:* 8 Team, tools and costs (Costs)

**Costs.** Unreal Engine is free to use for game development. Once a game has earned more than 1 million US dollars in lifetime gross revenue, Epic takes a 5% royalty on the revenue above that. Gross means what players paid, before the store's share. Sales made on the Epic Games Store are excluded, and the rate drops to 3.5% for eligible games that launch on the Epic Games Store no later than on other PC stores ('Launch Everywhere with Epic'). The EULA revision that took effect with UE 5.9 on 10 December 2026 did not change these rates; read the current EULA for the exact conditions before relying on the lower one. Steam charges 100 US dollars per game (not refundable, but recouped once the game passes 1,000 US dollars in adjusted gross revenue) and keeps 30% of sales, which is by far the largest deduction from revenue. Example, before taxes and refunds: 2 million US dollars of Steam sales leaves about 1.4 million after Steam's share, and the engine royalty is 5% of the second million, 50,000 US dollars (35,000 at the reduced rate). Epic Online Services and Blender are free. Dedicated servers are a running cost; see hosting.

Sources: <https://www.unrealengine.com/en-US/news/whats-changing-in-the-unreal-engine-eula-with-5-9>, <https://www.unrealengine.com/en-US/eula-change-log/unreal>, <https://www.gamingonlinux.com/2026/12/epic-games-get-more-generous-with-the-new-unreal-engine-5-9-eula/>, <https://www.tweaktown.com/news/100826/epic-offers-new-3-5-royalty-to-developers-if-they-launch-on-games-store/index.html>, <https://www.unrealengine.com/license>, <https://partner.steamgames.com/doc/gettingstarted/appfee>

### online-7 (medium, upheld)

*About:* 8 Team, tools and costs (Costs); 4.7 Networking

**Dedicated server hosting (only when ranked play is justified).** Build the server for Linux and package it as a container so it can move between providers, because this market changes: Hathora shut its game hosting on 5 May 2026 and Unity stopped running Multiplay at the end of March 2026 (it continues as Multiplay by Rocket Science), so older tutorials point at services that are gone or changed. Options in December 2026: Edgegap (pay per use, starts a server on demand near the players; the lightest route for a small team), Amazon GameLift Servers (official Unreal plugin; its releases list support up to UE 5.8 so far), Gameye, Nitrado GameFabric, Multiplay by Rocket Science, or rented machines running the open-source Agones on Kubernetes. Choose a provider with DDoS protection, because dedicated servers are reached by public IP address.

Rough cost, to be replaced by your own measurement. Set the server tick rate deliberately (Unreal's default cap is 30 Hz; a fighter may want 60) and measure CPU per match. Assuming a 1v1 match needs a quarter to one virtual CPU and about 15 kB/s of traffic per player, Edgegap's list prices (0.115 US cents per vCPU-minute, 10 US cents per GB of traffic) put a ten-minute match at roughly 0.5 to 1.5 US cents, or 1.5 to 4 US cents per player-hour. One hundred players in matches around the clock is then roughly 1,000 to 3,000 US dollars a month on demand. Reserved capacity is cheaper per vCPU but is billed whether used or not. A free-to-play game pays this for every non-paying player. A small always-on Linux machine for testing costs roughly 10 to 70 US dollars a month. Check current price lists before budgeting.

Sources: <https://gamesbeat.com/hathora-acquired-will-exit-game-infrastructure-biz-and-hand-over-customers-to-nitrado/>, <https://www.gamespress.com/Nitrado-and-Hathora-collaborate-on-customer-transition-to-GameFabric>, <https://docs.edgegap.com/docs/tools-and-integrations/switch-from-hathora>, <https://edgegap.com/pricing>, <https://github.com/amazon-gamelift/amazon-gamelift-plugin-unreal/releases>, <https://gameye.com/blog/game-server-shake-up-2026/>

### online-8 (medium, partly upheld)

*About:* 4.10 Online services and backend (ranking)

**Ranked needs a small backend of your own (or a rented one).** Steam and Epic Online Services give you identity, lobbies or sessions, relay, stats and leaderboard storage. They do not run a skill-based matchmaking queue, start dedicated servers or compute ratings, and any value a game client may write, a cheater can write. For ranked play, build or rent four pieces: (1) a queue that pairs players by rating and region and widens the search the longer a player waits; (2) a call to the hosting provider that starts a match server and returns its address; (3) a result endpoint that only the dedicated server can call, with a secret clients never see (clients never report results); (4) the rating update and storage: Elo or Glicko-2 for 1v1, OpenSkill (open source, MIT) for teams. The backend identifies players by validating a Steam session ticket (or an EOS token) on the server side, never by an ID the client sends. Leaderboards can then be written to Steam or EOS from the backend with client writes disabled. Ready-made alternatives to writing it all: Nakama (open source), AccelByte, PlayFab, or the matchmaker bundled with a hosting provider (Edgegap's matchmaker, GameLift FlexMatch); check that each is still offered on terms that suit you. Glicko-2 was designed to update in rating periods; if you update after every match, treat each match as its own period and apply the inactivity increase on a timer.

Sources: <https://github.com/philihp/openskill.js>

### online-9 (medium, partly upheld)

*About:* 4.7 Networking; 4.10 Online services; 10 Main risks (Cheating)

In 4.7, replace 'Fair and cheat-resistant' with 'Fairer and much harder to cheat on, but not cheat-proof'. Add: **Cheating, stated honestly.** A dedicated server makes health, damage, cooldowns, energy and movement authoritative, so a player cannot edit them. It does not stop client-side automation (auto-parry, aim scripts, macros), and it trusts whatever you let clients report, so validate reported aim and hits. Easy Anti-Cheat is free through Epic Online Services and works for Steam games; it checks the integrity of each player's game process. In a player-hosted match there is no trusted server: the anti-cheat authority runs on the host's own PC, which is weaker than a dedicated server you control. Integration is real work: the game starts through the anti-cheat launcher, each build needs its integrity files generated in the build pipeline, the anti-cheat calls must be wired into your connection handling (check whether your EOS plugin does this for you), and Linux and Steam Deck (Proton) support must be switched on or those players cannot play. No anti-cheat is complete: add a player report button, keep server-side match statistics (reaction times, hit rates) and be ready to ban by hand. Anti-cheat is not needed for friends-only play or closed playtests.

Sources: <https://raw.githubusercontent.com/PlayEveryWare/eos_plugin_for_unity/stable/com.playeveryware.eos/Runtime/EOS_SDK/Generated/AntiCheatClient/AntiCheatClientMode.cs>, <https://raw.githubusercontent.com/PlayEveryWare/eos_plugin_for_unity/stable/com.playeveryware.eos/Runtime/EOS_SDK/Generated/AntiCheatServer/BeginSessionOptions.cs>, <https://raw.githubusercontent.com/PlayEveryWare/eos_plugin_for_unity/stable/com.playeveryware.eos/Runtime/EOS_SDK/Generated/AntiCheatClient/AntiCheatClientInterface.cs>, <https://easy.ac/>, <https://github.com/EpicGames/EOS-Getting-Started>, <https://www.rocketleague.com/news/easy-anti-cheat-comes-to-rocket-league-on-pc-today>

### online-10 (medium, upheld)

*About:* 8 Team, tools and costs (Accounts); 9 Milestones (5)

**Steam timeline (start in milestone 2, not milestone 5).** Open the Steamworks partner account as soon as the prototype is networked: it needs the legal name of a person or company, bank and tax details, and identity checks that can take days to weeks. Pay the 100 US dollar fee to get your own app ID. Valve then requires 30 days between paying the fee and releasing the game, a public 'Coming Soon' store page for at least two weeks before release, and a review of the store page and then of the build before each goes live. Valve quotes 3 to 5 business days per review and asks you to plan for at least 7; in November 2026 a backlog was reported with build reviews taking up to 12 business days, so allow two to three weeks for each review plus time to fix what is rejected. Steam Playtest is a free feature attached to the main app: a separate playtest app, sign-up from the store page, and control over how many players are let in; it cannot be sold and collects no user reviews. Run the first closed tests with friends through keys or direct playtest access, and the open playtest only after the store page is approved.

Sources: <https://partner.steamgames.com/doc/store/review_process>, <https://godisageek.com/2026/11/steam-game-review-12-business-days/>, <https://www.neoteo.com/en/valve-said-steam-build-reviews-could-take-up-to-12-business-days-on-nov-3>, <https://partner.steamgames.com/doc/gettingstarted/appfee>, <https://partner.steamgames.com/steamdirect>

### online-11 (medium, partly upheld)

*About:* 8 Team, tools and costs (Store rules)

**Steam's AI disclosure (required, not optional).** Steam's content survey has a generative-AI section that every game must answer, and the answer is shown on the store page. As rewritten by Valve in January 2026 it covers AI-generated content that players see or hear (art, textures, animation, voices, music, text, and also store-page and marketing material), not behind-the-scenes efficiency tools such as code assistants. Content generated before release ('pre-generated') is declared and described; content generated while the game runs ('live-generated') also needs a description of the safeguards that stop it producing illegal content. Practical rule: keep a log of every shipped asset that a generative tool produced or substantially produced, including bought assets (check each listing's AI label) and capsule art, and answer the survey from the log. If it is unclear whether a tool counts, for example machine-learning motion capture from video, ask Steamworks support before submitting rather than guess.

Sources: <https://www.pcgamer.com/software/ai/steam-updates-ai-disclosure-form-to-specify-that-its-focused-on-ai-generated-content-that-is-consumed-by-players-not-efficiency-tools-used-behind-the-scenes/>, <https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use>, <https://gigazine.net/gsc_news/en/20260120-steam-updates-ai-disclosure-guidelines>, <https://www.gamingonlinux.com/2026/01/valve-tweak-steam-ai-disclosure-form-for-developers-to-clarify-its-for-content-consumed-by-players/>

### online-12 (medium, partly upheld)

*About:* 4.11 Pipeline and tooling (version control)

**Version control (decide before the first asset is committed; the repository is still empty, so this is the cheap moment).**
- *Perforce P4:* free for up to 5 users and 20 workspaces on a server you host: you provide the machine, storage and backups, and a build machine's user and workspace count toward the limits. Perforce's hosted P4 Cloud is listed at 39 US dollars per user per month. It has the best editor integration, and exclusive checkout of binary assets once the typemap is set up as Epic recommends.
- *Git with LFS:* GitHub's Free and Pro plans include 10 GiB of LFS storage and 10 GiB of LFS download per month, with a 2 GiB limit per file. Past the quota, LFS pushes or downloads are blocked until a payment method and budget are set; after that, extra storage and downloads are billed per GiB, of the order of 7 to 10 US cents each (check GitHub's pricing calculator). A 100 GiB project is then roughly 6 to 9 US dollars a month to store and a similar amount for every full fresh clone, so keep a persistent workspace on the build machine instead of cloning nightly. Before any binary is committed, commit a `.gitattributes` that sends `*.uasset`, `*.umap` and source art (`.blend`, `.fbx`, `.psd`, `.wav`) to LFS and marks them lockable; adding LFS rules afterwards means rewriting history. Use the open-source UEGitPlugin (Project Borealis, MIT) for in-editor LFS locking, because the engine's built-in Git support is limited. Azure DevOps or a self-hosted Git server are alternatives; check their current LFS limits.
- Either way, source `.blend` and texture files live in version control, not on one person's machine. Unreal assets cannot be merged, so two people must not edit the same asset at once.

Sources: <https://www.perforce.com/products/helix-core/free-version-control>, <https://www.perforce.com/resources/vcs/helix-core-pricing>, <https://raw.githubusercontent.com/github/docs/main/data/variables/large_files.yml>, <https://raw.githubusercontent.com/github/docs/main/content/billing/concepts/product-billing/git-lfs.md>, <https://github.com/pricing>, <https://github.com/ProjectBorealis/UEGitPlugin>

### online-13 (medium, upheld)

*About:* 1 Ground rules

**Name and trademark hygiene.**
- Choose a neutral internal code name now, before the Unreal project is created, and use it for the repository (today it is named after the reference game), the Unreal project, the executable, the Steam and EOS product entries and chat channels. Project and module names are painful to change later, and working names leak into crash reports, store back-ends, domains and social handles. Do not use the reference game's name, a respelling of it or a sound-alike, even as a working title.
- Before any public page or paid marketing, search the candidate title on Steam, the Epic Games Store, itch.io, console and mobile stores, and in the trademark registers of your main markets (USPTO Trademark Search, EUIPO eSearch plus and TMview, WIPO Global Brand Database) in classes 9 and 41 (game software and entertainment services). Search for sound-alikes, not only exact matches. An earlier game using a name can have rights without a registration.
- A clean search is not a legal opinion. Have a trademark lawyer review the final title before spending on a store page, capsule art and marketing, and consider registering it.
- Do not use other games' or shows' names in your store description, tags, capsule text or adverts ('like X'), and do not borrow a franchise's invented terms, faction names, symbols or character designs. Genre conventions and general mechanics are free for anyone to use; a specific game's names, characters, animations, move lists, UI layouts, audio and distinctive look are not yours to copy.
- Design the move list from your own paper design. Do not transcribe another game's move list, frame data or balance values.
- The same applies to code and data: anything another project has published is usable only under a licence that says so.

Sources: <https://gg.deals/game/flowbound/>

### online-14 (medium, upheld)

*About:* 4.10 Online services and backend (telemetry, crash reporting, voice)

**Player data and chat.** Before the first external playtest, publish a short privacy policy: what is collected (platform ID, match results, input statistics, crash dumps with hardware details and IP address), why, how long it is kept, who processes it, and how to ask for deletion. Link it from the store page and the game's menu. Collect the minimum, key it to a platform ID rather than names or e-mail addresses, and set a retention period. With players in the EU or UK this is a legal requirement (GDPR), not a courtesy; get a short legal review before a public release. Crash reporting is not automatic: point Unreal's crash reporter at a service such as Sentry or BugSplat, with debug symbols uploaded by the build machine. Leave in-game text and voice chat out of version 1 and rely on Steam's own chat and voice: built-in chat makes you responsible for mute, block and report tools and for moderation. If voice is added later, EOS Voice is free but still needs those tools.

### online-15 (medium, upheld)

*About:* 8 Team, tools and costs (Tools)

**Engine version.** Pick one engine version and stay on it until a release milestone. Today the latest release is UE 5.9, about two weeks old, and plugins trail the engine: choose UE 5.8 with its latest hotfix, or UE 5.9 once its first hotfix is out and every plugin you depend on (online plugin, hosting SDK, source-control plugin, anti-cheat) lists support for it. Assets saved in a newer version cannot be opened in an older one, so upgrade only between milestones, on a branch, with the dedicated server build and a two-machine online test as the acceptance check. UE 5.9 arrived with a revised EULA (effective 10 December 2026); read the EULA that applies to the version you install.

Sources: <https://www.unrealengine.com/en-US/news/whats-changing-in-the-unreal-engine-eula-with-5-9>, <https://github.com/mordentral/AdvancedSessionsPlugin/commits/master>, <https://github.com/amazon-gamelift/amazon-gamelift-plugin-unreal/releases>, <https://github.com/ProjectBorealis/UEGitPlugin/commits/dev>

### online-16 (low, upheld)

*About:* 8 Team, tools and costs (Store rules); 7 (Sources of motion)

**Asset licence ledger.** Keep one spreadsheet row per third-party item (asset packs, animations, sounds, music, fonts, plugins, code libraries): source link, licence, date, who acquired it, proof of purchase, restrictions. For each, check: commercial use in a shipped game; whether the licence is per studio or per seat; whether it is limited to Unreal Engine products (Epic's own sample content such as Lyra, the Game Animation Sample Project and the mannequins is; that is fine here, but it rules out reuse in a non-Unreal project); the Fab licence tier that matches your studio's revenue; attribution requirements; whether a font licence covers embedding in a game; whether music can be streamed by players without takedowns; and whether the item was made with generative AI (it then goes in the Steam disclosure). Mixamo animations may be used in commercial games but not redistributed as standalone files. Video-to-animation services often restrict commercial use on free plans. Never use model, animation or sound packs extracted from other games, however they are labelled. A placeholder is only temporary if a named person owns replacing it before the public build.

### online-17 (low, upheld)

*About:* 4.2 Combat framework: GAS

Ability System Component on the PlayerState for players, replication mode Mixed. Raise the PlayerState's net update frequency to match the character's (the community GAS documentation's sample uses 100); its default is very low and delays attribute and tag replication. Mixed mode requires the ASC owner's Owner to be the player's Controller, which is automatic for a PlayerState.

Sources: <https://raw.githubusercontent.com/tranek/GASDocumentation/master/README.md>, <https://github.com/tranek/GASDocumentation>

### online-18 (low, upheld)

*About:* 4.8 Match framework and UI

Match flow: waiting for players, element select, countdown, round, round end, match end, rematch. In version 1 these are all states inside the arena map, so no map travel happens while players are connected. When arena selection is added, use seamless travel (`bUseSeamlessTravel` on the GameMode with a small transition map) and test it in Standalone or packaged builds on two machines.

## Completeness, ordering, feasibility and originality

Through the completeness, ordering, feasibility and originality lens, the draft is a sound outline of the combat systems but not yet a plan that a team new to Unreal multiplayer can follow to a public alpha. Its schedule is the best-case sum of its own milestones for a team that is not this one, all online work and the first outside playtest come last, and everything a public build needs besides combat (legal and store items, accounts, onboarding, disconnect rules, a quality process, a release pipeline, a budget) is missing or one clause long. The largest unnamed risks are player population and the engine's direction: Unreal Engine 5.9 shipped on 10 December 2026, and Epic has said UE6 will drop Blueprints and the Actor framework this plan is built on. On originality, the draft does not reproduce any specific game's content, but its guidance stops at prohibitions and implies that self-made assets are automatically safe; it needs a differentiation sheet, reference rules and a one-game test. The one change that matters most is to replace section 9 with a schedule that defines the public alpha narrowly (1v1, two elements, one arena, unranked), moves real-internet play, a dedicated-server build and external playtests into the first production milestones, and states honestly that this is about 10 to 14 months for this team, with the full scope at roughly 18 to 30.

### completeness-1 (high, partly upheld)

*About:* 9. Milestones

Replace the milestone list and the closing sentence of section 9 with:

Public alpha means: 1v1 only, two finished elements, one arena, unranked quick match and private lobbies, a training room with a bot, settings, crash reporting, and the legal and store checklist done. Everything else comes after alpha.

0. Learning spike, 4 to 6 weeks. Programmer: a throwaway project with one predicted projectile ability and one dash that hold up at 150 ms simulated round trip in both 'Play As Listen Server' and 'Play As Client'. Animator: one attack taken from Blender to a montage with root motion on the game skeleton. Effects artist: one cast, trail and impact inside an agreed particle budget. If any of the three is not done after six weeks, re-scope before going on.
1. Pre-production, 3 to 4 weeks (may overlap the spike). Section 3 decisions, the differentiation sheet, name clearance, element one on paper, grey-box arena; version control, nightly build and naming convention working before the first real asset is made.
2. Networked combat prototype, 10 to 14 weeks (4 to 6 only with a programmer who has shipped GAS multiplayer before).
3. Vertical slice of element one, 10 to 14 weeks, ending in the first closed external playtest.
4. Second element and alpha plumbing, 10 to 14 weeks: matchups and clash rules, guided first session, alpha hosting, store page live, legal items.

These add up to 37 to 52 weeks if nothing overlaps. With holidays, illness and rework, plan on about 10 to 14 months to public alpha for a four-person team new to Unreal multiplayer.

After alpha: 6 to 10 weeks per additional element, 4 to 6 weeks per additional arena, 8 to 12 weeks for team modes, and ranked play only when measured concurrency supports it. The full scope of this document (four elements, team modes, several arenas, ranked play, dedicated servers, anti-cheat) is roughly 18 to 30 months for this team, or 12 to 18 months for a team that has shipped an Unreal multiplayer game. Starting assumption: 8 to 15 person-days per finished move across animation, effects, sound, ability scripting and network tuning. These are planning ranges, not promises: re-estimate at the end of milestone 2 from the measured days per finished move, and cut scope rather than quality.

Sources: <https://en.wikipedia.org/wiki/Spellbreak>

### completeness-2 (high, upheld)

*About:* 9. Milestones (with 4.7 and 4.10)

Reorder the online work:
- Milestone 2 adds: Steam or EOS chosen; a friend can join by invite through the platform relay by about week 4 (Steam's shared test App ID 480 is enough until you have your own); every feature is tried in both editor net modes, 'Play As Listen Server' and 'Play As Client' (the second runs a dedicated server behind the scenes and needs no source build); one playtest a week between two homes over the real internet; clash rules version 0 with two placeholder attack sizes; a written decision on whether moves must also work in team play.
- Milestone 3 adds: the engine built from source, a packaged dedicated server running on one rented cloud machine, crash reporting live, the Steamworks partner paperwork and store page started, and a first closed playtest with 10 to 30 invited players.
- Public builds never connect by raw IP address. Player-hosted matches go through the platform relay so the host's address is not exposed (on EOS, set relay control to force relays; its default also allows direct connections). Decide at the end of milestone 3, with measured server cost, whether public tests run on player hosts or on a small dedicated fleet in one or two regions; in a 1v1 fighter the host's zero-latency advantage is visible to players.
- Ranked play, anti-cheat and team modes move to after the public alpha.

Sources: <https://partner.steamgames.com/doc/features/playtest>, <https://partner.steamgames.com/doc/store/releasing>

### completeness-3 (high, partly upheld)

*About:* 1. Ground rules (with 4.6, 6 and 10)

Add to section 1:
- What we may match and what we may not. We match the genre's mechanics and its quality bar: responsiveness, readable wind-ups, hit feel, network quality. We do not reproduce any one game's move list, move names, element interaction table, animation poses and timings as a set, effect designs, characters, HUD layout, arenas, music or title. Making the assets ourselves does not make a copy original.
- Differentiation sheet, signed off in pre-production before any move is animated for the game: our own setting and element set (if we keep the four classical elements, at least one structural difference such as paired elements, a different resource or a different win condition); three design pillars that no single reference game shares; a one-page kit for element one that does not map one-to-one onto any existing game's kit.
- Reference rules. Study at least five games across neighbouring genres (arena brawlers, melee duel games, hero shooters, platform fighters) and write down principles, such as typical startup lengths and how telegraphs read, not specific moves. Animation reference is filmed martial arts, dance and sport and the team's own video, never another game's attack copied pose by pose. No ripping, tracing or rotoscoping of another game's assets, and no competitor footage on screen while a specific move, effect or HUD element is being made.
- The one-game test at every milestone review: if a stranger could map our move list, HUD or an arena onto a single existing game, change it before it ships.
- Names and franchises. Search the title in the USPTO, EUIPO and WIPO Global Brand Database as well as the stores. Stay away from the vocabulary and iconography of existing elemental franchises, for example the 'bending' terms and nation designs of Avatar: The Last Airbender.
- Have a games or IP lawyer look at the title, store page and trailer before they go public. This section is not legal advice.
In 4.6, label the fire, water, earth and air recipes 'examples, if you keep the classical elements'. In section 10, write 'each element needs eight or so moves (about 32 for four elements)'.

Sources: <https://gg.deals/game/flowbound/>

### completeness-4 (high, partly upheld)

*About:* missing

Add to section 3: '8. Business model. Decide free to play or paid before the backend is designed. Free to play brings the larger player pool a PvP game needs, but it needs an in-game store with a server-side record of what each player owns, a steady supply of things to sell and stronger anti-cheat (banned cheaters return for free), and you pay server costs for players who pay nothing. Paid is simpler to run but shrinks the pool. Tests before launch can be free either way (Steam Playtest). Write down how the game is still worth opening when ten people are online.'
Add to section 10: 'Population. The main commercial risk: a PvP-only game has nothing to play when nobody else is searching, and every extra mode, region and rank bracket splits the players again. Mitigations: one queue at alpha (1v1, one region group); fixed play sessions, for example two two-hour windows a week announced on Discord and Steam, so testers find each other; a clearly labelled bot match after 60 to 90 seconds of searching; private lobbies and a training room that work with nobody else online; no ranked queue and no extra modes until measured peak concurrency keeps the median wait under about a minute; one named person who owns the community channel, posts patch notes and collects feedback every week.'

Sources: <https://gg.deals/game/flowbound/>, <https://en.wikipedia.org/wiki/Spellbreak>

### completeness-5 (high, partly upheld)

*About:* 8. Team, tools and costs

Add a section 'Legal and store checklist' (start in milestone 3; finish four weeks before the first public build):
- Owner. Decide who legally owns the game: a company, or one named person as sole proprietor. That owner signs the Steamworks agreement and passes Valve's identity, tax and bank checks.
- Steam lead times. Valve requires 30 days between paying the app fee and release, asks for store-page review to be requested at least 7 business days ahead, and requires the page to be public as Coming Soon for at least two weeks before release. Open Steam Playtest sign-ups run from that store page; a closed playtest can run on Steam keys before the page is public.
- Ownership of the work. Written IP assignment to the owner from every contributor, paid or unpaid. A register of every third-party asset, plugin, font and sound with its licence and proof of purchase.
- Store disclosures. Complete Steam's content survey (it produces the age rating Steam requires for Germany and holds the AI-content questions), and fill in the anti-cheat field if Easy Anti-Cheat or any other kernel-mode anti-cheat ships.
- Privacy policy and EULA or terms, linked from the store page and the main menu, covering telemetry, crash reports, anti-cheat and a minimum age. Have a lawyer review both and budget for it.
- Chat. Ship the alpha without free-text or voice chat (preset pings and emotes only). Before enabling chat, add mute, block and report, name who acts on reports, and check your duties under rules such as the EU Digital Services Act and the UK Online Safety Act.
- Trademark. Once the name has passed the searches in section 1, file an application in your main markets.
- Credits and licence notices for Unreal Engine, Epic Online Services, Easy Anti-Cheat and every other third-party component, as their terms require.

Sources: <https://partner.steamgames.com/doc/store/releasing>, <https://partner.steamgames.com/doc/store/review_process>, <https://partner.steamgames.com/doc/store/coming_soon>, <https://partner.steamgames.com/doc/features/playtest>, <https://partner.steamgames.com/doc/gettingstarted/contentsurvey/germany>, <https://partner.steamgames.com/doc/store/review_process?l=english>

### completeness-6 (high, partly upheld)

*About:* 8. Team, tools and costs

Replace the 'Smallest workable team' and 'Costs' bullets with (keeping the royalty sentence as updated under completeness-7, and the line that Epic Online Services and Blender are free):
- Prototype and vertical slice: one gameplay and network programmer, one animator, one character and environment artist, one effects artist, and a named combat designer who spends at least half their time on design and balance (one of the four only if their other work is cut to match). Audio from a contractor or licensed libraries from the vertical slice on.
- From the alpha-plumbing milestone, online services, builds, tools and UI are a second programmer's work. Add that person, or add the time to the schedule.
- Budget, written before pre-production is signed off: (1) People: head count times months times monthly cost, written down even when the time is unpaid; normally well over 80% of the total. (2) Hardware: one minimum-spec test PC and one build machine. (3) Version control: Perforce P4 is free for up to 5 users and 20 workspaces on a server you run yourself; Perforce's hosted P4 Cloud is about US$39 per user per month. Part-timers and the build machine use up the free allowance quickly. (4) Services: crash reporting, telemetry storage, task tracker. (5) Servers: measure CPU per match on your own packaged server; monthly cost is then about peak concurrent matches times vCPUs per match times price per vCPU-hour times hours online, plus outbound data. As a first guess only, a few hundred US dollars a month per 100 concurrent players. (6) Audio and music. (7) Legal: owner or company set-up, EULA and privacy policy review, trademark. (8) Steam fee of US$100 per game, store-page art and a trailer. (9) Contingency of 20 to 30%.
- If the total cannot be carried for 18 months or more, cut scope to the public-alpha definition in section 9 before starting, not after.

Sources: <https://www.perforce.com/resources/vcs/helix-core-pricing>, <https://www.perforce.com/products/helix-core/free-version-control>, <https://aws.amazon.com/marketplace/pp/prodview-2xpecwarulgw2>, <https://www.perforce.com/perforce-and-cloud>

### completeness-7 (high, upheld)

*About:* 8. Team, tools and costs (and 10. Main risks)

Replace the engine entry in the tools bullet with: 'Unreal Engine 5.9, pinned. Start on 5.9 (released December 2026) and read its new EULA, dated 10 December 2026, before accepting it. Freeze the exact engine version at the end of the networked prototype and take only 5.9.x hotfixes after that, each tried on a branch first.'
Replace the royalty sentence in Costs with: 'Unreal is free to use; the royalty is 5% of a game's gross revenue above the first US$1 million per game (3.5% for games that qualify under Epic's Launch Everywhere with Epic terms). The new EULA asks for a Release Form when you ship: file it on time, and check whether the US$1 million exclusion depends on it.'
Add to section 10: 'Engine direction. In November 2026 Epic said Unreal Engine 6, from its Early Access on, will not include Blueprints or the Actor gameplay framework this plan is built on; gameplay there is written in Verse on Scene Graph. Epic's June 2026 roadmap targeted that Early Access for the end of 2027, which is a target, not a date. Epic says UE5 will keep getting targeted updates and fixes. This game is built and shipped on UE 5.9. We do not wait for UE6 and we do not migrate mid-project; an Early Access engine is not a base for a live multiplayer game. Keeping move data in tables (4.11) is cheap insurance.'

Sources: <https://www.unrealengine.com/news/whats-changing-in-the-unreal-engine-eula-with-5-9>, <https://www.unrealengine.com/en-US/eula-change-log/unreal>, <https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274>, <https://www.gamedeveloper.com/programming/unreal-engine-6-to-remove-blueprints-and-actor-gameplay-framework-from-the-beginning>, <https://80.lv/articles/unreal-engine-6-will-not-include-blueprints-gameplay-framework>, <https://www.pocketgamer.biz/epic-games-to-drop-blueprints-from-unreal-engine-6-as-ai-reshapes-migration-plans/>

### completeness-8 (medium, upheld)

*About:* 4.10 Online services and backend

Replace the second bullet of 4.10 with:
- Identity: the platform account only (SteamID or EOS Product User ID). No email-and-password system of our own. A dedicated server verifies the platform's auth ticket before it trusts an ID.
- Local data: graphics, audio, key bindings and sensitivity are saved on the client (GameUserSettings and Enhanced Input user settings), optionally synced through Steam Cloud. Nothing that affects other players is stored on the client.
- Alpha: unranked. Quick match is a lobby or session search filtered by region and build number; friends join by invite. Per-player numbers are collected for telemetry only.
- Ranked play, after alpha, needs all of the following: dedicated servers; results written only by the server with a server-side credential (on Steam, set leaderboard writes to 'Trusted'; on EOS, use a client policy that lets only the server credential ingest stats); a matchmaking queue service; a fleet manager that starts one server per match. Buy the queue and the fleet manager rather than build them, for example PlayFab, AccelByte, Edgegap or Amazon GameLift Servers, and check each vendor's current status and prices before committing: in 2026 Hathora closed its game hosting and Unity handed Multiplay to another operator. Rating maths (Elo or Glicko-2 for 1v1, OpenSkill for teams) is the last and smallest step. Budget three to four months of one programmer for ranked play.

Sources: <https://docs.unity.com/en-us/multiplay-hosting>, <https://status.unity.com/info_notices/362941>, <https://gamesbeat.com/hathora-acquired-will-exit-game-infrastructure-biz-and-hand-over-customers-to-nitrado/>, <https://www.gamespress.com/Nitrado-and-Hathora-collaborate-on-customer-transition-to-GameFabric>, <https://docs.edgegap.com/docs/tools-and-integrations/switch-from-hathora>, <https://gameye.com/best-game-server-hosting/>

### completeness-9 (medium, partly upheld)

*About:* 5. How one attack is built, end to end (and 9. Milestones)

Add a section 'Quality process':
- Exit test for milestone 2: two people on different home networks play ten rounds through the relay without a disconnect. The same build is played in the editor with network emulation in both net modes, at 120 ms round trip with 2% loss and at 200 ms with 5% loss (the editor's latency settings are per direction; set them so the ping shown in game reads the target). At 120 ms the dash does not rubber-band; at 200 ms the game stays playable; there is no crash at either. The share of hits the attacker's screen showed but the server refused is logged and stays under an agreed limit (start with 5% at 120 ms).
- Exit test for milestone 3: the closed playtest's 10 to 30 players each complete a session, and a forced test crash from a packaged build arrives in the crash service; the minimum PC holds 60 frames per second in a fixed stress scene (for example eight projectiles, two walls and two ultimates on screen); bot-versus-bot matches run for two hours on a dedicated server with no crash and no memory growth.
- Rhythm: one recorded team playtest a week on the nightly build; an external playtest every four to six weeks from the vertical slice on; a bug tracker with severity levels and one person who triages; a written definition of done for a move (animation, effects, sound, icon, data row, tested at 120 ms, readable from 20 metres).
- Budgets set in pre-production and measured on the nightly build: frame time on the minimum PC, translucent overdraw per move, bandwidth per client, server CPU per match.
- Balance: one owner. Every match logs build number, elements, each move's uses, hits and damage, and the result. Review after every test session; change numbers at most once per test cycle and publish the changes. Once there are two elements, watch the win rate of each matchup: outside 45 to 55% over a few hundred matches is a reason to investigate, and smaller samples prove nothing.

### completeness-10 (medium, upheld)

*About:* 4.10 and 4.11

In 4.10, change 'automatic crash reporting' to 'crash reporting, set up as described in 4.11'. Add to 4.11, 'Release pipeline':
- Once you have your own Steam app, the build machine uploads every green nightly build to a private Steam branch. A 'playtest' branch is promoted by hand after the weekly team playtest. The default branch changes only on announced patch days, and the previous build stays available as a rollback branch.
- Every build carries its changelist number: shown on the main menu, written into telemetry and crash reports, and set as a session attribute so that quick match only finds hosts and servers on the same build. On patch day dedicated servers are updated first and old ones are drained.
- Crash reporting: enable 'Include Crash Reporter' in the packaging settings, point it at your crash service, for example Sentry or BugSplat ([CrashReportClient] DataRouterUrl in DefaultEngine.ini; confirm the setting names for your engine version), and have the build machine upload debug symbols for every published build. Force a crash in a packaged build and confirm the report arrives before the first outside playtest.
- Patch notes go out with every promoted build.

### completeness-11 (medium, partly upheld)

*About:* 4.8 Match framework and UI

Add to 4.8, 'Abnormal endings and spectating' (decide the rules in milestone 2; they touch GameMode, UI and result reporting):
- A client drops: in the 1v1 alpha the match ends and the remaining player wins. A grace period (20 to 30 seconds to return before forfeiting) and rejoin come with team modes and ranked play.
- The host drops on a listen server: everyone returns to the menu with a clear message and the match is void; nothing is recorded. This is one more reason ranked play needs dedicated servers.
- Rejoin, when you build it, works only while the host or server is still running. Unreal's GameMode class (AGameMode, not AGameModeBase) keeps a leaver's PlayerState on an inactive-player list and hands it back on reconnect, but ability-system state is not restored for you, so decide what is kept (team, element, round score) and what resets (health, energy, cooldowns).
- Idle: a player idle in element select gets a default pick when the timer ends; a player idle during a round is treated as a disconnect.
- Spectating: in team modes a knocked-out player's camera follows a living team-mate. Build it on the engine's spectator support so that a free observer camera for casting and for reviewing playtests can be added later.
- Show every player's ping and a connection-quality icon in the lobby and in the match, and the host's region in the lobby list.

### completeness-12 (medium, upheld)

*About:* 4.8 Match framework and UI

Add a section 'First-time player experience and options':
- Onboarding: in milestone 3, a training room with a bot and a move list that shows each move's input and cost (short clips can come later). In milestone 4, a guided first session of about five minutes (move, aim, light, heavy, guard, dash, one special), offered before the first online match and skippable.
- Settings (milestone 3): resolution, window mode, quality presets, frame-rate cap, field of view, mouse and stick sensitivity, invert Y, separate volume sliders, key and gamepad rebinding, hold or toggle for guard.
- Accessibility (milestone 3): team and danger colours chosen to survive the common colour-vision deficiencies and backed by a shape or outline cue, plus a colour-blind option; sliders that take camera shake and hit flash down to zero; no full-screen flash faster than three times a second; subtitles or icons for warnings that are otherwise audio-only.
- Localisation (from the first widget): all player-facing text in FText or String Tables, no text baked into textures, and a font that covers the character sets you plan to ship. English only at alpha is fine; the rule is what keeps translation cheap later.
