# Prompts to paste

Ready-made prompts for the owner to give a session, in the order they are likely to be needed. Each one stands alone. Replace anything in angle brackets. The state they assume is the one in [README.md](README.md), last updated on 26 December 2026.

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

## 4. Start the real game for the first time (Windows PC)

The next step of the whole project. How to set the PC up and get the code is in [START-HERE.md](../../START-HERE.md); the work list the session follows is [WINDOWS-FIRST-RUN.md](WINDOWS-FIRST-RUN.md). Open Claude Code in the project's folder on that PC and paste the prompt of step 3 in START-HERE.md:

```text
You are on a Windows PC that has Unreal Engine 5.9. Continue the game Larch from where the cloud session stopped. Read START-HERE.md, SESSION.md, docs/handoff/README.md, docs/handoff/WINDOWS-FIRST-RUN.md, Game/Larch/README.md and docs/game/GAME.md. Then work through docs/handoff/WINDOWS-FIRST-RUN.md step by step: make the art, build the game, import the art, run the tests, play a match without a window, start the game, take pictures at 3840 x 2160 and look at them. When a step fails, find the cause and fix it in the code or the scripts, not around it, and run the step again. After every step tick it off in that file with what you saw, commit and push to the branch claude/beautiful-pascal-2jm5li. Do not commit .uasset files. The game is original: copy nothing from any existing game. Tell me in plain words after each step what works, and show me the pictures.
```

## 4b. The first build gave errors and there is no session on that PC

```text
I ran tools/larch/larch.ps1 <build | import | test | smoke> on my PC. Here is what it printed: <paste>. Fix it in Game/Larch or tools/larch, run tools/compile-check/check.sh --game and the other checks named in CLAUDE.md, update the notes and push.
```

## 4c. After playing

```text
I played Larch. What I noticed: <how it feels, what is unclear, what looks wrong, what broke>. Sort it into bugs, tuning and wishes, fix the bugs, change numbers in LarchMoves.csv or LarchBotLevels.csv where that is enough and check them with tools/larch/duel-bench, and tell me what you would do about the wishes. Update the notes and push.
```

## 4d. The spike's bot in the engine (only if the spike is still wanted)

The bot was reviewed and corrected in a cloud session on 26 December 2026. The corrected code passes the compile check but has not been built or run in Unreal. This needs the Windows PC with Unreal Engine 5.9 and Visual Studio.

```text
Prove the corrected practice bot in the real engine. Read docs/handoff/README.md, Spike/PROGRESS.md and "Bot checks" in Spike/README.md. Run tools/unreal/unreal.ps1 build, then test: all nine tests must pass. Then run these matches of 90 seconds with "play" and read each log: ?Opponent=Bot with BotLevel=Easy, Normal and Hard; ?Opponent=Dummy; ?Opponent=None; ?Opponent=Bot?OpponentCount=2?SpectatorOnly=1; ?Arena=0?Opponent=Bot. For Hard, count how often the log says "lost sight" and compare it with the 19 times of 25 December. Compare shots, knockouts and losses of sight with tools/bot-bench/README.md and add the engine's numbers to its table. Fix what is wrong, tick off the checks that passed, update Spike/PROGRESS.md, docs/handoff/README.md and docs/handoff/PROMPTS.md, and push.
```

## 5. Import the art into Unreal for the first time (Windows PC)

The import script was compared with the engine's source, but it has never run.

```text
Run tools/unreal/import_art.py for the first time. Read docs/handoff/README.md and tools/README.md. Run tools/build_art.sh --no-previews, then the import script with --project-dir set to an empty folder outside the repository, and fix it until it works. Compare what it measured with docs/art/technical-art-guide.md, docs/art/vfx-kit.md, docs/art/rig-export-pipeline.md and Art/Arena/README.md; correct them and tick off what is now proven. Run tools/build_art.sh --check. Do not commit any .uasset file and do not touch Spike/. Update the notes and push.
```

## 6. Review new C++ for logic

The review of the arena code and the bot is done. Use this again after the next piece of gameplay code.

```text
Run an independent logic review of the C++ under Spike/ArenaSpike/Source that changed since commit <commit>. Use docs/handoff/review-brief.md as the brief, give the reviewer the path of the engine source (an installed engine has it), and have it report only; it must not edit. Then fix what it confirms, build and test with tools/unreal/unreal.ps1 (on Linux: tools/compile-check/check.sh, and tools/bot-bench/bench.py table when the bot changed), update the notes and push.
```

## 7. Confirm or change the identity and the name

Larch was started with option A ("three pieces") and the code name Larch as working choices. If both are fine, say only: "Option A and the name Larch are confirmed; record it." To change them:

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

## 11. After playing the spike by hand

```text
I played the spike in Unreal Engine <version> following Spike/README.md. Here are any errors and warnings as text: <paste>. Here is what passed and what failed from the test list, in which net mode and at what simulated delay: <paste>. Fix the source, run tools/compile-check/check.sh, tell me what you changed and what to test again, update the notes and push.
```

## 12. After importing the generated art into Unreal

```text
I imported the generated art into Unreal Engine <version>. Here is what I saw for each checklist in Art/Arena/README.md, docs/art/vfx-kit.md and docs/art/rig-export-pipeline.md: <paste>. Correct the scripts and documents where the engine disagreed with them, re-run each track's tests and rebuild, update the notes and push.
```
