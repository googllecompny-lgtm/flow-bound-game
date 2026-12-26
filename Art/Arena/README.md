# Arena: grey-box kit and the first 1v1 arena

Written on 25 December 2026. A grey-box is a level made of plain blocks, used to test a layout before any real art exists.

This folder holds one arena for 1v1, stored as data, and the tools that check it, build it in Blender, draw it and export its pieces for Unreal Engine. Nothing here carries the game's identity: the names are working names, the colours are greys, and two marker colours tell the two sides apart. The layout is this project's own and was designed from the character's movement numbers. The reasoning is in [docs/design/arena-greybox-01.md](../../docs/design/arena-greybox-01.md).

**What has been checked and what has not.** Everything below was run on 25 December 2026 with Blender 5.2.6 LTS as a Python module, and every preview was looked at. Nothing was tested inside Unreal Engine, because a cloud session cannot run it. The section "Import into Unreal Engine 5.9" is a list of steps and checks for the team, not a report of a result.

## What is in this folder

| File | What it is |
| --- | --- |
| `movement_metrics.json` | The character's numbers (capsule, walking speed, jump, camera, shots, dash), copied from the learning spike, plus `ArenaRules`, the limits the checker tests against. Every tool reads its numbers from here. |
| `arena_metrics.py` | The formulas: jump height, air time, jump distances, shot times and drop. Prints the metrics table. |
| `sync_metrics.py` | Compares `movement_metrics.json` with the spike's source and says what has drifted. It only reads. |
| `arena_kit.json` | The kit: 10 piece types with size, shape, material and how each is meant to be reached. |
| `layouts/Arena_Greybox_01.half.json` | The hand-written source of the arena: side A and the shared pieces. **Edit this one.** |
| `generate_layout.py` | Adds side B by turning side A half a turn about the centre, and writes the full file. |
| `layouts/Arena_Greybox_01.json` | The full layout: 172 placements, 2 spawns. **Every consumer reads this one.** Generated; do not edit by hand. |
| `layouts/arena_layout.schema.json` | The JSON Schema of the full layout file (a formal description of its fields). |
| `arena_layout.py` | Shared helpers: reading and writing, footprints, the symmetry rule, the conversion between Unreal and Blender space. |
| `check_layout.py` | The layout checker. Plain Python, no Blender. |
| `tests/test_check_layout.py` | 52 unit tests for the metrics, the generator and the checker. |
| `build_arena.py` | The Blender script: kit meshes, collision hulls, the assembled arena, previews, FBX export, `.blend`, re-import check. |
| `PROGRESS.md` | Short note on the state of this track, for whoever continues it. |

## How to run

All commands are run from the repository root. The first four need only Python 3.

```
python3 Art/Arena/sync_metrics.py --check        # are the numbers still those of the spike?
python3 Art/Arena/arena_metrics.py               # the metrics table (add --markdown for a table to paste)
python3 Art/Arena/generate_layout.py             # half file -> full layout file
python3 Art/Arena/check_layout.py                # check the full layout; exit code 0 means no errors
python3 -m unittest discover -s Art/Arena/tests  # the unit tests
```

The Blender step, with Blender as a Python module (`pip install bpy==5.2.6` in a virtual environment, plus `Pillow` for the labels on the previews):

```
python Art/Arena/build_arena.py -- --all
```

or with a normal Blender 5.2 LTS:

```
blender --background --python Art/Arena/build_arena.py -- --all
```

The second form was not run here (the cloud machine has no Blender program, only the module). The script reads its options after the `--` marker and uses no user interface, so it should behave the same. A normal Blender does not include Pillow; without it the previews are still written, but with no title, labels or legend. To add it: `blender --background --python-expr "import subprocess, sys; subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'Pillow'])"`.

Options of `build_arena.py` (after `--`): `--all` (the default), `--render overview,topdown,spawn,kit,hulls` (or `all`, `none`), `--export`, `--blend`, `--verify`, `--samples N` (default 32), `--quick` (half size, 8 samples), `--layout`, `--kit`, `--metrics`, `--preview-dir PATH` (write the previews somewhere else while trying things out).

A full run takes about six minutes on two CPU threads. It renders with Cycles on the CPU only. The script never selects EEVEE or Workbench, which need a graphics card.

## What comes out

| Output | Where | In Git? |
| --- | --- | --- |
| 10 FBX files, one per kit piece, each with its collision hull | `Art/Export/Arena/SM_Arena_*.fbx` | No, rebuilt by the script |
| Export report: sizes, triangle counts, file checks, re-import check | `Art/Export/Arena/export_report.json` | No |
| Blender file with four scenes: the arena, `Kit` (the pieces at the origin with their hulls), `KitSheet`, `KitHulls` | `Art/Source/Arena/Arena_Greybox_01.blend` | No |
| Five previews | `docs/art/previews/arena/` | Yes |

The previews: `arena_greybox_01_overview.jpg` (three-quarter view), `arena_greybox_01_topdown.jpg` (map with a 4 m grid, scale bar and spawn markers), `arena_greybox_01_spawn_view.jpg` (what the player at spawn A sees through the shoulder camera), `arena_kit_sheet.jpg` (the ten pieces with a 180 cm figure), `arena_kit_hulls.jpg` (their collision hulls).

The FBX files are not byte-for-byte the same from run to run, because Blender writes the time into them. Their contents are the same.

## The kit

| Piece | Size (cm) X x Y x Z | Triangles | Collision hull | Meant to be reached by |
| --- | --- | --- | --- | --- |
| `SM_Arena_Floor` | 400 x 400 x 20 | 12 | box, 8 corners | walking (top face at height 0) |
| `SM_Arena_WallBoundary` | 400 x 200 x 800 | 12 | box | never |
| `SM_Arena_WallHalf` (low wall) | 400 x 100 x 80 | 12 | box | one jump |
| `SM_Arena_PlatformLow` | 400 x 400 x 80 | 12 | box | one jump, ramp or steps |
| `SM_Arena_BlockTall` | 400 x 400 x 260 | 12 | box | double jump only |
| `SM_Arena_Pillar` | 200 x 200 x 260 | 92 | 12-sided prism, 24 corners | double jump only |
| `SM_Arena_Ramp` | 400 x 200 x 80 | 8 | wedge, 6 corners | walking (slope 11.3 degrees) |
| `SM_Arena_Steps` | 200 x 200 x 80 | 44 | sloped wedge over the steps, 10 corners | walking (5 steps of 16 cm) |
| `SM_Arena_MarkerA` | 200 x 200 x 200 | 6 | none | decoration: orange pyramid, side A |
| `SM_Arena_MarkerB` | 200 x 200 x 200 | 224 | none | decoration: blue ball, side B |

Conventions that every piece follows:

- **Units and axes.** The JSON files are in Unreal space: centimetres, +X forward, +Y right, +Z up, yaw in degrees (a positive yaw turns +X towards +Y). The Blender scene is in metres. An Unreal point (x, y, z) is the Blender point (x/100, -y/100, z/100), and an Unreal yaw of a degrees is a Blender rotation of -a degrees about Z. The reason is that Unreal's importer flips Y when it reads an FBX file written with Blender's default axes.
- **Pivot** (the point a piece is placed and turned by): the bottom centre of its bounding box. A placement's X, Y, Z is therefore where the middle of the piece's underside goes. Ramp and steps rise along their own +X.
- **UV channel 0, `UVMap`:** 1 UV unit is 1 metre on every face, upright on the sides, so a tiling grid texture shows true size. Faces overlap in this channel on purpose.
- **UV channel 1, `UVLightmap`:** every face (or group of faces in one plane) has its own rectangle inside the 0 to 1 square with no overlap, for baked lighting. The gap between rectangles is 2 texels at a lightmap resolution of 64 and 1 texel at the border, so 64 is the lowest resolution to use. The script checks that the rectangles do not overlap and stay inside the square.
- **Collision:** one convex hull per solid piece, named `UCX_<piece>_01`, in the same FBX file. A convex hull is a shape with no dents, which is what Unreal needs for simple collision. Boxes use their own eight corners. The pillar's hull is a 12-sided prism that lies up to 3.4 cm inside the round surface. The steps' hull is a slope from the first riser to the top step, so a character walks up it smoothly. The two markers have no collision.
- **Materials:** each piece has one material slot named after the material instance it should use in Unreal: `MI_Arena_Grey_Floor` (#7C7C7C), `MI_Arena_Grey_Low` (#A8A8A8), `MI_Arena_Grey_High` (#D0D0D0), `MI_Arena_Grey_Boundary` (#4A4A4A), `MI_Arena_SideA` (#E69F00), `MI_Arena_SideB` (#0072B2). The grey tells the height: the lighter, the higher. The faint 4 m check on the floor in the previews is a Blender preview effect, not part of the export.
- **The two sides** are told apart by colour and by shape: side A is orange and pointed (pyramids on the walls, a triangle at the spawn), side B is blue and round (balls, a disc). The orange and the blue come from the Okabe-Ito palette, which was designed to stay distinguishable for people with the common colour-vision deficiencies; they also differ in lightness (relative luminance 0.42 against 0.15). This was not tested with a colour-vision simulator here.

## FBX export settings, and why

The options are the `FBX_OPTIONS` table at the top of `build_arena.py`.

| Setting | Value | Why |
| --- | --- | --- |
| Axes | forward -Z, up Y (Blender's defaults) | The convention all art tracks share; it gives the Y flip described above. |
| `apply_unit_scale`, `apply_scale_options` | on, `FBX_SCALE_NONE` | The file declares centimetres (unit scale factor 1.0), which is Unreal's own unit, so no unit conversion is left to the importer. |
| `bake_space_transform` ("Apply Transform" in Blender's export window) | on | The axis change and the factor of 100 are written into the vertices. Every object in the file then has scale 1 and no rotation. Without it, Blender writes vertices in metres and gives each object a scale of 100 and a turn of -90 degrees, which the importer must undo. Blender marks this option experimental because it breaks rigs and animation; these files hold only static meshes. |
| `object_types` | meshes only | No cameras, lights or empties. |
| `mesh_smooth_type` | `FACE` | Writes smoothing information so the importer does not warn about missing smoothing groups. Normals are written in any case. |
| One file per piece, exported by collection | | The piece and its `UCX_` hull travel together. |

After writing each file the script reads it back with the FBX add-on's own parser and checks: unit scale factor 1.0, no object scale or rotation, the expected object names, both UV sets, and the size in centimetres. It then re-imports two files (`SM_Arena_Ramp.fbx`, `SM_Arena_Pillar.fbx`) into an empty Blender scene and compares names, sizes, pivot, UV maps and material names with the kit table. Results of the last run are in `export_report.json`.

One thing looks odd on re-import and is expected: Blender shows the re-imported objects with scale 0.01 and a quarter turn. The file holds centimetres with Y up, and Blender's importer converts by setting the object's transform rather than changing the mesh. Measured in the scene, the sizes are right (for example 400 x 200 x 80 cm for the ramp).

The character track exports with `bake_space_transform` off, because rigs need that. The two tracks can differ, but the team should confirm both arrive at the right size in Unreal (see below).

## The layout file

`layouts/Arena_Greybox_01.json`, described field by field in `layouts/arena_layout.schema.json`. In short:

- `Schema` ("arena-layout") and `Version` (1). A reader must refuse a version it does not know.
- `Kit`: one row per piece type used, with `SizeX`, `SizeY`, `SizeZ` in cm. A reader that has only cubes can draw every placement as a box of that size with its pivot at the bottom centre.
- `Placements`: a flat list of `Piece`, `X`, `Y`, `Z`, `Yaw` and a `Tag` (which part of the arena the piece belongs to; `A.` or `B.` in front marks a side). Yaw is 0, 90, 180 or 270.
- `Spawns`: `Id`, `X`, `Y`, `Z`, `Yaw`. Z is the floor under the feet, not the middle of the capsule. To spawn a character, add the capsule's half-height (92 cm) to Z.
- `BoundsMin`/`BoundsMax`: the floor rectangle. `GridXY` and `GridZ`: the grids everything sits on (100 cm and 20 cm).

To change the arena: edit the half file, then run `generate_layout.py`, `check_layout.py` and `build_arena.py`, in that order.

## The checker

`check_layout.py` prints a summary, a table of every raised surface with how it can be reached, and its findings. Errors make it fail; warnings do not. It checks:

| Check | What must hold |
| --- | --- |
| schema | The file has the documented shape. |
| kit | Every placement names a known piece; the kit table matches `arena_kit.json`. |
| grid | Quarter-turn yaws; footprint edges on the 100 cm grid; heights on the 20 cm grid; spawns on the grid. |
| symmetry | Turning the arena half a turn gives the same arena, with each marker swapped for its partner. |
| overlap | No two pieces occupy the same space. |
| boundary | The floor fills the bounds; the wall has no gap; nobody can walk out; the wall top is at least 100 cm above the best jump from the highest surface. |
| spawns | On the floor, 200 cm of free floor around, each facing the other. |
| cover | No straight line from a spawn's muzzle to the other spawn's body. |
| route | The shortest walk between the spawns takes 6 to 9 seconds. |
| reach | Each raised surface is reached as the kit says: walk, one jump, double jump, or never. Ramps and steps are walkable and join what they should. |
| dead ends | No floor spot is enclosed on three sides within 3 m. |
| exposure | From no standing spot can a player hit a spawn while the player at the spawn cannot shoot back. |

The limits (6 to 9 seconds, 200 cm and so on) are `ArenaRules` in `movement_metrics.json`. The simplifications the checker makes are listed at the top of `check_layout.py` and in the design document.

Result on 25 December 2026: PASS, 0 errors, 1 warning. The warning says that a high piece is only 33 cm above a single jump from a low piece, and asks for a test in the engine.

## Import into Unreal Engine 5.9: steps and checks for the team

Not tested here. Since Unreal Engine 5.5, FBX files are imported through the Interchange framework, so the import window differs from older tutorials, and option names may differ slightly from the ones below.

1. Run `build_arena.py -- --all` (or at least `--export`). Import the ten files from `Art/Export/Arena/` into one content folder, for example `Content/Arena/Kit/`.
2. In the import window: import as static meshes; keep collision import on (the option that reads collision from mesh names such as `UCX_`); turn **Generate Lightmap UVs off**, because channel 1 already holds them; do not combine meshes; do not build Nanite for these pieces (the plan keeps Nanite off for the arena kit).
3. Materials: make one plain parent material with a colour parameter and six instances with the names and colours listed above, then assign them. If the importer created materials with the `MI_` names, replace them with the instances.
4. Check each mesh in the Static Mesh editor:
   - **Size:** the approximate size shown must match the kit table, for example 400 x 400 x 20 for the floor tile. If a mesh is 100 times too small or too large, stop and report it; do not fix it with an import scale.
   - **Pivot:** at the bottom centre.
   - **Collision:** show Simple Collision. Each solid piece must show exactly one convex hull that hugs the mesh; the two markers must show none. Leave Collision Complexity on the project default, so that characters use the simple hull.
   - **UV channels:** two. Light Map Coordinate Index must be 1; set it if it is not. Lightmap resolution 64 or higher.
   - **Normals:** flat faces on the blocks, a smooth side on the pillar and the ball.
5. Check the axes with the ramp: drop `SM_Arena_Ramp` at the origin with no rotation. It must rise towards +X (the red arrow). If it does not, the axis assumption of these scripts is wrong for your import settings: report it before building the arena.
6. Build the arena. The learning spike does this by itself: with the ten meshes in `/Game/Arena/Kit`, press Play ([Spike/README.md](../../Spike/README.md), "Swapping in the real kit meshes later"). By hand, each placement is one Static Mesh Actor: location (X, Y, Z) and rotation yaw exactly as in the JSON file, scale 1, and a Player Start at each spawn, raised by the capsule's half-height, with the spawn's yaw.
7. Check in play, in both net modes:
   - A single jump gets onto every low piece; a single jump does not get onto a tall block or the pillar from the floor **or from a low piece**; a double jump does.
   - Walking up the ramp and the steps is smooth; walking across the seams between floor tiles and between the terrace's three platforms does not catch.
   - Nobody can get over or onto the boundary wall.
   - Shots stop at the pieces and pass through the markers. The spike's projectile collides on its own collision channel, so check that the kit's meshes block that channel.
   - The camera does not jump when the player stands against a wall or a tall block.
   - Walking from one spawn to the other takes about 6.7 seconds.

## Known limits

- The checker's model of jumping is the textbook arc described in `arena_metrics.py`. Whether Unreal's capsule (which has a round bottom) can catch a ledge a little above that arc is not known until someone tries.
- `build_arena.py` has no automated tests of its own. It checks its own output on every run (closed meshes, convex hulls, lightmap rectangles, pivots, the FBX read-back and the re-import) and exits with code 1 if any check fails.
- The collision of the floor is 84 separate boxes. If characters catch on the seams in Unreal, replace it with one blocking volume.
- The learning spike has a loader that builds the arena from this file ([Spike/README.md](../../Spike/README.md), "The arena"). It uses plain boxes until the kit is imported.
