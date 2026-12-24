> **Superseded.** This is the first draft, written before the review. Do not follow it. It is kept only so that the section numbers in [appendix-review-findings.md](../appendix-review-findings.md) can be followed. The current plan starts at [01-plan.md](../01-plan.md).

# Build plan: an original elemental arena fighter in Unreal Engine and Blender

Draft for review · 24 December 2026

## 1. Ground rules

- This is a plan for an **original game in a genre**, not a copy of an existing title. The genre reference is the third-person elemental PvP arena fighter (for example Spellbreak and Flowbound). Study several games to learn what the genre expects; do not reuse any one game's name, characters, move sets, animations, maps, UI, music or look.
- Pick your own title early and check it against Steam, itch.io, the app stores and trademark databases. "Flowbound" is already used by a Steam game and several other projects.
- Extracting or tracing another game's assets is off the table. Every animation, model, effect and sound is either made by the team or properly licensed.

## 2. The target in one paragraph

Players fight in small arenas from an over-the-shoulder camera. Each player picks one element for the match. Every element has a light attack, a heavy attack, a guard, a movement ability, two or three special moves and an ultimate, all paid for from one energy bar. Attacks are aimed skill shots: projectiles, walls, waves and close-range strikes. The first playable version is 1v1 over the network; 2v2 and 3v3 come later.

## 3. Decisions to make before writing code

1. **Identity.** Name, world, and whether you use the four classical elements or your own set. A stylised art style is cheaper to produce and runs better than realism.
2. **Version 1 scope.** 1v1 only, one arena, one element finished to a high standard before a second is started.
3. **Hosting for version 1.** Player-hosted matches (a listen server) cost nothing and are enough for a prototype and friendly play. Ranked play later needs dedicated servers.
4. **Minimum PC.** Choose it now (for example a GTX 1060-class card at 1080p and 60 frames per second) and test on it monthly.
5. **Base project.** Start from the Third Person template and add the Gameplay Ability System yourselves, reading Epic's Lyra sample as a reference. Building directly on Lyra saves work only if someone on the team already understands it.
6. **Skeleton.** Use a skeleton compatible with the Unreal mannequin so that Epic's free animation sets and retargeting work without extra effort.
7. **Languages.** C++ for the foundation (attributes, ability system setup, movement extensions, projectiles, networking); Blueprints for individual abilities, UI and effect hookups.

## 4. Systems to build

### 4.1 Character, movement and camera
- Base class: `ACharacter` with the Character Movement Component (CMC). It already gives client-side prediction and server correction for walking, jumping and falling.
- Double jump is built in (`JumpMaxCount`).
- Dashes and other short bursts: gameplay abilities that move the character with root-motion-source ability tasks (constant force, move-to-force, jump force). These run through the CMC's prediction.
- Sustained special movement (sliding, gliding, riding a rock): a custom movement mode in a C++ subclass of the CMC.
- Camera: Spring Arm plus Camera with a shoulder offset, a shoulder-swap input and collision testing. The aim point is a line trace from the camera through the screen centre; attacks leave the hand socket and travel toward that point.
- Input: Enhanced Input (Input Actions and Mapping Contexts), which also supports gamepads and player key rebinding.
- Mover is Epic's newer movement framework and the intended successor to the CMC. Check its status for your engine version before choosing it; the CMC remains the proven, well-documented option.

### 4.2 Combat framework: the Gameplay Ability System (GAS)
- Ability System Component on the PlayerState for players, replication mode Mixed.
- Attribute set in C++: Health, MaxHealth, Energy, MaxEnergy, UltimateCharge, plus a temporary Damage meta-attribute.
- One Gameplay Ability per move. Costs and cooldowns are Gameplay Effects. Damage, burn, slow, freeze and armour are Gameplay Effects.
- Gameplay Tags carry state (Blocking, Stunned, Airborne, Element.Fire) and gate what can be activated.
- Gameplay Cues play the cosmetic side: effects, sounds, camera shake.
- GAS predicts ability activation on the owning client, so attacks feel instant; the server remains the authority and can reject.
- Useful built-in ability tasks: PlayMontageAndWait, WaitGameplayEvent, WaitInputRelease (charged attacks), the root-motion tasks.

### 4.3 Attacks: projectiles, close-range hits, walls
- **Projectiles.** An actor with a collision sphere, a Projectile Movement Component (speed, gravity scale, optional homing or turn rate) and a Niagara trail. The server spawns it when the attack's animation notify fires. Use dedicated collision channels for projectiles and element walls, ignore the owner and team-mates, and sweep each tick so that fast shots do not tunnel through thin targets.
- **Hiding latency.** For fast shots, the firing client spawns a cosmetic projectile immediately and the server's projectile replaces it. Slow projectiles need no trick.
- **Clash rules.** When two attacks meet, look the pair up in a data table (element A, element B, size class) to decide the outcome: both destroyed, bigger survives, one passes through, or a transformation. Designers tune the table without code changes.
- **Close-range hits.** An Anim Notify State opens a hit window; while it is open, sweep a sphere from the hand or foot socket's previous position to its current one each tick and record each target once.
- **Walls and shields.** Spawned actors with their own health and collision, placed by an aim trace onto the ground.
- **Guard and parry.** Holding guard applies an effect with a Blocking tag and damage reduction. A parry is a short window at the start of the guard that reflects a projectile by reversing its velocity and changing its owner.
- **Pooling.** Once many projectiles are on screen, reuse actors from a pool instead of spawning new ones.

### 4.4 Hit resolution and game feel
- Damage is a Gameplay Effect whose magnitude is set by the caller from the move's data.
- **Knockback** is a launch velocity taken from the move's data (direction, force, vertical lift), applied on the server with `LaunchCharacter` or a root-motion source with a strength curve. Hit-stun is a timed effect whose tag blocks ability activation.
- **Hit-stop** is cosmetic: each client pauses the animation of attacker and victim for roughly 0.05 to 0.12 seconds. Do not change actor time dilation on the server; it fights movement replication.
- Add camera shake, a brief flash on the victim's material, an impact effect and a layered sound through one Gameplay Cue.
- **Hit reactions.** Additive flinch animations for light hits, short montages for heavy hits, and the Physical Animation Component to blend a little simulated motion into the upper body. A knockout switches the mesh to ragdoll through its Physics Asset.

### 4.5 Animation system
- Animation Blueprint with a locomotion base, an Aim Offset so the upper body follows the crosshair, and Layered Blend Per Bone so attacks play on the upper body while the legs keep moving.
- Attacks are Animation Montages with sections (wind-up, release, recovery) and notifies on exact frames.
- Root motion for lunges and slams, enabled from montages only, which the CMC replicates.
- Locomotion: simple blend spaces are enough for the prototype. Motion Matching with Epic's Game Animation Sample Project gives much better movement later at some memory and CPU cost.
- Foot placement and small procedural adjustments with Control Rig.

### 4.6 Effects and audio
- Niagara for all effects. Fire: flipbook sprites, mesh flames, a light. Water: meshes and ribbons with panning normal maps and refraction, plus splash particles. Earth: rock meshes from Blender, dust, ground decals, debris. Air: distortion, ribbon trails, dust pulled along.
- Materials do most of the work: panning noise, erosion for dissolves, fresnel rims.
- Real-time fluid simulation is too expensive for a competitive multiplayer game on a modest PC; bake simulations to flipbooks instead.
- Readability beats beauty: clear silhouettes, team colour on effects, wind-ups the opponent can read.
- Audio with MetaSounds or Sound Cues: cast, travel loop, impact and element layer for every move, with concurrency limits.

### 4.7 Networking
- Unreal's built-in replication with the server as authority.
- **Listen server first.** One player hosts. It costs nothing, but the host has no latency, could cheat, and the match ends if the host leaves (Unreal has no built-in host migration).
- **Dedicated servers for ranked play.** Fair and cheat-resistant, but they cost money to run and need the engine compiled from source to build a server target.
- Prediction: movement by the CMC, ability activation by GAS, projectiles by the cosmetic-twin technique above. Being hit is never predicted; it comes from the server.
- Lag compensation for close-range and very fast attacks is not built into the engine. Either keep a short history of hitbox positions on the server and rewind to the attacker's view, or validate client-reported hits with tolerance checks.
- Test with simulated latency and packet loss (editor network emulation) from the first week, with at least two clients.

### 4.8 Match framework and UI
- GameMode holds the rules on the server; GameState replicates the phase and timers; PlayerState holds team, element and score.
- Match flow: waiting for players, element select, countdown, round, round end, match end, rematch.
- UI in UMG, with the CommonUI plugin for gamepad-friendly menus: main menu, lobby, element select, HUD (health, energy, ultimate, crosshair, move icons), scoreboard, settings with key rebinding, results screen.

### 4.9 Bots and arenas
- Bots with StateTree or Behavior Trees plus the Environment Query System for positioning. Simple rules by distance, with adjustable reaction time and aim error. Bots are also the fastest way to test abilities alone.
- Arenas: grey-box with the editor's modelling tools, playtest, then build a modular kit in Blender. Small, readable, mostly symmetrical. Prefer baked or very cheap lighting for stable frame rates.

### 4.10 Online services and backend
- Sessions, lobbies and peer-to-peer relay from Steam (Steamworks, Steam Datagram Relay) or Epic Online Services (free; also provides Easy Anti-Cheat and voice).
- Ranking with Elo or Glicko-2 for 1v1 and a team-aware system such as OpenSkill for team modes; leaderboards and player data in the same service or a small backend of your own.
- Telemetry on match results and move usage for balance, and automatic crash reporting from the first external playtest.

### 4.11 Pipeline and tooling
- Version control that copes with large binary files and file locking: Perforce (free for small teams) or Git with LFS and locking. Unreal assets cannot be merged, so two people must not edit the same asset at once.
- Move stats in Data Tables or Data Assets so designers can tune without programmers.
- A build machine that packages the game nightly, a naming convention, and the Gameplay Debugger and `showdebug abilitysystem` for diagnosis.

## 5. How one attack is built, end to end
1. **Paper design.** Startup, active and recovery time; damage; energy cost; projectile speed and size; knockback; what it can cancel into.
2. **Blender.** Animate on the game skeleton at 30 or 60 frames per second: anticipation, a strong release pose, follow-through, return to idle. Model any mesh the effect needs (rock, ice shard, slash arc).
3. **Export and import.** FBX into Unreal as an Animation Sequence.
4. **Montage.** Sections for wind-up, release and recovery; notifies for "spawn projectile", "hit window begin/end", "combo window", effect and sound cues.
5. **Ability.** A Gameplay Ability checks cost and tags, commits, plays the montage, waits for the notify event, and asks the server to spawn the projectile from the hand socket toward the aim point.
6. **Projectile and hit.** The projectile moves by its data. On overlap it resolves a clash through the table or applies damage, knockback and status effects to a character.
7. **Feel.** Hit-stop, camera shake, flash, impact effect, sound, hit reaction.
8. **Tune.** Adjust numbers in the data table and notify positions in the montage; play it against a bot and over simulated lag; repeat.

Typical timings at 60 frames per second: a light attack starts in about 6 to 10 frames, a heavy attack in about 20 to 40, and recovery is longer for stronger moves.

## 6. "Physics": what is simulated and what is not
- **Not simulated:** character movement, projectile flight, knockback. These are deterministic rules and tuned curves, because they must be fair and must replicate over a network.
- **Simulated with Chaos, cosmetic only:** debris from broken rock and ice walls (Geometry Collections, or cheaper pre-fractured meshes made with Blender's Cell Fracture add-on), cloth, hair and ragdolls. Replicate only the event ("wall broke"), and let each client simulate its own debris.

## 7. Blender to Unreal pipeline
- **Rig.** Either skin your character to the Unreal mannequin skeleton, or use your own skeleton and bring Epic's animations across with the IK Rig and IK Retargeter. In Blender, Rigify (free, built in) or Auto-Rig Pro (paid, with an Unreal export preset) provide the control rig.
- **Export pitfalls.** Unreal works in centimetres, so fix unit scale once and keep it. Leave the armature object named "Armature" so the importer does not add an extra root bone. Turn off "Add Leaf Bones". Bake to deform bones only. Keep one frame rate.
- **Add-ons.** Epic's "Send to Unreal" Blender add-on automates export and import.
- **Sources of motion.** Hand keyframing in Blender; motion capture from a suit or from video (markerless tools), cleaned up in Blender; Mixamo and Fab packs for placeholders, subject to their licences.
- **Inside Unreal.** Control Rig and Sequencer can author or adjust animation without leaving the engine.

## 8. Team, tools and costs
- **Smallest workable team:** one C++ gameplay and network programmer, one animator, one 3D artist, one effects and materials artist, with design, UI and audio shared or part-time. One experienced person can prototype alone, slowly.
- **Tools:** Unreal Engine 5 (latest stable release), Visual Studio or Rider, Blender, a texturing tool, an audio editor, version control, a task board.
- **Accounts:** Epic Games developer account (engine source access and Epic Online Services), Steamworks.
- **Costs:** Unreal is free to use, with a 5% royalty on a game's gross revenue above 1 million US dollars. Steam charges a 100 US dollar fee per game. Epic Online Services and Blender are free. Dedicated servers are a running cost that grows with player count.
- **Free learning material from Epic:** Lyra Starter Game (GAS, multiplayer, teams, bots, CommonUI) and the Game Animation Sample Project (more than 500 locomotion animations with Motion Matching).
- **Store rules:** Steam asks developers to disclose AI-generated content. Check every third-party asset's licence before it enters the project.

## 9. Milestones
1. **Pre-production, 1 to 2 weeks.** Decisions in section 3, one element's move set on paper, a grey-box arena sketch.
2. **Networked combat prototype, 4 to 6 weeks.** One character, one element, light and heavy attack, guard, dash, one arena, two players on a listen server, placeholder animation.
3. **Vertical slice, 6 to 8 weeks.** That element finished: final animation, effects, sound, hit feel, rounds, HUD, a bot.
4. **Content, 8 to 12 weeks.** Remaining elements, clash table, 2v2 and 3v3, two or three arenas.
5. **Online, 6 to 10 weeks.** Sessions and matchmaking, ranking, dedicated servers, anti-cheat, Steam playtest.

About six to nine months to a public alpha for a small team that already knows Unreal; longer if multiplayer is new to the team.

## 10. Main risks
- **Netcode.** The hardest part and the most expensive to retrofit. Networked from the first week.
- **Scope.** Four elements times eight or so moves, each needing animation, effects, sound and balance. Finish one element before starting the next.
- **Animation quality.** It carries the whole game. Budget for an animator, not only a modeller.
- **Performance.** Translucent effects stacked on screen are the usual frame-rate killer. Test on the minimum PC.
- **Cheating.** Player-hosted ranked matches cannot be trusted.
- **Originality.** A look-alike of a specific game invites takedowns and player backlash; a distinct identity is also a commercial advantage.
