# Handoff notes: state of the work and how to pick it up

Last updated: 26 December 2026, 07:53 UTC.

**In flight right now** (26 December 2026, a cloud session on the branch `claude/beautiful-pascal-2jm5li`, started from the merged state of pull request 3): the logic review of the arena code and the practice bot with fixes for what it finds, the bot's chapter in `Spike/README.md`, and the two missing art documents. No Unreal Engine here, so nothing that needs the engine is being done. Two companion files: [HOW-TO-WORK.md](HOW-TO-WORK.md) is the working method step by step, including how to keep these notes; [PROMPTS.md](PROMPTS.md) holds ready-made prompts to paste.

The owner's account can run out of usage in the middle of a step, so this file is kept current, and the working tree is committed and pushed automatically about every ten minutes while a session works (`tools/handoff/auto_checkpoint.sh`). The branch can therefore contain half-finished files. This file says which, and what to do next.

## Done and remaining, in short

**Done on 25 December 2026, third working period** (on a Windows PC that has Unreal Engine 5.9, Visual Studio and Blender 5.3)

- The spike as it was before the bot was **built and linked for the first time**: Windows, Microsoft's compiler, editor target, no errors and no warnings.
- Its **4 automation tests ran in the real engine for the first time** and passed. With the bot there are 9, and all pass.
- `tools/unreal/unreal.ps1`: one command each to build, test and play the spike on Windows. All three were used and work.
- `tools/build_art.sh` ran for the first time. From a clean copy it rebuilt all generated art with a normal Blender 5.3.1 in 49 seconds, and re-rendered the previews of four of the five tracks. The committed previews were kept, because the agent that compared them found only font and rounding differences. Its consistency checks all pass.
- Written: `docs/legal/ai-assistance-log.md` and `tools/README.md`.
- All Python tests and checks were run on Windows and pass.
- Fixed on the way: shell scripts keep Unix line endings on Windows; the editor no longer writes a random Android security token into `DefaultEngine.ini` (the Android File Server plugin is switched off in the project file).

**Half-finished**

- **The practice bot.** The code, three difficulty levels, the choice of opponent in the game mode and five new automation tests are written. It builds without errors or warnings. In one match of about 90 seconds with no window, on Hard, against a host who stood still, it left its start, got round the cover, first saw the host after 5 seconds, fired 112 light and 10 heavy shots, knocked the host out 8 times and never got stuck. The engine reported no crash or error. Not tried: Easy and Normal, the dummy and None, a target that moves or shoots back (so the bot was never stunned or knocked out), a separate client. One thing seen: at the edge of a cover block it loses and regains sight several times a second (19 times in that match), which may look nervous.
- **`tools/unreal/import_art.py`**, which imports the generated art into Unreal and measures it. 600 lines, written, **never run**. It names `docs/art/technical-art-guide.md`, which does not exist yet.

**Remaining, in order**

1. Finish the bot: the untried cases above, then describe it in `Spike/README.md` (prompt 4).
2. Finish the art pass: run the import script, write `docs/art/technical-art-guide.md` and `docs/art/README.md` (prompt 5).
3. An independent logic review of the arena code and the bot (prompt 6). None was started.
4. A test with a server and a separate client, and a person playing it by hand. Neither has ever been done.
5. The owner's decisions: identity option and code name (prompt 7). Guarding follows (prompt 10).
6. Things only a person can fetch: the animation packs (prompt 8), the ambientCG host (prompt 9).

## Start here in a new account

1. Connect GitHub to the new Claude account, and make sure the Claude GitHub App can reach the repository.
2. Start a session on this repository on the branch `claude/vibrant-gauss-s40gwf`. Pull requests 1 and 2 are merged; new commits on the branch need a new pull request. **On a Windows PC with Unreal Engine 5.9, skip steps 3 and 5:** use `tools/unreal/unreal.ps1` instead of the compile check, and the installed Blender. The account signed in to Git needs write access to the repository.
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
| Spike C++ | `Spike/ArenaSpike`, `Spike/PROGRESS.md` | The learning-spike project with the arena built from the layout file, plus the unfinished practice bot (`Source/ArenaSpike/Bot`, `Content/Data/SpikeBotLevels.csv`, the choice of opponent in the game mode) | Before the bot: real build on Windows with no errors or warnings, 4 of 4 automation tests passed in the engine, both run by the main assistant. With the bot: real build passed, 9 of 9 tests passed, one 90-second match on Hard with no window worked | The bot was tried on Hard only, against a host who stands still. No logic review of the arena code or the bot. No test with a separate client. Nobody has played it by hand. `Spike/README.md` does not describe the bot yet. |
| Compile check | `tools/compile-check` | `setup.sh`, `check.sh`, README with what it proves and does not | Whole module checked in about a minute. Four planted mistakes of different kinds were each caught on the right line. | `setup.sh` has not been re-run from an empty machine; expect small fixes the first time on a new one. Set `UE_CHECK_SCRATCH` there. |
| Real build tool | `tools/unreal/unreal.ps1` | Builds, tests and plays the spike with an installed engine on Windows | The main assistant ran all three | The first test run took four minutes, most of it Unreal's one-time scan of its own assets; the next took 33 seconds. It cannot start a server with a separate client. |
| Arena | `Art/Arena`, `docs/design/arena-greybox-01.md` | **Finished.** One 1v1 grey-box arena as data (48 m by 28 m, 172 placements, 10 piece types), a layout checker, a Blender build that renders five previews and exports the 10 kit pieces as FBX with collision hulls | The main assistant re-ran the 52 tests and the checker (pass, one warning) and looked at two renders | Nothing is confirmed in Unreal: import size and axes, collision hulls, whether shots hit the kit. The double jump onto the high pieces has only 35 cm to spare. No loader for the layout file exists in the Unreal project yet; it is the natural next piece of gameplay work. |
| Effects kit | `Art/VFX`, `docs/art/vfx-kit.md` | **Finished.** 14 textures, 17 effect meshes as FBX (1,726 triangles in all), eight preview sheets, a written recipe for one master material | The main assistant re-ran the 52 tests and looked at one sheet | Nothing imported into Unreal. The master material is a recipe in words that nobody has built. Particle budget numbers are proposals. |
| Placeholder character | `Art/Characters`, `docs/art/rig-export-pipeline.md` | **Finished.** A neutral 180 cm mannequin (5,320 triangles), a test skeleton of 23 bones, three test clips, a pre-export validator (35 rules), a one-command export tool, a round-trip check, an inspector for FBX files from other exporters, six previews | The main assistant re-ran the 57 tests and looked at two previews | The Unreal half of the round-trip test is a checklist for the team in the document. No rig made by an animator, by Rigify or by Auto-Rig Pro has been through the tools. The skeleton route is still the team's decision. |
| Free animation survey | `Art/AnimLibrary`, `docs/art/cc0-animation-survey.md` | **Finished as far as a cloud session can.** A survey of Quaternius's packs with licence quotations, the author's published clip lists (126 and 134 clip names), a coverage table against the plan's shared animation set, tested inventory and contact-sheet tools | The main assistant re-ran the coverage chart. The tools were only ever run on a generated test figure. | **No library file could be downloaded:** the packs are on itch.io and Google Drive, which a session cannot reach. Every coverage rating is from clip names, not from watching motion. A person must download the two free zips and run the documented commands. |
| Free assets | `tools/assets`, `docs/art/cc0-asset-shortlist.md`, `docs/legal/` | **Finished as far as a cloud session can.** Fetch, pin, validate and ledger tools; a shortlist of 32 candidate files with reasons; the record of each source's terms with quotations; preview tools | The main assistant re-ran the 103 tests, the manifest validator and the ledger check | **No third-party file is pinned, so the ledger is empty.** ambientCG needs one more host allowed. Poly Haven's terms ask for a User-Agent that names the project, which waits for the code name. Kenney's robots file turns automated programs away, so a person downloads there. |
| Identity options | `docs/design` | `identity-options.md` (the comparison the owner chooses from), three proposals and two judges' reviews in `identity/`, palette boards in `img/`, `differentiation-sheet-DRAFT.md` for the recommended option | The main assistant read the comparison's opening and looked at one palette board. Nobody has played any design. | **The owner chooses** between A with changes (recommended by the comparison), B (most original as written) and C (cheapest). The recommended version is a combination the judges did not see: it needs its own originality review, and a one-to-two-week test of its core rule in the spike, before sign-off. |
| Numbers tool | `tools/numbers`, `docs/design/numbers-report.md` | **Finished.** `python3 tools/numbers/moves.py validate` checks the move table against the C++ struct and the plan's ranges; `report` writes the numbers report; `metrics --compare` compares with the arena's metrics file | The main assistant re-ran the validator (no errors, one standing warning about dash speed), the comparison (no differences) and the 228 tests | Its planned independent review was not run. Its rules of thumb (for example the dash-speed warning) are the agent's own, not engine limits. |
| Pass over all art tracks | `tools/build_art.sh`, `tools/README.md`, `docs/legal/ai-assistance-log.md`, `tools/unreal/import_art.py` | The rebuild script, corrected for a normal Blender program; the list of tools; the log of generated content; an unproven import script | The agent ran the rebuild from clean (12 steps, no errors) and the previews of vfx, characters, animlib and assets. The main assistant read those logs and re-ran `--check`: all passed. | Run `import_art.py`. Write the technical art guide and the owner's index. `--tests` was not run through the script. The labelled arena previews need Pillow inside Blender. No independent check of this piece. |

Generated files (`Art/Export/`, `Art/Source/`) and third-party downloads (`Art/ThirdParty/_cache/`) are not in the repository. They are rebuilt by the scripts.

## What was stopped, and where

Stopped by the owner on 25 December 2026 at about 15:00 UTC. The script was `docs/handoff/workflows/finish-remaining-work.js`; its folder names are placeholders to fill in.

- **Practice bot:** stopped while its first build was waiting for the art renders to finish. The main assistant then added one missing include line, built it, ran the tests and one match. Continue with prompt 4.
- **Art pass:** stopped while rendering unlabelled arena previews for a comparison, with the import script still waiting for its first run. Continue with prompt 5.
- **Reviews and fixing step:** never started. Prompt 6.

The PC had 16 GB of memory with often less than 2 GB free, so builds, the editor and Blender were run one at a time. Do the same on a small machine.

## What was in flight earlier in the day

Three groups of agents were started and then stopped part-way. Their scripts, with every brief, are in `docs/handoff/workflows/`:

- `graphics-foundations-*.js`: five art tracks, a reviewer per track, then a consolidation step.
- `identity-design-panel-*.js`: three proposals, three judges, one comparison.
- `engineering-foundations-*.js`: the compile check and the numbers tool, each with a reviewer.

The scripts contain paths from the old machine (`/tmp/claude-0/s/998268310437/scratchpad/...` for scratch space and for the Blender interpreter). Change them before running. A stopped run cannot be resumed by its run number from another account, so agents must be told that files already exist and that they should continue from them, not start again.

## What to do next

The ordered list is "Remaining, in order" at the top of this file. The prompt for each item is named there in brackets; the prompts are in [PROMPTS.md](PROMPTS.md).

## Rules that worked for agents in parallel

- Each agent writes only inside the paths it was given.
- Agents never run Git commands that change anything. The main session commits.
- One agent at most uses the system package manager.
- Renders use two threads each, because the machine has four cores.
- No project name, personal name or e-mail address in any request to an outside service.
