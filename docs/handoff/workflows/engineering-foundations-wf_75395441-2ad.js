export const meta = {
  name: 'engineering-foundations',
  description: 'Try to build a compile-check harness for the Unreal C++ against the real engine source on this Linux machine, and build a move-table validator with a numbers report; then verify both independently',
  phases: [
    { title: 'Build', detail: 'compile-check harness and numbers tool, in parallel' },
    { title: 'Verify', detail: 'independent checks that each tool tells the truth' },
  ],
}

const COMMON = `You are one of several agents working at the same time in one shared checkout of a game project at /home/user/flow-bound-game. Read SESSION.md and Spike/README.md first.

THE PROJECT. An original third-person elemental PvP arena fighter for Unreal Engine 5.9. A throwaway C++ learning-spike project exists at Spike/ArenaSpike (module ArenaSpike, about 30 source files using the Gameplay Ability System). Its C++ has never been compiled: this machine cannot run Unreal Engine, and so far the code was only checked by reading it against the engine headers. Other agents are working on art and design in other folders at this moment.

WORKING IN PARALLEL.
- Write only inside the paths assigned to you below. Never edit, move or delete anything else. In particular do not change anything under Spike/ (report problems instead), nor SESSION.md, CLAUDE.md, README.md, .gitignore.
- Git in the project checkout: read-only commands only (status, diff, log, show). Never add, commit, stash, checkout, reset, clean or change config there.
- The machine has 4 CPU cores, 15 GB of memory and about 60 GB of free disk, shared with agents that are rendering in Blender. Prefix heavy commands with nice -n 10 and never use more than 3 parallel compile jobs.
- Never put this project's name, a person's name or an e-mail address into a request to an outside service.
- Documents: plain language; say what was checked and what was not. Today's date is 25 December 2026.

`

const HARNESS_BRIEF = `YOUR JOB: a compile-check harness (scratch key "harness").
Assigned paths in the project: tools/compile-check/** . Scratch space: /tmp/claude-0/s/998268310437/scratchpad/ue-build/ (create it; put the engine checkout, build outputs and installs here, never in the project). You are the ONLY agent allowed to use apt-get on this machine (run apt-get update first; *.ubuntu.com, packages.microsoft.com and api.nuget.org are reachable).

GOAL. Make it possible, on this Linux machine, to check the C++ in Spike/ArenaSpike/Source against the real Unreal Engine 5.9.0 source: at best a full front-end compile of every translation unit (syntax and semantics, no linking), run after the Unreal Header Tool has generated the reflection headers. Package the method as re-runnable scripts, run it on the current code, and report every error it finds. Do not fix the game code; another step does that.

WHAT IS KNOWN.
- The engine source is public at https://github.com/UnrealEngine/UnrealEngine , tag 5.9.0-release, and git can read it from here (partial clone with --filter=blob:none and sparse checkout work). It is under the Unreal Engine EULA: use it only to build and check this project, keep it in the scratch space, and never copy engine files into the project.
- A small sparse checkout already exists at /tmp/claude-0/s/998268310437/scratchpad/ue/src and is being read by another agent: do not modify it. Make your own clone. Be careful with blob-less clones: commands such as "git ls-tree -l" or "git grep" over the whole tree download every file one by one; check out with a sparse cone instead.
- cdn.unrealengine.com is NOT reachable, so the engine's Setup.sh and its GitDependencies downloads cannot run. That means: no bundled clang toolchain (the engine wants v26, clang 20.1.8), no bundled .NET, no bundled libc++, and none of the prebuilt third-party binaries. Do not look for mirrors and do not probe other hosts. If the job turns out to be impossible without those files, stop and say exactly which files are needed and why.
- Installed now: clang 18.1.3, cmake, python3, node. Not installed: dotnet. Try apt for a newer clang (clang-20 or clang-19 with the matching libc++ packages) and for the .NET SDK version that the engine's build tool targets (read the csproj and props files to find it).
- The project's .uproject leaves EngineAssociation empty and its Target.cs files use BuildSettingsVersion.Latest and EngineIncludeOrderVersion.Latest.

A SUGGESTED LADDER (use your judgement; read the build tool's own source instead of trusting memory, because flags change between versions).
1. Get UnrealBuildTool building with the system .NET SDK (the engine's Linux scripts under Engine/Build/BatchFiles/Linux show how the bundled one is located and how to use a system one).
2. Work on a COPY of the spike project in the scratch space (rsync from the project each run), so that you can add things the check needs, such as "DisableEnginePluginsByDefault": true in the copied .uproject with only the plugins the module needs, to keep the module graph and the header generation small. Never change the project's own .uproject.
3. Make the build tool run the Unreal Header Tool for the game target (not the editor target) for Linux, and emit the compile commands without building the engine: look at the GenerateClangDatabase mode and at options that skip compile and link, and at how the Linux toolchain can be told to use a system compiler and a system C++ standard library instead of the bundled ones.
4. Run the compile commands of the ArenaSpike module's .cpp files with -fsyntax-only (dropping or regenerating precompiled-header options as needed), at most 3 at a time.
5. Where an engine header needs a third-party header that only comes with the unreachable binary downloads, find the smallest workaround (a define that switches the feature off, or a stub header kept in your harness folder and added to the include path) and record every such deviation, because each one is a place where the check could be wrong.
Fallback levels, to be reported honestly: "full-syntax-check" (every .cpp of the module checked), "uht-only" (the header tool runs and validates the UCLASS/USTRUCT/UPROPERTY/UFUNCTION markup, but C++ is not compiled), "none".

WHAT TO DELIVER.
- tools/compile-check/README.md: what the harness proves and what it cannot (it does not link, does not run the game, checks Linux and not Windows, and each stub or switched-off feature weakens it); how long the first set-up and a re-check take; disk used; every deviation from a real engine build.
- tools/compile-check/setup.sh (one-time set-up from an empty machine: packages, engine checkout, build tool; safe to re-run; resumes where it stopped) and tools/compile-check/check.sh (re-check after the game code changed; prints diagnostics as file:line: error: text with paths mapped back to the project; exit code 0 only when there are no errors). Both take the scratch location from an environment variable with the path above as default.
- Calibration, with results: (a) a known-good sample, the engine's own Templates/TP_ThirdPerson source (base variant), must pass, or you must explain each failure as a harness artefact; (b) in a scratch copy of the spike, plant at least five different deliberate mistakes one at a time (a misspelled engine function, a wrong override signature, a missing include for a type used by value, a call to a protected engine member, a UPROPERTY on an unsupported type or another header-tool error) and show that each is caught and attributed to the right line.
- The findings for the current code: every error and every warning that looks like a real problem, each with file, line, the compiler's message, and your reading of the cause and the fix. Also write them to tools/compile-check/REPORT.md with the date and the commit you checked (git rev-parse HEAD; note that the working tree may be newer than the commit).
- If you reach only "uht-only" or "none", deliver what works, and write down precisely what blocked the next level.

Time-box yourself: if step 1 to 3 are not working after sustained effort, fall back and report rather than piling up workarounds you cannot explain.`

const HARNESS_SCHEMA = {
  type: 'object',
  properties: {
    level_reached: { type: 'string', enum: ['full-syntax-check', 'uht-only', 'none'] },
    summary: { type: 'string' },
    how_to_run: { type: 'array', items: { type: 'string' } },
    setup_minutes: { type: 'number' },
    recheck_minutes: { type: 'number' },
    disk_gb: { type: 'number' },
    compiler_used: { type: 'string' },
    deviations: { type: 'array', items: { type: 'string' }, description: 'Every stub, switched-off feature or difference from a real engine build' },
    calibration: {
      type: 'array',
      items: {
        type: 'object',
        properties: { check: { type: 'string' }, result: { type: 'string' }, passed: { type: 'boolean' } },
        required: ['check', 'result', 'passed'],
      },
    },
    findings_in_current_code: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          line: { type: 'number' },
          kind: { type: 'string', enum: ['error', 'header-tool-error', 'warning'] },
          message: { type: 'string' },
          cause_and_fix: { type: 'string' },
        },
        required: ['file', 'line', 'kind', 'message', 'cause_and_fix'],
      },
    },
    files: { type: 'array', items: { type: 'string' } },
    blockers: { type: 'array', items: { type: 'string' } },
    hosts_needed: { type: 'array', items: { type: 'string' }, description: 'Hosts that would have to be allowed to go further, with the reason' },
  },
  required: ['level_reached', 'summary', 'how_to_run', 'deviations', 'calibration', 'findings_in_current_code', 'files', 'blockers', 'hosts_needed'],
}

const NUMBERS_BRIEF = `YOUR JOB: a move-table validator and numbers report (scratch key "numbers").
Assigned paths: tools/numbers/** , docs/design/numbers-report.md .

GOAL. Designers tune the game in Spike/ArenaSpike/Content/Data/SpikeMoves.csv. Give them a tool that tells them at once when the table is broken, and what the numbers mean in play.

Do this (plain Python 3.13, standard library only, with unit tests that you run):
1. Schema check: the CSV's columns must match the float fields of the struct FSpikeMoveRow in Spike/ArenaSpike/Source/ArenaSpike/Combat/SpikeMoveData.h (read the header and extract the field names, so the check keeps working when a field is added); every value parses as a number; row names are unique; the first header cell is the row-name column in the form Unreal's data-table CSV import expects. Also compare the built-in fallback rows in SpikeMoveData.cpp (AddBuiltInDefaults) with the CSV and report any difference, because the two are meant to be equal.
2. Sanity rules, as warnings with the reason: the timing ranges the plan gives in docs/build-plan/01-plan.md (light and heavy attack start-up and recovery), no negative numbers, a shot that would be removed before reaching its range, a pushback longer than its hit-stun or the other way round where that matters, a dash faster than is sensible to predict over a network (state the threshold you chose and why), an energy cost a full bar cannot pay.
3. Derived numbers, each with its formula stated: damage per second and per energy for each shot; how long a full energy bar sustains each shot given the regeneration rate (read the rate and period from Abilities/SpikeGameplayEffects.cpp and the starting attributes from Abilities/SpikeAttributeSet.cpp); hits and time to bring 100 health to zero; each shot's travel time at 5, 10, 20 and 40 m and what is left for the defender after 200 to 250 ms of human reaction and 60 to 75 ms of one-way delay; the heavy shot's drop over distance; dash speed, and dashes per full bar; and the movement numbers from the character's constructor in Character/SpikeCharacter.cpp (jump height, air time, double-jump height, longest flat jump at walking speed). Unreal's character jump is a plain ballistic arc: launch speed JumpZVelocity, gravity 980 cm/s2 times GravityScale; a second jump in the air sets the upward speed to JumpZVelocity again.
4. Commands: one that validates and exits non-zero on errors (for use before every play test), one that writes docs/design/numbers-report.md (generated; says so at the top, with the date and the inputs), and one that prints the movement metrics as JSON. Another agent is writing a small movement-metrics file under Art/Arena/ at this moment (do not edit it): if it exists when you finish, compare its numbers with yours and report any difference.
5. docs/design/numbers-report.md must be readable by a designer who does not program: short explanations, tables, and a section "what stands out" with your own observations about the current numbers (for example whether the heavy shot is worth its cost, or whether energy ever runs out in practice). These are starting values that the team tunes; do not change the CSV.
6. tools/numbers/README.md with the exact commands.`

const RESULT_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files: { type: 'array', items: { type: 'string' } },
    how_to_run: { type: 'array', items: { type: 'string' } },
    verification: {
      type: 'array',
      items: {
        type: 'object',
        properties: { check: { type: 'string' }, result: { type: 'string' }, passed: { type: 'boolean' } },
        required: ['check', 'result', 'passed'],
      },
    },
    observations: { type: 'array', items: { type: 'string' }, description: 'What stands out in the current numbers' },
    open_issues: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'files', 'how_to_run', 'verification', 'open_issues'],
}

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string' },
    trustworthy: { type: 'boolean', description: 'Can the rest of the project rely on what this tool reports?' },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
          what: { type: 'string' },
          fixed: { type: 'boolean' },
          how_verified: { type: 'string' },
        },
        required: ['severity', 'what', 'fixed', 'how_verified'],
      },
    },
    confirmed_code_findings: {
      type: 'array',
      description: 'For the harness only: findings in the game code that you confirmed against the engine source, each restated',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          line: { type: 'number' },
          message: { type: 'string' },
          confirmed: { type: 'boolean' },
          fix: { type: 'string' },
        },
        required: ['file', 'line', 'message', 'confirmed', 'fix'],
      },
    },
    remaining_issues: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict', 'trustworthy', 'findings', 'remaining_issues'],
}

function verifyHarnessPrompt(built) {
  return COMMON + `YOUR JOB: independent check of the compile-check harness (scratch key "verify-harness").
Assigned paths: tools/compile-check/** (you may fix the scripts and documents). Scratch: /tmp/claude-0/s/998268310437/scratchpad/ue-build/ (shared with the harness that is already set up there; do not delete the engine checkout or the built tools, since rebuilding takes long) and /tmp/claude-0/s/998268310437/scratchpad/wf/verify-harness/ for your own files. You may use apt-get if a package is missing.

Another agent built a harness that claims to check the project's Unreal C++ against the real engine source. Everything later in the project will rely on its answers, so find out whether it tells the truth. Its report is below.

Do this:
1. Read tools/compile-check/README.md and the scripts. Run check.sh as documented and confirm the reported result.
2. False negatives: in a scratch copy of the spike (never in the project), plant at least eight mistakes of different kinds that the other agent did NOT use: for example a wrong argument count, a const-correctness violation, use of an incomplete type, a missing UFUNCTION on a function bound with AddDynamic (this one compiles and fails only at run time: say so if the harness cannot see it), a wrong delegate signature, an undefined gameplay tag, a GENERATED_BODY missing, a bad specifier in UPROPERTY, an unknown include, a mismatched override. For each, record whether the harness catches it. Any miss must be explained: either it is truly invisible to a compiler, or the harness has a hole (for example a stub that hides it).
3. False positives: every error it reports for the current code must be checked against the engine source by reading the declaration it complains about. Mark each as confirmed or as a harness artefact.
4. Deviations: go through the list of stubs and switched-off features and judge, for each, what kinds of error it could hide in game code of this sort (Gameplay Ability System, Enhanced Input, character movement, replication).
5. Reproducibility: read setup.sh critically for steps that only worked because of state left on this machine; fix the script or the README where you can prove the problem.
6. Report. Be plain about whether the project can rely on the harness, and for what.

--- THE HARNESS AGENT'S REPORT ---
` + JSON.stringify(built, null, 1)
}

function verifyNumbersPrompt(built) {
  return COMMON + `YOUR JOB: independent check of the numbers tool (scratch key "verify-numbers").
Assigned paths: tools/numbers/** , docs/design/numbers-report.md (you may fix them).

Another agent built a move-table validator and a numbers report. Its report is below. Check it:
1. Run the tests and the three commands exactly as the README states them.
2. Recompute by hand (show the arithmetic) at least eight of the derived numbers in docs/design/numbers-report.md from the source files, including jump height, double-jump height, one travel time, one time-to-zero-health, the energy sustain time and the heavy shot's drop. Any mismatch is a defect.
3. Break the CSV in a scratch copy in six different ways (missing column, extra column, text in a number cell, duplicate row name, negative time, wrong first header cell) and confirm each is reported clearly. Add a field to a scratch copy of the header and confirm the schema check notices.
4. Read the report as a designer would: is anything stated as fact that is only an assumption (for example human reaction time)? Are formulas stated? Is "what stands out" supported by the numbers?
5. Fix what you find, re-run, and report.

--- THE PRODUCING AGENT'S REPORT ---
` + JSON.stringify(built, null, 1)
}

const ITEMS = [
  { key: 'harness', prompt: COMMON + HARNESS_BRIEF, schema: HARNESS_SCHEMA },
  { key: 'numbers', prompt: COMMON + NUMBERS_BRIEF, schema: RESULT_SCHEMA },
]

const out = await pipeline(
  ITEMS,
  (it) => agent(it.prompt, { label: 'build:' + it.key, phase: 'Build', schema: it.schema }),
  (built, it) => {
    if (!built) {
      log(it.key + ' produced nothing')
      return { key: it.key, built: null, review: null }
    }
    if (it.key === 'harness' && built.level_reached === 'none') {
      log('Harness reached no usable level; skipping its review')
      return { key: it.key, built, review: null }
    }
    const prompt = it.key === 'harness' ? verifyHarnessPrompt(built) : verifyNumbersPrompt(built)
    return agent(prompt, { label: 'verify:' + it.key, phase: 'Verify', schema: VERIFY_SCHEMA })
      .then((review) => ({ key: it.key, built, review }), (e) => ({ key: it.key, built, review: null, review_error: String(e && e.message || e) }))
  },
)

return out.filter(Boolean)
