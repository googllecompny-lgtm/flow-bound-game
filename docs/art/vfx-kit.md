# Effects starter kit

Written on 25 December 2026. Generated and checked with Blender 5.2.6 LTS on a cloud machine. **Nothing in this document has been tried inside Unreal Engine yet.** Where a step can only be confirmed in the engine, it says so, and the list of first checks for the team is near the end.

## What this is

A small, neutral box of parts for real-time effects (VFX): 14 greyscale textures and 17 small meshes. An effects artist combines them in Unreal Engine's effects system, Niagara, as *mesh particles*: small 3D shapes that are spawned, moved, scaled and removed over a fraction of a second.

It is a starter kit, not a set of finished effects. The game's setting, elements and art style are not decided, so nothing here is themed: no fire, no water, no element colours. The shapes and textures are generic building blocks of the craft (rings, trails, noise) and were generated from our own scripts in [Art/VFX](../../Art/VFX/README.md); nothing was taken from another game or from a third party.

Some terms used below:

- **Texture coordinates (UVs):** two numbers, U and V, stored at every corner of a mesh, that say which point of a texture picture lands there.
- **Mask:** a greyscale picture used as data (how much, where) and not as a colour.
- **Panning:** sliding a texture across a mesh over time by adding to its UVs. It makes a still mesh look as if something flows over it.
- **Erosion:** cutting holes in a shape wherever a noise texture is darker than a threshold number. Raising the threshold eats the shape away. Also called dissolve.
- **Unlit:** a material that ignores the scene's lights and simply shows its own colour. Cheap, and it looks the same in a dark or a bright arena.
- **Masked:** a material whose pixels are either fully drawn or not drawn at all. Unlike a see-through (translucent) material it does not stack up cost when many layers overlap.
- **Overdraw:** drawing the same screen pixel several times in one frame, for example through many overlapping see-through layers. It is the usual reason effects make a game slow.
- **Flipbook:** a grid of animation frames stored in one texture.
- **Pivot:** a mesh's own origin, the point it is placed, rotated and scaled by.
- **Vertex colour:** a colour stored at every corner of a mesh. Here its alpha channel is used as a fade mask.
- **Material instance:** a copy of a material that only changes its numbers and textures. Cheap to make, and all instances share one compiled shader.

## The two-layer rule

The build plan ([02-engineering-notes.md](../build-plan/02-engineering-notes.md), "Effects") requires every effect to be built in two layers.

1. **The gameplay layer** tells players the truth about the game: a solid core that matches the real hit shape, the wind-up warning before an attack, the marker on the ground, the team colour. It looks identical on every graphics setting and is never reduced or removed to save performance.
2. **The decoration layer** makes it pretty: sparks, smoke, extra trails, debris. It may be scaled down to nothing on low settings, and the effect must still be readable without it.

Four more rules from the plan shape this kit:

- Effects are built **mostly from opaque or masked meshes with erosion and panning textures**, not from stacks of see-through sprites.
- Effect materials are **unlit**.
- **Nothing may depend on distortion or refraction** (the heat-haze or glass look). Unreal's low and medium effects settings switch that off, and competitive players run on low. If a shape matters, it must be a visible mesh.
- **At most one small, unshadowed light per effect, and none on basic attacks.** No effect may cover more than about a third of the screen with see-through material for more than a few frames.

So the kit is: meshes with UVs laid out for panning, noise textures made for erosion, and a recipe for one unlit masked material that does both.

## Preview images

| Sheet | Shows |
| --- | --- |
| [vfx_01_noise_textures.jpg](previews/vfx/vfx_01_noise_textures.jpg) | The five tiling noises, each repeated 2 x 2 so a seam would show, with the measured seam figures |
| [vfx_02_shape_textures.jpg](previews/vfx/vfx_02_shape_textures.jpg) | Shapes, erosion ramps and the UV debug texture |
| [vfx_03_packed_textures.jpg](previews/vfx/vfx_03_packed_textures.jpg) | The two channel-packed textures, split into their four channels |
| [vfx_04_flipbook.jpg](previews/vfx/vfx_04_flipbook.jpg) | All 64 flipbook frames and the loop point |
| [vfx_05_erosion.jpg](previews/vfx/vfx_05_erosion.jpg) | What the erosion threshold and the vertex-colour fade do |
| [vfx_06_meshes_uv_flow.jpg](previews/vfx/vfx_06_meshes_uv_flow.jpg) | The eleven flow meshes with the debug texture: direction of flow, pivot, size |
| [vfx_07_meshes_eroded.jpg](previews/vfx/vfx_07_meshes_eroded.jpg) | The same meshes with a preview of the erosion material, and the debris pieces |
| [vfx_08_placeholder_assembly.jpg](previews/vfx/vfx_08_placeholder_assembly.jpg) | A placeholder shot, impact and wind-up tell put together from the kit |

The mesh pictures were rendered in Blender with a stand-in material that uses the same arithmetic as the recipe below. They show what the parts are; they are not screenshots from Unreal.

## The textures

All are 8-bit PNG files in `Art/Export/VFX/`, made by `Art/VFX/make_textures.py`. They hold **linear data, not colour**: a value of 128 means "half", and it must reach the material as 0.5. See "Importing into Unreal" for the setting that guarantees this.

| Texture | Size | Repeats seamlessly | What it is for |
| --- | --- | --- | --- |
| `T_VFX_NoiseSoft_M` | 512 | both ways | Large soft blobs. The main erosion noise for big, slow dissolves. |
| `T_VFX_NoiseSharp_M` | 512 | both ways | Fine grit. Gives crisp, busy edges when a surface erodes. |
| `T_VFX_NoiseCells_M` | 512 | both ways | Cells, dark in the middle and bright along the walls. Erosion opens round holes that grow into a web. |
| `T_VFX_NoiseRidged_M` | 512 | both ways | Thin bright veins on a dark ground. A brightness detail layer (cracks, energy lines), not a main erosion noise. |
| `T_VFX_NoiseStreak_M` | 512 | both ways | Streaks stretched along U. For trails, speed lines and anything that should look as if it moves along the flow. |
| `T_VFX_ShapeRadial_M` | 256 | black border | Soft round falloff. Flashes, glows, soft round masks on flat cards. |
| `T_VFX_ShapeRing_M` | 256 | black border | Ring with a crisp outer edge and a soft inner tail. A shockwave profile for flat cards. |
| `T_VFX_ShapeBand_M` | 256 | along U | Soft band across V. Softens the two long edges of a strip. |
| `T_VFX_GradLinear_M` | 256 | no (a ramp) | Straight ramp from 0 at U = 0 to 1 at U = 1. Used as the erosion noise it dissolves a mesh from one end to the other with a clean edge, or thins a ring to a rim. |
| `T_VFX_GradCurved_M` | 256 | no (a ramp) | The same ramp with a bowed front: the centre line leads, the edges lag. Dissolves a strip to a rounded or pointed end. |
| `T_VFX_NoisePack_M` | 512 | both ways | Four noises in one file: red = soft, green = sharp, blue = cells, alpha = streak. |
| `T_VFX_ShapePack_M` | 256 | no | Four shapes in one file: red = radial, green = ring, blue = curved ramp, alpha = band. |
| `T_VFX_PuffLoop_8x8_M` | 1024 | no | Flipbook: 64 frames (8 x 8, 128 px each) of a soft churning puff that loops. Frames read left to right, then top to bottom. |
| `T_VFX_DebugFlow_M` | 256 | no | Working aid. Arrows point the way U grows; a white bar marks U = 0, a solid line V = 0, a dashed line V = 1. Put it on any mesh to see its UV layout. Not for shipped effects. |

**Channel packing.** A material pays for every texture it reads. The two "Pack" files hold a different mask in each of the red, green, blue and alpha channels, so one read gives four masks. The single files hold exactly the same data (a test checks this) and are there for looking at and for cases where only one mask is needed. In a shipped build, use either the packs or the singles for a given mask, not both.

**Evenly spread grey levels.** The soft, sharp, cells and streak noises are *equalised*: every grey level covers the same share of the picture. An erosion threshold of 0.3 therefore removes 30 % of the area, 0.6 removes 60 %, and a dissolve driven by a straight line over time looks steady instead of popping. The ridged noise is left natural, because its job is thin bright lines.

**What was measured.**

- *Seamless repeat.* For each tiling texture, the average difference between the last and the first pixel column (the wrap-around seam) is compared with the average difference between ordinary neighbouring columns, and the same for rows and for slopes. Example, `T_VFX_NoiseSoft_M` left to right: 1.74 grey levels across the seam against 1.57 between ordinary neighbours (largest ordinary pair 2.44). All five noises pass in both directions. The figures are in `Art/VFX/reports/textures.json` and under each picture in sheet 01.
- *Flipbook loop.* The generator's frame 64 is identical to frame 0, so the loop is exact by construction. Measured on the file: consecutive frames differ by 2.05 to 3.16 grey levels on average, and the step from frame 63 back to frame 0 is 2.01, an ordinary step. Every frame is black along its border, so neighbouring frames cannot bleed into each other.
- These checks run as unit tests (`python3 -m unittest discover -s Art/VFX/tests`, 52 tests, all passing).

## The meshes

One FBX file per mesh in `Art/Export/VFX/`, made by `Art/VFX/make_meshes.py`. All together they have 1,726 triangles.

Conventions, the same for every mesh:

- **U runs along the direction of flow; V runs across it,** or around the axis on round meshes. Both go from 0 to 1 exactly once over the whole mesh. The material decides how often a texture repeats and how fast it scrolls.
- **Size.** Round meshes are 100 cm across; long meshes are 100 cm long. Scale 1.0 in Unreal is one metre, so a scale is easy to work out from a gameplay number: a ring for a 250 cm blast radius gets scale 5.
- **Axes** are Unreal's: +X forward, +Y right, +Z up.
- **Vertex-colour alpha** is a fade mask: 1 = solid, 0 = faded out. The material turns it into extra erosion, so a "soft end" breaks up in the noise pattern instead of ending in a straight cut.
- **Normals** are smooth and exact on the round meshes; debris pieces are flat-shaded. The material is unlit, so normals only matter if someone later adds a rim or facing effect.

| Mesh | Triangles | Size in cm (forward x sideways x up) | Pivot | U = 0 to U = 1 (the flow) | One texture repeat covers (along U, along V) | Vertex-colour fade |
| --- | --- | --- | --- | --- | --- | --- |
| `SM_VFX_Ring` | 192 | 100 x 100 x 0 | centre, on the ground | inner edge to outer edge | 20 cm, 259 cm | 0 at the inner edge, 1 from mid-band outward |
| `SM_VFX_Disc` | 144 | 100 x 100 x 0 | centre, on the ground | centre to rim | 50 cm, 236 cm | none |
| `SM_VFX_Tube` | 192 | 100 x 100 x 100 | centre of the bottom rim | bottom to top | 100 cm, 314 cm | 0 at both rims, 1 over the middle 60 % |
| `SM_VFX_Dome` | 352 | 100 x 100 x 50 | centre of the rim, on the ground | top of the dome to the rim | 78 cm, 248 cm | 0 at the rim on the ground |
| `SM_VFX_Cone` | 168 | 100 x 100 x 100 | the tip | tip to the wide open end (forward) | 112 cm, 215 cm | 1 to halfway, then down to 0 at the wide end |
| `SM_VFX_SphereCore` | 360 | 100 x 100 x 100 | centre | front pole to back pole | 156 cm, 248 cm | none |
| `SM_VFX_TrailRibbon` | 15 | 100 x 20 x 0 | middle of the wide head | head to tail tip (backward) | 100 cm, 20 cm | 1 for the first 30 %, then down to 0 at the tip |
| `SM_VFX_TrailCross` | 30 | 100 x 20 x 20 | middle of the wide head | head to tail tip (backward) | 100 cm, 20 cm | as the ribbon |
| `SM_VFX_Helix` | 94 | 100 x 100 x 100 | on the axis, at the bottom | bottom end to top end, along the ribbon | 635 cm, 14 cm | 0 at both pointed ends |
| `SM_VFX_Arc` | 46 | 37 x 97 x 0 | the centre it curves around | left tip to right tip | 116 cm, 18 cm | 0 at the left tip, 1 from 60 % on |
| `SM_VFX_BurstCross` | 27 | 100 x 43 x 50 | middle of the base | base to far tip (forward) | 100 cm, 50 cm | 1 to 40 %, then down to 0 at the tip |
| `SM_VFX_Debris01` to `06` | 20, 16, 20, 16, 16, 18 | longest side 24, 16, 26, 20, 30, 22 | centre of volume | no flow (box-projected UVs) | about the piece's own size | none; RGB holds one grey per facet |

What each one is for:

- **Ring** (flat, on the ground): shockwave rings, ground pulses, the rim of a ground marker.
- **Disc** (flat, filled): ground markers, floor flashes.
- **Tube** (open cylinder wall): rising columns around a character, charge-up shells, and beams when turned on its side.
- **Dome** (half-sphere shell): blast shells, expanding shockwaves, bubbles.
- **Cone** (open, widening forward): cast bursts, impact sprays, and the wake around a shot when turned round.
- **SphereCore** (low-poly ball): the solid core of a shot or orb, scaled to the real hit size.
- **TrailRibbon** and **TrailCross** (tapered blades): trails. The cross has two blades at right angles, so it shows from the side and from above.
- **Helix** (ribbon winding twice around a column): spiral wind-ups, swirls around a beam.
- **Arc** (flat crescent): swing arcs, curved wave fronts.
- **BurstCross** (three leaf-shaped cards crossed along one line): directional bursts that read from any side.
- **Debris** (six convex chunks: blocky, small blocky, slab, flake, shard, wedge): thrown out by impacts and breaks as mesh particles, with no physics bodies. The plan's default for a broken wall is exactly this.

The "one texture repeat covers" column helps to choose how often to repeat a texture. Example: the tube is 100 cm tall and 314 cm around, so repeating a square noise once along U and three times around V keeps it roughly undistorted. On round meshes, repeat a texture a whole number of times around V, or its seam will show.

The triangle counts are deliberately small. A triangle that covers only a few pixels still costs as much as a larger one, so many tiny triangles are slow (see "Budget"). If a mesh is always used small, generate a lower level of detail in Unreal or ask for a lighter version from the generator.

## One master material: the recipe

Material assets can only be made inside the Unreal editor, so this is a written recipe, node by node. **It has not been built or tried in Unreal.** The Blender previews use the same arithmetic, so the arithmetic is known to give the pictures in sheets 05, 07 and 08. The node names, pins and defaults below are written from knowledge of the editor and must be confirmed there. A few facts the recipe leans on were read in the Unreal Engine 5.9.0 source code on 25 December 2026; they are listed under "Read in the engine source".

The idea in one line: *draw a pixel where the noise is at least as bright as a threshold; the threshold is the erosion number, raised where the mesh's vertex-colour fade says "soft".*

```
threshold = (Erosion + (1 - vertex alpha) x VertexFade + (1 - particle alpha)) x 1.02
kept      = noise - threshold          the pixel is drawn where kept >= 0
```

With Erosion 0 and no fade the whole mesh is solid, whatever the noise. With Erosion 1 everything is gone (the factor 1.02 makes sure the very brightest pixels go too).

**Name:** `M_VFX_Master`. Effects use *material instances* of it, named `MI_VFX_...`.

**Material settings** (Details panel with nothing selected):

| Setting | Value |
| --- | --- |
| Material Domain | Surface |
| Blend Mode | Masked |
| Shading Model | Unlit |
| Two Sided | on (shells, ribbons and cards are seen from both sides) |
| Opacity Mask Clip Value | 0.3333 (the default; the recipe relies on it) |
| Usage | tick "Used with Niagara Mesh Particles" (and "Used with Niagara Sprites" if the flipbook variant below is added) |

**Parameters** (all can be changed per material instance):

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `NoiseTex` | texture | `T_VFX_NoisePack_M` | The noise that is eroded |
| `NoiseChannel` | vector (4 numbers) | 1, 0, 0, 0 | Which channel of `NoiseTex` to use: 1,0,0,0 soft; 0,1,0,0 sharp; 0,0,1,0 cells; 0,0,0,1 streak. Mixed values blend channels. |
| `TileU`, `TileV` | scalar | 1, 1 | How often the noise repeats along and across the flow |
| `PanSpeedU`, `PanSpeedV` | scalar | 0, 0 | Scrolling speed in texture repeats per second. Positive `PanSpeedU` = with the flow. |
| `Erosion` | scalar, 0 to 1 | 0 | The erosion threshold: 0 = whole, 1 = gone |
| `VertexFade` | scalar, 0 to 1 | 1 | How strongly the mesh's vertex-colour fade is applied: 0 ignores it |
| `Color` | vector | 0.5, 0.5, 0.5 | The flat colour of the effect |
| `Brightness` | scalar | 1 | Multiplier on the colour |
| `RimWidth` | scalar | 0.08 | Width of the bright rim at the erosion front, in noise units |
| `RimBrightness` | scalar | 0 | Extra brightness of that rim; 0 switches the rim off |

**Nodes.** Each step names the node type as it appears in the material editor's palette.

*Part A: where to read the noise*

1. **TextureCoordinate** (Coordinate Index 0). This is the mesh's UV.
2. **ScalarParameter** `TileU` and **ScalarParameter** `TileV` into an **AppendVector**. **Multiply** the TextureCoordinate by the result. The noise now repeats `TileU` x `TileV` times.
3. **ScalarParameter** `PanSpeedU` and **ScalarParameter** `PanSpeedV` into an **AppendVector**, then **Multiply** by a **Constant** of -1. (A Panner adds to the UVs, which slides the picture the opposite way; the -1 makes a positive speed mean "with the flow".)
4. **Panner**: connect the result of step 2 to its Coordinate pin and the result of step 3 to its Speed pin. Leave its Time pin empty.

*Part B: the noise value*

5. **TextureSampleParameter2D** named `NoiseTex`, default texture `T_VFX_NoisePack_M`, Sampler Type to match the texture (see "Importing into Unreal"). Connect the Panner to its UVs pin.
6. **VectorParameter** `NoiseChannel`, default 1, 0, 0, 0. **DotProduct** of the texture's RGBA pin and the parameter's RGBA pin. (If the parameter node has no RGBA pin, use AppendVector to join its RGB and A pins.) The result is one number per pixel, called *noise* below.

*Part C: the threshold*

7. **ScalarParameter** `Erosion`.
8. **VertexColor**, pin A, into a **OneMinus**; **Multiply** by **ScalarParameter** `VertexFade`.
9. **ParticleColor**, pin A, into a **OneMinus**. (This lets a Niagara emitter dissolve a particle simply by fading its alpha over its life. To be checked: on a mesh that is not a particle this node should read 1, which leaves the threshold unchanged.)
10. **Add** the results of steps 7, 8 and 9, then **Multiply** by a **Constant** of 1.02. The result is the *threshold*.

*Part D: cut the shape*

11. **Subtract**: noise minus threshold. Call the result *kept*.
12. **Add** a **Constant** of 0.3333 to *kept* and connect it to the material's **Opacity Mask** pin. A pixel is drawn where *kept* is zero or more.

*Part E: colour*

13. **VectorParameter** `Color` (RGB pin) **Multiply** **ScalarParameter** `Brightness`, **Multiply** **ParticleColor** (RGB pin). Call the result *base colour*. If the rim in step 14 is not wanted, connect it to **Emissive Color** and stop here.
14. Rim at the erosion front: **Divide** *kept* by **ScalarParameter** `RimWidth`, then **Saturate**, then **OneMinus**. Separately, **Divide** the *threshold* by `RimWidth` and **Saturate**. **Multiply** the two, **Multiply** by **ScalarParameter** `RimBrightness`, **Add** a **Constant** of 1, and **Multiply** the *base colour* by the result. Connect that to **Emissive Color**. (The second factor keeps the rim off while nothing is being eroded.)

Nothing is connected to Base Color, Normal, Roughness or Opacity. The material reads one texture.

**Useful additions, once the core works**

- *Shape mask.* A second **TextureSampleParameter2D** `ShapeTex` (default `T_VFX_ShapePack_M`) read with the plain TextureCoordinate (no tiling, no panning), a `ShapeChannel` vector and a DotProduct as in step 6, then OneMinus, multiplied by a scalar `ShapeAmount` (default 0) and added into step 10. It carves a round, ring or band shape into a flat card and softens the long edges of a strip. This is a second texture read; leave it out of instances that do not need it by making it a separate master or a static switch.
- *Different look per particle.* A **DynamicParameter** node gives four numbers that a Niagara emitter can set per particle. Adding one of them to the U coordinate before step 4 makes every particle show a different part of the noise. Set the node's Default Value to 0, 0, 0, 0: the engine's default is 1, 1, 1, 1, which would shift every mesh that is not driven by an emitter.
- *Flipbook puff.* A variant for camera-facing sprites that reads `T_VFX_PuffLoop_8x8_M` through the sub-image (SubUV) texture node, with the sprite renderer set to 8 x 8 sub-images, and uses the puff value as the *noise* in step 11. It gives a churning puff with a crisp, eroding edge that stays masked. It belongs to the decoration layer.

**Suggested first instances** (names are working names):

| Instance | Settings | Use |
| --- | --- | --- |
| `MI_VFX_Solid` | Erosion 0, VertexFade 0 | Gameplay layer: cores, ground markers |
| `MI_VFX_SolidSoftEnds` | Erosion 0, VertexFade 1, NoiseChannel 0,0,0,1 | Solid shape whose faded ends break up in streaks |
| `MI_VFX_Streak` | NoiseChannel 0,0,0,1, PanSpeedU 1.5 | Trails, cones, tubes, helix |
| `MI_VFX_Cells` | NoiseChannel 0,0,1,0, TileV 3 | Dissolving shells |
| `MI_VFX_Rim` | NoiseTex `T_VFX_GradLinear_M`, Erosion 0.7 | Thins `SM_VFX_Ring` to its outer 30 %: a crisp rim |
| `MI_VFX_Debris` | separate small material: Emissive = VertexColor RGB x Color | Debris pieces; the facet greys keep an unlit chunk readable |

## Importing into Unreal

All of this is to be confirmed on the first import. Since Unreal Engine 5.5 FBX files import through the Interchange dialog, so option names may differ slightly from older tutorials. Where a default is given below, it was read in the 5.9.0 source code, not seen in the editor.

**Textures**

| Setting | Value | Why |
| --- | --- | --- |
| **sRGB** | **off, on every texture in the kit** | They are masks. With sRGB on, Unreal treats the numbers as display colours and darkens the mid-tones: 0.5 becomes about 0.21, and every erosion threshold is wrong. |
| Compression Settings | Masks (no sRGB) on every texture that may be plugged into the master material's `NoiseTex` or `ShapeTex` slot: in practice, all of them | A texture slot in a material accepts only textures of the kind its Sampler Type names. Unreal detects single-channel pictures and sets them to "Grayscale" by itself; change it by hand, or an instance will refuse them. If erosion edges look blocky, try BC7 (still with sRGB off). |
| Sampler Type in the material | Masks | Must match the textures' compression setting or the material will not compile |
| Texture Group | Effects | Lets effect textures be scaled per quality setting as a group |
| Address mode (X, Y) | Wrap, Wrap for the five noises and `T_VFX_NoisePack_M`. Clamp, Clamp for the shapes, both ramps, `T_VFX_ShapePack_M` and the flipbook. Wrap, Clamp for `T_VFX_ShapeBand_M`. | Ramps and shapes must not repeat; noises must |
| Mip maps | leave on (default) | Avoids shimmer when an effect is small on screen |

The two packs use their alpha channel as a fourth mask. Their alpha is never 0, so an importer cannot treat any pixel as "fully transparent" and discard its colour.

**Meshes**

| Setting | Value | Why |
| --- | --- | --- |
| Import as | Static Mesh, one asset per file | |
| Convert Scene, Convert Scene Unit | leave on (the defaults) | The files are already in centimetres with scale 1 on the mesh, so the unit option changes nothing for them |
| Vertex Color Import Option | Replace (the default) | The fade mask lives in the vertex colours. "Ignore" would lose it. |
| Recompute Normals | **off** (the default is on) | The normals are authored. Low stakes while the material is unlit, but a later rim or facing effect would need them. |
| Import Collisions | **off** (the default is on) | Effects never collide; gameplay shapes are separate |
| Build Nanite | **off** (the default is on) | Not meant for small masked effect meshes |
| Generate Lightmap UVs | off (the default) | Unlit effects have no baked lighting |
| Materials and textures | do not create | Assign instances of the master material by hand |

Suggested content folders: `Content/VFX/Kit/Meshes`, `Content/VFX/Kit/Textures`, `Content/VFX/Kit/Materials`. The FBX files were written with Blender's "Apply Transform" option, so the mesh node carries no scale or rotation; the reason and the full export settings are in [Art/VFX/README.md](../../Art/VFX/README.md).

## Budget and overdraw

From the build plan:

- **Frame budget:** 16.6 ms on the minimum PC in the worst-case scene, with about 12 ms for the graphics card. Measured in a packaged Development build, never in the editor.
- **Acceptance test:** the worst-case scene (every player's largest effect at once, camera close) stays inside that budget, checked with the editor's **Shader Complexity** and **Quad Overdraw** view modes.
- **See-through material:** no effect covers more than about a third of the screen with it for more than a few frames.
- **Lights:** at most one small, unshadowed light per effect; none on basic attacks.
- **Pooling and first use:** use Niagara's built-in pooling, and spawn each of a match's effects once behind the intro screen, so the first real use does not cause a hitch.
- **The learning spike's task for the effects artist:** one cast, trail and impact inside an agreed particle budget.

How the kit helps, and where care is still needed:

- A masked mesh is solid as far as the graphics card is concerned: a nearer one hides a farther one, and hidden pixels can be skipped. See-through layers cannot be skipped: every layer is drawn and blended, which is why stacks of large see-through sprites are the classic frame-rate killer. Prefer masked mesh particles for anything large.
- A pixel that erosion cuts away is still partly paid for, because the graphics card has to run the material to find out. A big shell that is 95 % eroded is not free. End the particle when its erosion reaches 1, and do not leave nearly invisible shapes alive.
- Very small triangles are expensive for their size (that is what the Quad Overdraw view shows). The ring, dome and sphere have 150 to 360 triangles, which is right when they are large on screen. For shapes that are always small, use a lower level of detail.
- The flipbook puff is the one part of the kit that tempts towards see-through sprites. Keep it masked as described above, or keep such sprites few, small and short-lived, and count them against the one-third rule.
- Do not rely on bloom (the glow around bright pixels) to make an effect readable; it changes with quality settings. Keep `Brightness` modest and let shape and colour carry the message.

The plan asks for "an agreed particle budget" but gives no numbers. As a **starting proposal for the team to change**, not a rule from the plan: per effect at its peak, at most 3 mesh particles in the gameplay layer, at most 30 mesh particles and 12 debris pieces in the decoration layer, at most 2,500 triangles in total, at most 3 material instances, no light on basic attacks. Measure, then adjust.

## Assembly instructions for three placeholders

These are stand-ins so that the programmer's spike and early playtests have *something* neutral to look at, and so the effects artist's first hours in Niagara go into learning the tool, not modelling. They are **not designed effects for any element**. Sheet 08 shows all three. In each, grey or white is used; the team colour and element looks come later.

In all three, each line of a table is one Niagara emitter with a Mesh Renderer. "Erosion over life" is a curve on the particle's colour alpha (alpha 1 = whole, alpha 0 = gone), which the master material turns into erosion in step 9.

### 1. Placeholder shot

Attach the system to the projectile (in the spike, the cosmetic twin on the shooter's machine and the real projectile on everyone else's), in local space, with the mesh's +X along the direction of travel.

| Layer | Mesh | Material instance | How many, how long | Size and motion |
| --- | --- | --- | --- | --- |
| Gameplay | `SM_VFX_SphereCore` | `MI_VFX_Solid` | 1, lives as long as the shot | Scale = hit diameter in cm / 100. The spike's light shot has a 10 cm radius, so scale 0.2; the heavy shot has 22 cm, so scale 0.44. Never scaled by quality settings. |
| Decoration | `SM_VFX_TrailCross` | `MI_VFX_Streak` (PanSpeedU about 2) | 1, lives as long as the shot | Pivot at the core's centre. Length scale 1.5 to 2, width scale about 1.5 times the core. The streaks scroll backward along the trail, and the tail end is already soft through the vertex-colour fade. |
| Decoration | `SM_VFX_Cone`, turned round (yaw 180 degrees) so its tip is just ahead of the core and it opens backward | `MI_VFX_Streak`, Erosion about 0.45 | 1, optional | A thin wake around the core. Scale about 0.7 long, 0.5 wide. |

When the shot ends, stop the trail and let it erode to nothing over about 0.15 s; do not cut it off.

### 2. Placeholder impact

Spawned once at the hit point by the same Gameplay Cue that plays the hit sound and camera shake. Total life about 0.4 s.

| Layer | Mesh | Material instance | How many, how long | Size and motion |
| --- | --- | --- | --- | --- |
| Gameplay | `SM_VFX_Ring` (ground hits) | `MI_VFX_Rim` | 1, about 0.25 s | Scale grows quickly from 20 % to 100 % of the real damage radius (ring scale = radius in cm / 50) and holds there for the last few frames, so the largest ring a player sees is the true reach. |
| Gameplay | `SM_VFX_SphereCore` | `MI_VFX_Solid`, white | 1, 2 to 3 frames | A flash at the hit point, the size of the hit shape. Short enough not to hide the fight. |
| Decoration | `SM_VFX_Dome` | `MI_VFX_Cells` | 1, about 0.3 s | Scale 0.5 to 1.5 times the radius while erosion runs from 0.2 to 1. |
| Decoration | `SM_VFX_BurstCross` | `MI_VFX_SolidSoftEnds` with NoiseChannel 0,1,0,0 | 4 to 6, about 0.2 s | Pointing outward from the hit point, tilted 30 to 45 degrees up, stretching to about the radius while eroding. |
| Decoration | `SM_VFX_Debris01` to `06` | `MI_VFX_Debris` | 6 to 12, about 0.5 s | Thrown outward and up with gravity and spin, shrinking to nothing at the end. No physics bodies. |

For a hit in mid-air or on a character, leave out the ground ring and let the flash and the burst carry it.

### 3. Placeholder wind-up tell

A *tell* is the warning a player gets before an attack lands. Started by an animation notify at the beginning of the attack's wind-up and ended at release. Its length is the move's wind-up time; in the spike the heavy shot's is 0.48 s and the light shot's 0.13 s, which is too short for anything but a brief flash.

| Layer | Mesh | Material instance | How many, how long | Size and motion |
| --- | --- | --- | --- | --- |
| Gameplay | `SM_VFX_Disc` on the ground | `MI_VFX_Solid`, dim (Brightness about 0.2) | 1, the whole wind-up | Only for attacks that hit an area: scale = radius in cm / 50, at the place the attack will land. Fixed size from the first frame, so the warning is honest. |
| Gameplay | `SM_VFX_Ring`, a hair above the disc | `MI_VFX_Rim` | 1, the whole wind-up | Same scale as the disc: a crisp outline of the area. A second ring that shrinks from the outline to the centre over the wind-up makes a readable timer. |
| Decoration | `SM_VFX_Helix` around the attacker | `MI_VFX_Streak`, PanSpeedU about 1 | 1 to 2 | Scale about 1.3 wide and 1.9 high around a 180 cm character; the streaks climb the spiral. Rotate it slowly. |
| Decoration | `SM_VFX_Tube` around the attacker | `MI_VFX_Streak`, TileV 3, Erosion about 0.6 | 1 | A faint column of rising streaks. First candidate to drop on low settings. |

For an aimed attack with no area, the tell is the pose and a small charge at the hand: a `SM_VFX_SphereCore` growing to the shot's real size over the wind-up is enough.

## Read in the engine source

These points were read in the Unreal Engine 5.9.0 source code (tag `5.9.0-release`) on 25 December 2026. Reading source is weaker than trying it in the editor, but it is better than memory.

- A Masked material's Opacity Mask Clip Value defaults to 0.3333 (`Material.cpp`).
- The Panner node computes UV + time x speed (`MaterialExpressions.cpp`), so a positive speed slides the picture towards smaller U. Hence the -1 in step 3.
- The DynamicParameter node's default value is white, that is 1, 1, 1, 1 (`MaterialExpressionDynamicParameter.h`).
- For Niagara mesh particles the mesh's own vertex colour and the particle's colour reach the material separately (`NiagaraMeshVertexFactory.ush`), so the VertexColor node should give the mesh's fade and the ParticleColor node the particle's colour, as the recipe assumes.
- The FBX importer turns each vertex colour into 8 bits per channel straight from the numbers in the file, and alpha gets no gamma change (`FbxMesh.cpp` in the Interchange plugin). The kit's FBX files hold the authored numbers unchanged. What the VertexColor node finally shows for red, green and blue (the debris greys) was not traced further and is on the check list below.
- Interchange defaults for static meshes: Convert Scene Unit on, Vertex Color Import Option "Replace", Recompute Normals on, Import Collisions on, Build Nanite on, Generate Lightmap UVs off.
- A greyscale picture is detected on import and set to Grayscale compression (`EditorFactories.cpp`).
- Texture compression names: "Masks (no sRGB)", "Grayscale (G8/16) from source R", "BC7 Compressed (BC7)" (`TextureDefines.h`).

## First checks for the team in Unreal

None of these could be done on the cloud machine. In this order:

1. Import `SM_VFX_Tube.fbx`. Its bounds should read 100 x 100 x 100 units, standing on the ground plane with its pivot at the centre of the bottom rim, at scale 1 in the level.
2. Import `SM_VFX_TrailRibbon.fbx` and place it at a character's hand. It should point backward (towards -X of the mesh) and be 100 units long.
3. Import `T_VFX_DebugFlow_M.png` with sRGB off, put it in a plain unlit material, and apply it to the ring, the cone and the arc. The arrows should point outward on the ring, from tip to mouth on the cone, and from the left tip to the right tip on the arc, as in sheet 06. If they point the other way on every mesh, the V or U direction was flipped on import; say so and the generator will be changed.
4. Open the Tube in the static mesh editor and switch on the vertex-colour view. Both rims should be black in alpha and the middle white.
5. Build `M_VFX_Master` from the recipe. With `Erosion` 0 the tube should be solid in the middle and broken up at both rims. Dragging `Erosion` to 1 should eat it away completely. A positive `PanSpeedU` should move the pattern upward on the tube.
6. Use the material on a Niagara mesh emitter. The mesh's own fade should still work there (the VertexColor node should give the mesh's colours, the ParticleColor node the particle's), and fading the particle's alpha to 0 over its life should dissolve it.
7. Check that the debris greys look right through the VertexColor node. If the facets look too flat or too harsh, the engine read the colours in a different colour space than assumed; the alpha fade is not affected.
8. Assemble the placeholder shot and look at it with the Shader Complexity and Quad Overdraw view modes.

Report what differs from this document; the scripts are quick to change.

## Open points and decisions

- The **particle budget** above is a proposal. The plan says the team agrees one during the learning spike.
- **Texture compression** for the packed textures (Masks or BC7) is a look-against-memory choice to make on real erosion edges.
- **Storing the generated files.** `Art/Export/` is not in Git at present; the files are rebuilt from the scripts. Whether to keep them in Git LFS or Perforce is part of the open version-control decision.
- **Naming.** `M_VFX_Master` and the `MI_VFX_...` names are working names; the kit's file names follow the common Unreal prefixes and can be renamed in one place in the generators once the team has a naming guide.
- When the setting and elements are chosen, each element will need its own shapes and its own noise character. This kit is the neutral base to learn on and to block effects in, not the final vocabulary.
