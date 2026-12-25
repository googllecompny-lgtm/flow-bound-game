// Run on 25 December 2026. The three folder constants below are placeholders: set them for your machine.
// bin/heavy.sh in the scratch folder is a small lock that lets one memory-hungry command run at a time.
export const meta = {
  name: 'finish-remaining-work',
  description: 'Practice bot in the spike and the pass over all art tracks, each independently reviewed, then review findings fixed and re-proven in the real engine',
  phases: [
    { title: 'Build', detail: 'practice bot (Spike/) and art pass (docs/art, docs/legal, tools)' },
    { title: 'Review', detail: 'two C++ reviewers with different lenses, one checker for the art pass' },
    { title: 'Fix', detail: 'verify each C++ finding, fix it, rebuild and re-run in Unreal' },
  ],
}

const REPO = '<REPOSITORY FOLDER>'
const SCR = '<SCRATCH FOLDER>'
const UE = '<UNREAL ENGINE FOLDER>'

const COMMON = `You are working in the repository at ${REPO} (its path contains a space: always quote it). Read first: CLAUDE.md, SESSION.md, docs/handoff/README.md and section 4 to 6 of docs/handoff/HOW-TO-WORK.md.

THE PROJECT. An original third-person elemental PvP arena fighter for Unreal Engine 5.9 and Blender. Spike/ArenaSpike is its throwaway learning-spike C++ project: no binary assets, server authority with client prediction, must work for a listen-server host, a client of that host, and a client of a dedicated server. The identity (setting, elements, code name) is not decided, so everything stays neutral. Do not imitate any existing game.

THIS MACHINE IS DIFFERENT FROM WHAT THE NOTES DESCRIBE. The notes were written in a cloud session on Linux. This is a Windows 11 PC, with Git Bash and PowerShell 5.1, and it HAS Unreal Engine 5.9.0 (installed build, with engine source to read, at "${UE}"), Visual Studio 2026 with MSVC, and Blender 5.3.1 at "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" (a normal Blender program; there is no bpy Python module). Python is "python" (3.14, with numpy, Pillow, pytest). tools/compile-check/ is for Linux and does not run here; it is replaced here by a real build.
- tools/unreal/unreal.ps1 is new: "build" compiles and links the editor target, "test" runs the automation tests, "play" runs the game with no window for some seconds and prints the spike's log lines. Read it. If it has a bug, say so in open_issues (the bot agent and the fix agent may correct it).

MEMORY IS SHORT: 16 GB in all, often under 2 GB free, and other programs of the user are running (Chrome, and Blender processes of another project). So:
- Run every memory-hungry command (Unreal build, Unreal editor or game, every Blender run) through the lock script, which lets one such command run at a time across all agents: bash "${SCR}/bin/heavy.sh" <command> <args...>. From Git Bash a build is: bash "${SCR}/bin/heavy.sh" powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal/unreal.ps1 build
- These can take minutes, and you may have to wait for the lock. Start them with run_in_background and wait for the completion notice, rather than a foreground call that times out.
- Light, independent checks (Python tests) may run side by side. Commands you write to measure something should finish in about a minute unless a longer run is needed for a reliable answer. Never skip a check to save time.
- Stop only processes you started yourself, by their id. Never stop a process by name.

RULES.
- Write only inside the paths your brief names. Another agent is working in other folders at the same time.
- Git: read-only commands only (status, diff, log, show). Never add, commit, stash, checkout, reset or clean. The main session commits.
- Temporary files go in your own folder under "${SCR}" (create it), never in the repository. Before deleting or overwriting something you did not create, look at what it is.
- Nothing is downloaded and nothing is installed. No request to any outside service.
- Work in small complete steps; the session can be cut off at any moment. Rewrite your progress note after each step.
- Take the time from the machine (date -u +"%H:%M UTC"). Plain language in documents, for a reader who is not a specialist. Never put a person's name, user name, home-folder path or e-mail address into a file of the repository.
- Say what was checked and how, and what was not. Never claim a check you did not run. Your final structured result is read by the main session, not by a person.
`

const STR = { type: 'array', items: { type: 'string' } }

const BOT_BRIEF = `
YOUR FEATURE: a practice bot. Write only under Spike/ (and tools/unreal/unreal.ps1 if it needs a correction). Read Spike/README.md, Spike/PROGRESS.md (especially "What the next feature should know"), every file under Spike/ArenaSpike/Source, the Config and Content/Data folders, and the parts of docs/build-plan/02-engineering-notes.md about bots.

Today the game mode can place one practice dummy that stands still. A person testing alone has nothing that fights back. Add a bot that moves, aims and shoots, as a stand-in until the team builds the real one with StateTree and the Environment Query System (those need editor-made assets, which this project cannot have yet). The engineering notes say: bots run on the server only, use the same abilities as players through the ability system, and simple rules by distance with adjustable reaction time and aim error are enough.

What to build:
1. A bot controller (server only) with a small rule-based brain: pick the nearest other character as target; keep a preferred distance band (approach when far, back off when close, strafe otherwise, change strafe direction now and then); check line of sight before shooting; turn the control rotation towards the target, including pitch, at a limited turn rate, so that the existing aim code (which reads the controller's view point) aims where the bot looks; add an aim error and a reaction delay before the first shot at a newly visible target; fire the light shot when it has line of sight, the heavy shot now and then when far or when the target is stunned, and dash sideways sometimes; lead a moving target by the shot's travel time, reading shot speed from the move table (and allow for the heavy shot's drop). It must press and release the same ability inputs a player does (through the project's ability system component), never call damage or spawn shots itself, and never read anything a player could not know, except the target's position.
2. No navigation mesh exists. Steer with movement input and simple feelers (short traces): slide along walls, try a jump when a low obstacle blocks the way, give up a direction that makes no progress. It only has to be a credible sparring partner in the grey-box arena, not clever. The two spawn points have cover between them, so a bot that only walks straight at its target will get stuck: prove it does not.
3. Difficulty as data: reaction time, aim error, turn rate, how often it dashes, preferred distance, how often it uses the heavy shot. Three presets (easy, normal, hard) and a way to choose one.
4. Game mode: replace the on/off dummy switch with a choice between no opponent, the standing dummy and the bot, settable as a property, in the config file and from the URL options a host uses to start a match (confirm in the engine source how options reach the game mode). Suggested: ?Opponent=None|Dummy|Bot and ?BotLevel=Easy|Normal|Hard. Keep the dummy working and keep it the default.
5. Stun and knockout: the bot must stop acting while it has the stunned tag and recover afterwards; after its health is refilled by the knockout reset it carries on.
6. Pure helper functions (lead calculation, distance band choice, option parsing) get Unreal automation tests, in the style of Arena/SpikeArenaLayoutTests.cpp and not in a folder called Tests.
Follow the code's existing style: the Spike prefix, includes by path from the module root, comments that explain why for a reader learning Unreal multiplayer, tunable numbers as properties or data.

HOW TO PROVE IT. A real build must pass with no errors and no new warnings, all ArenaSpike automation tests must pass, and "play" must show the bot working in the real engine: run it with -Options "?Opponent=Bot&BotLevel=Hard" (the host's character stands still at the other spawn). Make the bot log sparse, useful lines to LogArenaSpike (target seen or lost, a short summary every several seconds with position, shots fired, distance walked) so the log shows it leaves its spawn, gets past the cover, sees the target, hits it and knocks it out. Run all three levels and the dummy and None as well, for as long as each needs, and check the log for ensures, errors and warnings that the spike causes. For every engine behaviour you rely on, read the engine source and name the file. If the first real build or the first real run shows errors in code that existed before you, fix them, and list each one.

Update Spike/README.md: state that the project has now been built with MSVC and run (what exactly was run, and what was not: nobody has played it by hand, no two-machine network test); the table; how to choose the opponent; the bot as a stand-in, what it cannot do, how to judge it in a play test; known gaps. Then rewrite Spike/PROGRESS.md.`

const BOT_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files: STR,
    build_passed: { type: 'boolean' },
    tests: { type: 'string', description: 'Number of automation tests run, passed and failed, from the real log' },
    play_evidence: { type: 'string', description: 'What each play run showed, with the log lines that prove it' },
    fixed_in_existing_code: STR,
    verified_against_engine_source: STR,
    unverified: STR,
    open_issues: STR,
  },
  required: ['summary', 'files', 'build_passed', 'tests', 'play_evidence', 'fixed_in_existing_code', 'verified_against_engine_source', 'unverified', 'open_issues'],
}

const ART_BRIEF = `
YOUR TRACK: the pass over all art tracks. Write only: tools/build_art.sh, tools/README.md, docs/art/README.md, docs/art/technical-art-guide.md, docs/legal/ai-assistance-log.md, tools/unreal/import_art.py, plus the generated folders Art/Export and Art/Source (ignored by Git) and small corrections of fact in the documents under docs/art/ and in docs/design/arena-greybox-01.md. You may not edit the tracks' own scripts unless one of them fails on this machine with a plain Windows or Blender 5.3 incompatibility; then make the smallest fix and list it. Do not touch Spike/.

The five tracks (arena, vfx, characters, animlib, assets) are finished; there are no track reports, so read each track's README, PROGRESS note and document. The full original brief is the text that starts "YOUR TRACK: consolidation of the art tracks" in docs/handoff/workflows/graphics-foundations-wf_4d5d9b9a-d0c.js, with conventions in SHARED at the top of that file; the paths and tool notes in it are from the old machine.

Do this, in this order:
1. Prove tools/build_art.sh, which nobody has ever run. Art/Export and Art/Source do not exist in this fresh clone, so this is a build from clean. This PC gives the untried case: a normal Blender program (set BLENDER to its full path; the path contains spaces). Fix what fails in the script. First --dry-run, then --no-previews, then the previews one track at a time with --only, then --tests, then --check. Rendering overwrites committed preview images: before that, copy docs/art/previews to your scratch folder; afterwards compare old and new by eye and numerically, and where the new picture is not clearly better, copy the old file back, so that the repository only changes where there is a reason. Rendering uses the processor with two threads; run it in the background and write documents meanwhile.
2. A first real import into Unreal, which has never been done. Make a copy of Spike/ArenaSpike in your scratch folder is NOT possible for the C++ build, so instead create a small content-only project in your scratch folder (a .uproject with the PythonScriptPlugin and EditorScriptingUtilities plugins enabled, no C++), and write tools/unreal/import_art.py: an editor Python script that imports the exported arena kit, effects meshes, textures and the test character from Art/Export into /Game folders with the settings the documents prescribe, then measures what arrived (bounding-box size and axes against arena_kit.json and the reports, number of collision hulls, UV channels, vertex colours, skeleton bone count, animation length, texture sRGB off) and writes a JSON result plus a readable summary. Run it with UnrealEditor-Cmd.exe -run=pythonscript (check in the engine source and plugins how to pass the script and what works in a commandlet; Interchange or the older FBX factory, say which). Do not commit any .uasset. Tick off, correct or extend the import checklists in docs/art/vfx-kit.md, docs/art/rig-export-pipeline.md with what was really seen, and list in open_issues the corrections needed in Art/Arena/README.md. Things that still need eyes in the editor stay on the list.
3. docs/art/technical-art-guide.md, docs/art/README.md, docs/legal/ai-assistance-log.md and tools/README.md as the original brief describes (items 2, 3, 4 and the last line of item 6). Budgets marked as starting values to be measured on the minimum PC, each rule with where it comes from. The log says that an AI assistant (Claude, by Anthropic) wrote the scripts, generated meshes, textures and documents on 24 and 25 December 2026 at the owner's direction; no legal advice. tools/README.md also covers tools/unreal and says which tool runs on which system.
4. The consistency checks and the completeness critic of the original brief (items 5 and 6), reported in your result.`

const ART_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files: STR,
    rebuild_from_clean_passed: { type: 'boolean' },
    rebuild_notes: { type: 'string' },
    unreal_import: { type: 'string', description: 'What was imported into the real engine, what was measured, what disagreed with the documents' },
    previews_changed: STR,
    consistency_checks: STR,
    gaps: STR,
    open_issues: STR,
    decisions_for_team: STR,
  },
  required: ['summary', 'files', 'rebuild_from_clean_passed', 'rebuild_notes', 'unreal_import', 'previews_changed', 'consistency_checks', 'gaps', 'open_issues', 'decisions_for_team'],
}

const FINDINGS = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' }, line: { type: 'integer' }, severity: { type: 'string', enum: ['high', 'medium', 'low'] },
          problem: { type: 'string' }, evidence: { type: 'string', description: 'Engine source file and line, or the run that shows it' },
          fix: { type: 'string' }, confidence: { type: 'string', enum: ['confirmed', 'plausible'] },
        },
        required: ['file', 'line', 'severity', 'problem', 'evidence', 'fix', 'confidence'],
      },
    },
    checked_and_fine: STR,
  },
  required: ['findings', 'checked_and_fine'],
}

const REVIEW = (lens) => COMMON + `
YOUR JOB: an independent logic review of C++ you did not write. Report only; edit nothing in the repository and run no Unreal build. Read docs/handoff/review-brief.md, then the code under Spike/ArenaSpike/Source that was added since the last review: the Arena folder, Game/SpikeGameMode, the bot and its tests, and whatever existing code they touch. Prove every finding from the engine source under "${UE}/Engine/Source" and "${UE}/Engine/Plugins/Runtime/GameplayAbilities", and try to refute it yourself before you report it. Report real defects with a concrete failure, not style. An empty list is a fine answer.
YOUR LENS: ${lens}`

const LENSES = [
  { key: 'network', text: 'network and ability-system logic. Replication and dormancy of arena pieces and starts; what happens when a client joins late; order of InitGame, login, possession and StartPlay in the three net modes; travel and restart; the bot as a server-controlled owner of an ability system on a PlayerState (IsLocallyControlled for an AI pawn, prediction keys, rate limits, input buffer processing on the server, replication mode Mixed with an owner that has no connection); stun and knockout reset, including projectiles in flight and stale state after the reset; URL options and config properties reaching the game mode.' },
  { key: 'behaviour', text: 'the bot\'s behaviour and the geometry. The lead and drop mathematics against how SpikeProjectile and ComputeAim really work (camera view point of an AI controller against a player\'s, GetPlayerViewPoint for AAIController, control rotation and pawn yaw); steering traces against the arena\'s real collision, ramps, ledges, falling off, getting stuck, the no-arena fallback level; timers and frame-rate dependence; null and destroyed targets; possession and unpossession; collision and ramp stand-in boxes; automation tests that would pass even if the code were wrong; anything that would break in the game target or a packaged build but not in the editor.' },
]

const [spike, art] = await parallel([
  async () => {
    const bot = await agent(COMMON + BOT_BRIEF, { label: 'practice bot', phase: 'Build', schema: BOT_SCHEMA, effort: 'high' })
    if (!bot) return { bot: null }
    log('Bot: build ' + (bot.build_passed ? 'passed' : 'NOT passed') + '; ' + bot.tests)
    const reviews = (await parallel(LENSES.map(l => () => agent(REVIEW(l.text), { label: 'review: ' + l.key, phase: 'Review', schema: FINDINGS, effort: 'high' })
      .then(r => r && { lens: l.key, ...r })))).filter(Boolean)
    const findings = reviews.flatMap(r => r.findings.map(f => ({ lens: r.lens, ...f })))
    log(findings.length + ' findings from ' + reviews.length + ' of 2 reviewers')
    if (!findings.length) return { bot, reviews, fix: null }
    const fix = await agent(COMMON + `
YOUR JOB: settle the findings of two independent reviewers about the C++ under Spike/ArenaSpike/Source. Write only under Spike/ (and tools/unreal/unreal.ps1 if needed). For each finding: check it yourself against the code and the engine source; fix it when it is real, with the smallest change that is right; reject it with the reason when it is not. Do not refactor beyond the findings. Then prove the result: a real build with no errors or new warnings, all ArenaSpike automation tests, and "play" runs with the bot (Normal and Hard), the dummy and None, reading the logs. Add or correct a test where a finding shows one was missing. Update Spike/README.md where behaviour or known gaps changed, and rewrite Spike/PROGRESS.md.
FINDINGS: ` + JSON.stringify(findings, null, 1), {
      label: 'fix C++ findings', phase: 'Fix', effort: 'high',
      schema: {
        type: 'object',
        properties: {
          verdicts: { type: 'array', items: { type: 'object', properties: { problem: { type: 'string' }, verdict: { type: 'string', enum: ['fixed', 'rejected', 'left open'] }, detail: { type: 'string' } }, required: ['problem', 'verdict', 'detail'] } },
          build_passed: { type: 'boolean' }, tests: { type: 'string' }, play_evidence: { type: 'string' }, files: STR, open_issues: STR,
        },
        required: ['verdicts', 'build_passed', 'tests', 'play_evidence', 'files', 'open_issues'],
      },
    })
    return { bot, reviews, fix }
  },
  async () => {
    const made = await agent(COMMON + ART_BRIEF, { label: 'art pass', phase: 'Build', schema: ART_SCHEMA, effort: 'high' })
    if (!made) return { made: null }
    log('Art pass: rebuild from clean ' + (made.rebuild_from_clean_passed ? 'passed' : 'NOT passed'))
    const check = await agent(COMMON + `
YOUR JOB: check the pass over the art tracks, which another agent has just finished; its report is below. Do not trust the report. Write only: tools/build_art.sh, tools/README.md, tools/unreal/import_art.py, docs/art/*.md, docs/legal/ai-assistance-log.md. Do this: (1) run tools/build_art.sh --check and --no-previews from the present state, and read the script for faults; (2) re-run tools/unreal/import_art.py in the real engine the way tools/README.md says, and compare the numbers in the documents with the result; (3) take the factual claims in docs/art/technical-art-guide.md, docs/art/README.md, docs/legal/ai-assistance-log.md and tools/README.md and check each against its source (the build plan, the track's document, the scripts); look for invented numbers, wrong paths, claims of checks that were not run, and personal data or machine paths; (4) open every preview image that changed and judge it. Correct what is wrong directly and list each correction.
REPORT: ` + JSON.stringify(made, null, 1), {
      label: 'check art pass', phase: 'Review', effort: 'high',
      schema: { type: 'object', properties: { verdict: { type: 'string' }, corrections: STR, reran: STR, remaining_issues: STR }, required: ['verdict', 'corrections', 'reran', 'remaining_issues'] },
    })
    return { made, check }
  },
])

return { spike, art }