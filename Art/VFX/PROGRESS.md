# Effects kit: progress note

Rewritten after every finished step, so the next person or agent can pick up if the session is cut off. Last update: 25 December 2026.

## Finished and checked

- **Textures.** `kit_textures.py` (library) and `make_textures.py` write 14 PNG files to `Art/Export/VFX/` and the measurements to `reports/textures.json`.
- **Mesh data.** `kit_meshes.py` describes 17 effect meshes as plain numbers (no Blender needed).
- **Tests.** `python3 -m unittest discover -s Art/VFX/tests` runs 52 tests; all pass. The earlier failure (`test_convex_hull_helper`) was a real fault in the helper: when more than three points lay in one plane it returned overlapping triangles. Fixed in `kit_meshes.convex_hull`; the six debris pieces are unchanged by the fix (compared point for point).

- **Texture contact sheets.** `python3 Art/VFX/make_texture_previews.py` writes five labelled JPEG sheets (`vfx_01` to `vfx_05`) into `docs/art/previews/vfx/`. All five were looked at; each is under 400 KB.

- **Mesh builder and export.** `<python with bpy> Art/VFX/make_meshes.py` writes 17 FBX files to `Art/Export/VFX/`, `Art/Source/VFX/VFX_Kit.blend` and `reports/meshes.json`. All 17 files pass both read-back checks (raw FBX parse: centimetres, node scale 1, predicted Unreal size equals the authored size; import into an empty Blender scene: every corner's position, UV, colour and normal matches). Not checked inside Unreal Engine.

- **Mesh previews.** `<python with bpy> Art/VFX/make_mesh_previews.py` renders 26 small pictures with Cycles on the CPU (about 2 minutes) and writes `vfx_06_meshes_uv_flow.jpg`, `vfx_07_meshes_eroded.jpg` and `vfx_08_placeholder_assembly.jpg`. All were looked at. The preview material uses the same arithmetic as the recipe that goes into the document: threshold = erosion + (1 - vertex alpha), pixel kept where noise >= threshold.

## Next, in this order

4. `docs/art/vfx-kit.md` and `Art/VFX/README.md`.

## Known problems

FBX files differ in a few bytes between runs unless `PYTHONHASHSEED=0` is set (Blender derives internal object numbers from Python's string hash). The content is identical; the report stores a content hash.
