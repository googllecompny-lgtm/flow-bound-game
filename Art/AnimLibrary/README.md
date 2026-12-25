# Animation-library survey tools

These scripts answer one question with evidence: how much of the game's shared animation set could start from free (CC0) library animation, here the two "Universal Animation Library" packs by Quaternius. The findings and the recommendation are in [docs/art/cc0-animation-survey.md](../../docs/art/cc0-animation-survey.md).

**State on 25 December 2026:** the library files could not be downloaded from a cloud session, because their download pages are on itch.io, which a cloud session cannot reach. So the inventory of the real files and the contact sheet of the real clips do not exist yet. Everything that could be done without the files is done, and the scripts for the rest have been run on a generated test character.

Nothing downloaded is ever committed. Downloads live in `Art/ThirdParty/_cache/`, which Git ignores.

## What is in this folder

| File | What it is | Made by |
| --- | --- | --- |
| `quaternius_packs.csv` | The packs on quaternius.com that matter for a humanoid fighter: contents, formats, licence sentence, where the download is | written by hand from the pack pages |
| `published_clips.csv` | 260 clip names of the two libraries with the author's tags, free or paid, root-motion twins | `read_published_clip_list.py` |
| `coverage_shared_set.csv` | The coverage table: 32 needed clips, the library clips that could stand in, the rating, what is missing | written by hand; checked by `make_coverage_chart.py` |
| `coverage_totals.csv` | The counts | `make_coverage_chart.py` |
| `contact_sheet_clips.csv` | Which library clips the contact sheet shows, most important first | written by hand |
| `candidates/quaternius.json` | The files a person must download, in the shape `tools/assets/pin_candidates.py` reads | written by hand |
| `inventory_*.csv` | **Not there yet.** The inventory of the real files | `inventory_library.py`, once the files exist |
| `contact_sheet_result.csv` | **Not there yet.** Which wanted clips were found | `render_contact_sheet.py` |
| `animlib_common.py` | Shared helpers; not run on its own | |
| `make_selftest_fixture.py`, `selftest.py` | A generated block figure with known contents, and the test that runs the inventory on it | |
| `PROGRESS.md` | Short status note for whoever continues | |

## Commands

Run from the repository root. `BLENDER_PYTHON` stands for a Python that has Blender's `bpy` module (`python3 -m venv --system-site-packages ~/bl && ~/bl/bin/pip install bpy==5.2.6`, then `~/bl/bin/python`). Every Blender script here also runs as `blender --background --python SCRIPT -- ARGS`.

### 1. Things that need no library file (already run)

```
# The author's published clip names and tags -> published_clips.csv
# (downloads one data file from quaternius.com to a temporary folder and deletes it)
python3 Art/AnimLibrary/read_published_clip_list.py

# Check the coverage table against that list, write the totals and draw the chart
python3 Art/AnimLibrary/make_coverage_chart.py

# Prove the inventory script on a generated character (15 checks, a few seconds)
BLENDER_PYTHON Art/AnimLibrary/selftest.py

# Check the manifest and see what waits for a person
python3 tools/assets/validate_manifests.py
python3 tools/assets/pin_candidates.py --list --candidates Art/AnimLibrary/candidates
```

### 2. What a person does first

In a web browser, download the free "Standard" version of each pack. The pack pages are on quaternius.com; their Download buttons open itch.io.

| Candidate id | Download page |
| --- | --- |
| `universal-animation-library-standard` | <https://quaternius.itch.io/universal-animation-library> |
| `universal-animation-library-2-standard` | <https://quaternius.itch.io/universal-animation-library-2> |
| `universal-base-characters-standard` (optional) | <https://quaternius.itch.io/universal-base-characters> |

Then register each zip. This copies it into the cache, unpacks it, measures its size and fingerprint, and writes its manifest item and its ledger row:

```
python3 tools/assets/pin_candidates.py --candidates Art/AnimLibrary/candidates --source quaternius \
    --id universal-animation-library-standard --file ~/Downloads/NAME-OF-THE-FIRST.zip
python3 tools/assets/pin_candidates.py --candidates Art/AnimLibrary/candidates --source quaternius \
    --id universal-animation-library-2-standard --file ~/Downloads/NAME-OF-THE-SECOND.zip
python3 tools/assets/make_ledger.py
```

If itch.io offers several files for one pack (for example one zip per engine), take the one for Unreal Engine and note the others in the ledger's `used_for` cell. Open the licence text file inside each zip and compare it with the sentence in the candidate's `licence_evidence`.

### 3. The inventory and the contact sheet of the real files

```
# Five CSV files in this folder: inventory_files, _skeletons, _bones, _clips, _meshes
BLENDER_PYTHON Art/AnimLibrary/inventory_library.py

# The same, plus a score for how well each skeleton matches Epic's mannequin
# (the .cpp file is in the team's engine install or source checkout)
BLENDER_PYTHON Art/AnimLibrary/inventory_library.py -- \
    --ue-source ENGINE/Engine/Plugins/Animation/IKRig/Source/IKRigEditor/Private/RigEditor/IKRigAutoCharacterizer.cpp

# Contact sheets of the clips in contact_sheet_clips.csv on the library's own character:
# docs/art/previews/animlib/animlib_contact_sheet_01.jpg and following, six clips per sheet,
# about 45 seconds per sheet on two CPU threads
BLENDER_PYTHON Art/AnimLibrary/render_contact_sheet.py -- --title "Quaternius Universal Animation Library (CC0)"
```

Both scripts read `Art/ThirdParty/_cache/quaternius` by default; `--input PATH` (repeatable) points them at any file, folder or zip instead. They only read: nothing from the library is converted or exported.

If the library holds the same clip as FBX and as GLB, the inventory lists both, which is useful (the two formats can differ in scale and frame rate). The contact sheet shows each wanted clip once, from the first file in alphabetical order that has it; to choose a format, point `--input` at the folder or file of that format.

`ENGINE` is the team's Unreal Engine folder. The path of `IKRigAutoCharacterizer.cpp` above is where the file is in the Unreal Engine 5.9.0 source; the option was tried with that file on the generated test figure. The engine source is under Epic's licence: the script only reads the file, and it must not be copied into this repository.

### 4. After the inventory exists

1. Read `inventory_skeletons.csv` first: one root bone at the origin, height near 1.8 m, no warnings.
2. In `inventory_clips.csv`, the `travel` column says for each clip whether it stays in place, moves the root bone (root motion) or moves only the hips (which Unreal cannot use as root motion).
3. Look at the contact sheets and correct the ratings in `coverage_shared_set.csv`; they were made from clip names alone. Re-run `make_coverage_chart.py`.
4. Follow the "one-hour proof" in the survey document for the Unreal side.

## How the scripts were checked

- `selftest.py` builds a 1.80 m block figure on a 23-bone skeleton with seven clips, as one GLB and two FBX files with different scale settings inside a zip, runs the inventory on the zip and compares the result with what was built: 15 of 15 checks pass (25 December 2026, Blender 5.2.6 as the `bpy` module).
- `render_contact_sheet.py` was run on the same figure, with the wanted-clip list and with `--all-clips`, and the image was looked at. That image is kept as `docs/art/previews/animlib/animlib_tool_selftest_sheet_01.jpg`; it shows a generated block figure, **not** the library.
- `read_published_clip_list.py` was run against the live site. Its counts for the free part of the second library (42) match the number printed on that pack's page.
- `make_coverage_chart.py` refuses to run if the coverage table names a clip that is not in the published list, or lists a paid clip as free.
- The by-hand registration in step 2 was tried with a dummy zip and scratch folders.
- Not checked: any script under a normal `blender --background` start (only the `bpy` module was available here), and anything on the real library files.

## Preview images

| Image | Shows |
| --- | --- |
| `docs/art/previews/animlib/animlib_coverage_chart.png` | The coverage table as a chart |
| `docs/art/previews/animlib/animlib_tool_selftest_sheet_01.jpg` | The contact-sheet layout on the generated test figure (not library art) |
| `docs/art/previews/animlib/animlib_contact_sheet_NN.jpg` | Not there yet: the real clips, once the files are downloaded |
