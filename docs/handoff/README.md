# Handoff notes: state of the work and how to pick it up

Last updated: 25 December 2026, 14:34 UTC.

**Work is running on a Windows PC that has Unreal Engine 5.9.** See "In flight right now" below. Two companion files: [HOW-TO-WORK.md](HOW-TO-WORK.md) is the working method step by step, including how to keep these notes; [PROMPTS.md](PROMPTS.md) holds ready-made prompts to paste.

The owner's account can run out of usage in the middle of a step, so this file is kept current, and the working tree is committed and pushed automatically about every ten minutes while a session works (`tools/handoff/auto_checkpoint.sh`). The branch can therefore contain half-finished files. This file says which, and what to do next.

## In flight right now

Started on 25 December 2026 from `docs/handoff/workflows/finish-remaining-work.js`:

- **Practice bot** (prompt 4): writes under `Spike/`; its trail is `Spike/PROGRESS.md`. Two independent logic reviews and a fixing step follow (prompt 6).
- **Pass over all art tracks** (prompt 5), with a first scripted import into the real engine: writes `docs/art/`, `docs/legal/ai-assistance-log.md`, `tools/README.md`, `tools/build_art.sh`, `tools/unreal/import_art.py`. A checking step follows.

Already done today: the spike's first real build (Windows, Microsoft's compiler, editor target) succeeded with no errors and no warnings, through `tools/unreal/unreal.ps1`.

## Start here in a new account

1. Connect GitHub to the new Claude account, and make sure the Claude GitHub App can reach the repository.
2. Start a cloud session on this repository on the branch `claude/vibrant-gauss-s40gwf`. Pull request 1 is open for that branch; new commits update it.
3. In the cloud environment's network settings, allow these hosts. The first account's environment had them; a new account's will not: `dl.polyhaven.org`, `api.polyhaven.com`, `ambientcg.com`, `quaternius.com`, `kenney.nl`, and one more that was missing in the first account: `acg-download.struffelproductions.com`, the file store every ambientCG download forwards to. GitHub, PyPI, Ubuntu packages and NuGet are reachable by default.
4. Paste prompt 1 from [PROMPTS.md](PROMPTS.md).
5. Nothing installed in the old container survives. Set the tools up again:
   - **Blender** (takes under a minute): `python3 -m venv --system-site-packages ~/bl && ~/bl/bin/pip install bpy==5.2.6`, then run Blender scripts with `~/bl/bin/python script.py -- args`. Only the Cycles renderer on CPU works.
   - **Compile check** (takes a while; downloads about 2 GB of engine source): `tools/compile-check/setup.sh`, then `tools/compile-check/check.sh`.
   - **Checkpoints:** start `tools/handoff/auto_checkpoint.sh &` from the repository root.

## State of each piece

"Checked" means checked on this machine on 25 December 2026 by the session's main assistant, after the agents were stopped.

| Piece | Where | What exists | Checked | Still to do |
| --- | --- | --- | --- | --- |
| Spike C++ | `Spike/ArenaSpike`, `Spike/PROGRESS.md` | The learning-spike project (see `Spike/README.md`), with the first logic review's seven findings fixed, and since then the arena built from the layout file: a layout reader with automation tests, one replicated actor per piece, start points from the layout, a switch to turn it off, a debug drawing command | `tools/compile-check/check.sh` was run by the main assistant after everything was stopped: header tool no errors, 24 translation units, no errors, no warnings. The project's copy of the layout equals the art side's file. | Never linked, never run; Linux and the game target only. The arena code has had no logic review. Its automation tests compile but have never been run. The practice bot was not started. The team's first build and play test. |
| Compile check | `tools/compile-check` | `setup.sh`, `check.sh`, README with what it proves and does not | Whole module checked in about a minute. Four planted mistakes of different kinds were each caught on the right line. | `setup.sh` has not been re-run from an empty machine; expect small fixes the first time on a new one. Set `UE_CHECK_SCRATCH` there. |
| Arena | `Art/Arena`, `docs/design/arena-greybox-01.md` | **Finished.** One 1v1 grey-box arena as data (48 m by 28 m, 172 placements, 10 piece types), a layout checker, a Blender build that renders five previews and exports the 10 kit pieces as FBX with collision hulls | The main assistant re-ran the 52 tests and the checker (pass, one warning) and looked at two renders | Nothing is confirmed in Unreal: import size and axes, collision hulls, whether shots hit the kit. The double jump onto the high pieces has only 35 cm to spare. No loader for the layout file exists in the Unreal project yet; it is the natural next piece of gameplay work. |
| Effects kit | `Art/VFX`, `docs/art/vfx-kit.md` | **Finished.** 14 textures, 17 effect meshes as FBX (1,726 triangles in all), eight preview sheets, a written recipe for one master material | The main assistant re-ran the 52 tests and looked at one sheet | Nothing imported into Unreal. The master material is a recipe in words that nobody has built. Particle budget numbers are proposals. |
| Placeholder character | `Art/Characters`, `docs/art/rig-export-pipeline.md` | **Finished.** A neutral 180 cm mannequin (5,320 triangles), a test skeleton of 23 bones, three test clips, a pre-export validator (35 rules), a one-command export tool, a round-trip check, an inspector for FBX files from other exporters, six previews | The main assistant re-ran the 57 tests and looked at two previews | The Unreal half of the round-trip test is a checklist for the team in the document. No rig made by an animator, by Rigify or by Auto-Rig Pro has been through the tools. The skeleton route is still the team's decision. |
| Free animation survey | `Art/AnimLibrary`, `docs/art/cc0-animation-survey.md` | **Finished as far as a cloud session can.** A survey of Quaternius's packs with licence quotations, the author's published clip lists (126 and 134 clip names), a coverage table against the plan's shared animation set, tested inventory and contact-sheet tools | The main assistant re-ran the coverage chart. The tools were only ever run on a generated test figure. | **No library file could be downloaded:** the packs are on itch.io and Google Drive, which a session cannot reach. Every coverage rating is from clip names, not from watching motion. A person must download the two free zips and run the documented commands. |
| Free assets | `tools/assets`, `docs/art/cc0-asset-shortlist.md`, `docs/legal/` | **Finished as far as a cloud session can.** Fetch, pin, validate and ledger tools; a shortlist of 32 candidate files with reasons; the record of each source's terms with quotations; preview tools | The main assistant re-ran the 103 tests, the manifest validator and the ledger check | **No third-party file is pinned, so the ledger is empty.** ambientCG needs one more host allowed. Poly Haven's terms ask for a User-Agent that names the project, which waits for the code name. Kenney's robots file turns automated programs away, so a person downloads there. |
| Identity options | `docs/design` | `identity-options.md` (the comparison the owner chooses from), three proposals and two judges' reviews in `identity/`, palette boards in `img/`, `differentiation-sheet-DRAFT.md` for the recommended option | The main assistant read the comparison's opening and looked at one palette board. Nobody has played any design. | **The owner chooses** between A with changes (recommended by the comparison), B (most original as written) and C (cheapest). The recommended version is a combination the judges did not see: it needs its own originality review, and a one-to-two-week test of its core rule in the spike, before sign-off. |
| Numbers tool | `tools/numbers`, `docs/design/numbers-report.md` | **Finished.** `python3 tools/numbers/moves.py validate` checks the move table against the C++ struct and the plan's ranges; `report` writes the numbers report; `metrics --compare` compares with the arena's metrics file | The main assistant re-ran the validator (no errors, one standing warning about dash speed), the comparison (no differences) and the 228 tests | Its planned independent review was not run. Its rules of thumb (for example the dash-speed warning) are the agent's own, not engine limits. |
| Pass over all art tracks | `tools/build_art.sh` | Only the one-command rebuild script, written by an agent that the owner then stopped | Shell syntax only. **Nobody has run it.** | Prove the script from clean; write the technical art guide, the owner's index of the art, the log of generated content, and `tools/README.md`. Prompt 5. |

Generated files (`Art/Export/`, `Art/Source/`) and third-party downloads (`Art/ThirdParty/_cache/`) are not in the repository. They are rebuilt by the scripts.

## What was stopped, and where

Stopped by the owner on 25 December 2026 at about 14:10 UTC. Nothing is running.

- **Gameplay batch 1** (`docs/handoff/workflows/gameplay-batch-1.js`) was stopped between its two features. Feature 1, the arena built from the layout file, is finished according to `Spike/PROGRESS.md`, and the compile check passes on the code as left. Feature 2, the practice bot, was not started. Continue with prompt 4.
- **The pass over all art tracks** was stopped after its agent had written `tools/build_art.sh` and nothing else. Continue with prompt 5.
- The automatic checkpoint was stopped with the session. Start it again in the next one.

## What was in flight earlier in the day

Three groups of agents were started and then stopped part-way. Their scripts, with every brief, are in `docs/handoff/workflows/`:

- `graphics-foundations-*.js`: five art tracks, a reviewer per track, then a consolidation step.
- `identity-design-panel-*.js`: three proposals, three judges, one comparison.
- `engineering-foundations-*.js`: the compile check and the numbers tool, each with a reviewer.

The scripts contain paths from the old machine (`/tmp/claude-0/s/998268310437/scratchpad/...` for scratch space and for the Blender interpreter). Change them before running. A stopped run cannot be resumed by its run number from another account, so agents must be told that files already exist and that they should continue from them, not start again.

## What to do next

The numbers are the prompts in [PROMPTS.md](PROMPTS.md).

1. In a new account: set up and report the state found (prompt 1).
2. The practice bot in the spike (prompt 4).
3. The pass over all art tracks (prompt 5).
4. A logic review of the arena code and the bot (prompt 6).
5. Whenever the owner has chosen: the identity and code name (prompt 7), then guarding (prompt 10).
6. Whenever a person has done them: the animation packs (prompt 8), the ambientCG host (prompt 9).
7. The team's first real build and play test of the spike (prompt 11) and the import of the generated art (prompt 12). Everything in this repository is unproven until then.

Finished on 25 December 2026, for the record: the compile check; the logic review of the first C++ and its seven fixes; the arena, effects kit and placeholder character tracks; the free asset tools and the animation survey, as far as a session can take them; the identity options; the numbers tool; the arena inside the spike.

## Rules that worked for agents in parallel

- Each agent writes only inside the paths it was given.
- Agents never run Git commands that change anything. The main session commits.
- One agent at most uses the system package manager.
- Renders use two threads each, because the machine has four cores.
- No project name, personal name or e-mail address in any request to an outside service.
