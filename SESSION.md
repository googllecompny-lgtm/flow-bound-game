# Session handoff

Written on 24 December 2026, last updated on 26 December 2026, so that work can continue in a new chat if the original conversation is gone. Read this file first, then [docs/build-plan/01-plan.md](docs/build-plan/01-plan.md).

## Where we are right now

**The real game runs.** Larch, in [Game/Larch](Game/Larch/README.md), was built, filled with its art and played by an autopilot in Unreal Engine on the owner's Windows PC on 26 December 2026; a version without Unreal exists there. What is proven, what is not, and what a cloud session should do now is at the top of [docs/handoff/README.md](docs/handoff/README.md). The identity (option A, "three pieces") and the code name **Larch** are still working choices the owner has not confirmed.

**Read [docs/handoff/README.md](docs/handoff/README.md) next.** It is the live status: what each piece is, what was checked, what is half-finished, how to set the tools up in a new account, and the ordered list of what to do next. It is updated at every step, and the working tree is pushed automatically about every ten minutes, because the owner's account can run out of usage without warning.

Standing instruction from the owner (25 December 2026): keep working, and make sure the code is pushed with these notes before a usage limit is reached, so that another account can continue. A session cannot see the usage meter, so it pushes after every step instead.

## State in one paragraph

This repository holds the planning documents, the programmer's learning-spike project in [Spike/](Spike/README.md), stand-in art with the tools that make it ([docs/art/README.md](docs/art/README.md)), three drafts for the game's identity, and engineering tools. The spike is throwaway Unreal Engine C++. It was built and its automation tests passed on a Windows PC on 25 December 2026; **no person has played it yet**. The real game project, Larch, was started on 26 December 2026. The team has Blender and Unreal Engine and wants to build a third-person elemental PvP arena fighter. The direction recorded here is an original game in that genre, not a copy of any existing title. The next step is the first build of Larch on Windows; then the team's own decisions (listed below).

## What happened in the first session (24 December 2026)

1. **Research on "flow bound game".** A first search found several unrelated projects called Flowbound. The owner then named the site flowbound.org. Finding: flowbound.org is an unofficial fan guide to a Steam game, Flowbound: Masters of Four. The write-up with sources is in [docs/research/flowbound-org.md](docs/research/flowbound-org.md).
2. **Request to build "the same game".** The owner asked how to build the same game, with the same fight abilities, animations and physics, using Blender and Unreal Engine. The assistant declined to plan a copy of that game and proposed an original game in the same genre instead. The owner's next message asked for these files to be saved; the original-game direction was not discussed further. The rule stands for future sessions (see below).
3. **Plan drafted and reviewed.** A first draft was read by five reviewers (engine, animation, physics and effects, online and shipping, completeness), and a second pass tried to refute each proposed correction. All 77 findings were upheld in full or in part. They are in [docs/build-plan/appendix-review-findings.md](docs/build-plan/appendix-review-findings.md).
4. **Plan published.** The corrected plan was written into a live document with four tabs and two drawings, then exported to [docs/build-plan/](docs/build-plan/).

## What happened in the second session (25 December 2026)

1. **Second request for a clone.** The owner asked to start building a clone of the researched game with the same physics, attack animations and jump physics, and offered to provide video of it. The assistant declined the copy again, did not take the video, and started the original game's foundation instead. Movement, jump and attack numbers in the spike are this project's own starting values, to be tuned by the team's playtests, not matched to another game.
2. **Housekeeping.** `.gitignore` for Unreal and Blender, and `.gitattributes` with Git LFS patterns. The LFS lines only matter if the team stays on Git; that decision is still open.
3. **Learning spike written.** [Spike/ArenaSpike](Spike/README.md) is a complete Unreal project with no binary assets: ability system on the PlayerState, attribute set, input bridge with a buffer, strafing movement with double jump, shoulder camera, a predicted root-motion dash, light and heavy aimed shots with client aim sent as target data and checked by the server, a cosmetic twin projectile, server-decided damage with pushback and hit-stun, and a move table in a CSV file.
4. **How it was checked.** The cloud session cannot compile Unreal code. The Unreal Engine 5.9.0 source turned out to be readable from the session at `github.com/UnrealEngine/UnrealEngine` (tag `5.9.0-release`), so the calls the code makes were checked against the real headers, and a second reviewer read the whole project against them. That is weaker than a compile.

## What happened later on 25 December 2026

1. **Request for graphics and more, with several agents.** The owner asked for work on graphics and other parts with multiple agents.
2. **What the cloud machine can do turned out to be more than assumed.** Blender 5.2 LTS runs headless as the `bpy` Python module (CPU rendering only). The four free CC0 asset libraries allowed in the environment respond. The engine source can be checked out far enough to run Unreal's own header tool and a compiler front end over the game code.
3. **Three groups of agents were started:** art foundations (arena, effects kit, placeholder character, free animation survey, free asset tools), three rival proposals for the game's own identity with judges, and engineering tools (compile check, numbers tool).
4. **The account ran out of usage part-way.** The agents were stopped and everything on disk was pushed. All of their work is unfinished and unreviewed; the handoff notes list each piece.
5. **The compile check had already produced a result before it was stopped:** the spike's C++ passes the header tool and a compiler front end against the Unreal Engine 5.9.0 source on Linux. One error was found and fixed. It has still never been linked or run.
6. **The owner then asked to continue,** and to keep the repository ready to hand to another account.
7. **Finished in the second run of the day:** the compile check as a packaged tool; the logic review of the C++ with seven findings fixed; the arena, effects kit and placeholder character art tracks; the free asset tools and the free animation survey (no third-party file could be downloaded from a session); the three identity options with a recommendation; the numbers tool; and the arena built inside the spike from the layout file.
8. **The owner stopped all work again at about 14:10 UTC** and asked for the method and the prompts to be written down for the next account. The practice bot was not started, and the pass over all art tracks had produced only an unrun script.

## What happened in the third working period (25 December 2026, about 14:20 to 15:02 UTC)

1. **The work moved to a Windows PC** that has Unreal Engine 5.9.0, Visual Studio and Blender 5.3.1. That lifted the main limit of the cloud sessions.
2. **First real build and first real test run of the spike.** No errors, no warnings, 4 of 4 automation tests passed. `tools/unreal/unreal.ps1` does both with one command.
3. **The art rebuild script was run for the first time** and works with a normal Blender program.
4. **The practice bot was written.** It builds, its tests pass (9 of 9 with the older ones), and it won one short match on Hard against a host who stood still. Easy, Normal, a target that fights back and a separate client were not tried.
5. **An import script for Unreal was written but not run.** The technical art guide and the owner's index of the art were not started.
6. **The owner stopped the work** and asked for everything to be pushed with notes. The planned independent reviews did not take place.

## What happened in the fourth working period (26 December 2026, a cloud session)

1. **The owner asked to resume the work.** The session had no Unreal Engine and could not reach the Windows PC, so it did what was left that needs neither.
2. **The logic review** of the arena code and the practice bot, planned since 25 December, was done. Seven findings, all in the bot and what it touches; all fixed.
3. **A bench for the bot** was written ([tools/bot-bench](tools/bot-bench/README.md)). It runs the bot's real source files without the engine and showed the worst finding: the bot could circle a block for ever.
4. **The bot is described** in the spike's README, and the two missing art documents were written: the technical art guide and the owner's index.
5. **Not done, because it needs Unreal:** building and testing the corrected code, the bot's other levels in the engine, the first run of the import script, a test with a separate client.

## What happened in the fifth working period (26 December 2026, the same cloud session)

1. **The owner asked to start building the actual PC game,** "same graphics like theme or much better UHD graphics". Taken as: a real game now, with high-end graphics for 4K. The look of the researched game was not copied, as in the earlier sessions.
2. **Working choices,** because the owner had not chosen: identity option A "three pieces", code name Larch, and in place of the draft's flat colours realistic materials with cinematic light. The brief is [docs/game/GAME.md](docs/game/GAME.md).
3. **The game's code was written:** eight moves, two elements, rounds, a bot, menus, HUD, settings up to 4K, sky and light, animation, two players over a network. About 11,000 lines of C++, no Blueprints.
4. **The art was made by two agents** with Blender and Python scripts: the yard and its surroundings with 4K materials, and two fighters with their animations.
5. **How it was checked without Unreal:** the compile check against the 5.9.0 source; an independent review of the behaviour against the same source, whose findings were fixed; seven of the game's own tests; and a bench in which bots play full matches with the game's real rules, which led to several changes ([tools/larch/duel-bench](tools/larch/duel-bench/README.md)).
6. **Stopped by the owner at 10:01 UTC** to go on at a PC with Unreal. The two art agents were ended shortly before they were done; what is left is in their `PROGRESS.md` files and in [docs/handoff/WINDOWS-FIRST-RUN.md](docs/handoff/WINDOWS-FIRST-RUN.md).
7. **Not done, because it needs Unreal on Windows:** building, importing, starting, and judging the picture.

## What happened in the sixth working period (26 December 2026, the Windows PC, until 11:41 UTC)

1. **First build, first import, first match of Larch in Unreal.** The build passed at the first try. The import needed two corrections. The steps with what was seen are in [docs/handoff/WINDOWS-FIRST-RUN.md](docs/handoff/WINDOWS-FIRST-RUN.md).
2. **Found by looking at the running game and corrected:** fighters hovered 16 cm (the ground's own mesh was used as a block), the arena's corners were open, fighters were black against the sun, solid marks hid the fight, posts stood in front of the camera, the menu hid its fighters.
3. **Faster:** from 49 to 110 pictures a second at Medium on an RTX 3050 laptop, mostly by cheaper clouds.
4. **New:** guided training, tuning of the feel while playing, music, list of keys, real pause against the bot, a test autopilot, `Play Larch.bat`, five reworked animations.
5. **A code review by a second agent** found six problems; all were fixed.
6. **The owner offered another game's recording** to copy animations and physics. Declined and not opened, as before.
7. **The owner started to play** and then asked to push and to do the rest in the cloud.

## Rules that carry over

- **Original game only.** Do not reproduce any existing game's name, characters, move list, move names, animations, effect designs, HUD, arenas, music or look. Genre mechanics and the genre's quality bar are free to match. The researched game is a genre benchmark, nothing more.
- **Placeholder name.** The repository is called `flow-bound-game` after the researched game. The plan says to choose a neutral code name before the Unreal project is created and to use it for the repository, project and executable. `ArenaSpike` is only the name of the throwaway spike project, not the code name.
- **No footage of other games as a build reference.** Video of an existing game is not used to copy its timings, animations or effects. Animation reference is filmed martial arts, dance, sport and the team's own video, as the plan says.
- **Recent facts need re-checking.** Versions, prices and store rules dated after mid-2026 were read through web search on 24 December 2026, not from the pages themselves. Each plan file says so where it matters, and `01-plan.md` ends with the source list.
- **Estimates are planning ranges,** to be re-estimated at the end of the prototype from measured days per finished move.

## The plan in ten lines

- **Game:** original third-person elemental PvP arena fighter, over-the-shoulder aiming, one element per player per match.
- **Public alpha scope:** 1v1 only, two finished elements, one arena, unranked quick match and private lobbies, training room with a bot, settings, crash reporting, legal and store checklist done.
- **Time:** about 10 to 14 months to public alpha for a four-person team new to Unreal multiplayer; 18 to 30 months for the full scope.
- **Team:** one gameplay and network programmer, one animator, one character and environment artist, one effects artist, a named combat designer; a second programmer from the alpha milestone.
- **Engine:** Unreal Engine 5.8.4, or 5.9 after its first hotfix, pinned for the whole team. C++ Third Person template plus the Gameplay Ability System. Character Movement Component, not Mover.
- **Networking:** server authority with client prediction; every feature tested in both editor net modes from the first week; player-hosted matches for the alpha; ranked play on dedicated servers only later.
- **Attacks:** move data in tables; the attacker's PC sends its aim to the server; the server spawns projectiles and checks hits from shapes relative to the character's capsule, never from bones.
- **Physics:** gameplay motion is rule-driven; the physics solver is for cosmetic debris, cloth and ragdolls only.
- **Blender:** Auto-Rig Pro or Rigify plus a game-rig step; a round-trip export test before production animation.
- **Phases:** learning spike, pre-production, networked prototype, vertical slice, alpha build.

## What the review changed from the first chat answer

The first answer in the chat, before the review, was too optimistic or incomplete on these points. The plan files carry the corrected version.

- Prototype length is 10 to 14 weeks for a team new to Unreal multiplayer, not 4 to 6.
- A server does not update a character's bones by default, so "spawn the projectile from the hand" fails on a server.
- Both server types must be tested from the first week; the editor's Play As Client mode runs a dedicated server with no source build.
- Online work and Steam paperwork start during the prototype because Steam has fixed lead times.
- A new Unreal project is too heavy for a GTX 1060 by default; Lumen and Virtual Shadow Maps are turned off in week one.
- Epic no longer maintains its Send to Unreal add-on, and a Rigify rig needs a game-skeleton step before export.
- The first answer had no legal and store checklist, no player-population risk, no business-model decision and no training room.

## Decisions the team still has to make

- [ ] **Confirm or change the working choices of 26 December: code name Larch and identity option A.** Changing the name later costs a search and replace in `Game/Larch`; changing the identity costs most of the abilities and pieces.
- [ ] Neutral code name, then rename the repository and use it for the Unreal project. Candidates that passed quick web searches: Larch, Hornbeam, Fieldfare, Cobnut, Siskin. None has had the store and trade-mark searches.
- [ ] Setting, element set and the differentiation sheet. Three options with a recommendation are in [docs/design/identity-options.md](docs/design/identity-options.md) (drafted by agents on 25 December 2026); the owner has not chosen yet.
- [ ] Free to play or paid
- [ ] Skeleton route: Epic's mannequin skeleton, or an own skeleton with retargeting
- [ ] Rig tool: Auto-Rig Pro, or Rigify with a game-rig step
- [ ] Steam only, or Epic Online Services for more than one store
- [ ] Version control: Perforce, or Git with LFS and locking (this repository is on GitHub, so staying with Git means committing `.gitattributes` for LFS before the first binary asset)
- [ ] Who is on the team, and the written budget

## Suggested next steps for a new chat

**Superseded.** The current list is "What to do next" in [docs/handoff/README.md](docs/handoff/README.md). The list below is the state after the first part of 25 December and is kept for the record.

1. **Team: build and test the spike.** Follow [Spike/README.md](Spike/README.md). Bring back the engine version, every compile error and warning as text, and which lines of the test list passed in which net mode.
2. **Next session: fix what the build found,** then re-test until the dash and the shot hold up at 150 ms simulated round trip in both net modes. That is the plan's exit test for the programmer's part of the spike.
3. Record the decisions above as they are made. The code name, the setting and the element set block everything after the spike.
4. Element one on paper, using the nine-step attack recipe in `01-plan.md`, once the differentiation sheet exists.
5. Not started, and good next pieces for the spike once it builds: guard and parry, one close-range attack with hit shapes relative to the capsule, a rising wall that follows a curve of time, and a bot that moves and shoots.

To start, open a new session on this repository and write something like: "Read SESSION.md. Here are the compile errors from the first build of the spike: ..."

## What a cloud session can and cannot do

- **Can:** write C++ source, config files, data tables, Blender Python scripts and documents, and commit them here.
- **Can check code against the engine's headers.** On 25 December 2026 the engine source was readable without a login at `github.com/UnrealEngine/UnrealEngine`. A shallow, sparse checkout of the `5.9.0-release` tag (only the folders needed, for example `Engine/Plugins/Runtime/GameplayAbilities/Source`) is about 70 MB. Engine content such as template levels is not in that repository.
- **Cannot:** run Unreal Engine, build the game or play it. The team builds and tests on its own machines and reports back what happened.
- **Can run Blender,** headless, as the `bpy` Python module (`pip install bpy==5.2.6`), with the Cycles renderer on CPU only. Scripts under `Art/` were all run this way.
- **Can check the C++** with Unreal's header tool and a compiler front end against the engine source: `tools/compile-check/`.
- **Web access:** search works. Opening pages directly is limited to a short list of allowed hosts unless the environment's network settings are changed.

## Where everything is

| File | What it holds |
| --- | --- |
| `SESSION.md` | This handoff |
| `Game/Larch/` | **The game.** Its README says how to start it |
| `docs/game/` | The brief of the game and the contract between art and code |
| `Art/Larch/` | The scripts that make the game's art |
| `tools/larch/` | One command each to make the art, build, import, test and play; the bench where bots play without Unreal |
| `CLAUDE.md` | Short standing notes that a new Claude session loads automatically |
| `docs/build-plan/01-plan.md` | Ground rules, decisions, the 14 systems, how one attack is built, team and budget, milestones, risks, sources |
| `docs/build-plan/02-engineering-notes.md` | Set-up and common traps for the programmer |
| `docs/build-plan/03-animation-pipeline.md` | Skeleton, rig, export, animation system, sources of motion, backlog size |
| `docs/build-plan/04-online-release-legal.md` | Online layer, ranked play, hosting, Steam timeline, legal checklist, version control, release and quality process |
| `docs/build-plan/appendix-review-findings.md` | All 77 review findings in their checked wording, with sources |
| `docs/build-plan/archive/first-draft.md` | The superseded first draft, kept only so the findings' section numbers can be followed |
| `docs/build-plan/img/`, `docs/build-plan/diagrams/` | The two drawings as images, and their source |
| `docs/research/flowbound-org.md` | The research on flowbound.org and the game it covers |
| `Spike/README.md` | What the learning spike contains, how to build and test it, how to tune it, known gaps |
| `Spike/ArenaSpike/` | The spike's Unreal project: `ArenaSpike.uproject`, `Config/`, `Source/`, and the move table in `Content/Data/SpikeMoves.csv` |
| `.gitignore`, `.gitattributes` | Ignore rules for Unreal and Blender; Git LFS patterns for binary assets |
| `docs/handoff/README.md` | The live status: state of every piece, how to set up a new account, what to do next |
| `tools/compile-check/` | Header tool and compiler front end against the Unreal Engine source |
| `tools/handoff/auto_checkpoint.sh` | Commits and pushes the working tree every few minutes |
| `Art/Arena/`, `docs/design/arena-greybox-01.md` | The first grey-box arena as data, its checker, its Blender build and export |
| `Art/VFX/`, `docs/art/vfx-kit.md` | The effects starter kit: textures, effect meshes, material recipe |
| `Art/Characters/`, `docs/art/rig-export-pipeline.md` | Placeholder mannequin, export tool, validator, round-trip check, the Unreal checklist |
| `docs/art/previews/` | Preview images of everything generated |
| `docs/art/README.md`, `docs/art/technical-art-guide.md` | The owner's index of the art with pictures; the rules all art follows |
| `tools/bot-bench/` | Matches with the practice bot without Unreal |
| `tools/unreal/` | Real build, test and play on Windows; the import of the art |
| `docs/design/identity-options.md` | The three identity options for the owner to choose from, with the draft differentiation sheet beside it |

## Links

- Live plan document: <https://claude.ai/artifact/JVwuL9Wo44fR8sHTtkm8w4>. It is private to the owner's Claude account until shared. The markdown files here are the durable copy, exported on 24 December 2026; later edits to the live document are not reflected.
- Original session, which may no longer exist: <https://claude.ai/code/session_01CydwA4q1y3CpBqdyKrFU63>
- These files were first pushed to the branch `claude/fervent-hopper-j7cia9`.
- The second and third working periods are on the branch `claude/vibrant-gauss-s40gwf`, merged. The fourth is on `claude/beautiful-pascal-2jm5li`.
