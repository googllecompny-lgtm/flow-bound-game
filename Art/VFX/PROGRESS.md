# Effects kit: progress note

Rewritten after every finished step, so the next person or agent can pick up if the session is cut off. Last update: 25 December 2026.

## State: every item of the brief is done

- **Textures.** `kit_textures.py` (library) and `make_textures.py` write 14 PNG files to `Art/Export/VFX/` and the measurements to `reports/textures.json`. They regenerate byte for byte.
- **Mesh data.** `kit_meshes.py` describes 17 effect meshes as plain numbers (no Blender needed).
- **Tests.** `python3 -m unittest discover -s Art/VFX/tests` runs 52 tests; all pass. The earlier failure (`test_convex_hull_helper`) was a real fault in the helper: with more than three points in one plane it returned overlapping triangles. Fixed in `kit_meshes.convex_hull`; the six debris pieces are unchanged by the fix (compared point for point).
- **Mesh builder and export.** `<python with bpy> Art/VFX/make_meshes.py` writes 17 FBX files to `Art/Export/VFX/`, `Art/Source/VFX/VFX_Kit.blend` and `reports/meshes.json`. All 17 files pass both read-back checks (raw FBX parse: centimetres, node scale 1, predicted Unreal size equals the authored size; import into an empty Blender scene: every corner's position, UV, colour and normal matches).
- **Previews.** Eight labelled sheets in `docs/art/previews/vfx/` (`vfx_01` to `vfx_08`), each under 400 KB, all looked at. `make_texture_previews.py` makes 01 to 05 without Blender; `make_mesh_previews.py` renders 06 to 08 with Cycles on the CPU (about two minutes).
- **Documents.** `docs/art/vfx-kit.md` (what each part is for, the two-layer rule, the master-material recipe, import settings, budget, three placeholder assemblies, first checks in Unreal) and `Art/VFX/README.md` (exact commands, export settings, what was and was not checked).

## Not done here, because it needs Unreal Engine

Nothing was imported into Unreal. The master material is a written recipe that has not been built. The list of first checks is at the end of `docs/art/vfx-kit.md`.

## Known problems

- FBX files differ in a few bytes between runs unless `PYTHONHASHSEED=0` is set (Blender derives internal object numbers from Python's string hash). The content is identical; the report stores a content hash and is identical between runs.
- `Art/Export/` and `Art/Source/` are ignored by Git, so the textures, FBX files and the `.blend` are not in the repository. Rebuild them with the commands in `README.md`.

## Sensible next steps

1. The team runs the first checks in Unreal and reports what differs.
2. Build `M_VFX_Master` from the recipe and correct the recipe from what the editor shows.
3. Agree the particle budget (the document only proposes one).
