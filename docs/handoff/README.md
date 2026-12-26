# Handoff notes: state of the work and how to pick it up

Last updated: 26 December 2026, 10:05 UTC.

**Nothing is running.** The owner stopped the cloud session at 10:01 UTC to go on at a PC with Unreal.

**What to do next:** [WINDOWS-FIRST-RUN.md](WINDOWS-FIRST-RUN.md) is the work list for the session on that PC, first the start of the game, then the rest of the work in order. [START-HERE.md](../../START-HERE.md) is the page for the owner: what to install, how to get the code, which prompt to paste.

## The real game, Larch: state of each part

On 26 December 2026 the owner asked for the real PC game with 4K graphics. The brief is [docs/game/GAME.md](../game/GAME.md), the project is [Game/Larch](../../Game/Larch/README.md). **The identity (option A, "three pieces") and the code name Larch are working choices the owner has not confirmed.** All of it is on the branch `claude/beautiful-pascal-2jm5li`.

| Part | State | Checked how |
| --- | --- | --- |
| C++, `Game/Larch/Source` | Complete first version: eight moves, two elements, rounds, bot, menus, interface, settings, animation, network | Compile check against the 5.9.0 source: 38 files, no errors. Read by a second reviewer against the engine source, findings fixed. Seven of eight automation tests pass in `tools/larch/rules-check`. Bots play full rounds in `tools/larch/duel-bench`. The interface was drawn and looked at with `tools/larch/hud-preview`. **Never built or run in Unreal** |
| World, `Art/Larch/World` | As good as finished: 41 textures, 55 meshes, 499 placements | Its own check and the import's lists passed at 09:56 UTC; one line changed since. Looked at in renders |
| Fighters, `Art/Larch/Fighter` | Both outfits, textures and 42 clips exist | A build of all clips ended at 09:56 UTC. **Small changes after that were never built through**; a build from nothing never finished. See its [PROGRESS.md](../../Art/Larch/Fighter/PROGRESS.md) |
| Sounds, `Art/Larch/Sound` | 17 sounds | Measured, never heard by anybody |
| `tools/larch/` | `larch.ps1`, `build_art.py`, `import_larch.py`, the benches | `larch.ps1` tried in PowerShell on Linux with a stand-in engine, the import against a pretend `unreal` module. **Never run on Windows** |

Two companion files: [HOW-TO-WORK.md](HOW-TO-WORK.md) is the working method step by step, including how to keep these notes; [PROMPTS.md](PROMPTS.md) holds ready-made prompts to paste.

The owner's account can run out of usage in the middle of a step, so this file is kept current, and the working tree is committed and pushed automatically about every ten minutes while a session works (`tools/handoff/auto_checkpoint.sh`). The branch can therefore contain half-finished files. This file says which, and what to do next.

## Older: the learning spike and its tools

Everything below is about the work before Larch. It is only needed if the spike is used again; **it is not the next step.**

### Done and remaining on the spike

**Done on 26 December 2026** (cloud session, Linux, no Unreal Engine)

- **The logic review of the arena code and the bot,** against the engine's source. Seven findings, all fixed; the list is in [Spike/PROGRESS.md](../../Spike/PROGRESS.md). The worst: the bot ran round a block for ever when its target stood on top of it, or when a second bot did the same on the other side.
- **A bench that plays matches with the bot's real source files without Unreal,** in seconds: [tools/bot-bench](../../tools/bot-bench/README.md). It agrees with the one match played in the engine (122 shots against 118, 8 knockouts against 7.9). It is a model, not a test in the engine.
- **The bot is described** in [Spike/README.md](../../Spike/README.md), with a list of checks and the meaning of every number of its levels.
- **The two missing art documents:** [the technical art guide](../art/technical-art-guide.md) and [the owner's index with pictures](../art/README.md).
- **The import script was compared with the engine's source.** Every Unreal name it uses exists in 5.9.0. It has still never run.
- `tools/build_art.sh` was run on Linux with Blender as a Python module, from an empty `Art/Export`: it gave exactly what is committed. The tests of all tracks were run through it for the first time.

**Changed since the last real build, so it must be built again:** `Bot/SpikeBotController`, `Game/SpikeGameMode.cpp`, `Abilities/SpikeAttributeSet.cpp`. They pass the compile check (28 files, no errors, no warnings).

**Remaining on the spike, if it is still wanted**

1. **On the Windows PC: build, test, and try the bot** (prompt 4). About ten commands. The list is "Bot checks" in `Spike/README.md`.
2. **On the Windows PC: run the import script** for the first time (prompt 5).
3. A test with a server and a separate client, and a person playing it by hand. Neither has ever been done.
4. The owner's decisions: identity option and code name (prompt 7). Guarding follows (prompt 10).
5. Things only a person can fetch or allow: the animation packs (prompt 8), the ambientCG host (prompt 9).

**What a cloud session can still do without the owner:** very little. Everything left needs the Windows PC, a decision, or a person.

## Start here in a new account

1. Connect GitHub to the new Claude account, and make sure the Claude GitHub App can reach the repository.
2. Start a session on this repository from its default branch (`claude/fervent-hopper-j7cia9`), into which pull requests 1 to 3 are merged. The work of 26 December is on `claude/beautiful-pascal-2jm5li` until it is merged too: use that branch if it is newer. **On a Windows PC with Unreal Engine 5.9, skip steps 3 and 5:** use `tools/unreal/unreal.ps1` instead of the compile check, and the installed Blender. The account signed in to Git needs write access to the repository.
3. In the cloud environment's network settings, allow these hosts. The first account's environment had them; a new account's will not: `dl.polyhaven.org`, `api.polyhaven.com`, `ambientcg.com`, `quaternius.com`, `kenney.nl`, and one more that was missing in the first account: `acg-download.struffelproductions.com`, the file store every ambientCG download forwards to. GitHub, PyPI, Ubuntu packages and NuGet are reachable by default.
4. Paste prompt 1 from [PROMPTS.md](PROMPTS.md).
5. Nothing installed in the old container survives. Set the tools up again:
   - **Blender** (takes under a minute): `python3 -m venv --system-site-packages ~/bl && ~/bl/bin/pip install bpy==5.2.6`, then run Blender scripts with `~/bl/bin/python script.py -- args`. Only the Cycles renderer on CPU works.
   - **Compile check** (takes a while; downloads about 2 GB of engine source): `tools/compile-check/setup.sh`, then `tools/compile-check/check.sh`.
   - **Checkpoints:** start `tools/handoff/auto_checkpoint.sh &` from the repository root.

## State of each piece

"Checked" means checked on 25 or 26 December 2026 by the session's main assistant.

| Piece | Where | What exists | Checked | Still to do |
| --- | --- | --- | --- | --- |
| Spike C++ | `Spike/ArenaSpike`, `Spike/PROGRESS.md` | The learning-spike project: arena built from the layout file, practice dummy, practice bot with three levels | 25 December, before the corrections: real build on Windows with no errors or warnings, 9 of 9 automation tests passed in the engine, one 90-second match on Hard with no window. 26 December: logic review done, seven findings fixed, compile check passed | **Build and test again on Windows.** Then the "Bot checks" and "Arena checks" in `Spike/README.md`. No test with a separate client. Nobody has played it by hand. The corrections of 26 December had no second reader. |
| Compile check | `tools/compile-check` | `setup.sh`, `check.sh`, README with what it proves and does not | On 26 December set up from an empty machine in 3 minutes without a change, and the whole module checked in about 80 seconds. Earlier, four planted mistakes were each caught on the right line. | Nothing open. It writes about 2.4 GB to `~/ue-check`, or to `UE_CHECK_SCRATCH` when that is set. |
| Bot bench | `tools/bot-bench` | A stand-in for the engine, about 850 lines, that plays matches with the bot's real source files | Compared with the one engine match of 25 December; the numbers are in its README. It flatters the bot at the edges of cover | Compare it again after the next engine runs. It covers the bot only. |
| Real build tool | `tools/unreal/unreal.ps1` | Builds, tests and plays the spike with an installed engine on Windows | The main assistant ran all three | The first test run took four minutes, most of it Unreal's one-time scan of its own assets; the next took 33 seconds. It cannot start a server with a separate client. |
| Arena | `Art/Arena`, `docs/design/arena-greybox-01.md` | **Finished.** One 1v1 grey-box arena as data (48 m by 28 m, 172 placements, 10 piece types), a layout checker, a Blender build that renders five previews and exports the 10 kit pieces as FBX with collision hulls | The main assistant re-ran the 52 tests and the checker (pass, one warning) and looked at two renders | Nothing is confirmed in Unreal: import size and axes, collision hulls, whether shots hit the kit. The double jump onto the high pieces has only 35 cm to spare. The spike builds this arena from the layout file. |
| Effects kit | `Art/VFX`, `docs/art/vfx-kit.md` | **Finished.** 14 textures, 17 effect meshes as FBX (1,726 triangles in all), eight preview sheets, a written recipe for one master material | The main assistant re-ran the 52 tests and looked at one sheet | Nothing imported into Unreal. The master material is a recipe in words that nobody has built. Particle budget numbers are proposals. |
| Placeholder character | `Art/Characters`, `docs/art/rig-export-pipeline.md` | **Finished.** A neutral 180 cm mannequin (5,320 triangles), a test skeleton of 23 bones, three test clips, a pre-export validator (35 rules), a one-command export tool, a round-trip check, an inspector for FBX files from other exporters, six previews | The main assistant re-ran the 57 tests and looked at two previews | The Unreal half of the round-trip test is a checklist for the team in the document. No rig made by an animator, by Rigify or by Auto-Rig Pro has been through the tools. The skeleton route is still the team's decision. |
| Free animation survey | `Art/AnimLibrary`, `docs/art/cc0-animation-survey.md` | **Finished as far as a cloud session can.** A survey of Quaternius's packs with licence quotations, the author's published clip lists (126 and 134 clip names), a coverage table against the plan's shared animation set, tested inventory and contact-sheet tools | The main assistant re-ran the coverage chart. The tools were only ever run on a generated test figure. | **No library file could be downloaded:** the packs are on itch.io and Google Drive, which a session cannot reach. Every coverage rating is from clip names, not from watching motion. A person must download the two free zips and run the documented commands. |
| Free assets | `tools/assets`, `docs/art/cc0-asset-shortlist.md`, `docs/legal/` | **Finished as far as a cloud session can.** Fetch, pin, validate and ledger tools; a shortlist of 32 candidate files with reasons; the record of each source's terms with quotations; preview tools | The main assistant re-ran the 103 tests, the manifest validator and the ledger check | **No third-party file is pinned, so the ledger is empty.** ambientCG needs one more host allowed. Poly Haven's terms ask for a User-Agent that names the project, which waits for the code name. Kenney's robots file turns automated programs away, so a person downloads there. |
| Identity options | `docs/design` | `identity-options.md` (the comparison the owner chooses from), three proposals and two judges' reviews in `identity/`, palette boards in `img/`, `differentiation-sheet-DRAFT.md` for the recommended option | The main assistant read the comparison's opening and looked at one palette board. Nobody has played any design. | **The owner chooses** between A with changes (recommended by the comparison), B (most original as written) and C (cheapest). The recommended version is a combination the judges did not see: it needs its own originality review, and a one-to-two-week test of its core rule in the spike, before sign-off. |
| Numbers tool | `tools/numbers`, `docs/design/numbers-report.md` | **Finished.** `python3 tools/numbers/moves.py validate` checks the move table against the C++ struct and the plan's ranges; `report` writes the numbers report; `metrics --compare` compares with the arena's metrics file | The main assistant re-ran the validator (no errors, one standing warning about dash speed), the comparison (no differences) and the 228 tests | Its planned independent review was not run. Its rules of thumb (for example the dash-speed warning) are the agent's own, not engine limits. |
| Pass over all art tracks | `tools/build_art.sh`, `tools/README.md`, `docs/art/technical-art-guide.md`, `docs/art/README.md`, `docs/legal/ai-assistance-log.md`, `tools/unreal/import_art.py` | The rebuild script; the list of tools; the rules for all art; the owner's index; the log of generated content; an import script that has never run | Rebuild from clean on Windows (25 December) and on Linux (26 December), both without errors. `--tests` and `--check` passed on 26 December. The names in the import script were looked up in the engine's source | Run `import_art.py` on the Windows PC and correct the documents with what it measures. The budgets marked "Proposal" in the guide are guesses. |

Generated files (`Art/Export/`, `Art/Source/`) and third-party downloads (`Art/ThirdParty/_cache/`) are not in the repository. They are rebuilt by the scripts.

## The scripts of the agents of 25 December

Several groups of agents worked on 25 December and were stopped part-way. All of their pieces have been finished since. Their scripts, with every brief, are in `docs/handoff/workflows/`, in case a piece is to be done again:

- `graphics-foundations-*.js`: five art tracks, a reviewer per track, then a consolidation step.
- `identity-design-panel-*.js`: three proposals, three judges, one comparison.
- `engineering-foundations-*.js`: the compile check and the numbers tool, each with a reviewer.

The scripts contain paths from the old machine (`/tmp/claude-0/s/998268310437/scratchpad/...` for scratch space and for the Blender interpreter). Change them before running. A stopped run cannot be resumed by its run number from another account, so agents must be told that files already exist and that they should continue from them, not start again.

## What was to do next before Larch

The ordered list is "Remaining, in order" at the top of this file. The prompt for each item is named there in brackets; the prompts are in [PROMPTS.md](PROMPTS.md).

## Rules that worked for agents in parallel

- Each agent writes only inside the paths it was given.
- Agents never run Git commands that change anything. The main session commits.
- One agent at most uses the system package manager.
- Renders use two threads each, because the machine has four cores.
- No project name, personal name or e-mail address in any request to an outside service.
