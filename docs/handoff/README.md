# Handoff notes: state of the work and how to pick it up

Last updated: 25 December 2026, 13:14 UTC.

The owner's account can run out of usage in the middle of a step, so this file is kept current, and the working tree is committed and pushed automatically about every ten minutes while a session works (`tools/handoff/auto_checkpoint.sh`). The branch can therefore contain half-finished files. This file says which, and what to do next.

## Start here in a new account

1. Connect GitHub to the new Claude account, and make sure the Claude GitHub App can reach the repository.
2. Start a cloud session on this repository on the branch `claude/vibrant-gauss-s40gwf`. Pull request 1 is open for that branch; new commits update it.
3. In the cloud environment's network settings, allow these hosts. The first account's environment had them; a new account's will not: `dl.polyhaven.org`, `api.polyhaven.com`, `ambientcg.com`, `quaternius.com`, `kenney.nl`. GitHub, PyPI, Ubuntu packages and NuGet are reachable by default.
4. First message, for example: "Read SESSION.md and docs/handoff/README.md, set up the tools, and continue from 'What to do next'. Push after every step."
5. Nothing installed in the old container survives. Set the tools up again:
   - **Blender** (takes under a minute): `python3 -m venv --system-site-packages ~/bl && ~/bl/bin/pip install bpy==5.2.6`, then run Blender scripts with `~/bl/bin/python script.py -- args`. Only the Cycles renderer on CPU works.
   - **Compile check** (takes a while; downloads about 2 GB of engine source): `tools/compile-check/setup.sh`, then `tools/compile-check/check.sh`.
   - **Checkpoints:** start `tools/handoff/auto_checkpoint.sh &` from the repository root.

## State of each piece

"Checked" means checked on this machine on 25 December 2026 by the session's main assistant, after the agents were stopped.

| Piece | Where | What exists | Checked | Still to do |
| --- | --- | --- | --- | --- |
| Spike C++ | `Spike/ArenaSpike` | The whole learning-spike project (see `Spike/README.md`). An independent logic review finished on 25 December; its seven findings are fixed (see below). | `tools/compile-check/check.sh` passes: the Unreal Header Tool reports no errors, and all 19 translation units (18 source files and the generated reflection code) pass clang 20 with `-fsyntax-only` against the Unreal Engine 5.9.0 source, after one fix in `SpikeGameMode.cpp`. | Never linked, never run. Linux and the game target only: not Windows, not the editor target. The team's first build and play test. |
| Compile check | `tools/compile-check` | `setup.sh`, `check.sh`, README with what it proves and does not | Whole module checked in about a minute. Four planted mistakes of different kinds were each caught on the right line. | `setup.sh` has not been re-run from an empty machine; expect small fixes the first time on a new one. Set `UE_CHECK_SCRATCH` there. |
| Arena | `Art/Arena` | Layout data for one 1v1 grey-box arena (172 placements, 10 piece types, 2 spawns), the kit table, a movement-metrics tool, the generator that mirrors a half into the full layout | Metrics tool and generator run | Schema file, layout checker with tests, Blender build script, renders, FBX export, README, design document |
| Effects kit | `Art/VFX` | Texture generator (14 textures), effect meshes as data, tests | Textures regenerate byte for byte. 51 tests pass, 1 fails (`test_convex_hull_helper`). | Blender mesh builder and FBX export, previews, `docs/art/vfx-kit.md`, README, the failing test |
| Placeholder character | `Art/Characters` | Builder for a neutral mannequin, a test skeleton and three test clips; preview renderer | Builder runs. One of six planned previews renders: `docs/art/previews/characters/mannequin_turnaround.jpg`. | Export tool, pre-export validator with tests, round-trip check, the other previews, `docs/art/rig-export-pipeline.md`, README |
| Free animation survey | `Art/AnimLibrary` | Inventory script, contact-sheet renderer, a self-test fixture | Syntax only | The survey itself: what Quaternius offers and under what licence, manifest, ledger rows, inventory of the real files, coverage table against the plan's shared animation set, contact sheet, document. The CSV files in `docs/handoff/salvage/animlib-inventory/` were found in the agent's scratch space and may describe only its self-test fixture. |
| Free asset tools | `tools/assets` | Fetch tool, manifest validator, ledger tool, a tool that pins candidates | 67 tests pass | The shortlist itself, manifests, ledger files, the licence quotations (`docs/legal/README.md`), previews, `docs/art/cc0-asset-shortlist.md` |
| Identity options | `docs/design` | `identity-options.md` (the comparison the owner chooses from), three proposals and two judges' reviews in `identity/`, palette boards in `img/`, `differentiation-sheet-DRAFT.md` for the recommended option | The main assistant read the comparison's opening and looked at one palette board. Nobody has played any design. | **The owner chooses** between A with changes (recommended by the comparison), B (most original as written) and C (cheapest). The recommended version is a combination the judges did not see: it needs its own originality review, and a one-to-two-week test of its core rule in the spike, before sign-off. |
| Numbers tool | `tools/numbers` | Library modules that read the move table and the C++ | Syntax only | Command line, tests, `docs/design/numbers-report.md`, README |

Generated files (`Art/Export/`, `Art/Source/`) and third-party downloads (`Art/ThirdParty/_cache/`) are not in the repository. They are rebuilt by the scripts.

## In flight right now

Updated 25 December 2026, 13:14 UTC. If this section is still here and nothing below it has changed, the session was cut off during this step.

- **Wave 1 of finishing the art tracks:** three agents, one each for the arena, the placeholder character and the effects kit, continuing from the files on disk. Script: `docs/handoff/workflows/finish-art-tracks.js` (run with the tracks to finish as its argument, for example `{"tracks": ["arena", "characters", "vfx"]}`). Each agent keeps a progress note: `Art/Arena/PROGRESS.md`, `Art/Characters/PROGRESS.md`, `Art/VFX/PROGRESS.md`. Read those first.
- **The numbers tool** is being finished by one agent (brief: the `NUMBERS_BRIEF` text in `docs/handoff/workflows/engineering-foundations-*.js`). Its progress note is `tools/numbers/PROGRESS.md`.
- Next waves, not started: the free asset shortlist and the animation survey (script `finish-art-tracks.js` with tracks `assets` and `animlib`), then gameplay.

## What the logic review found, and what was done

The review read the code against the Unreal Engine 5.9 source. All fixes below pass the compile check; none has been played.

| Finding | Fix |
| --- | --- |
| Two hits close together could leave the hit player stunned for good on their own machine: a client can be told to start the hit reaction while its previous copy is still running. | `USpikeGameplayAbility::PreActivate` ends a copy that is still running before starting again. |
| The server refused a legitimate attack after the previous one was interrupted by a hit, because it measured from the interrupted attack. | The server's busy time is cleared when a move is cancelled, and only the server may end the server's copy (`ServerOnlyTermination`). |
| Mouse look was about 14 times slower than intended: Enhanced Input multiplies mouse movement by 0.07 by default. | `MouseLookScale` is 2.5, which gives the feel of the engine's third-person template. |
| Two network settings sat in the wrong configuration file and were ignored. | Moved to `Config/DefaultGame.ini`. |
| A modified client could end its own stun on the server. | The hit reaction is `ServerOnly` and ignores client cancel requests. |
| A light and a heavy shot could run at the same time. | Attacks share one group: the controlling machine blocks a second attack while one is running, the server keeps one busy time for the group and ends a leftover copy when it accepts the next attack. |
| Comments claimed the server hears button releases. It does not. | Comments corrected; noted as a gap for charged moves. |

Smaller points it raised are listed under "Known gaps" in `Spike/README.md`. Areas it could not check: behaviour inside engine source it did not have, the Windows compiler's back end, how attribute replication orders against prediction (the "energy never jumps back up" test), and how well the dash is corrected at 150 ms.

## What was in flight earlier

Three groups of agents were started and then stopped part-way. Their scripts, with every brief, are in `docs/handoff/workflows/`:

- `graphics-foundations-*.js`: five art tracks, a reviewer per track, then a consolidation step.
- `identity-design-panel-*.js`: three proposals, three judges, one comparison.
- `engineering-foundations-*.js`: the compile check and the numbers tool, each with a reviewer.

The scripts contain paths from the old machine (`/tmp/claude-0/s/998268310437/scratchpad/...` for scratch space and for the Blender interpreter). Change them before running. A stopped run cannot be resumed by its run number from another account, so agents must be told that files already exist and that they should continue from them, not start again.

## What to do next

1. Done on 25 December: the compile check is packaged (`tools/compile-check/`). Run it after every change to the C++.
2. Done on 25 December: the logic review finished and its findings are fixed; the compile check passes again. `docs/handoff/review-brief.md` is kept for the next review, after gameplay is added.
3. Finish the five art tracks from where they stand, one agent per track, then one pass that checks them together and writes the technical art guide and a one-command rebuild.
4. Done on 25 December: the identity options are written (`docs/design/identity-options.md`). **Waiting for the owner's choice.** After the choice: an originality review of the chosen version, then the short test of its core rule in the spike.
5. Finish the numbers tool.
6. Only then add gameplay to the spike, one feature at a time with the compile check after each: the arena built from `Art/Arena/layouts/Arena_Greybox_01.json`, guard and parry, a bot, an on-screen display, hit feedback, a close-range attack, a rising wall.
7. The team's first real build and play test, following `Spike/README.md`. Everything above is unproven until then.

## Rules that worked for agents in parallel

- Each agent writes only inside the paths it was given.
- Agents never run Git commands that change anything. The main session commits.
- One agent at most uses the system package manager.
- Renders use two threads each, because the machine has four cores.
- No project name, personal name or e-mail address in any request to an outside service.
