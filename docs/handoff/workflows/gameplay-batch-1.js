export const meta = {
  name: 'gameplay-batch-1',
  description: 'Add two identity-neutral gameplay pieces to the learning spike, one after the other, each checked with the compile check: the arena built from the layout file, then a bot that moves and shoots',
  phases: [
    { title: 'Arena loader', detail: 'the Unreal project builds the grey-box arena from the layout data' },
    { title: 'Bot', detail: 'a practice opponent that moves, aims and shoots through the same abilities as a player' },
  ],
}

const COMMON = `You are adding one feature to a small Unreal Engine 5.9 C++ project in the repository at /home/user/flow-bound-game. Read these first, in this order: SESSION.md, docs/handoff/README.md, Spike/README.md, then every file under Spike/ArenaSpike/Source (it is small, about 20 source files using the Gameplay Ability System), Spike/ArenaSpike/Config and Spike/ArenaSpike/Content/Data. Then the sections of docs/build-plan/02-engineering-notes.md that touch your feature.

THE PROJECT. An original third-person elemental PvP arena fighter. Spike/ArenaSpike is its throwaway learning-spike project: no binary assets at all (the character is two engine shapes, input actions are created in code, numbers live in CSV), server authority with client prediction, and it must work for a listen-server host, for a client of that host, and for a client of a dedicated server. The game's identity (setting, elements) is not decided, so everything stays neutral. Do not imitate any existing game.

WHAT YOU CAN AND CANNOT CHECK. Unreal Engine does not run here, so nothing can be played. But the code can be checked against the real engine:
- tools/compile-check/check.sh runs Unreal's header tool and a compiler front end (syntax and types, no linking) over the whole module in about one minute. It must pass when you finish, and you should run it after every meaningful step. Read tools/compile-check/README.md for what it does not prove. If you add a module to ArenaSpike.Build.cs that belongs to an engine plugin, the plugin must also be added to the plugin list inside check.sh and to the project's .uproject.
- The engine source is at /tmp/claude-0/s/998268310437/scratchpad/ue-build/engine (Unreal Engine 5.9.0, a partial checkout). Read it freely with grep and the Read tool to confirm every engine function, signature and behaviour you rely on. Do not run git commands there and do not change anything there. Do not trust memory of the engine API.
- A compiler cannot see behaviour. For every behaviour you rely on (replication order, what runs on which machine, what the engine does by default), find the engine source that proves it, or list it as unverified.

RULES.
- Write only inside Spike/** (and, if your brief says so, the extra paths it names). Other agents are working in Art/, tools/ and docs/ right now.
- Git: read-only commands only (status, diff, log, show). Never add, commit, stash, checkout, reset or clean. An automatic job commits and pushes the working tree every ten minutes.
- The session can be cut off at any moment (the account has a usage limit). Work in small complete steps; after each one the compile check must pass and you rewrite Spike/PROGRESS.md (what is finished and checked, what is next, known problems). Never leave the module unable to pass the check between steps.
- No binary assets, no editor-made assets. Engine content may be referenced by path only where the code already does so or where failure to load is handled.
- Follow the code's existing style: the Spike prefix, includes by path from the module root, comments that explain why for a reader who is learning Unreal multiplayer, tunable numbers as properties or data, nothing on the server that depends on rendering or bones.
- Keep the feature switchable, so the team can test the project with and without it.
- Update Spike/README.md for your feature: the table of what is in the project, the controls if they change, the test list (what to check in each net mode, written as things a person can see), and the known gaps.
- Be economical: build what the brief asks, verify it, document it, stop.
- Never put the project's name, a person's name or an e-mail address into a request to an outside service.

`

const RESULT_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files: { type: 'array', items: { type: 'string' } },
    compile_check_passed: { type: 'boolean' },
    compile_check_output: { type: 'string', description: 'The last lines of the final check.sh run' },
    verified_against_engine_source: { type: 'array', items: { type: 'string' }, description: 'Behaviours you confirmed, each with the engine file you read' },
    unverified: { type: 'array', items: { type: 'string' }, description: 'Behaviours you rely on but could not confirm' },
    tests_for_the_team: { type: 'array', items: { type: 'string' } },
    open_issues: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'files', 'compile_check_passed', 'compile_check_output', 'verified_against_engine_source', 'unverified', 'tests_for_the_team', 'open_issues'],
}

const ARENA_BRIEF = `YOUR FEATURE: the arena, built from data.

The art side has produced the project's first grey-box arena as a data file: Art/Arena/layouts/Arena_Greybox_01.json (Unreal space: centimetres, +X forward, +Y right, +Z up, yaw in degrees), with its schema in Art/Arena/layouts/arena_layout.schema.json, its reasoning in docs/design/arena-greybox-01.md and its tools described in Art/Arena/README.md. Read those. The layout file carries the kit table (each piece type's box-shaped footprint and height) so that a consumer with only cubes can approximate every piece. Today the spike plays on a flat engine template level. Make it play in this arena.

What to build:
1. Data in the project. The Unreal project reads its own copy at Spike/ArenaSpike/Content/Data/Arena_Greybox_01.json (that folder is already staged into packaged builds as loose files). Add a small script, Spike/ArenaSpike/Scripts/sync_arena_layout.py (plain Python), that copies the layout from Art/Arena/layouts and, with --check, fails when the two differ. Run it. Do not edit anything under Art/.
2. A parser, as a plain function that turns the JSON text into C++ structs and reports problems in words (unknown piece type, missing field, wrong version). Keep it free of world access so it can be tested. Add Unreal automation tests for it (they will be compiled by the check and run later by the team) covering the real file's shape and several broken inputs.
3. The pieces. On the server, at the start of play, spawn one replicated actor per placement, using engine basic shapes scaled to the kit table's sizes (a pitched box is an acceptable ramp; say what each piece type becomes). Requirements: characters must be able to stand and move on the pieces on every machine without rubber-banding (think about what the character movement component replicates about the thing a character stands on, and prove from the engine source that your pieces can be resolved on clients); shots must stop on them (the Projectile channel, see SpikeTypes.h); the over-the-shoulder aim trace must hit them; they must cost almost nothing on the network after the first replication; a player who joins late must get them. Decide and justify mobility, dormancy, relevancy and how scale reaches clients.
4. Spawns. Players start at the layout's spawn points, facing as the layout says, one per side; the practice dummy stands at the other side's spawn. A third player gets a sensible fallback.
5. Where it sits. The engine template level has its own floor and player start at the origin. Place the arena so the two do not fight (say how), and keep a switch on the game mode that turns the arena off and returns to the old behaviour. If the layout file is missing or broken, log the reason and fall back to the old behaviour.
6. Later mesh swap. When the team has imported the FBX kit (Art/Export/Arena, names like SM_Arena_WallHalf), a piece should use that static mesh if it can be found at a documented content path, and the scaled basic shape otherwise. Loading must not fail or warn loudly when the asset is absent.
7. A debug aid: a console variable or command that draws each piece's box and each spawn, so the layout can be compared with the top-down map in docs/art/previews/arena/.
Then update Spike/README.md and Spike/PROGRESS.md, and return the structured report.`

const BOT_BRIEF = `YOUR FEATURE: a practice bot.

Today the game mode can place one practice dummy that stands still. A person testing alone has nothing that fights back. Add a bot that moves, aims and shoots, as a stand-in until the team builds the real one with StateTree and the Environment Query System (those need editor-made assets, which this project cannot have yet). The engineering notes say: bots run on the server only, use the same abilities as players through the ability system, and simple rules by distance with adjustable reaction time and aim error are enough.

What to build:
1. A bot controller (server only) with a small rule-based brain: pick the nearest other character as target; keep a preferred distance band (approach when far, back off when close, strafe otherwise, change strafe direction now and then); check line of sight before shooting; turn the control rotation towards the target, including pitch, at a limited turn rate, so that the existing aim code (which reads the controller's view point) aims where the bot looks; add an aim error and a reaction delay before the first shot at a newly visible target; fire the light shot when it has line of sight, the heavy shot now and then when far or when the target is stunned, and dash sideways sometimes; lead a moving target by the shot's travel time, reading shot speed from the move table. It must press and release the same ability inputs a player does (through the project's ability system component), never call damage or spawn shots itself, and never read anything a player could not know, except the target's position.
2. No navigation mesh exists. Steer with movement input and simple feelers (short traces): slide along walls, try a jump when a low obstacle blocks the way, give up a direction that makes no progress. It only has to be a credible sparring partner in the grey-box arena, not clever.
3. Difficulty as data: reaction time, aim error, turn rate, how often it dashes, preferred distance, how often it uses the heavy shot. Three presets (easy, normal, hard) and a way to choose one.
4. Game mode: replace the on/off dummy switch with a choice between no opponent, the standing dummy and the bot, settable as a property and from the command line or the URL options a host uses to start a match (confirm how the engine passes options to the game mode). Keep the dummy working.
5. Stun and knockout: the bot must stop acting while it has the stunned tag and recover afterwards; after its health is refilled by the knockout reset it carries on.
6. Pure helper functions (lead calculation, distance band choice) get Unreal automation tests.
State clearly in Spike/README.md that this is a stand-in, what it cannot do, and how to judge it in a play test. Then update Spike/PROGRESS.md and return the structured report.`

phase('Arena loader')
const arena = await agent(COMMON + ARENA_BRIEF, { label: 'arena loader', phase: 'Arena loader', schema: RESULT_SCHEMA, effort: 'high' })
log('Arena loader: ' + (arena ? (arena.compile_check_passed ? 'compile check passed' : 'compile check NOT passed') : 'no result'))

phase('Bot')
const botPrompt = COMMON + BOT_BRIEF + '\n\nThe agent before you has just added the arena. Its report follows; build on what it made (the layout spawns, the game mode changes) and do not undo it.\n' + JSON.stringify(arena, null, 1)
const bot = await agent(botPrompt, { label: 'practice bot', phase: 'Bot', schema: RESULT_SCHEMA, effort: 'high' })
log('Bot: ' + (bot ? (bot.compile_check_passed ? 'compile check passed' : 'compile check NOT passed') : 'no result'))

return { arena, bot }
