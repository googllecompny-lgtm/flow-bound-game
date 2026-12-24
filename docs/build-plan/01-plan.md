# Build plan: an original elemental arena fighter in Unreal Engine and Blender

As of 24 December 2026. Exported from the live document; see [README](README.md).

A four-person team that is new to Unreal multiplayer should plan on about 10 to 14 months to reach a public alpha of an original third-person elemental PvP fighter built with Blender and Unreal Engine. The plan gets one element fighting over the network first, tested against both server types, and adds everything else after that.

## Ground rules

This is a plan for an original game in a genre, not a copy of an existing title.

- **What may be matched.** The genre's mechanics and its quality bar: responsiveness, readable wind-ups, hit feel and network quality.
- **What may not be reproduced.** Any one game's title, characters, move list, move names, element interaction table, animation poses and timings as a set, effect designs, HUD layout, arenas or music. Making the assets yourselves does not make a copy original.
- **Differentiation sheet,** signed off before any move is animated. It holds your own setting and element set, three design pillars that no single reference game shares, and a one-page kit for element one that does not map one-to-one onto any existing game's kit. If you keep the four classical elements, add at least one structural difference, such as paired elements, a different resource or a different win condition.
- **Reference rules.** Study at least five games across neighbouring genres and write down principles, not specific moves. Animation reference is filmed martial arts, dance, sport and the team's own video. No ripping, tracing or rotoscoping of another game's assets.
- **The one-game test** at every milestone review: if a stranger could map your move list, HUD or an arena onto a single existing game, change it before it ships.
- **Code name.** Choose a neutral internal code name before the Unreal project is created, and use it for the repository, the project, the executable and the store entries. Do not use a reference game's name, a respelling or a sound-alike, even as a working title. "Flowbound" is already used by a Steam game and several other projects.
- **Franchises.** Stay away from the vocabulary and iconography of existing elemental franchises, for example the "bending" terms and nation designs of Avatar: The Last Airbender. Do not name other games in store text or adverts.

The title searches, the lawyer review and the full store checklist are in [Online, release and legal](04-online-release-legal.md).

## Decisions before any code

1. **Identity.** Name, world and element set, recorded in the differentiation sheet. A stylised art style is cheaper to produce and runs better than realism.
2. **Public alpha scope.** 1v1 only, two finished elements, one arena, unranked quick match and private lobbies, a training room with a bot, settings, crash reporting, and the legal and store checklist done. Everything else comes after alpha.
3. **Business model.** Free to play or paid, decided before any backend is designed. Free to play brings the larger player pool a PvP game needs, but it needs a store with a server-side record of ownership and stronger anti-cheat, and you pay server costs for players who pay nothing. Write down how the game is still worth opening when ten people are online.
4. **Hosting.** The alpha runs on player-hosted matches through the platform relay. Ranked play on dedicated servers is a later, optional project.
5. **Minimum PC and rendering.** GTX 1060 6 GB or RX 580 8 GB, quad-core CPU, 1080p at 60 frames per second on the lowest preset. A new Unreal project starts with Lumen and Virtual Shadow Maps on, which that PC cannot hold, so turn them off in week one.
6. **Engine version, pinned.** On 24 December 2026 the newest release is Unreal Engine 5.9.0 (10 December 2026, no hotfix yet). Start on 5.8.4, or on 5.9 once its first hotfix is out and every plugin and add-on you depend on lists it. Move at most once, before the vertical slice. Never build on Preview releases.
7. **Movement framework.** The Character Movement Component. Mover, its planned successor, is still Experimental in 5.9.
8. **Base project.** The C++ Third Person template, base variant, with the Gameplay Ability System added by the team. Lyra is a reference to read, not the base, unless someone on the team already understands it.
9. **Skeleton route.** Epic's mannequin skeleton, or your own skeleton with retargeting, proven by a round-trip test before production animation starts.
10. **Languages.** C++ for the foundation (attributes, ability system set-up, movement extensions, projectiles, networking). Blueprints for individual abilities, UI and effect hookups.
11. **Latency policy.** Who decides hits, how much lag is compensated and how wide parry windows are, written down before combat is built.
12. **Version control.** Chosen before the first asset is committed.

Items 5, 7, 8 and 11 are detailed in [Engineering notes](02-engineering-notes.md), item 9 in [Animation pipeline](03-animation-pipeline.md), and item 12 in [Online, release and legal](04-online-release-legal.md).

## What to build

Fourteen systems make up the game. Each row is detailed in [Engineering notes](02-engineering-notes.md).

| System | What it does | Built with |
| --- | --- | --- |
| Character and camera | Strafing movement, dash, double jump, over-the-shoulder aim | Character Movement Component, Spring Arm, Enhanced Input |
| Ability system | Every move with its cost, cooldown, damage and status effects | Gameplay Ability System (GAS) |
| Projectiles | Aimed elemental shots that look instant to the shooter | A C++ projectile base class; client aim sent as target data |
| Close-range hits | Hit shapes defined in move data and confirmed by the server | Shapes relative to the capsule, sweeps, server validation |
| Walls and solid objects | Blocking, rideable and breakable objects that move by rule | Replicated state plus time-driven curves; cosmetic debris per PC |
| Hit reactions | Pushback, launch, hit-stun, hit-stop | Root-motion sources, LaunchCharacter, tags read by the movement component |
| Animation | Strafe locomotion, attack montages, aim, reactions | Animation Blueprint, montages, notifies |
| Effects and audio | Effects that read the same on every quality setting; impact sound | Niagara in two layers, MetaSounds |
| Networking | Server authority, prediction, a written latency policy | Default replication, tested in both editor net modes |
| Match and UI | Rounds, element select, HUD, menus, settings, training room | GameMode, GameState, PlayerState, UMG with CommonUI |
| Bots | Practice opponents and slot fillers | StateTree with the Environment Query System |
| Arenas | Small, readable, mostly symmetrical maps | Grey-box in the editor, then a modular kit from Blender |
| Online | Lobbies, invites, relay; ranked play later | Online Subsystem with Steam or Epic Online Services |
| Pipeline | Version control, nightly builds, crash reports, telemetry | Perforce or Git LFS, a build machine, a crash service |

## How one attack is built

The feel of an attack comes from tuned timing and numbers, not from the physics engine. Every move goes through the same nine steps.

1. **Paper design.** Startup, active and recovery time in milliseconds; damage; energy cost; projectile speed and size; hit shapes relative to the character's capsule; pushback or launch; full-body or upper-body slot; what it can cancel into.
2. **Blender.** Animate on the game skeleton at 30 or 60 frames per second: anticipation, a strong release pose, follow-through, and a return to one shared combat-ready pose. Model any mesh the effect needs.
3. **Export and import.** One action per FBX file, imported into Unreal as an Animation Sequence on the project's Skeleton.
4. **Montage.** Sections for wind-up, release and recovery, a short blend-in of about 0.03 to 0.08 s, and notifies for effects, sound, the local cosmetic projectile and cancel windows.
5. **Ability.** A Gameplay Ability checks cost and tags, commits and plays the montage. At release, the attacker's PC traces from its camera and sends the aim to the server as target data.
6. **Server.** The server runs the move's timings on its own clock, checks the aim claim, and spawns the real projectile from a fixed offset relative to the capsule. It does not use the hand bone, because a server does not update bones by default.
7. **Hit.** The server applies damage, pushback or launch, hit-stun and status effects.
8. **Feel.** One Gameplay Cue plays on every PC: a held pose for 0.05 to 0.10 s (hit-stop), camera shake, flash, impact effect and sound, then the hit reaction.
9. **Tune.** Change numbers in the data table and notify positions in the montage, play against a bot and at 120 ms simulated lag in both net modes, and repeat.

Starting timings, to tune by playtest: a light attack starts in about 100 to 170 ms and recovers in 200 to 300 ms. A heavy attack starts in about 330 to 670 ms and recovers for longer. A close-range attack that the opponent is meant to block on reaction needs roughly 400 ms or more of readable wind-up, because a defender needs 200 to 250 ms to react plus the network delay between the two players.

## Who does what when an attack fires

![How one attack flows between the attacking player, the server and the other players](img/attack-flow.png)

Read down the middle column: the server is the only place where a hit is decided, and the other two columns only show what it sends them.

## Physics: what is simulated and what is not

Nothing that affects the fight is left to the physics solver.

- **Rule-driven, never rigid-body simulated:** character movement, projectile flight, pushback and launches, and every object that can block, carry, push or damage a player (walls, rising pillars, ridden rocks, boulders, waves). They move by the Character Movement Component, the Projectile Movement Component, root-motion sources, or a position worked out from a replicated start time.
- **Why.** These must feel the same every time and agree across the network. The model is server authority with client prediction: machines agree closely and the server settles any difference.
- **Simulated with Chaos, cosmetic, on each PC separately:** debris, cloth, secondary motion and knockout ragdolls. Simulated bodies use their own collision channel, which capsules, projectiles, walls, gameplay traces and the camera ignore. Replicate the event or state, never the bodies.
- **Never** combine Simulate Physics with Replicate Movement on a gameplay object. A boulder is a bouncing projectile whose mesh is rotated by distance travelled. A rising wall follows a curve of time since its replicated start.

## Team, tools and budget

The smallest team that can carry this plan is four specialists plus a named combat designer, with a second programmer from the alpha milestone.

**People**

- Prototype and vertical slice: one gameplay and network programmer, one animator, one character and environment artist, one effects artist, and a combat designer who spends at least half their time on design and balance. Audio comes from a contractor or licensed libraries from the vertical slice on.
- From the alpha milestone, online services, builds, tools and UI are a second programmer's work. Add that person or add the time to the schedule.
- The animator starts on day one of the prototype, not at the vertical slice.

**Tools and accounts**

| Item | Choice | Note |
| --- | --- | --- |
| Engine | Unreal Engine 5.8.4, or 5.9 after its first hotfix | One exact version for the whole team and the build machine |
| Modelling and animation | Blender 5.2 LTS or 5.3 | Use the version your rig and export add-ons list |
| Rigging | Auto-Rig Pro (paid), or Rigify plus a game-rig step | Auto-Rig Pro is the lower-risk route for a first project |
| Code | Visual Studio or Rider | C++ project from the start |
| Version control | Perforce P4, or Git with LFS and file locking | Decide before the first asset is committed |
| Accounts | Epic Games account, Steamworks partner account | Steamworks needs identity, tax and bank checks, so open it during the prototype |
| Free references from Epic | Lyra Starter Game, Game Animation Sample Project | Use the copy that matches your engine version |

**Costs**

- Unreal Engine is free to use. Epic takes a 5% royalty on a game's lifetime gross revenue above 1 million US dollars, or 3.5% for games that qualify under Launch Everywhere with Epic. Read the EULA for the version you install, because 5.9 arrived with a revised one.
- Steam charges 100 US dollars per game and keeps 30% of sales.
- Epic Online Services and Blender are free.
- Dedicated servers, if ranked play is built later: as a first guess, several hundred to about 3,000 US dollars a month for 100 players in matches around the clock, depending on tick rate and provider. Measure your own packaged server before budgeting.
- People are normally well over 80% of the total. Write the budget before pre-production is signed off: people (even when the time is unpaid), a minimum-spec test PC and a build machine, version control, crash and telemetry services, audio, legal review, store art and a trailer, and a contingency of 20 to 30%.
- If the total cannot be carried for 18 months or more, cut scope to the public-alpha definition before starting, not after.

## Milestones

![Roadmap of five phases from learning spike to public alpha](img/roadmap.png)

The phases add up to 37 to 52 weeks if nothing overlaps. With holidays, illness and rework, that means about 10 to 14 months to public alpha for a four-person team new to Unreal multiplayer.

1. **Learning spike, 4 to 6 weeks.** Programmer: a throwaway project with one predicted projectile ability and one dash that hold up at 150 ms simulated round trip in both net modes. Animator: one attack taken from Blender to a montage with root motion on the game skeleton. Effects artist: one cast, trail and impact inside an agreed particle budget. If any of the three is not done after six weeks, re-scope before going on.
2. **Pre-production, 3 to 4 weeks,** which may overlap the spike. The decisions in this plan, the differentiation sheet, name clearance, element one on paper and a grey-box arena. Version control, a nightly build and a naming convention work before the first real asset is made.
3. **Networked combat prototype, 10 to 14 weeks** (4 to 6 only with a programmer who has shipped GAS multiplayer before). One character, one element, light and heavy attack, guard, dash and one arena. In the same phase: Steam or Epic Online Services chosen, a friend joining by invite through the relay by about week 4, and one playtest a week between two homes. Exit test: two people on different home networks play ten rounds without a disconnect, and the dash does not rubber-band at 120 ms.
4. **Vertical slice of element one, 10 to 14 weeks.** Final animation, effects, sound and hit feel, rounds, HUD, a bot and the training room. In the same phase: the engine built from source, a packaged dedicated server on one rented machine, crash reporting live, and the Steamworks paperwork and store page started. It ends in the first closed playtest with 10 to 30 invited players.
5. **Second element and alpha build, 10 to 14 weeks.** Matchups and clash rules, the guided first session, alpha hosting, the store page live and the legal items done.

After alpha: 6 to 10 weeks per additional element, 4 to 6 weeks per arena, 8 to 12 weeks for team modes, and ranked play only when measured player numbers support it. The full scope (four elements, team modes, several arenas, ranked play) is roughly 18 to 30 months for this team.

These are planning ranges, not promises. Re-estimate at the end of the prototype from the measured days per finished move, starting from an assumption of 8 to 15 person-days per move, and cut scope before quality.

## Main risks

- **Netcode.** The hardest part and the most expensive to retrofit. Every feature is tested in both editor net modes from the first week, and two homes play over the real internet every week from the prototype on.
- **Scope and the animation backlog.** A shared set of about 35 to 45 clips (strafe locomotion, jumps, dashes, guard, parry, flinches, knockdown, knockout) comes before any element, and each element adds about 10 to 12 more. As a planning estimate that is five to ten animator-months for four elements. Finish one element before starting the next.
- **Too few players online.** A PvP-only game has nothing to play when nobody else is searching, and every extra mode, region and rank bracket splits the players again. Keep one queue at alpha, announce fixed play sessions, offer a clearly labelled bot match after 60 to 90 seconds of searching, and make private lobbies and the training room work with nobody else online.
- **Performance and hitches.** Stacked translucent effects are the usual frame-rate killer, and a freeze the first time a move is used decides exchanges. Run a worst-case scene on the minimum PC every week.
- **Cheating.** A player-hosted ranked match cannot be trusted. Dedicated servers make health, damage and movement authoritative, but they do not stop client-side automation, so validate everything a client reports.
- **Originality.** A look-alike of one specific game invites takedowns and player backlash. Apply the one-game test at every milestone review.
- **Engine direction.** Epic has announced Unreal Engine 6, with early access targeted for the end of 2027 and gameplay moving to the Verse language. This game is built and shipped on Unreal Engine 5; do not wait for the new engine and do not migrate mid-project. Keeping move data in tables is cheap insurance.

## Sources

Version, licence, price and store facts were read on 24 December 2026 through search-engine extracts of these pages, not by opening the pages themselves. Re-check any of them before relying on it.

- **Epic, engine and licence:** [Unreal Engine 5.9 is now available](https://www.unrealengine.com/news/unreal-engine-5-9-is-now-available), [5.9 release notes](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes), [What's changing in the EULA with 5.9](https://www.unrealengine.com/en-US/news/whats-changing-in-the-unreal-engine-eula-with-5-9), [licence page](https://www.unrealengine.com/license), [engine source](https://github.com/UnrealEngine/UnrealEngine)
- **Epic, Unreal Engine 6:** [State of Unreal 2026](https://www.unrealengine.com/en-US/news/state-of-unreal-2026-top-news-from-the-show), [An update on Blueprints and the path to UE6](https://www.unrealengine.com/news/an-update-on-blueprints-and-the-path-to-ue6)
- **Epic, references:** [Online subsystems and services](https://dev.epicgames.com/documentation/unreal-engine/online-subsystems-and-services-in-unreal-engine), [Game Animation Sample Project, updated for 5.8](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8), [community GAS documentation](https://github.com/tranek/GASDocumentation)
- **Steam:** [Steam Direct](https://partner.steamgames.com/steamdirect), [app fee](https://partner.steamgames.com/doc/gettingstarted/appfee), [releasing](https://partner.steamgames.com/doc/store/releasing), [Coming Soon pages](https://partner.steamgames.com/doc/store/coming_soon), [review process](https://partner.steamgames.com/doc/store/review_process), [Steam Playtest](https://partner.steamgames.com/doc/features/playtest)
- **Blender to Unreal:** [Blender for Unreal Engine add-on](https://github.com/xavier150/Blender-For-UnrealEngine-Addons/releases), [BlenderTools community fork](https://github.com/poly-hammer/BlenderTools), [Game Rig Tools](https://superhivemarket.com/products/game-rig-tools-blender-addon-game-rigs), [Cell Fracture extension](https://extensions.blender.org/add-ons/cell-fracture/)
- **Version control:** [Perforce free tier](https://www.perforce.com/products/helix-core/free-version-control), [UEGitPlugin](https://github.com/ProjectBorealis/UEGitPlugin)
- **Online and hosting:** [Advanced Sessions plugin](https://github.com/mordentral/AdvancedSessionsPlugin), [EOS Integration Kit](https://github.com/betidestudio/EOSIntegrationKit), [Edgegap pricing](https://edgegap.com/pricing), [Hathora's exit from game hosting](https://gamesbeat.com/hathora-acquired-will-exit-game-infrastructure-biz-and-hand-over-customers-to-nitrado/)

---

Part of the build plan: [Plan](01-plan.md) · [Engineering notes](02-engineering-notes.md) · [Animation pipeline](03-animation-pipeline.md) · [Online, release and legal](04-online-release-legal.md) · [Review findings](appendix-review-findings.md)
