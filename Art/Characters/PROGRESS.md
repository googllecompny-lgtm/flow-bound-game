# Characters track: progress note

Written for the next agent or person, in case the session is cut off. Updated 25 December 2026.

## Finished and checked

- `charpipe/mannequin.py`, `build_test_mannequin.py`: placeholder mannequin (5,320 triangles, 180 cm), test skeleton (23 deform bones under `root`), three test clips. Runs.
- `charpipe/export.py`, `export_character.py`: the export tool. Ran on the test mannequin: 1 mesh FBX and 3 animation FBX files plus `export_manifest.json` in `Art/Export/Characters/TestMannequin/` (that folder is ignored by Git; re-run to rebuild).
- `charpipe/roundtrip.py`, `roundtrip_check.py`: the round-trip check. Ran on the export above: 105 checks, 105 passed.
- `charpipe/validation.py`: the pre-export validator (module written; used by the export tool; reports 0 problems on the mannequin).

## Next, in this order

1. `validate_rig.py` (command line for the validator) and `tests/` (unit tests that build broken scenes; also one hand-made-style rig exported and round-tripped, and one deliberately bad export that the round-trip check must fail).
2. The five missing previews in `render_previews.py` (skeleton overlay, limb-sweep strip, ready idle, root motion, distance read). Only `mannequin_turnaround.jpg` exists.
3. `docs/art/rig-export-pipeline.md` and `Art/Characters/README.md`.

## Known problems

- None found yet. Nothing here has been imported into Unreal Engine.

## Commands

    PY=<python with bpy 5.2.6>
    $PY Art/Characters/build_test_mannequin.py
    $PY Art/Characters/export_character.py
    $PY Art/Characters/roundtrip_check.py
