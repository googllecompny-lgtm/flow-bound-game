# Continue on your own PC

Everything is on GitHub, in the branch `claude/beautiful-pascal-2jm5li`. This page takes you from a PC with Unreal to the running game. "Larch" is the working name of the game.

## 1. Install (once)

| Program | Where | Note |
| --- | --- | --- |
| Unreal Engine **5.9** | Epic Games Launcher | about 60 GB |
| Visual Studio 2022 or newer | visualstudio.microsoft.com, the free Community edition | in its installer, tick **Game development with C++** |
| Python **3.13** | python.org | tick "Add python.exe to PATH" |
| Git | git-scm.com | |
| Claude Code | the Claude desktop app or the terminal version | sign in with your account |

You need about 100 GB of free disk space in all. The game needs a graphics card; for the 4K preset one with 8 GB of memory or more.

## 2. Get the code

Open PowerShell. For the first time on this PC:

```powershell
git clone -b claude/beautiful-pascal-2jm5li https://github.com/googllecompny-lgtm/flow-bound-game.git C:\flow-bound-game
```

If the project is already on this PC, go into its folder and run these two instead:

```powershell
git fetch origin claude/beautiful-pascal-2jm5li
```

```powershell
git checkout claude/beautiful-pascal-2jm5li; git pull
```

## 3. Let Claude do the rest

Open Claude Code **in the folder of the project** and paste this:

```text
You are on a Windows PC that has Unreal Engine 5.9. Continue the game Larch from where the cloud session stopped. Read START-HERE.md, SESSION.md, docs/handoff/README.md, docs/handoff/WINDOWS-FIRST-RUN.md, Game/Larch/README.md and docs/game/GAME.md. Then work through docs/handoff/WINDOWS-FIRST-RUN.md step by step: make the art, build the game, import the art, run the tests, play a match without a window, start the game, take pictures at 3840 x 2160 and look at them. When a step fails, find the cause and fix it in the code or the scripts, not around it, and run the step again. After every step tick it off in that file with what you saw, commit and push to the branch claude/beautiful-pascal-2jm5li. Do not commit .uasset files. The game is original: copy nothing from any existing game. Tell me in plain words after each step what works, and show me the pictures.
```

Claude asks before it runs commands; allow the ones that belong to these steps.

## 4. Without Claude on that PC

Run this in PowerShell in the project's folder. It makes the art, builds, imports, tests and plays a minute without a window:

```powershell
powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 all
```

Then start the game:

```powershell
powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 play
```

If something stops with an error, copy the text from the window into any Claude session on this repository, with the words "This is what larch.ps1 printed. Fix it, push, and tell me what to run again."

## 5. Prompts for later

After you have played:

```text
I played Larch. What I noticed: <how it feels, what is unclear, what looks wrong, what broke>. Sort it into bugs, tuning and wishes. Fix the bugs, build and test with tools/larch/larch.ps1, change numbers in Game/Larch/Content/Data where that is enough, and tell me what you would do about the wishes. Update the notes and push.
```

A new chat, another PC or another Claude account:

```text
Read SESSION.md, then docs/handoff/README.md, docs/handoff/HOW-TO-WORK.md and docs/handoff/WINDOWS-FIRST-RUN.md. Tell me in a few lines what state the game is in and what you would do first, then do it. Push after every step.
```

The name and the design are working choices made for you. To confirm or change them:

```text
I confirm the design "three pieces" and the name Larch. Record it in SESSION.md and docs/game/GAME.md and push.
```

```text
Change the name of the game to <name>. Search the web first for existing games and trade marks with that name and tell me what you find, then rename it everywhere, build, test and push.
```

Stop and save at any time:

```text
Stop. Update docs/handoff/README.md with the real state, commit, push, confirm that GitHub has everything, and tell me which prompt to paste next.
```

More prompts are in [docs/handoff/PROMPTS.md](docs/handoff/PROMPTS.md).

## Good to know

- **One at a time.** Do not let two sessions work on the project at the same moment, for example this PC and a cloud session. Finish one, let it push, then start the other and let it pull first.
- **The second PC or laptop** needs the same steps. The art and the Unreal files are made anew there; only code, scripts and settings are on GitHub.
- **The first start is slow.** Unreal prepares shaders; many minutes are normal, later starts are fast.
- **It runs.** Since 26 December 2026 the game builds and plays in Unreal 5.9 on a Windows PC. After `larch.ps1 package` a double-click on `Play Larch.bat` starts the finished version; before that it starts the one in Unreal.
