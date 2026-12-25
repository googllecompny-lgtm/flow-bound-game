# Compile check for the spike's C++

A cloud session cannot run Unreal Engine, but it can run two of the engine's own tools over the game code: the Unreal Header Tool, which reads the `UCLASS`, `USTRUCT`, `UPROPERTY` and `UFUNCTION` markup and writes the reflection code, and a C++ compiler front end, which checks syntax and types against the real engine headers. This folder packages that.

```bash
tools/compile-check/setup.sh
```

```bash
tools/compile-check/check.sh
```

`setup.sh` is run once per machine. `check.sh` is run after every change to `Spike/ArenaSpike/Source`. It exits with 0 only when there are no errors, and prints each problem as `file:line: error: text` with paths inside the project.

Useful options of `check.sh`: `--only Dash` checks only source files whose path contains that text, `--project DIR` checks another copy of the project folder, and `--no-sync` checks the scratch copy as it is, which is how test mistakes are planted without touching the project.

## What it checked on 25 December 2026

- Unreal Header Tool: no errors.
- Compiler front end: 19 translation units (the module's 18 source files and the generated reflection code), no errors and no warnings, after one fix in `SpikeGameMode.cpp`.
- Four planted mistakes were each caught on the right line: a misspelled engine function, an `override` with the wrong signature, a `UPROPERTY` on a type the header tool does not know, and a call to a protected engine member.
- A whole check takes about one minute on a four-core machine once set up.

## What it does not prove

- **Nothing is linked and nothing runs.** A missing module dependency that only shows at link time, and every mistake in behaviour, are invisible to it.
- **Linux and clang only.** The team builds on Windows with Microsoft's compiler, which rejects some code that clang accepts.
- **The game target only.** The editor target, and code inside `WITH_EDITOR`, is not checked.
- **A handler bound with `AddDynamic` that lacks `UFUNCTION`** compiles and fails only when the game runs.

## How it differs from a real engine build

Each difference is a place where the check could be wrong.

- The engine's own downloads (`Setup.sh`) come from a host this environment cannot reach, so there is no bundled compiler, no bundled .NET and no prebuilt third-party libraries. The check uses Ubuntu's `clang-20` and `libc++-20` packages and the system .NET 10 SDK instead. The engine asks for clang 20.1.8; Ubuntu's 20.x package is close but not identical.
- The build tool passes the compiler's install folder as the system root; the check changes that to `/`, where the system headers are.
- The scratch copy of the project switches off every engine plugin except Gameplay Abilities and Enhanced Input, to keep the header tool's work small. Code that needs another plugin fails here until that plugin is added to the list in `check.sh`, and a plugin missing from the project's own `.uproject` would not be noticed here.
- Code-generation steps other than the header tool (for example the ISPC compiler) are skipped. The module does not use them.
- Nine small stand-in files in `engine-overlay/` replace build-configuration files of the engine's C# projects that are not in its public repository. They affect only how the build tool itself is built.
- Every source file is compiled on its own, where a normal build merges several into one. That makes the check stricter about missing includes, not looser.

## Set-up notes

- The engine source is under the Unreal Engine EULA. It is checked out into a scratch area outside the project and must never be copied into this repository. `lib/engine-sparse.txt` lists the folders that are checked out.
- Scratch location: the environment variable `UE_CHECK_SCRATCH`. The default in `lib/env.sh` is a path on the machine where this was written; set the variable on any other machine.
- `setup.sh` was written by an agent that was stopped before it finished its own documentation. It ran here from start to end, but it has not been re-run from an empty machine since, so expect to fix small things the first time.
- Needs network access to GitHub, Ubuntu's package servers and NuGet.
