# Characters track: progress note

Written for the next agent or person. Updated 25 December 2026. **The brief for this track is finished.** What is left is the Unreal half, which only the team can do.

## Finished and checked

- `charpipe/mannequin.py`, `build_test_mannequin.py`: placeholder mannequin (5,320 triangles, 180 cm), test skeleton (23 deform bones under `root`), three test clips.
- `charpipe/export.py`, `export_character.py`: the export tool. Ran on the test mannequin and, through the command line, on a hand-made-style rig file.
- `charpipe/roundtrip.py`, `roundtrip_check.py`: the round-trip check. On the mannequin export: 113 checks, 113 passed.
- `charpipe/validation.py`, `validate_rig.py`: the pre-export validator, 35 rule codes.
- `charpipe/fbx_inspect.py`, `inspect_fbx.py`: checks any FBX without a manifest (for other exporters). Python 3 only.
- `tests/`: 57 tests, all pass (`tests/run_tests.py`).
- `render_previews.py`: six images in `docs/art/previews/characters/`, each rendered and looked at.
- `README.md` here and `docs/art/rig-export-pipeline.md` (results, Unreal checklist, rig-tool notes, open decisions).

## What the team does next

1. Run the Unreal 5.9 checklist in `docs/art/rig-export-pipeline.md` and report each line.
2. Decide the skeleton route and the rig tool (see "Open decisions" in that document).

## What a next session could do

- Fix whatever the Unreal checklist turns up.
- Try the scripts with a normal Blender program (`blender --background --python ...`); only the `bpy` module was used so far.
- Once a rig tool is chosen: run the tools on a real animator's file; build a real Rigify game rig and export it with `--anim-object`.
- Not done, by choice: shape keys, custom normals, textures.

## Known problems

- Nothing here has been imported into Unreal Engine.
- `Art/Export/` and `Art/Source/` are ignored by Git; rebuild with the commands below.

## Commands

    PY=<python with bpy 5.2.6>
    $PY Art/Characters/build_test_mannequin.py
    $PY Art/Characters/validate_rig.py
    $PY Art/Characters/export_character.py
    $PY Art/Characters/roundtrip_check.py
    python3 Art/Characters/inspect_fbx.py Art/Export/Characters/TestMannequin
    $PY Art/Characters/tests/run_tests.py
    $PY Art/Characters/render_previews.py
