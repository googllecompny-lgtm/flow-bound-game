# Technical art guide

Written on 26 December 2026. The rules every piece of art in this project follows, collected from the build plan and the five art tracks. It is meant for the artists, and for whoever imports their work into Unreal.

**Where a rule comes from is said beside it:** *Plan* is the [build plan](../build-plan/01-plan.md) with its [engineering notes](../build-plan/02-engineering-notes.md) and [animation notes](../build-plan/03-animation-pipeline.md). *Arena*, *Effects*, *Character* and *Assets* are the documents of the tracks: [Art/Arena/README.md](../../Art/Arena/README.md), [vfx-kit.md](vfx-kit.md), [rig-export-pipeline.md](rig-export-pipeline.md), [cc0-asset-shortlist.md](cc0-asset-shortlist.md). *Proposal* is a starting value made up for this guide or by a track: nobody has measured it, and the team should change it freely.

**None of it has been confirmed inside Unreal Engine.** No generated file has been imported yet. The script that does and measures the first import is [tools/unreal/import_art.py](../../tools/unreal/import_art.py).

The game's look is not decided. This guide is about sizes, names, settings and cost, not about style.

## The short version

1. Unreal's space is the reference: centimetres, +X forward, +Y right, +Z up. Work in Blender in metres, with its default units.
2. Everything arrives in Unreal at scale 1. If something is 100 times too big or too small, fix the export, never the import scale.
3. Names say what a file is: `SM_`, `SK_`, `A_`, `T_`, `M_`, `MI_`.
4. No Lumen, no Nanite, no Virtual Shadow Maps. The game has to hold 60 frames per second on an old graphics card.
5. Every effect has a gameplay layer that never changes with quality settings, and a decoration layer that may vanish.
6. Colour never carries information alone. A shape always says the same thing.
7. sRGB is on for colour pictures and off for everything else.
8. Generated files are rebuilt by script. Third-party files are fetched by manifest. Neither is committed.
9. Nothing comes from another game: no model, texture, sound, font, picture or footage.

## Units, axes and pivots

| Rule | Value | Source |
| --- | --- | --- |
| Unit | 1 Unreal unit = 1 cm. Blender scenes use metres, Unit Scale 1.0 | Character (the plan also allows centimetre scenes; the tracks chose metres) |
| Conversion | Unreal (x, y, z) cm is Blender (x/100, -y/100, z/100) m. Unreal's importer flips Y | Arena, Effects, Character |
| Turning | An Unreal yaw of *a* degrees is a Blender turn of -*a* about Z | Arena |
| Which way a piece faces | Arena pieces and effects: +X is forward, and slopes rise towards +X | Arena, Effects |
| Which way a character faces | +Y in its Unreal mesh, which is -Y in Blender. The character class turns the mesh to face +X | Character |
| Size of a character | 180 cm for the stand-in. The collision capsule is 184 cm tall and 76 cm wide | Character; `SpikeCharacter.cpp` |
| Pivot of an arena piece | The middle of its underside | Arena |
| Pivot of an effect mesh | The point it is placed by: the centre of a ring, the tip of a cone, the head of a trail | Effects |
| Pivot of a character | On the ground between the feet | Character |
| Arena grid | Floor tiles of 4 m; footprints on 1 m; heights on 20 cm | Arena |

## Names and folders

| Prefix | For | Example |
| --- | --- | --- |
| `SM_` | Static mesh | `SM_Arena_WallHalf` |
| `SK_`, `SKEL_` | Skeletal mesh, skeleton | `SK_TestMannequin` |
| `A_` | Animation, named after its character first | `A_TestMannequin_ReadyIdle` |
| `T_` | Texture, with an ending: `_D` colour, `_N` normal, `_M` mask, `_ORM` packed occlusion, roughness, metallic, `_H` height | `T_VFX_NoisePack_M` |
| `M_`, `MI_` | Material, material instance | `M_VFX_Master`, `MI_Arena_Grey_Floor` |
| `UCX_<mesh>_01` | A collision hull inside the same FBX file as the mesh | `UCX_SM_Arena_Ramp_01` |

After the prefix: PascalCase, the group first, then the thing. Bones are lower case with `_`, sides at the end as `_l` and `_r`, chains numbered `_01`. No spaces and no dots, because Unreal replaces them (*Character*). Sounds have no prefix yet; that is a decision for the team.

| Where | What | In Git? |
| --- | --- | --- |
| `Art/<Track>/` | Scripts and their input data | Yes |
| `Art/Export/<Track>/` | FBX files and textures for Unreal | No, rebuilt by [tools/build_art.sh](../../tools/README.md#build_artsh) |
| `Art/Source/<Track>/` | Generated `.blend` files | No, rebuilt |
| `Art/ThirdParty/manifests/`, `Art/ThirdParty/_cache/` | The list of free files; the files themselves | List yes, files no |
| `docs/art/previews/<track>/` | Pictures for people. At most 1600 px wide, 400 KB each, 10 per track | Yes |
| In Unreal: `/Game/Arena/Kit`, `/Game/VFX/Kit/Meshes` and `/Textures`, `/Game/Characters/<Name>` | Imported assets. The spike looks for the arena pieces at exactly the first path | To be decided with version control |
| In Unreal: `/Game/ThirdParty/<Source>/<Asset>` | Free assets, never mixed with the team's own | As above |

A real character or arena made by an artist by hand is **not** generated. Its `.blend` file is the source, and it needs Git LFS or Perforce before the first one is committed (*Plan*, open decision).

## The PC it has to run on

GTX 1060 6 GB or RX 580 8 GB, quad-core processor, 1920 x 1080, 60 frames per second on the lowest preset (*Plan*).

| Rule | Source |
| --- | --- |
| One frame has 16.6 ms. Aim for about 12 ms on the graphics card and 8 ms on the game thread, in the worst-case scene | Plan |
| Global illumination: none. Reflections: screen space or none. Shadows: ordinary shadow maps | Plan; set in the spike's `Config/DefaultEngine.ini` |
| No Nanite on the arena kit, the characters or effect meshes. Use ordinary levels of detail (LODs: simpler versions for a distance) | Plan |
| Anti-aliasing on the lowest preset: TAA or FXAA | Plan |
| Lighting is one of two: baked (needs the lightmap UV channel), or one movable sun with short shadows, a sky light and unshadowed fill lights. **Not decided.** The spike runs without baking; the arena kit has the lightmap channel, so it serves both | Plan, Arena |
| Measure in a packaged Development build with `stat unit`, `stat gpu` and Unreal Insights. Never in the editor | Plan |

### Budgets

Every number marked *Proposal* is a guess to start from. The first job of the vertical slice is to replace it with a measurement on the minimum PC.

| Thing | Start with | Source |
| --- | --- | --- |
| One effect at its peak | 3 mesh particles in the gameplay layer; 30 mesh particles and 12 debris pieces in the decoration layer; 2,500 triangles; 3 material instances | Proposal (Effects) |
| Lights | At most one small, unshadowed light per effect. None on basic attacks | Plan |
| See-through material | No effect covers more than about a third of the screen for more than a few frames | Plan |
| Effect textures | 256 to 512 px for masks, 1024 px for a flipbook. Several masks packed into one file | Effects (what the kit uses) |
| Grey-box arena | About 5,000 triangles in all, so it costs nothing worth measuring. It says nothing about a finished arena | Arena (counted) |
| A finished character | 30,000 triangles near the camera, with two simpler versions for a distance; two material slots; one set of 2048 px textures | Proposal |
| A finished arena | 300,000 triangles in view; textures of 1024 px, repeated; at most 15 materials, as instances of 2 or 3 masters | Proposal |
| Bones that pull one point of the mesh | At most 4; the validator refuses more than 8 | Proposal (Character) |

## Static meshes

- **UV channel 0** is for textures. On the arena kit, 1 UV unit is 1 m on every face, so a tiling texture shows its true size (*Arena*). On effect meshes U runs along the flow and V across it, each from 0 to 1 once (*Effects*).
- **UV channel 1** is for baked light: no overlaps, everything inside the 0 to 1 square, two texels between islands at a lightmap resolution of 64. Every arena mesh needs it, effect meshes do not (*Plan, Arena, Effects*).
- **Collision** is a few convex hulls named `UCX_`. Characters and shots use the simple hull, never the triangles. Steps get a smooth slope as their hull, so nobody stumbles (*Arena*). Effect meshes have no collision (*Effects*).
- **Vertex colours** on effect meshes: alpha is a fade mask, 1 solid and 0 gone. Import them, or the soft ends are lost (*Effects*).
- **Material slots** carry the name of the material instance that belongs there (*Arena*).

## Characters and animation

The full rules, with the reason for each, are in [rig-export-pipeline.md](rig-export-pipeline.md). The ones that hurt most when forgotten:

- One real bone called `root` at the origin, the parent of everything. Travel is keyed on it, never on the armature object (*Plan*).
- Only deform bones are exported, without leaf bones. No bone is ever scaled (*Plan*).
- 30 frames per second, set before the first key. Blender starts at 24. The team may still choose 60 (*Plan, Character*).
- One FBX file for the mesh, one per animation (*Plan, Character*).
- Attacks are animated on the spot. How far a dash or a push goes comes from the move table, so that it can be tuned without a new export (*Plan*).
- Attack montages blend in within 0.03 to 0.08 s, not Unreal's default 0.25 s (*Plan*).
- Export with [Art/Characters/export_character.py](../../Art/Characters/README.md). It checks the rig first and refuses a broken one.
- Whether the skeleton is Epic's or the project's own is **not decided**. Do not animate for production before it is.

## Effects

The full kit, a recipe for the one master material and three assembled examples are in [vfx-kit.md](vfx-kit.md).

- **Two layers** (*Plan*). The gameplay layer is a solid core the size of the real hit, the wind-up warning, the ground marker and the team colour. It is the same on every setting. The decoration layer may be switched off, and the attack must still be readable.
- **Solid shapes with holes, not see-through clouds.** Opaque or masked meshes, eroded by a noise texture that slides over them. Unlit (*Plan*).
- **Nothing may depend on distortion or refraction.** Unreal switches both off on low settings (*Plan*).
- **Sizes tell the truth.** A ring is as wide as the hit, from the first frame of a warning to the last (*Effects*).
- **One master material, many instances.** Every new master means more shader variants to compile, and those cause freezes (*Plan*).
- **Nothing is seen for the first time in a fight.** Every effect of a match is spawned once behind the intro screen (*Plan*).

## Colour and readability

- Team and danger colours must survive the common colour-vision deficiencies, and each has a shape or outline that says the same (*Plan*).
- The two arena sides show how: side A is orange (`#E69F00`) and pointed, side B is blue (`#0072B2`) and round. They also differ in lightness. No colour-vision simulator has been used to check them (*Arena*).
- In the grey-box, lighter grey means higher ground (*Arena*).
- No flash fills the screen more than three times a second. Camera shake and hit flash have sliders that go to zero (*Plan*).
- Do not rely on bloom, the glow around bright pixels. It changes with quality settings (*Effects*).

## Export from Blender

| Setting | Static meshes | Characters and animation |
| --- | --- | --- |
| Forward, up | -Z, Y (Blender's defaults) | the same |
| Apply Transform (`bake_space_transform`) | **On** | **Off**. It breaks rigs |
| Apply Scalings | All Local (`FBX_SCALE_NONE`) | All Local. The export tool turns its copy into centimetres first |
| Smoothing | Face | Face |
| Leaf bones | none to add | Off |
| Only deform bones | not used | On |
| Simplify | not used | 0 |
| NLA strips, all actions | Off | Off, one action per file |
| One file holds | one mesh with its hulls | one mesh, or one animation |

The reasons are in the README of each track. The scripts set all of this by themselves; the table is for exports made by hand.

## Import into Unreal 5.9

Unreal imports FBX files through a system called Interchange since version 5.5, so its window looks different from older tutorials. The defaults below were read in the 5.9.0 source, not seen in the editor.

| Setting | Arena | Effects | Characters |
| --- | --- | --- | --- |
| Build Nanite (default on) | Off | Off | Off |
| Import collisions (default on) | On; off for the two markers | Off | does not apply |
| Fallback collision (default: a generated 18-sided hull) | None, so that a missing hull is noticed | None | does not apply |
| Generate lightmap UVs (default off) | Off; channel 1 has them. Set Light Map Coordinate Index to 1 | Off | does not apply |
| Recompute normals (default on) | Off | Off | Off |
| Vertex colours | Replace (default) | Replace (default) | Replace (default) |
| Create materials | Off; assign instances | Off; assign instances | Off |
| Skeleton | does not apply | does not apply | The mesh first, which makes the skeleton. Then every animation against it, animations only |

| Texture | Name | Compression | sRGB |
| --- | --- | --- | --- |
| Colour | `_D` | Default | **On** |
| Normal, DirectX kind | `_N` | Normalmap | Off |
| Packed occlusion, roughness, metallic | `_ORM` | Masks | Off |
| Any mask, all effect textures | `_M` | Masks. Unreal picks Grayscale by itself for one-channel pictures; change it | Off |
| Sky panorama | `T_Sky_` | HDR | Off |

Effect textures go in the texture group Effects. Noises repeat, shapes and ramps are clamped; the list is in [vfx-kit.md](vfx-kit.md#importing-into-unreal).

[tools/unreal/import_art.py](../../tools/unreal/import_art.py) uses these settings for all generated art and measures what arrives. On 26 December 2026 every Unreal class, function and property it names was looked up in the 5.9.0 source and found. The script itself has never run.

## Generated or made by hand

| Generated by script, never edited by hand | Made by people |
| --- | --- |
| Arena kit and layout, effects kit, test mannequin and its clips, previews, licence ledger | Everything a player will finally see, apart from what the team decides to keep of the effects kit |

To change a generated file, change its script or its data and run `tools/build_art.sh`. A change made by hand to a generated file is lost at the next run.

Two records are kept from the first day, because they cannot be put together afterwards:

- **Third-party files:** a manifest entry and a row in the [licence ledger](../legal/asset-licence-ledger.md) before the file is used. CC0 only, from the four sources whose terms are on record in [docs/legal](../legal/README.md).
- **Anything a generative tool made,** including the scripts here and what they compute: a row in the [log](../legal/ai-assistance-log.md) on the day it is made.

## Where the tracks disagreed

| Question | What this guide says | Why |
| --- | --- | --- |
| Apply Transform on export: on for the arena and the effects, off for characters | Both are right | It writes the conversion into the points, which is safe for a plain mesh and breaks a rig |
| The plan offers centimetre scenes or rescaling on export | Metres, rescaled by the export tool | The other tracks already work in metres, and the tool's result is checked on every export |
| Recompute normals was only written down for effects | Off everywhere | The arena and the mannequin have authored normals too, and the import script does the same |

## What is missing

In order of importance for a team that has to make the first finished arena, character and element:

1. **An art direction.** It waits for the choice of identity ([identity-options.md](../design/identity-options.md)).
2. **Proof in Unreal.** Nothing here has been imported, lit or measured there.
3. **The master materials.** The effects master exists as a recipe in words. There is none for characters, and only a plan for surfaces.
4. **Measured budgets.** All proposals above are guesses.
5. **The skeleton, rig tool and rest pose.** Production animation cannot start before them.
6. **A lighting test,** baked against unbaked, on the minimum PC.
7. **Rules for sound and interface art.** Nobody has written any.
