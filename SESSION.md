# Session handoff

Written on 24 December 2026 so that work can continue in a new chat if the original conversation is gone. Read this file first, then [docs/build-plan/01-plan.md](docs/build-plan/01-plan.md).

## State in one paragraph

This repository holds planning documents only. There is no game code, no Unreal project and no Blender file yet. The team has Blender and Unreal Engine and wants to build a third-person elemental PvP arena fighter. The direction recorded here is an original game in that genre, not a copy of any existing title. The plan was drafted, reviewed and corrected in one session and is ready to act on. The next steps are the team's own decisions (listed below) and a 4 to 6 week learning spike.

## What happened in the session

1. **Research on "flow bound game".** A first search found several unrelated projects called Flowbound. The owner then named the site flowbound.org. Finding: flowbound.org is an unofficial fan guide to a Steam game, Flowbound: Masters of Four. The write-up with sources is in [docs/research/flowbound-org.md](docs/research/flowbound-org.md).
2. **Request to build "the same game".** The owner asked how to build the same game, with the same fight abilities, animations and physics, using Blender and Unreal Engine. The assistant declined to plan a copy of that game and proposed an original game in the same genre instead. The owner's next message asked for these files to be saved; the original-game direction was not discussed further. The rule stands for future sessions (see below).
3. **Plan drafted and reviewed.** A first draft was read by five reviewers (engine, animation, physics and effects, online and shipping, completeness), and a second pass tried to refute each proposed correction. All 77 findings were upheld in full or in part. They are in [docs/build-plan/appendix-review-findings.md](docs/build-plan/appendix-review-findings.md).
4. **Plan published.** The corrected plan was written into a live document with four tabs and two drawings, then exported to [docs/build-plan/](docs/build-plan/).

## Rules that carry over

- **Original game only.** Do not reproduce any existing game's name, characters, move list, move names, animations, effect designs, HUD, arenas, music or look. Genre mechanics and the genre's quality bar are free to match. The researched game is a genre benchmark, nothing more.
- **Placeholder name.** The repository is called `flow-bound-game` after the researched game. The plan says to choose a neutral code name before the Unreal project is created and to use it for the repository, project and executable.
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

- [ ] Neutral code name, then rename the repository and use it for the Unreal project
- [ ] Setting, element set and the differentiation sheet
- [ ] Free to play or paid
- [ ] Skeleton route: Epic's mannequin skeleton, or an own skeleton with retargeting
- [ ] Rig tool: Auto-Rig Pro, or Rigify with a game-rig step
- [ ] Steam only, or Epic Online Services for more than one store
- [ ] Version control: Perforce, or Git with LFS and locking (this repository is on GitHub, so staying with Git means committing `.gitattributes` for LFS before the first binary asset)
- [ ] Who is on the team, and the written budget

## Suggested next steps for a new chat

1. Record the decisions above as they are made.
2. Add `.gitignore` and `.gitattributes` for an Unreal project before any asset is committed.
3. Learning spike, programmer's part: C++ foundation for a throwaway project (ability system on the PlayerState, attribute set, input bridge, one predicted attack, one root-motion dash, one projectile aimed with client target data, move data tables).
4. Element one on paper, using the nine-step attack recipe in `01-plan.md`.

To start, open a new session on this repository and write something like: "Read SESSION.md and the build plan, then start on step 2."

## What a cloud session can and cannot do

- **Can:** write C++ source, config files, data tables, Blender Python scripts and documents, and commit them here.
- **Cannot:** run Unreal Engine or Blender, compile the game or play it. The team builds and tests on its own machines and reports back what happened.
- **Web access:** search works. Opening pages directly is limited to a short list of allowed hosts unless the environment's network settings are changed.

## Where everything is

| File | What it holds |
| --- | --- |
| `SESSION.md` | This handoff |
| `CLAUDE.md` | Short standing notes that a new Claude session loads automatically |
| `docs/build-plan/01-plan.md` | Ground rules, decisions, the 14 systems, how one attack is built, team and budget, milestones, risks, sources |
| `docs/build-plan/02-engineering-notes.md` | Set-up and common traps for the programmer |
| `docs/build-plan/03-animation-pipeline.md` | Skeleton, rig, export, animation system, sources of motion, backlog size |
| `docs/build-plan/04-online-release-legal.md` | Online layer, ranked play, hosting, Steam timeline, legal checklist, version control, release and quality process |
| `docs/build-plan/appendix-review-findings.md` | All 77 review findings in their checked wording, with sources |
| `docs/build-plan/archive/first-draft.md` | The superseded first draft, kept only so the findings' section numbers can be followed |
| `docs/build-plan/img/`, `docs/build-plan/diagrams/` | The two drawings as images, and their source |
| `docs/research/flowbound-org.md` | The research on flowbound.org and the game it covers |

## Links

- Live plan document: <https://claude.ai/artifact/JVwuL9Wo44fR8sHTtkm8w4>. It is private to the owner's Claude account until shared. The markdown files here are the durable copy, exported on 24 December 2026; later edits to the live document are not reflected.
- Original session, which may no longer exist: <https://claude.ai/code/session_01CydwA4q1y3CpBqdyKrFU63>
- These files were first pushed to the branch `claude/fervent-hopper-j7cia9`.
