# Art/Characters: placeholder mannequin and the rig export tools

This folder holds the Blender half of the character pipeline: a placeholder mannequin with a test skeleton and three test clips, a tool that checks a rig, a tool that exports it to FBX for Unreal Engine, and a tool that reads the exported files back and checks them.

Everything generated here is a **pipeline test asset**. The mannequin is not a game character, the skeleton is not the game's skeleton, and the clips are not production animation. The team has not yet chosen between Epic's mannequin skeleton and its own skeleton; the tools work with either.

The full explanation, the results and the checklist for Unreal are in [docs/art/rig-export-pipeline.md](../../docs/art/rig-export-pipeline.md).

Nothing here has been imported into Unreal Engine. Unreal does not run on the machine these scripts were written on.

## What you need

- Blender 5.2 LTS. The scripts were written and run with Blender 5.2.6 as a Python module (`pip install bpy==5.2.6`).
- No add-ons. Rendering the previews uses the Cycles renderer on the processor, so no graphics card is needed.

Every script can be started in two ways. Arguments for the script always come after a `--` marker.

    python Art/Characters/SCRIPT.py -- ARGUMENTS                               (Python with the bpy module)
    blender --background --python Art/Characters/SCRIPT.py -- ARGUMENTS       (a normal Blender)

Only the first way was run here, because the cloud machine has no Blender program, only the module. Run from the repository root; the scripts find their folders from their own location.

## The commands, in order

Below, `PY` stands for a Python that has the `bpy` module.

| Step | Command | What it makes |
| --- | --- | --- |
| 1. Build the mannequin | `PY Art/Characters/build_test_mannequin.py` | `Art/Source/Characters/SK_TestMannequin.blend` |
| 2. Check the rig | `PY Art/Characters/validate_rig.py` | A report on screen; nothing is written |
| 3. Export | `PY Art/Characters/export_character.py` | `Art/Export/Characters/TestMannequin/`: `SK_TestMannequin.fbx`, three `A_TestMannequin_*.fbx`, `export_manifest.json` |
| 4. Read the files back | `PY Art/Characters/roundtrip_check.py` | A pass/fail table on screen |
| 5. Run the tests | `PY Art/Characters/tests/run_tests.py` | 57 tests; prints `OK` |
| 6. Render the previews | `PY Art/Characters/render_previews.py` | Six images in `docs/art/previews/characters/` (about five minutes on two processor cores) |

With no arguments, steps 2 to 4 work on the test mannequin. `Art/Source/` and `Art/Export/` are not stored in Git; steps 1 and 3 rebuild them.

## Using the tools on your own rig

The export is one command. It takes a `.blend` file, the name of the armature object and an output folder:

    PY Art/Characters/export_character.py -- --blend path/to/Hero.blend --armature Hero_Rig --out Art/Export/Characters/Hero

It checks the rig first and refuses to export if a rule is broken, telling you what to fix. Then check the result:

    PY Art/Characters/roundtrip_check.py -- --dir Art/Export/Characters/Hero

To check a rig without exporting:

    PY Art/Characters/validate_rig.py -- --blend path/to/Hero.blend --armature Hero_Rig

From inside a Blender that has the file open, leave out `--blend`:

    blender path/to/Hero.blend --background --python Art/Characters/export_character.py -- --armature Hero_Rig --out Art/Export/Characters/Hero

Options of `export_character.py`:

| Option | Meaning |
| --- | --- |
| `--blend FILE` | The file to open. Default: the open file, otherwise the test mannequin. |
| `--armature NAME` | The armature object whose deform bones become the game skeleton. Default `Armature`. |
| `--out FOLDER` | Where to write. Default `Art/Export/Characters/<file name without SK_>`. |
| `--actions A B ...` | Export only these actions. Default: every action that animates the rig. |
| `--meshes M N ...` | Export only these mesh objects. Default: every mesh the armature deforms. |
| `--anim-object NAME` | The object the actions belong to when that is not the armature itself, for example a Rigify control rig that a game rig follows. |
| `--mesh-name NAME` | Name of the mesh file. Default: the first mesh object's name. |
| `--no-mesh`, `--no-animations` | Write only the animation files, or only the mesh file. |
| `--fps N` | The project's frame rate, 30 or 60. Default 30. The check fails if the scene differs. |
| `--max-influences N` | Most bones allowed on one vertex. Default 8. |
| `--force` | Export although the check found errors. |
| `--skip-check` | Do not run the check. |

`validate_rig.py` takes `--blend`, `--armature`, `--actions`, `--anim-object`, `--fps`, `--max-influences`, plus `--strict` (a wrong armature name becomes an error, for people who export by hand) and `--list-rules`.

`roundtrip_check.py` takes `--dir`, `--test-mannequin` (adds the checks that only hold for the mannequin), `--markdown FILE` (also writes the table as Markdown) and `--no-blender-import`.

To check FBX files written by another exporter (Auto-Rig Pro, the Blender for Unreal Engine add-on, Blender's own File > Export), use the inspector. It needs no manifest and no Blender, only Python 3:

    python3 Art/Characters/inspect_fbx.py path/to/file.fbx
    python3 Art/Characters/inspect_fbx.py path/to/folder

For a game rig that follows a separate control rig (Rigify plus a game-rig step), name both:

    PY Art/Characters/export_character.py -- --blend Hero.blend --armature GameRig --anim-object rig --out Art/Export/Characters/Hero

Exit codes: 0 means success. `validate_rig.py` and `export_character.py` end with 2 when the rig breaks a rule, `roundtrip_check.py` and `inspect_fbx.py` with 1 when a check fails.

## What the export writes

- `SK_<Mesh>.fbx`: the mesh, its skin weights and the skeleton. No animation.
- `A_<Action>.fbx`: one file per action, with the skeleton and that action only. No mesh. Each file starts its clock at zero and has exactly the action's length, one key per frame.
- `export_manifest.json`: what was exported and what was measured in the source rig (bone list, rest positions, height, frame ranges, where the root is at the start and the end of each clip). The round-trip check compares the files against it.

The tool never changes or saves the source file. It builds a temporary copy that obeys the rules by construction, exports the copy and deletes it:

- an armature object named exactly `Armature`, with location 0, rotation 0 and scale 1;
- only the deform bones, each parented to its nearest deform ancestor;
- sizes in centimetres with the scene's Unit Scale at 0.01, so no node in the file carries a scale of 100;
- the meshes with their modifiers and transforms applied;
- each action sampled on every frame from the rig as it really moves (constraints and drivers included) and written as plain location and rotation keys.

Two things to know as an animator:

- **A channel that an action does not key is exported at its rest value,** not at whatever the pose showed when you last looked. If a clip needs the pelvis lowered, key it in that clip.
- **Every file starts at time zero.** An action on frames 10 to 40 is written as 30 frames starting at 0.

## FBX settings and why

The settings are in `charpipe/rules.py` (`FBX_COMMON_OPTIONS`). They are passed to Blender's own FBX exporter.

| Setting | Value | Why |
| --- | --- | --- |
| Scale | 1.0 | The copy is already in centimetres. |
| Apply Unit | on | With Unit Scale 0.01 this writes scale 1 on every node and "1 unit = 1 cm" in the file header. |
| Apply Scalings | All Local | With the two settings above nothing is left to apply; the other choices change the header unit or bake a scale into nodes. |
| Forward, Up | -Z Forward, Y Up | Blender's defaults. Unreal's importer turns them into its own axes: a point (x, y, z) m in Blender arrives at (100x, -100y, 100z) units. A character that faces -Y in Blender faces +Y in its Unreal mesh asset, which is the engine's convention for character meshes. |
| Apply Transform (bake space transform) | off | It is marked experimental in Blender and is known to break armatures. |
| Object types | Armature and Mesh for the mesh file; Armature only for animation files | The mesh file is separate from the animation files. |
| Apply Modifiers | off | The tool has already applied them on its copy. |
| Triangulate Faces | on | Blender and Unreal then agree on the triangles. |
| Smoothing | Face | Writes smoothing groups, which avoids Unreal's "no smoothing group information" warning. |
| Only Deform Bones | on | Rule. Control and mechanism bones stay in Blender. |
| Add Leaf Bones | off | Rule. Otherwise every chain gets an extra `_end` bone. |
| Primary, Secondary Bone Axis | Y, X | Blender's defaults, which mean "do not re-orient bones". |
| Armature FBXNode Type | Null | The top node is then a plain node named `Armature`, which Unreal leaves out. |
| Bake Animation | on for animation files, off for the mesh file | |
| NLA Strips, All Actions | off | Rule. One action per file. |
| Key All Bones, Force Start/End Keying | on | Every bone has keys in every file. |
| Sampling Rate | 1 | One key per frame. |
| Simplify | 0 | Rule. No key is removed. |

Reaching "1 Blender metre = 100 Unreal units with object scale 1": the animation pipeline document allows two approaches, working in centimetres from day one or an exporter that rescales the rig. This tool is the second, and it also accepts a scene made the first way. Artists model in metres with Blender's default units; the tool rescales its temporary copy. A scene whose Unit Scale is already 0.01 is exported as it is. The reasons are in the pipeline document.

## Conventions of the test mannequin

- Blender scene in metres, Z up. The character faces -Y; its left side is +X.
- 180 cm from sole to top of head, feet on the ground plane, origin between the feet.
- Rest pose: T-pose, palms down.
- Blue hand and toes mark its **left**, orange its **right**; the lighter plates on chest and head mark its **front**. A mirrored import shows at once because the colours swap sides.
- Bone names: lower case, `_l` and `_r` for the sides. The list is in the pipeline document.
- Bone roll: every bone's local Z axis points to the character's front, except the feet and toes (Z up) and `root` (same axes as the armature).
- 30 frames per second, set before the first key.

## Files

| File | What it is |
| --- | --- |
| `build_test_mannequin.py` | Builds the mannequin file. |
| `validate_rig.py` | Command line of the validator. |
| `export_character.py` | Command line of the export tool. |
| `roundtrip_check.py` | Command line of the round-trip check. |
| `render_previews.py` | Renders the six preview images. |
| `charpipe/rules.py` | The export rules as constants: names, frame rate, units, FBX options, limits. |
| `charpipe/validation.py` | The validator: 35 rules, each with a code, a message and a fix. |
| `charpipe/export.py` | The export tool. |
| `charpipe/roundtrip.py` | The round-trip checks. |
| `charpipe/fbx_reader.py` | A small reader of the FBX file format that shares no code with Blender. Runs with any Python 3. |
| `charpipe/mannequin.py` | The mannequin's mesh, skeleton and clips, as tables and code. |
| `charpipe/scene_utils.py`, `charpipe/cli.py` | Helpers. |
| `inspect_fbx.py`, `charpipe/fbx_inspect.py` | Checks any FBX file against the rules without a manifest. Needs only Python 3. |
| `tests/` | 57 tests. `rig_factory.py` builds small rigs in code; each test breaks one thing. |
| `PROGRESS.md` | A short status note for whoever continues this work. |

## Known limits

- Shape keys (morph targets) are not exported. The validator warns when a mesh has them.
- Custom split normals have not been tested; the mannequin has none.
- Materials arrive in Unreal as empty slots with the Blender material names. Textures are not handled here.
- The tool does not turn a Rigify rig into a game skeleton. It exports a game skeleton that already exists; see the pipeline document for how the two fit together.
- Bone scale is never exported. A rig that relies on scaled bones (stretchy limbs) is reported by the validator and would lose that motion.
