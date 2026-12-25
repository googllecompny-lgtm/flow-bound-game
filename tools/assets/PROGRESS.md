# Progress note: free asset tools and shortlist (track "assets")

Last updated: 25 December 2026, about 15:15 UTC. Everything in the brief that can be done from a cloud session today is done.

## Finished and checked

- **Terms record:** `docs/legal/README.md`. What Poly Haven, ambientCG and Kenney say, quoted with address and date; what was not read; what follows.
- **Tools** in `tools/assets/` (guide: `README.md`): `fetch_assets.py`, `validate_manifests.py`, `pin_candidates.py`, `make_ledger.py`, `render_surface_previews.py` (Blender), `make_contact_sheets.py`, with `assetlib.py`, `previewlib.py`, `source_policy.json`. 103 offline tests pass (`python3 -m unittest discover -s tools/assets/tests`).
- **Shortlist as candidates:** `tools/assets/candidates/ambientcg.json` (10 files), `polyhaven.json` (18 files for 8 assets), `kenney.json` (4 packs). `pin_candidates.py --list` shows each one's state.
- **Manifests and ledger files** for the three sources: valid and empty on purpose. `docs/legal/asset-licence-ledger.md` is generated and up to date (`make_ledger.py --check` passes; it also reads the animation track's `quaternius.csv`).
- **Documents:** `docs/art/cc0-asset-shortlist.md`, `Art/ThirdParty/README.md`.
- **Preview:** `docs/art/previews/assets/selftest_contact_sheet.jpg`, the preview tools' self-test. It contains no third-party material.

## Why there are no real assets and no real previews

| Source | What stops a cloud session | What opens it |
| --- | --- | --- |
| ambientCG | Download links forward to `acg-download.struffelproductions.com`, which the environment's network settings do not allow | Allow that host, or run on a team machine: `python3 tools/assets/pin_candidates.py --source ambientcg` |
| Poly Haven | Its terms ask for a User-Agent that names the project; sessions must not send one and the code name is not chosen | The team picks it: `pin_candidates.py --source polyhaven --user-agent "..."` |
| Kenney | Its robots.txt asks automated programs, AI assistants by name, to stay away | A person downloads in a browser: `pin_candidates.py --source kenney --id ... --file ... --evidence "..."` |

## Next, when a source is unblocked

1. Pin (commands above), then `python3 tools/assets/make_ledger.py`.
2. `<python with bpy> tools/assets/render_surface_previews.py`, then `python3 tools/assets/make_contact_sheets.py`.
3. **Look at every sheet.** The map names inside real archives have never been seen by these tools; if a surface shows as "flat colour map only" or a tile looks wrong, fix `MAP_PATTERNS` in `previewlib.py`.
4. Drop candidates that do not fit, update the shortlist document's tables and its "Read this first" section, and embed the sheets there.
5. Useful small job once files exist: a script that packs ambientCG's separate roughness, occlusion and metalness maps into one ORM texture for Unreal.

## Known problems

- Fifteen Poly Haven texture addresses in the candidates file follow its naming from memory and have never been requested.
- Three of the four Kenney page addresses are from general knowledge.
- The Unreal import table in the shortlist document has not been tried in Unreal.
- The Blender script was run with the `bpy` module only; there is no Blender program on the cloud machine to try `blender --background --python`.
- `docs/handoff/README.md` (outside this track's paths) should add `acg-download.struffelproductions.com` to its list of hosts to allow, and note that Poly Haven and Kenney are closed to sessions by their own rules.
