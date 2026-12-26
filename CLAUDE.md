# Notes for Claude sessions on this repository

- Read `SESSION.md` first. It records what was decided, what is still open and what comes next.
- How to work here, step by step, is in `docs/handoff/HOW-TO-WORK.md`, and the prompts the owner pastes are in `docs/handoff/PROMPTS.md`. Follow the first and keep the second current.
- Then read `docs/handoff/README.md`, the live status. Keep it current: update it and push after every finished step, and run `tools/handoff/auto_checkpoint.sh &` while working. The owner's account can run out of usage without warning and the work must be ready for another account at any moment.
- The build plan is in `docs/build-plan/`; start with `01-plan.md`.
- This project is an original elemental arena fighter. Do not reproduce any existing game's name, characters, move lists, animations, effect designs, HUD, arenas, music or look. The game covered in `docs/research/` is a genre benchmark only.
- `flow-bound-game` is a placeholder repository name. Use the team's neutral code name once it is chosen.
- Cloud sessions cannot run Unreal Engine. Write code, data and scripts here; the team builds and tests on its own machines.
- Blender does run in a cloud session, headless, as the `bpy` Python module (`pip install bpy==5.2.6`, checked on 25 December 2026). Only the Cycles renderer on CPU works; EEVEE and Workbench need a graphics card and crash. Run every Blender script you write and look at its renders before calling it done.
- Free art sources this environment can reach, all CC0: Poly Haven, ambientCG, Quaternius and Kenney. Every third-party file needs a row in the asset licence ledger (`docs/legal/`) and is fetched by manifest, not committed. Never use assets taken from another game.
- Generated art (FBX, textures, `.blend`) is rebuilt from the scripts under `Art/`. Small preview images go in `docs/art/previews/`.
- `Spike/ArenaSpike` is the throwaway learning-spike project. On 25 December 2026 it was built and its automation tests were run on a Windows PC; the bot code changed on 26 December and needs that again. Nobody has played it. After every change to it: on a Windows PC with Unreal, run `tools/unreal/unreal.ps1 build` and `test`; in a cloud session, run the compile check in `tools/compile-check/`, and for the bot `tools/bot-bench/bench.py table`. Say what was and was not checked.
- Do not take or use footage of another game to match its timings, animations or effects.
- Facts in the documents dated after mid-2026 came from web search on 24 December 2026. Re-check versions, prices and store rules before relying on them.
