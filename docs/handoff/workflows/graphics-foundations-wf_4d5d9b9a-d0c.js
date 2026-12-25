export const meta = {
  name: 'graphics-foundations',
  description: 'Build and independently verify identity-neutral art foundations (grey-box arena, effects kit, placeholder character and export pipeline, CC0 animation survey, CC0 material sourcing with licence ledger), then consolidate into a technical art guide and a one-command rebuild',
  phases: [
    { title: 'Produce', detail: 'one agent per art track writes scripts, runs them in headless Blender and renders previews' },
    { title: 'Verify', detail: 'a fresh agent per track reproduces from clean, inspects the previews, fixes defects' },
    { title: 'Synthesize', detail: 'technical art guide, one-command rebuild, merged ledger, gap list' },
  ],
}

const SHARED = `You are one of several agents working at the same time in one shared checkout of a game project at /home/user/flow-bound-game. Read SESSION.md and Spike/README.md first, then the parts of docs/build-plan/ that touch your track (01-plan.md always; 02-engineering-notes.md for effects, rendering and physics rules; 03-animation-pipeline.md for rigs, export and animation; 04-online-release-legal.md for the legal checklist).

THE PROJECT. An original third-person elemental PvP arena fighter for Unreal Engine 5.9 and Blender 5.2 LTS, at the very start: a throwaway C++ learning-spike project exists (Spike/ArenaSpike), and no art exists. The game's setting, element set, art style and code name are NOT decided yet (another group of agents is drafting options for the team). So everything you make must be identity-neutral: plain working names, neutral greys unless a colour carries information, no element theming, no lore, no logos. It must also be original: do not imitate the look, arenas, effects, characters or HUD of any existing game or franchise.

WORKING IN PARALLEL.
- Write only inside the paths assigned to your track below. Never edit, move or delete anything else, including other tracks' folders, Spike/, SESSION.md, CLAUDE.md, README.md and .gitignore. If something outside your paths needs changing, say so in open_issues.
- Git: read-only commands only (status, diff, log, show). Never add, commit, stash, checkout, reset, clean or change config. The orchestrator commits.
- No apt, no sudo, no global installs. If you need a Python package, install it with pip --target into your own scratch folder and add that folder to PYTHONPATH.
- Scratch folder for temporary files: /tmp/claude-0/s/998268310437/scratchpad/wf/<your track key>/ (create it). Do not leave temporary files in the repository.
- The machine has 4 CPU cores and 15 GB of memory shared by all agents. Run one render at a time and give Blender a fixed 2 render threads (scene.render.threads_mode = 'FIXED', scene.render.threads = 2).

TOOLS ON THIS MACHINE.
- Blender 5.2.6 LTS as a Python module. Run scripts with: /tmp/claude-0/s/998268310437/scratchpad/tools/bl/bin/python your_script.py -- args   (that interpreter has bpy, numpy and Pillow). There is no blender executable and no display.
- Rendering: ONLY Cycles on CPU works (scene.render.engine = 'CYCLES', scene.cycles.device = 'CPU'). EEVEE and Workbench abort the whole process (no graphics card, no libEGL). Never select them, not even to test. Use 24 to 64 samples with denoising for previews; a 1280x720 frame of a simple scene takes well under a minute.
- FBX and glTF export and import work (bpy.ops.export_scene.fbx, bpy.ops.export_scene.gltf, bpy.ops.wm.fbx_import). Rigify is bundled.
- Also available: python3 with numpy and Pillow, ffmpeg, ImageMagick (convert), node 22.
- Blender's Python API changed between 4.x and 5.x (slotted actions, bone collections, renamed properties). Do not trust memory: check with dir(), help() or bpy.types.X.bl_rna.properties in the real interpreter whenever a call fails or you are unsure.
- Network: only some hosts are reachable. For art: api.polyhaven.com, dl.polyhaven.org, ambientcg.com, quaternius.com, kenney.nl (kenney.nl needs a browser-like User-Agent), plus github.com, raw.githubusercontent.com and PyPI. Do not probe other hosts; if you need one, say so in open_issues. Send a generic User-Agent such as asset-fetch/0.1 and never put the project's name, a person's name or an e-mail address into any request.

CONVENTIONS (all tracks follow these so the pieces fit together).
- Unreal space is the reference: centimetres, +X forward, +Y right, +Z up. Blender scenes are built in metres. A point (x, y, z) cm in Unreal is (x/100, -y/100, z/100) m in Blender, because Unreal's importer flips Y when it reads an FBX written with Blender's default axes (forward -Z, up Y). A character that should face +Y in its Unreal mesh asset (the engine's convention for character meshes) faces -Y in Blender.
- Exported sizes must arrive in Unreal at 1 Blender metre = 100 Unreal units with object scale 1. State in your README which FBX export settings you used and why.
- Folders: scripts and their inputs live in your track folder under Art/. Generated files for Unreal go to Art/Export/<Track>/ (FBX, textures); generated .blend files go to Art/Source/<Track>/. Third-party downloads go to Art/ThirdParty/_cache/<source>/ (ignored by Git) and are described by a manifest in Art/ThirdParty/manifests/<source>.json. Preview images go to docs/art/previews/<track>/.
- Asset names follow the common Unreal prefix convention: SM_ static mesh, SK_ skeletal mesh, SKEL_ skeleton, A_ animation, T_ texture (suffix _D colour, _N normal, _M mask, _ORM packed occlusion/roughness/metallic), M_ material, MI_ material instance. PascalCase after the prefix, for example SM_Arena_WallHalf.
- Scripts: Python, deterministic (fixed random seeds), no absolute paths (resolve from the script's own location), safe to re-run (overwrite outputs), each with a short module docstring saying what it makes and how to run it. Every Blender script must work both with the bpy module interpreter above and with a normal Blender started as: blender --background --python script.py -- args . So read arguments after the -- marker from sys.argv and do not depend on a user interface.
- Previews: PNG or JPEG, at most 1600 px wide, each file under 400 KB (JPEG quality around 85 is fine for renders), at most 10 files per track. A non-technical owner will look at them, so make them clear: label what is shown, and include a scale reference where size matters.
- Third-party files: only CC0 material from the four sources above, never committed, always listed in a manifest of this shape: {"source": "<site>", "items": [{"id": "...", "title": "...", "author": "...", "page": "<human page URL>", "url": "<direct download URL>", "bytes": 0, "sha256": "...", "licence": "CC0-1.0", "licence_evidence": "<where and when you read the licence, with the quoted sentence>", "restrictions": "none", "dest": "<path under Art/ThirdParty/_cache/>", "unpack": true, "retrieved": "2026-12-25"}]}
- Documents: plain language for a reader who is not a specialist; explain a term the first time it appears; say what was checked and what was not. Today's date is 25 December 2026.

QUALITY BAR. Run everything you write. Look at every preview you render: open the image file with the Read tool and judge it as an art lead would (is the shape right, is the scale right, is anything broken, clipped, black, unlabelled or misleading?). Fix what is wrong and render again. Do not claim a check you did not run. Things that can only be confirmed inside Unreal Engine cannot be confirmed here: list them as steps for the team instead of asserting them.

`

const TRACKS = [
  {
    key: 'arena',
    folder: 'Arena',
    paths: 'Art/Arena/**, Art/Export/Arena/**, Art/Source/Arena/**, docs/art/previews/arena/**, docs/design/arena-greybox-01.md',
    brief: `Goal: the project's first grey-box arena for 1v1, defined as data, with a Blender script that builds it from a small modular kit, renders it, and exports the kit for Unreal. (Grey-box: a level made of plain blocks, used to test layout before any real art.)

Do this:
1. Movement metrics. Read Spike/ArenaSpike/Source/ArenaSpike/Character/SpikeCharacter.cpp (the constructor), Abilities/SpikeAttributeSet.cpp and Spike/ArenaSpike/Content/Data/SpikeMoves.csv. Work out, showing the formulas: single-jump height and air time; the highest point a double jump can reach; the longest flat jump and double jump at walking speed; dash length; how long each shot takes to cross 5, 10, 20 and 40 m; how far the heavy shot drops over its range. Unreal's character jump is a plain ballistic arc: launch speed JumpZVelocity, gravity 980 cm/s2 times GravityScale; a second jump in the air sets the upward speed to JumpZVelocity again. The character's capsule is 76 cm wide and 184 cm tall. These numbers are starting values that will be tuned, so the checker in step 4 must read them from one small metrics file, not hard-code them.
2. Design one arena from those numbers. The plan asks for small, readable, mostly symmetrical maps. Requirements: two spawn points facing each other; cover that breaks the direct line between the spawns; at least two heights above the floor, one reachable with a single jump and one only with a double jump; no dead ends; no spot from which a player can hit the other spawn without being exposed; everything on a grid; footprint sized so that crossing between the spawns on foot takes roughly 6 to 9 seconds; a boundary wall too high to jump. Use 180-degree rotational symmetry or mirror symmetry so neither side is favoured. Explain each choice in one line in the design document. It must be your own layout, not a copy of any existing game's arena.
3. Layout data. Store the arena as JSON in Unreal space (cm, yaw in degrees): a list of kit-piece placements and spawn points. A C++ loader in the Unreal project will read this same file later, so keep the schema flat and documented (write a JSON Schema file next to it), put a version number in it, and keep the kit small (aim for 8 to 12 piece types, for example floor tile, full wall, half-height wall, cover block, round pillar, ramp, raised platform, steps). For each piece type record its box-shaped footprint and height so a consumer that has only cubes can still approximate it. If the layout is generated from a half by symmetry, keep the generator and the generated full file; the full file is the one consumers read.
4. Layout checker (plain Python, no Blender): validates the JSON against the schema; checks symmetry, grid alignment, that nothing overlaps a spawn, the spawn-to-spawn distance and walk time, and that each raised surface is reachable according to the metrics file. Give it unit tests and run them.
5. Blender build script: creates the kit pieces as clean low-poly meshes with documented pivots (bottom centre unless you justify otherwise), a UV map, a second non-overlapping UV channel for lightmaps, and simple convex collision hulls named with Unreal's convention UCX_<mesh name>_NN so they import as collision; assembles the arena from the JSON; gives pieces neutral grey-box materials (a few greys; the two spawn sides marked by two colours that stay distinguishable under the common colour-vision deficiencies and also by a shape marker, because colour alone must not carry information).
6. Renders: (a) a three-quarter overview; (b) a top-down orthographic map with spawn markers, a scale bar and a 4 m grid; (c) the view a player has at spawn through the over-the-shoulder camera (about 330 cm behind, 55 cm to the right and 62 cm above the capsule centre, looking forward); (d) a labelled contact sheet of the kit pieces with a 180 cm figure for scale.
7. Export one FBX per kit piece (with its collision hulls) into Art/Export/Arena/ and save the assembled scene as a .blend into Art/Source/Arena/. Re-import two exported FBX files into an empty Blender scene and check that dimensions and names survived.
8. Write Art/Arena/README.md (how to run, what comes out, how to import the kit into Unreal 5.9 and what to check there) and docs/design/arena-greybox-01.md (the metrics table with formulas, the design reasoning, the previews, and the weaknesses to look for in play tests).`,
  },
  {
    key: 'vfx',
    folder: 'VFX',
    paths: 'Art/VFX/**, Art/Export/VFX/**, Art/Source/VFX/**, docs/art/previews/vfx/**, docs/art/vfx-kit.md',
    brief: `Goal: an element-neutral starter kit for real-time effects: procedural textures and effect meshes that an effects artist combines in Unreal (mesh particles with unlit, masked materials). Follow the effects rules in docs/build-plan/02-engineering-notes.md (two layers per effect; mostly opaque or masked meshes with erosion and panning textures; unlit; nothing that depends on distortion or refraction; strict overdraw budget).

Do this:
1. Texture generator (numpy and Pillow, no Blender needed): tileable greyscale building blocks at 256 or 512 px. At least: soft and sharp gradient noise (several octaves), cellular (Worley) noise, ridged noise, a stretched streak noise for trails, a smooth radial falloff, a ring, a linear and a curved erosion gradient, and one or two channel-packed textures (a different mask in each of R, G, B and A, documented) to save texture samplers; plus one looping flipbook (a grid of frames, for example 6x6, of an evolving soft puff made with domain-warped noise that loops seamlessly in time). Prove tileability numerically (the difference across the wrap-around edge is comparable to the difference between interior neighbours) and prove the flipbook loops; put both in unit tests and run them. Output 8-bit PNG holding linear data, and state that these must be imported into Unreal with sRGB switched off.
2. Mesh generator (Blender): effect primitives with UVs laid out for panning. State the convention (U runs along the direction of flow, V across, both tiling in the 0 to 1 range), use vertex-colour alpha for soft ends where useful, clean normals, pivot at the logical origin. At least: flat ring, tube shell, half-dome shockwave shell, cone, tapered ribbon for trails, helix ribbon, curved arc strip, crossed-plane burst, a low-poly sphere with a clean UV for cores, and 5 to 8 convex low-poly debris chunks. Keep triangle counts modest and list them.
3. Previews: contact sheets of the textures (each shown tiled 2x2 so seams would be visible), the flipbook frames, and Cycles renders of the meshes with a preview emission material that uses your textures so the UV flow can be seen. Label everything.
4. Export one FBX per mesh and the PNG textures into Art/Export/VFX/ with names per the conventions (SM_VFX_..., T_VFX_...). Save a .blend with all meshes into Art/Source/VFX/. Re-import two FBX files into an empty scene to confirm UVs, vertex colours and size survived.
5. Write docs/art/vfx-kit.md: what each texture and mesh is for; the two-layer rule in plain words; a written recipe, node by node in words, for one unlit masked master material in Unreal with parameters for panning speed, erosion threshold, colour and vertex-colour fade (material assets cannot be made outside the editor, so this recipe is the deliverable, and it must be marked as not yet tried in Unreal); the import settings for these textures; overdraw and budget guidance from the plan; and assembly instructions showing how a neutral placeholder shot, impact and wind-up tell could be put together from the kit. These are assembly instructions for placeholders, not designed effects for any element.
Also write Art/VFX/README.md with the exact commands.`,
  },
  {
    key: 'characters',
    folder: 'Characters',
    paths: 'Art/Characters/**, Art/Export/Characters/**, Art/Source/Characters/**, docs/art/previews/characters/**, docs/art/rig-export-pipeline.md',
    brief: `Goal: prove the Blender half of the character pipeline described in docs/build-plan/03-animation-pipeline.md with a neutral placeholder character, and leave the team a one-command export plus a checklist for the Unreal half.

Important: the team has NOT chosen between Epic's mannequin skeleton (route A) and an own skeleton (route B). Do not choose for them. Build tooling that serves both, and a test skeleton of your own that is clearly labelled as a test. Epic's skeleton cannot be exported here because Unreal does not run here.

Do this:
1. Placeholder mannequin: build in code an original, neutral, stylised humanoid about 180 cm tall, made of separate rigid segments (so it deforms acceptably with one bone per segment and needs no weight painting), with a silhouette that reads at a distance and makes facing and the arms obvious (the game is aimed from over the shoulder and attacks come from the arms). No face, no costume, no theme. Roughly 3,000 to 8,000 triangles.
2. Test game skeleton: deform bones only; one real bone named root at the origin as the parent of everything; pelvis, a spine chain, neck, head, clavicles, upper and lower arms, hands, thighs, calves, feet, toes. Documented naming and bone roll. Note in the document how your names relate to the common mannequin-style naming that Unreal's retargeter can map automatically, without claiming the skeleton matches Epic's.
3. Test animations, keyed in code. These are pipeline tests, not production animation: a one-second clip that moves the root bone exactly 300 cm forward; a limb-sweep clip that rotates each major joint through a known angle so twisted limbs would show after import; a short idle in a neutral ready pose. Frame rate 30, set before any key is made.
4. Export tool implementing every rule in the Export section of the animation pipeline document: the armature object named exactly Armature; the unit approach (pick one of the two the document allows, justify it, and make it the default); transforms applied; only deform bones; no leaf bones; simplify 0; one action per FBX over its exact frame range; the mesh FBX separate from the animation FBX files. It must work on a rig an animator made by hand, not only on your generated one: a command that takes a .blend file, the armature's name and an output folder.
5. Pre-export validator: checks a scene against those rules and reports every violation in plain words (unapplied transforms, scale not 1, missing root bone, wrong armature name, wrong frame rate, weighted bones without the deform flag, too many influences per vertex, scale keys on bones, actions with no frames, and so on). Unit-test it by building small broken scenes in code, and run the tests.
6. Round-trip check inside Blender: re-import each exported FBX into an empty scene and verify what can be verified without Unreal: the bone count equals the deform-bone count; the root bone's scale is 1; the character measures 180 units in the FBX file's units; the root travels 300 cm in the root-motion clip; no extra leaf bones; frame ranges intact. Print a pass/fail table and include it in the document.
7. Renders: front, side and three-quarter views of the mannequin with a height ruler; the skeleton drawn over the mesh; a pose strip from the limb sweep.
8. Write docs/art/rig-export-pipeline.md: how to run the tool; what the Blender-side checks proved and what they cannot prove; the plan's five-point round-trip test as a checklist the team runs in Unreal 5.9, with what to look at in the importer; how the tool would be used with Auto-Rig Pro or with Rigify plus a game-rig step; open decisions. Also write Art/Characters/README.md with the exact commands.`,
  },
  {
    key: 'animlib',
    folder: 'AnimLibrary',
    paths: 'Art/ThirdParty/manifests/quaternius.json, Art/AnimLibrary/**, docs/art/previews/animlib/**, docs/art/cc0-animation-survey.md, docs/legal/ledger/quaternius.csv',
    brief: `Goal: find out, with evidence, how much of the game's shared animation set could start from CC0 library animation.

Background: the plan needs a shared set of about 35 to 45 clips before any element exists (strafe locomotion in four directions, jump, double jump, fall and land, four dashes, guard and guard-hit, parry, flinches from four directions, heavy reactions, a launched loop, knockdown, get-up, knockout, aim poses, select, win and lose), and says the schedule only holds if that set starts from licensed or retargeted animation and is replaced gradually. Quaternius (quaternius.com) publishes CC0 packs, including rigged base characters and a large universal animation library. Verify everything yourself; do not rely on this description.

Do this:
1. On quaternius.com, find the packs relevant to a humanoid arena fighter (animation libraries, base characters, modular characters). For each: what it contains; the file formats offered and whether an Unreal-ready or mannequin-compatible version exists; where the download actually comes from; and the licence, quoting the exact sentence and where you read it. If a download sits on a host that is not reachable from here, or behind a sign-up or payment step, do not work around it: record it as needing a person to download, with the page URL.
2. For what can be downloaded freely and directly: download into Art/ThirdParty/_cache/quaternius/, record size and sha256 in the manifest (shape given in the conventions), and write one ledger row per file in docs/legal/ledger/quaternius.csv with exactly these columns: item, source_page, download_url, author, licence, licence_evidence, date_retrieved, sha256, restrictions, used_for, in_repository (always no).
3. Open the files in Blender and take inventory: the skeleton (bone count, names, depth, whether there is a root bone at the origin, scale and height), every animation clip (name, frame count, frame rate, whether the root moves), and mesh triangle counts. Save the inventory as CSV files in Art/AnimLibrary/.
4. Coverage table: for each clip the shared set needs, name the library clip or clips that could stand in, rate the fit (good, usable placeholder, none) and say what is missing. Count the totals. Be strict: a sword swing is not a parry.
5. Render a contact sheet of representative frames from 12 to 20 of the most relevant clips on the library's own character, labelled, so the team can judge style and quality.
6. In docs/art/cc0-animation-survey.md, assess: how these files would enter the pipeline on each skeleton route (A: Epic's mannequin skeleton; B: an own skeleton with Unreal's IK Retargeter); the round-trip risks (root bone, scale, naming, frame rate); what replacing them later would cost; and whether using them fits the plan's rules on where motion may come from (CC0, recorded in a provenance sheet, nothing taken from another game). Give a clear recommendation and list what you could not verify.
7. Write Art/AnimLibrary/README.md with the exact commands to repeat your inventory.
Do not commit or redistribute any downloaded file, and do not convert the library into this project's formats beyond what the inventory and the contact sheet need. If nothing can be downloaded from here, still deliver steps 1, 4 (from the published clip lists) and 6, and say plainly that the inventory could not be run.`,
  },
  {
    key: 'assets',
    folder: 'ThirdParty',
    paths: 'tools/assets/**, Art/ThirdParty/manifests/polyhaven.json, Art/ThirdParty/manifests/ambientcg.json, Art/ThirdParty/manifests/kenney.json, Art/ThirdParty/README.md, docs/art/previews/assets/**, docs/art/cc0-asset-shortlist.md, docs/legal/ledger/polyhaven.csv, docs/legal/ledger/ambientcg.csv, docs/legal/ledger/kenney.csv, docs/legal/asset-licence-ledger.md, docs/legal/README.md',
    brief: `Goal: a reproducible, licence-clean way to bring CC0 material into the project, a first neutral shortlist, and the asset licence ledger that the plan's legal checklist requires.

Do this:
1. Terms first. For Poly Haven, ambientCG and Kenney, read the licence statements and, where an API is used, its terms (Poly Haven publishes its API terms in its Public-API repository on GitHub; check what they say about commercial use and about identifying the client). Quote the sentences you rely on, with URL and date, in docs/legal/README.md. If a term is unclear or does not allow what this track does, stop using that route and say so. This is a record of what was read, not legal advice; say that too.
2. Fetch tool: tools/assets/fetch_assets.py reads every manifest in Art/ThirdParty/manifests/*.json (shape given in the conventions; another agent is writing quaternius.json at the same time, so do not touch that file, but make sure your tool handles any valid manifest), downloads missing files into Art/ThirdParty/_cache/, verifies size and sha256, unpacks archives safely (no path can escape the cache folder), is polite (one download at a time, retries with backoff, generic User-Agent), supports --only <source>, --dry-run and --verify, and never downloads anything that is not listed. Add a manifest validator and unit tests that run offline (use a temporary local HTTP server inside the tests), and run them.
3. Ledger tool: tools/assets/make_ledger.py merges docs/legal/ledger/*.csv (columns exactly: item, source_page, download_url, author, licence, licence_evidence, date_retrieved, sha256, restrictions, used_for, in_repository) into docs/legal/asset-licence-ledger.md, and fails if a manifest item has no ledger row or a ledger row has no manifest item. Run it at the end over whatever ledger files exist at that moment.
4. A first neutral shortlist, small on purpose because the art direction is undecided: from Kenney, prototype or grid textures suited to grey-boxing, and any neutral interface or impact sounds worth having for a first playable build; from Poly Haven, two or three sky HDRIs for neutral lighting (1k or 2k) and a handful of basic ground and wall surfaces; from ambientCG, a handful of comparable basic surfaces. Stay under 300 MB of downloads in total. For each item say in one line why it is on the list.
5. Previews: one contact sheet per source: flat swatches for plain textures and, for surface materials, a Cycles render of a sphere and a plane lit by one of the HDRIs, labelled with the asset id.
6. docs/art/cc0-asset-shortlist.md: the list with previews; how to fetch; how each kind of file is imported into Unreal 5.9 (compression and sRGB settings per map type, how packed maps are handled); and what must not be done (no committing of third-party files, nothing from other games, keep the ledger current).
7. Art/ThirdParty/README.md: what the folder is and how manifests work.`,
  },
]

const RESULT_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'What now exists, in a few plain sentences' },
    files: { type: 'array', items: { type: 'string' }, description: 'Repository-relative paths of files created or changed (folders allowed for generated outputs)' },
    how_to_run: { type: 'array', items: { type: 'string' }, description: 'Exact commands that reproduce the outputs' },
    verification: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          check: { type: 'string' },
          result: { type: 'string' },
          passed: { type: 'boolean' },
        },
        required: ['check', 'result', 'passed'],
      },
    },
    best_previews: { type: 'array', items: { type: 'string' }, description: 'Up to 4 preview image paths worth showing the owner' },
    open_issues: { type: 'array', items: { type: 'string' } },
    decisions_for_team: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'files', 'how_to_run', 'verification', 'open_issues', 'decisions_for_team'],
}

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', description: 'One paragraph: is the track fit to hand to the team, and what are the real limits' },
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
    reproduced_from_clean: { type: 'boolean' },
    tests_passed: { type: 'boolean' },
    files_changed: { type: 'array', items: { type: 'string' } },
    best_previews: { type: 'array', items: { type: 'string' } },
    remaining_issues: { type: 'array', items: { type: 'string' } },
    decisions_for_team: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict', 'findings', 'reproduced_from_clean', 'tests_passed', 'remaining_issues'],
}

function producePrompt(t) {
  return SHARED + 'YOUR TRACK: ' + t.key + ' (scratch key "' + t.key + '").\nAssigned paths: ' + t.paths + '\n\n' + t.brief +
    '\n\nWhen you finish, return the structured report. List every file you created, the exact commands that reproduce the outputs, each check you ran with its real result, the open issues, and the decisions that belong to the team.'
}

function verifyPrompt(t, produced) {
  return SHARED + 'YOUR TRACK: independent review of the "' + t.key + '" track (scratch key "verify-' + t.key + '").\nAssigned paths (you may edit only here): ' + t.paths +
    '\n\nAnother agent has just finished this track. Its brief and its own report are below. Your job is to find what is wrong, missing or overstated, fix it, and report. Assume the report is optimistic until you have checked it.\n\n' +
    'Do this:\n' +
    '1. Compare what exists with the brief, point by point. List every requirement that is not met.\n' +
    '2. Reproduce from clean: move this track\'s generated outputs (its folders under Art/Export and Art/Source, and its previews) into your scratch folder, then run the commands exactly as the README states them, and confirm the same files come back. A README command that does not work as written is a defect. Run the unit tests. (Third-party downloads in Art/ThirdParty/_cache may stay; verify their sha256 against the manifest instead of downloading again, except for one small file that you do download again to prove the route works.)\n' +
    '3. Inspect: open every preview with the Read tool and judge it critically. Check measured facts yourself (dimensions, triangle counts, symmetry, tile seams, bone counts, checksums, licence quotations against the live pages), not from the report.\n' +
    '4. Originality and licence: nothing may imitate an existing game\'s look or come from one; every third-party file must be CC0 from an allowed source with a manifest entry and a ledger row, and none may sit in the repository outside Art/ThirdParty/_cache/.\n' +
    '5. Conventions: names, folders, units and axes, script rules (deterministic, relative paths, arguments read after the -- marker so the scripts also run under a normal Blender), preview size limits, and documents in plain language with no claim that was not checked.\n' +
    '6. Fix every defect you can inside the assigned paths, run again, and inspect again. Do not rewrite work that is fine and do not add features beyond the brief.\n' +
    '7. Report each finding with its severity, whether you fixed it and how you verified the fix; say whether the track reproduced from clean and whether the tests pass; list what remains.\n\n' +
    '--- THE TRACK BRIEF ---\n' + t.brief + '\n\n--- THE PRODUCING AGENT\'S REPORT ---\n' + JSON.stringify(produced, null, 1)
}

const trackResults = await pipeline(
  TRACKS,
  (t) => agent(producePrompt(t), { label: 'produce:' + t.key, phase: 'Produce', schema: RESULT_SCHEMA }),
  (produced, t) => {
    if (!produced) {
      log('Track ' + t.key + ' produced nothing; skipping its review')
      return { track: t.key, produced: null, review: null }
    }
    return agent(verifyPrompt(t, produced), { label: 'verify:' + t.key, phase: 'Verify', schema: VERIFY_SCHEMA })
      .then((review) => ({ track: t.key, produced, review }), (e) => ({ track: t.key, produced, review: null, review_error: String(e && e.message || e) }))
  },
)

const done = trackResults.filter(Boolean)
log(done.length + ' of ' + TRACKS.length + ' tracks finished; starting consolidation')

phase('Synthesize')
const synthPrompt = SHARED + `YOUR TRACK: consolidation of the art tracks (scratch key "synthesis").
Assigned paths: docs/art/README.md, docs/art/technical-art-guide.md, tools/build_art.sh, tools/README.md, docs/legal/ai-assistance-log.md. You may also run tools/assets/make_ledger.py to regenerate docs/legal/asset-licence-ledger.md, and make small corrections of fact in the other tracks' documents under docs/art/ and docs/design/arena-greybox-01.md. You may not edit other tracks' scripts; report script problems in open_issues.

Five art tracks have been produced and independently reviewed. Their reports are at the end. Make them one coherent, reproducible whole, and tell the truth about the gaps.

Do this:
1. tools/build_art.sh: one command that regenerates every track's generated outputs and previews from the scripts. It takes the interpreter from the environment variable BL_PY (the bpy-module Python) and, when that is unset and a blender executable is on the PATH, runs Blender scripts as blender --background --python script.py -- args . It stops at the first error and prints a short summary of what it built. Fetching third-party files is a separate optional step behind a flag. Then prove it: move Art/Export and Art/Source into your scratch folder, run the script, and confirm it completes and the outputs return.
2. docs/art/technical-art-guide.md: the rules all art in this project follows, consolidated from the tracks and the build plan: units and axes; naming; folder layout; pivots; UV channels; collision naming; triangle and texture budgets for the minimum PC in the plan (GTX 1060 class, 1080p, 60 frames per second on the lowest preset); the rendering baseline (no Lumen, no Nanite, no Virtual Shadow Maps); effects rules; colour and accessibility rules; export settings; Unreal 5.9 import settings; what is generated and what is hand-made; how the asset ledger and the generative-tool log are kept. Mark every budget number as a starting value to be measured on the minimum PC, and say where each rule comes from (the plan, a track's measurement, or common practice). Where tracks disagree, choose the convention the plan supports and correct the documents.
3. docs/art/README.md: an index for a non-technical owner: what exists, with the best previews shown inline, what each piece is for, what is placeholder, and what the team must decide next.
4. docs/legal/ai-assistance-log.md: the plan's legal checklist says the Steam content survey has a generative-AI section and asks for a log of every shipped asset that a generative tool produced. Start that log: state plainly that the scripts, generated meshes, generated textures and documents in this repository were written by an AI assistant (Claude, by Anthropic) on 24 and 25 December 2026 at the owner's direction, list them by folder, and explain what the team must record from now on. Do not give legal advice; say that the store's current wording must be checked.
5. Consistency checks, with results reported: every file under Art/Export follows the naming convention; no third-party file is tracked by Git or sits outside the cache; every preview obeys the size and count limits; total size of docs/art/previews; each README's commands run; the ledger regenerates without error.
6. Completeness critic: list what is missing or weak for a team that now has to make the art for the vertical slice, specific and ordered by importance. Also write tools/README.md listing the tools that exist under tools/ at this moment.

--- TRACK REPORTS ---
` + JSON.stringify(done.map((r) => ({
  track: r.track,
  produced_summary: r.produced && r.produced.summary,
  files: r.produced && r.produced.files,
  how_to_run: r.produced && r.produced.how_to_run,
  open_issues: r.produced && r.produced.open_issues,
  decisions_for_team: r.produced && r.produced.decisions_for_team,
  review_verdict: r.review && r.review.verdict,
  review_findings: r.review && r.review.findings,
  remaining_issues: r.review && r.review.remaining_issues,
  best_previews: (r.review && r.review.best_previews) || (r.produced && r.produced.best_previews),
})), null, 1)

const SYNTH_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    files: { type: 'array', items: { type: 'string' } },
    rebuild_from_clean_passed: { type: 'boolean' },
    consistency_checks: {
      type: 'array',
      items: {
        type: 'object',
        properties: { check: { type: 'string' }, result: { type: 'string' }, passed: { type: 'boolean' } },
        required: ['check', 'result', 'passed'],
      },
    },
    gaps: { type: 'array', items: { type: 'string' }, description: 'Missing or weak things, most important first' },
    best_previews: { type: 'array', items: { type: 'string' }, description: 'Up to 8 preview image paths to show the owner, best first' },
    open_issues: { type: 'array', items: { type: 'string' } },
    decisions_for_team: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'files', 'rebuild_from_clean_passed', 'consistency_checks', 'gaps', 'open_issues', 'decisions_for_team'],
}

const synthesis = await agent(synthPrompt, { label: 'consolidate art', phase: 'Synthesize', schema: SYNTH_SCHEMA })

return {
  tracks: done.map((r) => ({
    track: r.track,
    summary: r.produced && r.produced.summary,
    verdict: r.review && r.review.verdict,
    reproduced_from_clean: r.review && r.review.reproduced_from_clean,
    tests_passed: r.review && r.review.tests_passed,
    unfixed_findings: r.review ? r.review.findings.filter((f) => !f.fixed) : null,
    remaining_issues: r.review && r.review.remaining_issues,
    decisions_for_team: [].concat((r.produced && r.produced.decisions_for_team) || [], (r.review && r.review.decisions_for_team) || []),
    best_previews: (r.review && r.review.best_previews) || (r.produced && r.produced.best_previews) || [],
    review_error: r.review_error || null,
  })),
  synthesis,
}
