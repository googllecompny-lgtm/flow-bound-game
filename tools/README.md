# The tools in this folder

Small programs that check, build or measure parts of the project. None of them is part of the game. Written on 25 December 2026, last changed on 26 December 2026.

| Tool | What it is for | Runs on | Needs | Guide |
| --- | --- | --- | --- | --- |
| [larch/larch.ps1](larch/larch.ps1) | **The game Larch:** makes its art, builds it, imports the art, tests it, starts it, packages it; one word each | Windows only (PowerShell). Never run on Windows yet; its parts were tried in PowerShell on Linux with a stand-in for the engine | Unreal Engine 5.9, Visual Studio with the C++ game workload, Python 3.13 | the head of the file, and [Game/Larch/README.md](../Game/Larch/README.md) |
| [larch/build_art.py](larch/build_art.py) | Makes the art of Larch: sounds, effects kit, world, fighters. Skips what is up to date | Any | Python 3.13 with `bpy`, numpy and Pillow | the head of the file |
| [larch/import_larch.py](larch/import_larch.py) | Imports the art of Larch into Unreal and checks what arrived; with `--data-only` compares the art's lists with what the import expects, without Unreal | Any for `--data-only`; the import itself never ran yet | Unreal Engine 5.9 for the import | the head of the file |
| [larch/duel-bench/](larch/duel-bench/README.md) | Bots play rounds of Larch with the game's real rules and a stand-in for the engine: finds dead ends, moves nobody uses, numbers that are off | Linux; not tried elsewhere | Python 3, clang or g++ with C++20 | [README](larch/duel-bench/README.md) |
| [larch/hud-preview/hud.py](larch/hud-preview/hud.py) | Makes pictures of the game's interface with the game's own drawing code, over any picture | Linux; not tried elsewhere | Python 3 with Pillow, clang or g++ with C++20 | the head of the file |
| [larch/rules-check/run.py](larch/rules-check/run.py) | Runs seven of the game's own automation tests without Unreal | Linux; not tried elsewhere | Python 3, clang or g++ with C++20 | the head of the file |
| [build_art.sh](build_art.sh) | Rebuilds all generated art with one command: the files for Unreal, the Blender files, the preview pictures. Also runs the art tests and the consistency checks | Linux, macOS; on Windows in Git Bash | Blender 5.2 or 5.3, Python 3 with numpy and Pillow | `--help`, and [below](#build_artsh) |
| [unreal/unreal.ps1](unreal/unreal.ps1) | Builds the learning spike with a real Unreal Engine, runs its automation tests, and plays it for some seconds with no window | Windows only (PowerShell) | Unreal Engine 5.9, Visual Studio with the C++ game workload | the head of the file, and [below](#unreal) |
| [unreal/import_art.py](unreal/import_art.py) | Imports the generated art into Unreal, measures what arrived and compares it with what was exported | Windows; the paths for Linux and macOS are in it but were never tried | Unreal Engine 5.9, Python 3 with numpy, and the output of `build_art.sh` | the head of the file, and [below](#unreal) |
| [compile-check/](compile-check/README.md) | Checks the spike's C++ against the engine's source when there is no Unreal Engine on the machine. It does not link or run anything | Linux only (Ubuntu packages) | About 2 GB of engine source, clang, .NET | [README](compile-check/README.md) |
| [bot-bench/](bot-bench/README.md) | Plays quick matches with the practice bot's real source files and a stand-in for the engine, to see whether it gets stuck, circles or flickers after a change | Linux; not tried elsewhere | Python 3, clang or g++ with C++20 | [README](bot-bench/README.md) |
| [numbers/](numbers/README.md) | Checks the spike's move table, writes [the numbers report](../docs/design/numbers-report.md), compares the arena's copy of the movement numbers with the spike | Any | Python 3 | [README](numbers/README.md) |
| [assets/](assets/README.md) | Downloads free third-party art by manifest, proves where it came from, keeps [the licence ledger](../docs/legal/asset-licence-ledger.md) | Any | Python 3; Pillow and Blender only for its previews | [README](assets/README.md) |
| [handoff/auto_checkpoint.sh](handoff/auto_checkpoint.sh) | Commits and pushes the working tree every few minutes while a session works, so nothing is lost if the session is cut off | Any system with Git and Bash | Git with the right to push | the head of the file |

**Which C++ check to use.** On a Windows machine with Unreal: `unreal.ps1`. It is a real build and a real run, so it proves far more. `compile-check` is for a Linux cloud session, which has no Unreal Engine; for a change to the bot, use `bot-bench` as well.

Each art track has more scripts of its own, next to its data: `Art/Arena`, `Art/VFX`, `Art/Characters`, `Art/AnimLibrary`. Each folder has a README. `build_art.sh` calls them in the right order.

On Windows, Python is often called `python`, not `python3`. Where a guide says `python3`, use the name that works on your machine.

## build_art.sh

```bash
tools/build_art.sh --dry-run
```

lists every command without running anything. On Windows, in Git Bash, with a normal Blender program:

```bash
BLENDER="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" tools/build_art.sh --no-previews
```

This makes the files that go into Unreal, in under a minute. Leave out `--no-previews` to render the pictures too, `--only arena,vfx` limits it to some tracks, `--tests` adds the tests, and `--check` runs only the consistency checks and needs no Blender.

Rendering overwrites the pictures in `docs/art/previews/`, which are stored in Git. Pictures from another machine differ a little even when nothing changed (other fonts, other rounding), so commit a new one only when it shows something new.

## unreal

```powershell
powershell -ExecutionPolicy Bypass -File tools\unreal\unreal.ps1 build
```

The other two actions are `test` and `play`. The head of the file explains the options.

```bash
python tools/unreal/import_art.py --project-dir "C:/some/empty/folder"
```

is meant to make a small Unreal project in that folder, import the art and print what was measured. **It has never been run,** so expect to fix something first. On 26 December 2026 every Unreal class, function, property and choice it names was looked up in the 5.9.0 source and found, its way of starting Unreal was compared with the source of the command it uses (a folder name with a space in it is fine), and the files it imports were rebuilt from scratch. What only a run can show is whether the importer does what those settings promise. Choose a folder outside the repository. The assets it makes are never committed; the command makes them again.
