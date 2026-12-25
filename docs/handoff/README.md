# Handoff notes: state of the work and how to pick it up

Last updated: 25 December 2026, 13:52 UTC.

The owner's account can run out of usage in the middle of a step, so this file is kept current, and the working tree is committed and pushed automatically about every ten minutes while a session works (`tools/handoff/auto_checkpoint.sh`). The branch can therefore contain half-finished files. This file says which, and what to do next.

## Start here in a new account

1. Connect GitHub to the new Claude account, and make sure the Claude GitHub App can reach the repository.
2. Start a cloud session on this repository on the branch `claude/vibrant-gauss-s40gwf`. Pull request 1 is open for that branch; new commits update it.
3. In the cloud environment's network settings, allow these hosts. The first account's environment had them; a new account's will not: `dl.polyhaven.org`, `api.polyhaven.com`, `ambientcg.com`, `quaternius.com`, `kenney.nl`, and one more that was missing in the first account: `acg-download.struffelproductions.com`, the file store every ambientCG download forwards to. GitHub, PyPI, Ubuntu packages and NuGet are reachable by default.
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
| Arena | `Art/Arena`, `docs/design/arena-greybox-01.md` | **Finished.** One 1v1 grey-box arena as data (48 m by 28 m, 172 placements, 10 piece types), a layout checker, a Blender build that renders five previews and exports the 10 kit pieces as FBX with collision hulls | The main assistant re-ran the 52 tests and the checker (pass, one warning) and looked at two renders | Nothing is confirmed in Unreal: import size and axes, collision hulls, whether shots hit the kit. The double jump onto the high pieces has only 35 cm to spare. No loader for the layout file exists in the Unreal project yet; it is the natural next piece of gameplay work. |
| Effects kit | `Art/VFX`, `docs/art/vfx-kit.md` | **Finished.** 14 textures, 17 effect meshes as FBX (1,726 triangles in all), eight preview sheets, a written recipe for one master material | The main assistant re-ran the 52 tests and looked at one sheet | Nothing imported into Unreal. The master material is a recipe in words that nobody has built. Particle budget numbers are proposals. |
| Placeholder character | `Art/Characters`, `docs/art/rig-export-pipeline.md` | **Finished.** A neutral 180 cm mannequin (5,320 triangles), a test skeleton of 23 bones, three test clips, a pre-export validator (35 rules), a one-command export tool, a round-trip check, an inspector for FBX files from other exporters, six previews | The main assistant re-ran the 57 tests and looked at two previews | The Unreal half of the round-trip test is a checklist for the team in the document. No rig made by an animator, by Rigify or by Auto-Rig Pro has been through the tools. The skeleton route is still the team's decision. |
| Free animation survey | `Art/AnimLibrary`, `docs/art/cc0-animation-survey.md` | **Finished as far as a cloud session can.** A survey of Quaternius's packs with licence quotations, the author's published clip lists (126 and 134 clip names), a coverage table against the plan's shared animation set, tested inventory and contact-sheet tools | The main assistant re-ran the coverage chart. The tools were only ever run on a generated test figure. | **No library file could be downloaded:** the packs are on itch.io and Google Drive, which a session cannot reach. Every coverage rating is from clip names, not from watching motion. A person must download the two free zips and run the documented commands. |
| Free assets | `tools/assets`, `docs/art/cc0-asset-shortlist.md`, `docs/legal/` | **Finished as far as a cloud session can.** Fetch, pin, validate and ledger tools; a shortlist of 32 candidate files with reasons; the record of each source's terms with quotations; preview tools | The main assistant re-ran the 103 tests, the manifest validator and the ledger check | **No third-party file is pinned, so the ledger is empty.** ambientCG needs one more host allowed. Poly Haven's terms ask for a User-Agent that names the project, which waits for the code name. Kenney's robots file turns automated programs away, so a person downloads there. |
| Identity options | `docs/design` | `identity-options.md` (the comparison the owner chooses from), three proposals and two judges' reviews in `identity/`, palette boards in `img/`, `differentiation-sheet-DRAFT.md` for the recommended option | The main assistant read the comparison's opening and looked at one palette board. Nobody has played any design. | **The owner chooses** between A with changes (recommended by the comparison), B (most original as written) and C (cheapest). The recommended version is a combination the judges did not see: it needs its own originality review, and a one-to-two-week test of its core rule in the spike, before sign-off. |
| Numbers tool | `tools/numbers`, `docs/design/numbers-report.md` | **Finished.** `python3 tools/numbers/moves.py validate` checks the move table against the C++ struct and the plan's ranges; `report` writes the numbers report; `metrics --compare` compares with the arena's metrics file | The main assistant re-ran the validator (no errors, one standing warning about dash speed), the comparison (no differences) and the 228 tests | Its planned independent review was not run. Its rules of thumb (for example the dash-speed warning) are the agent's own, not engine limits. |

Generated files (`Art/Export/`, `Art/Source/`) and third-party downloads (`Art/ThirdParty/_cache/`) are not in the repository. They are rebuilt by the scripts.

## In flight right now

Updated 25 December 2026, 13:52 UTC. If this section is still here and nothing below it has changed, the session was cut off during this step.

- **Gameplay batch 1** in the spike, one agent after the other: first the arena built from `Art/Arena/layouts/Arena_Greybox_01.json` (replicated pieces, layout spawns, a switch to turn it off), then a practice bot that moves and shoots. Script: `docs/handoff/workflows/gameplay-batch-1.js`. Progress note: `Spike/PROGRESS.md`. If the note says a step is unfinished, run `tools/compile-check/check.sh` first to see whether the module still passes.
- **One pass over all art tracks together** by one agent: technical art guide, a one-command rebuild (`tools/build_art.sh`), the art index for the owner, and the log of generated content that the store survey needs. Its files: `docs/art/README.md`, `docs/art/technical-art-guide.md`, `tools/build_art.sh`, `tools/README.md`, `docs/legal/ai-assistance-log.md`.

## Things only a person can do

- **Choose the identity** in `docs/design/identity-options.md`, and the code name.
- **Download the two free animation packs** in a browser from the addresses in `Art/AnimLibrary/README.md` (they are on itch.io), then run the pin, inventory and contact-sheet commands given there. About an hour, and it shows whether the free animations are usable before anything is bought.
- **Download the four Kenney packs** in a browser, read the licence on the page, and pin them with the command in `docs/art/cc0-asset-shortlist.md`. Kenney's site asks automated programs to stay out.
- **Allow the ambientCG file host** (see the host list above), or pin the ambientCG shortlist on a team machine.
- **After the code name is chosen,** set the User-Agent the tools send to Poly Haven; its terms ask for the project's name.
- **Import the generated art into Unreal** and run each track's checklist: `Art/Arena/README.md`, `docs/art/vfx-kit.md`, `docs/art/rig-export-pipeline.md`.
- **Build and play the spike** following `Spike/README.md`.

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
3. All five art tracks were taken as far as a cloud session can on 25 December. Still to do: the pass that checks them together (in flight), and the steps under "Things only a person can do".
4. Done on 25 December: the identity options are written (`docs/design/identity-options.md`). **Waiting for the owner's choice.** After the choice: an originality review of the chosen version, then the short test of its core rule in the spike.
5. Done on 25 December: the numbers tool is finished. Two things it found are for the designer, not bugs: a heavy hit from beyond about 23 m guarantees a following light hit (the light shot is faster and arrives during the stun), and the dash is fast enough that a network correction would be large. One comment in `SpikeCharacter.cpp` is wrong (braking takes about 0.08 s, not 0.18 s) and should be corrected when that file is next edited.
6. Only then add gameplay to the spike, one feature at a time with the compile check after each: the arena built from `Art/Arena/layouts/Arena_Greybox_01.json`, guard and parry, a bot, an on-screen display, hit feedback, a close-range attack, a rising wall.
7. The team's first real build and play test, following `Spike/README.md`. Everything above is unproven until then.

## Rules that worked for agents in parallel

- Each agent writes only inside the paths it was given.
- Agents never run Git commands that change anything. The main session commits.
- One agent at most uses the system package manager.
- Renders use two threads each, because the machine has four cores.
- No project name, personal name or e-mail address in any request to an outside service.
