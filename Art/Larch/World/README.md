# World art of Larch

Everything the players see around the two fighters is made by the Python scripts in this folder: the duel yard on the dry lake bed, the gear the crews left beside it, the rocks on the horizon, and the four pieces (burr and coal). Nothing is downloaded and nothing is taken from another game, film or photo. What must be delivered, and under which names, is fixed in [the asset contract](../../../docs/game/ASSET-CONTRACT.md).

## How to run it

```
python Art/Larch/World/build_world.py -- --textures --meshes      # all Unreal needs
python Art/Larch/World/build_world.py -- --previews               # the five pictures, 20 to 40 minutes on two threads
python Art/Larch/World/build_world.py -- --previews hero4k        # one 3840 x 2160 picture
python Art/Larch/World/check_world.py --fbx                       # checks, and reads some FBX files back
```

- It needs Python with `bpy` 5.2 and numpy, or a normal Blender 5.2: `blender --background --python Art/Larch/World/build_world.py -- --meshes`. Pillow makes writing the PNG files faster and is not required.
- `--size 1024` paints small textures for a quick try. `--only Clay,Stone` or `--only SM_Barrel` makes just those.
- Everything is repeatable: the same scripts give the same files.

It writes to `Art/Export/Larch/World/` (not in Git): `Textures/`, `Meshes/`, `manifest.json` and `yard.json`. The pictures go to `docs/art/previews/larch/`.

| File | What it does |
| --- | --- |
| `texkit.py`, `textures.py` | Noise, cells and filters; the materials painted with them |
| `meshkit.py` | Beams, poles, rope, chain, cloth that really hangs, stone, FBX export |
| `pieces.py` | The burr and the coal, shape and picture |
| `yard_ground.py` | Floor, flats, kerb, blocks, range strips, dust |
| `yard_props.py`, `yard_far.py` | Gear, stones, brush; buttes, mesas, dunes |
| `catalogue.py`, `layout.py` | The list of materials and meshes; where each one stands |
| `preview.py`, `shots.py` | Load the exported files and photograph them |

## What to know when setting up the materials in Unreal

- **UVs are in metres.** `Tiling` in the manifest is 1 divided by the metres one repeat covers. Wood is painted twice as long as wide, which is already in the UVs.
- **`Tint` is a linear colour multiplier** and goes above 1 for the orange cloth. Do not clamp it.
- **`Ground` materials have a `Macro` texture** (`T_ClayMacro_M`, no sRGB): red is lighter or darker (0.5 is no change), green is loose dust, blue is warmer or cooler. Its scalars are `MacroTiling` and `MacroStrength`. The formula used for the pictures is in `preview.py`: colour x (1 + (red - 0.5) x 0.9), then 38 % of green towards the dust colour `#B9A98F`.
- **`MI_Clay` also lists a `Height` texture** (`T_Clay_H`, 3.6 cm from black to white) for Nanite displacement or parallax, if wanted. It works without.
- **Pieces:** `Emissive` is a grey mask, white where it glows. A multiplier of 2.5 to 5 looked right in the pictures. The closed burr glows along its five seams; the open one inside; the coal in its cracks.
- **`yard.json` has two extra keys:** `CornerCut` (the yard's corners are cut off 490 cm from the corner, so a square wall at `HalfX`, `HalfY` leaves four small triangles behind the kerb), and `Sun` (the light the yard was composed for; neither fighter looks into it).
- `SM_Yard_Ground` has one flat box as its hull, top at Z = 0. Its cracks are at most 2 cm deep inside the kerb.

## What was checked, on 26 December 2026

In a Linux cloud session with Blender 5.2.6 as a Python module. Nothing here has been imported into Unreal, and the scripts have not been run on Windows. They use no Linux-only paths or commands.

- The tiling textures were looked at lit, whole and in a full-size crop; the maps of the pieces on the pieces themselves. The main props were rendered close up one by one. The hurdle, stone stack, second basket and second rope coil, third windbreak, stakes, corner stone and the two smaller plants were only seen in the wider pictures.
- `check_world.py`: every file that the manifest names is there and has the stated size, every material finds its textures, every mesh finds its materials, all placements use listed meshes, nothing stands on the fighting ground except what belongs there, the two blocks mirror each other by half a turn.
- `check_world.py --fbx`: ground, a kerb stone, the block, both kinds of piece and a windbreak were read back. Size in centimetres, pivot, slot names, UVs and hull names are right. The fighting ground lies between 1.1 cm above and 2.3 cm below zero, cracks included.
- Which way the faces look was worked out for all closed parts, because Unreal hides faces from behind and Blender does not. It found one fault, the seams of the burr, which is mended.

## Known weaknesses

- **The clay repeats every 5 metres.** The large modelled cracks and the macro texture hide it well from the player's height; from high above it can be seen.
- **Where the ground mesh meets the flats** (about 13 m outside the kerb) the open cracks simply end in dust. It is out of reach and hardly seen from the yard.
- **Range strips and dust skins lie only millimetres above uneven plates**, so single plate edges may poke through or flicker at a distance.
- **The cloth is stiff:** it was hung once and does not move. Marker strips would gain most from a wind effect in the material.
- **The buttes share five shapes**, turned and scaled. Someone who looks for it will find the same rock twice.
- **The burrs in the baskets and on the bench are simplified** and look reddish without their glow.
- **Wood on round poles is smooth close up:** knots and grain are drawn, only a few are modelled.
- **The sky, the sun and the haze in the pictures are Blender's.** In Unreal they must be made by the level.
- About 22 million triangles are placed in all. That is meant for Nanite; without it the props need simpler versions.
