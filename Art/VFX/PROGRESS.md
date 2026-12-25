# Effects kit: progress note

Rewritten after every finished step, so the next person or agent can pick up if the session is cut off. Last update: 25 December 2026.

## Finished and checked

- **Textures.** `kit_textures.py` (library) and `make_textures.py` write 14 PNG files to `Art/Export/VFX/` and the measurements to `reports/textures.json`.
- **Mesh data.** `kit_meshes.py` describes 17 effect meshes as plain numbers (no Blender needed).
- **Tests.** `python3 -m unittest discover -s Art/VFX/tests` runs 52 tests; all pass. The earlier failure (`test_convex_hull_helper`) was a real fault in the helper: when more than three points lay in one plane it returned overlapping triangles. Fixed in `kit_meshes.convex_hull`; the six debris pieces are unchanged by the fix (compared point for point).

- **Texture contact sheets.** `python3 Art/VFX/make_texture_previews.py` writes five labelled JPEG sheets (`vfx_01` to `vfx_05`) into `docs/art/previews/vfx/`. All five were looked at; each is under 400 KB.

## Next, in this order

2. Blender mesh builder (`make_meshes.py`): objects, FBX per mesh, `Art/Source/VFX/VFX_Kit.blend`, re-import check.
3. Mesh renders with Cycles on CPU (`make_mesh_previews.py`).
4. `docs/art/vfx-kit.md` and `Art/VFX/README.md`.

## Known problems

None open.
