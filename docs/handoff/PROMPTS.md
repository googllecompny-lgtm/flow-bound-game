# Prompts to paste

Ready-made prompts for the owner to give a session, in the order they are likely to be needed. Each one stands alone. Replace anything in angle brackets. The state they assume is the one in [README.md](README.md), last updated when work was stopped on 25 December 2026.

How these prompts are kept current is in section 6 of [HOW-TO-WORK.md](HOW-TO-WORK.md): when a step is finished, its prompt is rewritten or removed and the next one is added.

## 1. First prompt in a new account

```text
Read SESSION.md, then docs/handoff/README.md, docs/handoff/HOW-TO-WORK.md and docs/handoff/PROMPTS.md. Follow section 2 of HOW-TO-WORK.md: look at the repository, set up Blender, the compile check and the automatic checkpoint, and run the health checks. Then tell me in a few lines what state you found and what you would do first. Do not start new work until you have told me. Push after every step.
```

## 2. Stop and push, at any time

```text
Stop everything that is running. Then follow section 7 of docs/handoff/HOW-TO-WORK.md exactly: run the health checks, update docs/handoff/README.md and docs/handoff/PROMPTS.md with the real state, commit, push, confirm that the branch on GitHub matches, and tell me which prompt to paste next.
```

## 3. Where does everything stand

```text
Tell me in plain words where everything stands: what is finished and checked, what is half-finished, what is waiting for me, and what you would do next. Read docs/handoff/README.md and check it against the repository before you answer.
```

## 4. Finish the practice bot

The bot builds, its tests pass, and it won one short match on Hard against a host who stood still. This needs a Windows PC with Unreal Engine 5.9 and Visual Studio.

```text
Finish the practice bot in the spike. Read docs/handoff/README.md, Spike/PROGRESS.md and the files in Spike/ArenaSpike/Source/ArenaSpike/Bot. The brief is BOT_BRIEF with the rules in COMMON, in docs/handoff/workflows/finish-remaining-work.js; the code exists, so continue from it. Build and test with tools/unreal/unreal.ps1. Hard against a standing host works. Now play Easy and Normal, Dummy and None, and two bots against each other ("?Opponent=Bot?OpponentCount=2?SpectatorOnly=1"), which is the first time a bot is hit, stunned and knocked out. Read the log and fix what is wrong. Look at the rapid losing and regaining of sight at the edge of cover. Try one server with a separate client. Update Spike/README.md (it still describes the old bSpawnPracticeDummy switch), Spike/PROGRESS.md, docs/handoff/README.md and docs/handoff/PROMPTS.md, and push.
```

## 5. Finish the pass over all art tracks

The rebuild script is proven. The import script has never been run, and two documents are missing.

```text
Finish the pass over all art tracks. Read docs/handoff/README.md and tools/README.md. The brief is ART_BRIEF in docs/handoff/workflows/finish-remaining-work.js; step 1 is done. Run tools/build_art.sh --no-previews, then run tools/unreal/import_art.py for the first time, in an empty folder outside the repository, and fix it until it works. Compare what it measured with the documents and correct them. Then write docs/art/technical-art-guide.md and docs/art/README.md (an index for the owner with the best previews). Run tools/build_art.sh --only <track> --tests for each track and --check. Do not commit any .uasset file and do not touch Spike/. Update the notes and push.
```

## 6. Review the new C++ for logic

```text
Run an independent logic review of the C++ under Spike/ArenaSpike/Source that was added since the last review: the Arena folder, the game mode changes, and the bot. Use docs/handoff/review-brief.md as the brief and the two lenses in LENSES of docs/handoff/workflows/finish-remaining-work.js, give the reviewer the path of the engine source (an installed engine has it), and have it report only; it must not edit. Then fix what it confirms, build and test with tools/unreal/unreal.ps1 (on Linux: tools/compile-check/check.sh), update the notes and push.
```

## 7. After the owner has chosen the identity

```text
I choose identity option <A with the changes | B | C> from docs/design/identity-options.md, and the code name <name>. Record both decisions in SESSION.md. Then: (1) have one agent that did not write the proposals review the chosen version for originality against existing games, with web search, the way docs/design/identity/review-originality.md did; (2) list what must change in docs/design/differentiation-sheet-DRAFT.md because of that review and make the changes, keeping it marked as a draft; (3) plan the short test of the option's core rule in the spike and show me the plan before building anything. Update the notes and push.
```

## 8. After a person has downloaded the free animation packs

The packs are on itch.io, which a session cannot reach. Attach the two zip files to the session first.

```text
I downloaded the two free Quaternius animation packs. The zip files are at <paths>. Follow Art/AnimLibrary/README.md: pin them, rebuild the ledger, run the inventory and render the contact sheets. Then correct the coverage table by looking at the sheets, update docs/art/cc0-animation-survey.md, show me the sheets, update the notes and push. Do not commit any downloaded file.
```

## 9. After the ambientCG file host has been allowed

```text
The host acg-download.struffelproductions.com is now allowed in this environment. Pin the ambientCG shortlist with python3 tools/assets/pin_candidates.py --source ambientcg, rebuild the ledger, render the preview sheets as docs/art/cc0-asset-shortlist.md describes, look at them, update the notes and push. Do not commit any downloaded file.
```

## 10. Guarding, after the identity is chosen

```text
Add guarding to the spike in the form the chosen identity describes: read docs/design/differentiation-sheet-DRAFT.md and the latency policy in docs/build-plan/02-engineering-notes.md. Hits are decided on the server, timing windows are generous, and the slower walk while guarding is carried in the movement component's saved move as the engineering notes say. One agent, files under Spike/ only, the compile check after every step, a progress note in Spike/PROGRESS.md. Then a logic review as in prompt 6. Update the notes and push.
```

## 11. After the team's first real build in Unreal

```text
I built the spike in Unreal Engine <version> on Windows following Spike/README.md. Here are all compile errors and warnings as text: <paste>. Here is what passed and what failed from the test list, in which net mode and at what simulated delay: <paste>. Fix the source, run tools/compile-check/check.sh, tell me what you changed and what to test again, update the notes and push.
```

## 12. After importing the generated art into Unreal

```text
I imported the generated art into Unreal Engine <version>. Here is what I saw for each checklist in Art/Arena/README.md, docs/art/vfx-kit.md and docs/art/rig-export-pipeline.md: <paste>. Correct the scripts and documents where the engine disagreed with them, re-run each track's tests and rebuild, update the notes and push.
```
