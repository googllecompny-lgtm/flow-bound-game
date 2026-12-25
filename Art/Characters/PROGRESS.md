# Characters track: progress note

Written for the next agent or person, in case the session is cut off. Updated 25 December 2026.

## Finished and checked

- `charpipe/mannequin.py`, `build_test_mannequin.py`: placeholder mannequin (5,320 triangles, 180 cm), test skeleton (23 deform bones under `root`), three test clips. Runs.
- `charpipe/export.py`, `export_character.py`: the export tool. Ran on the test mannequin (1 mesh FBX, 3 animation FBX files, `export_manifest.json` in `Art/Export/Characters/TestMannequin/`; that folder is ignored by Git, re-run to rebuild) and on a hand-made-style rig file through the command line.
- `charpipe/roundtrip.py`, `roundtrip_check.py`: the round-trip check. On the mannequin export: 111 checks, 111 passed.
- `charpipe/validation.py`, `validate_rig.py`: the pre-export validator with 35 rule codes.
- `tests/`: 54 tests, all pass (`tests/run_tests.py`). 44 validator tests on broken scenes built in code; 10 export and round-trip tests, including a rig with control bones and a constraint, a centimetre scene, a clip starting at frame 10, and two wrong files the round-trip check must fail.

## In progress

- `render_previews.py`: all six image functions are written. Rendered and looked at: turnaround, ready idle, root motion (good). Skeleton overlay and limb-sweep strip were re-laid-out and need one more look; distance view not yet looked at. Final images go to `docs/art/previews/characters/` (only the turnaround is there until the others are approved).

## Next

1. Finish the previews (see above).
2. `docs/art/rig-export-pipeline.md` and `Art/Characters/README.md`.

## Known problems

- Nothing here has been imported into Unreal Engine. The Unreal half is a checklist for the team.

## Commands

    PY=<python with bpy 5.2.6>
    $PY Art/Characters/build_test_mannequin.py
    $PY Art/Characters/validate_rig.py
    $PY Art/Characters/export_character.py
    $PY Art/Characters/roundtrip_check.py
    $PY Art/Characters/tests/run_tests.py
    $PY Art/Characters/render_previews.py
