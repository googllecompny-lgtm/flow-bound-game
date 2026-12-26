# Contract between the art and the code

Both sides work from this page. The code loads assets by these names and paths, and falls back to plain shapes when one is missing. Names not listed here are free, as long as they are in the manifest.

## Space

Unreal space is the reference: centimetres, +X forward, +Y right, +Z up. A point (x, y, z) cm is (x/100, -y/100, z/100) m in Blender. Static meshes are exported with Blender's "Apply Transform" (`bake_space_transform`) on, characters with it off, both with forward -Z and up Y, so that everything arrives at scale 1. See `docs/art/technical-art-guide.md`.

## Folders

| Track | Writes to | Imported into |
| --- | --- | --- |
| World | `Art/Export/Larch/World/{Meshes,Textures}/`, `manifest.json`, `yard.json` | `/Game/Larch/World/` |
| Fighter | `Art/Export/Larch/Fighter/{Meshes,Textures,Anims}/`, `manifest.json` | `/Game/Larch/Fighter/` |

## manifest.json, the same for every track

```json
{
  "textures":  [{"name": "T_Clay_D", "file": "Textures/T_Clay_D.png", "kind": "color", "size": 4096}],
  "materials": [{"name": "MI_Clay", "master": "Surface",
                 "textures": {"BaseColor": "T_Clay_D", "Normal": "T_Clay_N", "ORM": "T_Clay_ORM"},
                 "scalars": {"Tiling": 1.0}, "vectors": {"Tint": [1, 1, 1, 1]}}],
  "static_meshes":   [{"name": "SM_Yard_Block", "file": "Meshes/SM_Yard_Block.fbx", "slots": ["MI_Stone"],
                       "collision": "hulls", "nanite": true, "size_cm": [300, 120, 90]}],
  "skeletal_meshes": [{"name": "SK_Fighter_A", "file": "Meshes/SK_Fighter_A.fbx", "slots": ["MI_Skin"], "bones": 60}],
  "animations":      [{"name": "A_Fighter_Idle", "file": "Anims/A_Fighter_Idle.fbx", "loop": true, "length_s": 3.0}]
}
```

- `kind`: `color` (sRGB on), `normal` (DirectX, green down), `orm` (red occlusion, green roughness, blue metallic), `mask`, `emissive` (sRGB on).
- `master`: `Surface` (opaque), `Cloth` (two-sided, soft), `Skin` (subsurface), `Hair` (masked, two-sided; needs `Opacity` in the alpha of BaseColor), `Eye`, `Piece` (opaque with a glow mask in `Emissive`, coloured by the owner's side at run time), `Ground` (as Surface, with a second, larger colour variation).
- Scalars every master knows: `Tiling` (UV multiplier), `NormalStrength`, `RoughnessScale`. Vector: `Tint`.
- `collision`: `hulls` (convex hulls named `UCX_<mesh>_01` in the same file), `complex` (use the triangles; only for ground), `none`.
- The material slot in a mesh has the name of its `MI_`.

## The world

`yard.json`: `{"Schema": "larch-yard", "Version": 1, "Units": "cm", "HalfX": .., "HalfY": .., "Spawns": [{"Id": "A", "X", "Y", "Z", "Yaw"}, {"Id": "B", ...}], "Placements": [{"Mesh", "X", "Y", "Z", "Pitch", "Yaw", "Roll", "Scale", "Blocks": true, "Group": "Play|Near|Far"}]}`. Angles as in an Unreal rotator, in degrees. `Blocks` false: no collision, whatever the mesh has. Group `Far` is scenery that never needs shadows or detail nearby.

- The place to fight is a flat rectangle, about 36 m by 26 m with cut corners, centred on (0, 0, 0), floor at Z = 0. Spawns at (-1300, 0) facing +X and (1300, 0) facing -X. The code adds an invisible wall at `HalfX`, `HalfY`.
- Fighting ground stays flat within 2 cm. Nothing inside it except two fixed low blocks, about 90 cm high (one jump), placed half-turn symmetric, off the centre line so that each side has one near its right hand.
- Range marks on the ground every 4 m along X, as inlaid stone or iron strips, flush.

## The pieces

Each about 34 cm across, pivot at the centre, readable as a dark silhouette at 20 m. Material `Piece`: the `Emissive` mask is white where the owner's colour glows.

| Mesh | What |
| --- | --- |
| `SM_Piece_Burr` | The closed spiny seed case, as held and thrown |
| `SM_Piece_BurrOpen` | The same case split open, as it lies. Same size of core, spines spread to about 70 cm |
| `SM_Piece_Coal` | Ragged wedge of coal with hot cracks |
| `SM_Piece_CoalLit` | The same, cracked wider |

## The fighter

One skeleton, `root` at the origin, bones named like Epic's older mannequin (`pelvis`, `spine_01` to `spine_03`, `neck_01`, `head`, `clavicle_l`, `upperarm_l`, `lowerarm_l`, `hand_l`, `thumb_01_l` to `pinky_03_l`, `thigh_l`, `calf_l`, `foot_l`, `ball_l`, and `_r`). Extra bones for cloth are free. Height 182 cm. Faces +Y in the Unreal mesh asset. Frame rate 30. One FBX per clip, armature only, animated in place: the code moves the character.

`SK_Fighter_A` and `SK_Fighter_B`: the same body rules, two different working outfits. Material slots whose name ends in `_Side` are the cloth that takes the owner's side colour; the code sets the vector `Tint` on them.

Clips, all named `A_Fighter_<Name>`. "Key time" is the moment the move takes effect; the code plays the clip so that this moment lands on the move's own timing.

| Name | Length, loop | Key time | What |
| --- | --- | --- | --- |
| `Idle` | 3 s, loop | | Combat-ready, light on the feet, breathing |
| `MenuIdle` | 6 s, loop | | Relaxed stand for the menu, weight on one leg |
| `RunF`, `RunB`, `RunL`, `RunR`, `RunFL`, `RunFR`, `RunBL`, `RunBR` | about 0.66 s, loop, all the same length and the same foot timing (left foot down at 0) | | Running at 620 cm/s while the chest keeps facing forward |
| `JumpStart` | 0.25 s | | Push-off |
| `JumpAir` | 0.8 s, loop | | In the air |
| `JumpDouble` | 0.4 s | | Second push, a tuck |
| `Land` | 0.3 s | | Landing |
| `DashF`, `DashB`, `DashL`, `DashR` | 0.35 s | | Low, fast shift of weight; the move itself lasts 0.2 s |
| `Flick1`, `Flick2`, `Flick3` | 0.36 s | 0.12 s | Quick snaps of the wrist and arm: right, left, right |
| `Throw` | 0.95 s | 0.45 s | A heavy throw with the whole body, like a shot-putter or a handball player |
| `CallStart`, `CallLoop`, `CallEnd` | 0.2 s; 0.6 s loop; 0.3 s | | Plants the feet and hauls on something heavy, like tug of war |
| `Go` | 0.45 s | | Pulled forward off the feet by one arm |
| `GuardStart`, `GuardLoop`, `GuardHit`, `GuardBreak` | 0.12 s; 1.2 s loop; 0.3 s; 0.6 s | | Forearms up behind the pieces, shoulder in |
| `Shove` | 0.5 s | 0.16 s | A short push with both palms |
| `Point` | 0.7 s | 0.3 s | One hand clenches and twists: the lodged piece answers |
| `Line` | 0.8 s | 0.35 s | Both hands pull apart, as if drawing a cord tight |
| `Triangle` | 1.6 s | 1.2 s | Slow gather with both arms, then slams them together |
| `HitF`, `HitB`, `HitL`, `HitR` | 0.3 s | | Flinches |
| `HitHeavy` | 0.6 s | | Knocked back a step |
| `Knockout` | 1.5 s | | Falls and stays down; the last frame is held |
| `Win`, `Lose` | 2.5 s | | After the match. Win: gathers the pieces, a nod. Lose: hands on knees |

## Rules that hold for all art

Everything is made by script in this repository. No file, picture or footage from any other game, film or real person. The only third-party source allowed here is the MakeHuman base mesh, targets, skeleton and weights (CC0; the licence is recorded in `docs/legal/README.md`), fetched at a pinned commit into `Art/ThirdParty/_cache/makehuman/`, never committed. No network request other than that clone. Textures at 4096 px where a surface fills the screen, 2048 or 1024 elsewhere.
