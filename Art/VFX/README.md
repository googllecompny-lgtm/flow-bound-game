# Effects kit: the scripts

This folder holds the scripts that generate the element-neutral starter kit for real-time effects (VFX): greyscale textures and small effect meshes that an effects artist combines in Unreal Engine. What each piece is for, and how to use it in Unreal, is in [docs/art/vfx-kit.md](../../docs/art/vfx-kit.md).

Nothing here has been opened in Unreal Engine yet. The files were generated and checked on a cloud machine on 25 December 2026 with Blender 5.2.6 LTS.

## What is in the folder

| File | What it does | Needs |
| --- | --- | --- |
| `kit_textures.py` | Library: computes every texture as an array of numbers, plus the seam and loop measurements | numpy |
| `make_textures.py` | Writes the 14 textures as PNG files and a measurement report | numpy, Pillow |
| `kit_meshes.py` | Library: describes the 17 effect meshes as plain numbers (points, faces, UVs, vertex colours, normals) in Unreal space | numpy |
| `make_meshes.py` | Turns the mesh numbers into Blender objects, exports one FBX each, saves a `.blend`, and reads every FBX back to check it | Blender (bpy), numpy |
| `make_texture_previews.py` | Draws the five labelled texture sheets | numpy, Pillow |
| `make_mesh_previews.py` | Renders the three mesh sheets with Cycles on the CPU | Blender (bpy), numpy, Pillow |
| `tests/` | 52 unit tests for the two libraries | numpy, Pillow |
| `reports/textures.json`, `reports/meshes.json` | Measurements written by the two `make_` scripts | |
| `PROGRESS.md` | Short status note for whoever continues this work | |

## Commands

Run everything from the repository root.

Set-up once (a Python that contains Blender; takes under a minute):

```
python3 -m venv --system-site-packages ~/bl
~/bl/bin/pip install bpy==5.2.6
```

Then, in this order:

```
python3 Art/VFX/make_textures.py
python3 -m unittest discover -s Art/VFX/tests
~/bl/bin/python Art/VFX/make_meshes.py
python3 Art/VFX/make_texture_previews.py
~/bl/bin/python Art/VFX/make_mesh_previews.py
```

The tests include one that compares the PNG files on disk with the generator, so run `make_textures.py` first.

With a normal Blender instead of the Python module:

```
blender --background --python Art/VFX/make_meshes.py
blender --background --python Art/VFX/make_mesh_previews.py -- --render-only --cells /some/empty/folder
python3 Art/VFX/make_mesh_previews.py --compose-only --cells /some/empty/folder
```

The last step is split in two because a stock Blender has no Pillow (the picture library used for the labels). Options for a script go after a lone `--`. Each script's own header lists its options.

Only the Cycles renderer on the CPU is used. On a machine without a graphics card the other Blender renderers crash, so the scripts never select them. `make_mesh_previews.py` renders 26 small pictures with 32 samples and two threads; that took about two minutes here.

## What gets written

| Where | What | In Git? |
| --- | --- | --- |
| `Art/Export/VFX/T_VFX_*.png` | 14 textures, 8-bit PNG, linear data (about 1.2 MB together) | No, rebuilt by the scripts |
| `Art/Export/VFX/SM_VFX_*.fbx` | 17 static meshes, one per file (16 to 24 KB each) | No |
| `Art/Source/VFX/VFX_Kit.blend` | All 17 meshes side by side on a grid, for looking at | No |
| `Art/VFX/reports/*.json` | Measurements and check results | Yes |
| `docs/art/previews/vfx/vfx_01` to `vfx_08` | Eight labelled preview sheets (JPEG, each under 400 KB) | Yes |

Every script overwrites its outputs, so it is safe to run again.

## Conventions used by every mesh

- Authored in Unreal space: centimetres, +X forward, +Y right, +Z up. The conversion to Blender is (x, y, z) cm to (x/100, -y/100, z/100) m.
- Round meshes are 100 cm across and long meshes are 100 cm long, so a scale of 1.0 in Unreal means one metre.
- **U runs along the direction of flow, V runs across it** (or around the axis). Both cover 0 to 1 exactly once over the whole mesh, so a texture can be repeated and scrolled by the material.
- V is Unreal's V: 0 is the top row of the texture picture.
- Vertex-colour alpha is a fade mask: 1 = solid, 0 = faded out. Vertex-colour RGB is white, except on debris, where it holds one grey per facet.
- The pivot (the mesh's own origin) is the point an effect is placed by: the centre of a ring on the ground, the tip of a cone, the head of a trail.
- One UV layer (`UVMap`), one colour layer (`Color`), one material slot (`M_VFX_Slot`, an empty stand-in that only gives the slot a stable name).

## FBX export settings, and why

| Setting | Value | Why |
| --- | --- | --- |
| Scene unit | metres, unit scale 1.0 | Blender's default; the kit is built in metres |
| Forward / Up | -Z forward, Y up | Blender's defaults, and what Unreal's importer expects from Blender. Unreal mirrors Y on import, which the generator allows for. |
| Apply Unit, Apply Scalings | on, "All Local" (`FBX_SCALE_NONE`) | The metre-to-centimetre factor of 100 is applied by the exporter |
| Apply Transform (`bake_space_transform`) | **on** | The factor of 100 and the axis change are written into the points themselves. The file is in centimetres and the mesh node has scale 1 and no rotation, so the mesh cannot arrive at scale 100 or 0.01 whatever the import dialog says. Suitable for single static meshes only; do not copy this setting for skeletons. |
| Selected Objects | on, one mesh per file, placed at the origin | One static mesh asset per file, pivot where it was authored |
| Smoothing | Face | Avoids Unreal's "no smoothing group" warning; normals are written as authored |
| Vertex colours | Linear | Alpha is a mask and must arrive unchanged |
| Triangulate | off | The meshes are built as triangles already, so the counts in the documents are what Unreal shows |
| Tangent space, animation, custom properties | off | Not needed for unlit static meshes |

The FBX time stamp is fixed. Blender's exporter also writes internal object numbers that change from run to run, so two runs differ in a few bytes. Set `PYTHONHASHSEED=0` in front of the command to get byte-identical files (checked: two runs gave identical files). The mesh content is the same either way; `reports/meshes.json` stores a hash of the content, and that report is identical between runs.

## What was checked, and what was not

Checked on 25 December 2026:

- **Unit tests:** 52 of 52 pass. They cover seamless tiling (the difference across the wrap-around edge is compared with the difference between ordinary neighbouring pixel lines, for values and for slopes), the flipbook loop (the frame after the last equals the first; the last-to-first step is no larger than an ordinary step), channel packing, UV ranges and directions, seams of round meshes, triangle counts, sizes, pivots, normals, vertex-colour fades, convex debris, and that both generators give the same result every time.
- **Textures regenerate byte for byte** (a test compares the files with the generator).
- **Raw FBX check, all 17 files.** Each file is parsed without importing it. Result: unit is centimetres, axes are Y up and right-handed, the mesh node has no translation, rotation or scale, every polygon is a triangle, and UVs, colours and normals are present. The coordinates Unreal should end up with (file x, z, y) match the authored numbers to within 0.00001 cm.
- **Import check, all 17 files.** Each file is imported into an empty Blender scene and every face corner is compared with what was exported. Largest differences: position 0.00001 cm, UV 0, vertex colour 0, normal 0.00016 (about 0.01 of a degree, from the limited precision at which Blender stores authored normals).
- **Every preview image was opened and looked at.**

- **Engine facts read in source.** A handful of Unreal Engine 5.9.0 defaults that the document relies on (import options, the Panner node, vertex colours on Niagara mesh particles) were read in the engine's source code. They are listed in the document under "Read in the engine source".

Not checked, because it needs Unreal Engine:

- That the meshes import at the predicted size and orientation, with one material slot and usable vertex colours.
- That the textures look right with sRGB off and the suggested compression.
- The material recipe in the document. It is written from knowledge of the editor, not from a material that was built.
- Frame cost and overdraw of anything assembled from the kit.

## Changing the kit

- A new texture: add a function and a `Texture(...)` entry in `kit_textures.py`, then a test.
- A new mesh: add a function in `kit_meshes.py`, list it in `build_all()`, add its expected triangle count and bounds to `tests/test_meshes.py`, and add a row to `ERODED_LOOK` in `make_mesh_previews.py` if it should appear on the sheets.
- Keep seeds fixed and names neutral. The game's setting and elements are not decided, so nothing here is themed.
