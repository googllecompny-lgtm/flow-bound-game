# Animation pipeline

The route from a Blender rig to a networked attack in Unreal has to be proven with one character before any production animation exists. These notes cover the skeleton, the rig, export, the animation system in Unreal, where motion may come from, and the size of the backlog.

## Skeleton: pick one route and prove it

- **Route A, Epic's skeleton.** Skin your character to the UE5 mannequin skeleton (`SK_Mannequin`, used by the Third Person template and Lyra). Epic's template and Lyra animations and many Fab packs then play directly. The cost is in Blender: bones must keep Epic's exact names, hierarchy and orientations. Start from the skeleton exported from Unreal and never rename or re-orient its bones. This suits roughly human proportions.
- **Route B, your own skeleton.** Free proportions and Blender-native bones. Bring Epic's animations across with the IK Rig and IK Retargeter and bake them to new assets on your skeleton. This suits a stylised cast.
- The Game Animation Sample's animations are authored on a different skeleton from `SK_Mannequin`, so using them means a retarget on either route.
- **Round-trip test, all five must pass:** Unreal shows the same bone count as Blender's deform skeleton; the root bone's scale is 1.0; a 1.8 m character measures 180 units; one Epic animation plays on your mesh without twisted limbs; a root-motion clip moves the capsule the authored distance.

## Rig in Blender

- **Auto-Rig Pro (paid)** writes a clean deform-only skeleton and has an Unreal export preset. It is usually the lower-risk choice for a first project.
- **Rigify (free, bundled)** is an animation rig, not a game skeleton: its deform bones hang off mechanism bones, so a plain FBX export leaves broken chains. With Rigify, add a game-rig step: a separate deform-only skeleton under one `root` bone, constrained to the Rigify rig and baked on export. Game Rig Tools is the long-standing add-on for this.
- Turn limb stretch off and keep bone scale at 1.
- Budget one to two weeks in pre-production for the first character's rig and a proven export. Freeze bone names and hierarchy before production animation starts, because renaming a bone later means re-exporting every animation.

## Export

- **Add-ons.** Send to Unreal and UE to Rigify began as Epic's tools, but Epic's last release was in November 2023. They continue as a volunteer fork, so test before relying on them. The actively maintained free option is Blender for Unreal Engine, whose December 2026 release lists Unreal 4.26 to 5.9. Auto-Rig Pro's exporter does the same job for its own rigs. Keep a written manual FBX preset as a fallback and make export a one-click step, so every animator produces identical files.
- **Units and the Armature name go together.** Unreal's importer drops a top-level node named `Armature`, so the exported armature object must have exactly that name. That node also carries the metre-to-centimetre conversion, which is where scale-100 root bones come from. Either work in centimetres from day one (Unit Scale 0.01, character about 180 units tall) or use an exporter that rescales the rig.
- **Transforms.** Armature and meshes at location 0, rotation 0, scale 1, applied before animating.
- **Root.** One real bone named `root` at the origin, parent of all other bones. Key character travel on this bone, never on the armature object.
- **FBX options that are wrong by default.** Add Leaf Bones off. Only Deform Bones on. Simplify 0. NLA Strips and All Actions off, with one action exported per file over its exact frame range.
- **Frame rate.** Blender scenes default to 24 frames per second. Set 30 or 60 before the first key and never change it.
- **Unreal side.** Since UE 5.5, FBX imports through Interchange, so dialogs in older tutorials look different. Import the mesh once to create the Skeleton, then import every animation against that Skeleton.
- **Versions.** Pin exact Blender and Unreal versions that your rig tool and export add-on list, and upgrade only between milestones after re-running the round-trip test. Older tutorials predate Blender's bone collections and slotted Actions.

## Animation system in Unreal

- **Locomotion is strafing.** A 2D blend space for forward, backward, left and right. For the prototype, use or retarget the strafe animations from Lyra or the Game Animation Sample and replace them later.
- **Aim Offset.** With the body turned to the camera it only has to cover pitch: up, level and down. Drive it from `GetBaseAimRotation()`, because other players' controllers do not exist on your machine.
- **Layered Blend Per Bone.** Blend from the first spine bone with Mesh Space Rotation Blend on. Use two montage slots: full-body for committed moves and anything with root motion, and upper-body for casts the player can move during.
- **Root motion.** Set Root Motion Mode to Root Motion from Montages Only and play those montages through the ability. As the default rule, take gameplay displacement (dash distance, lunge reach, knockback) from root-motion-source tasks driven by move data, with the animation authored in place, so designers tune distance without a re-export.
- **Vertical motion.** The movement component ignores the vertical part of animation root motion while Walking or Falling. Drive a jump-and-slam arc with a jump-force or move-to-force task.
- **Montage settings.** Montages blend in over 0.25 seconds by default, which is longer than a light attack's whole startup. Give attack montages 0.03 to 0.08 s, and start and end every attack near one shared combat-ready pose.
- **Motion Matching.** Decide by the end of the prototype whether to adopt it. It is production-ready, but it replaces the locomotion part of the Animation Blueprint and its quality comes from a large, consistent motion-capture set. For a stylised cast, a hand-authored strafe set is a legitimate final answer. Attacks stay montages either way.

## Where motion may come from

- **Hand keyframing,** in Blender or on a Control Rig in Unreal, for attacks. Readable game attacks rely on exaggerated anticipation and held poses that capture does not give you.
- **Video capture of your own performer.** Epic's MetaHuman Animator Markerless Motion Capture plugin is free on Fab and turns single-camera video into body animation on your own PC; it is labelled Beta in 5.9. Third-party services are alternatives with their own prices and terms. Treat capture as a fast first pass and budget cleanup for every clip.
- **Mixamo** for placeholders. It is free with an Adobe account and usable in a commercial game, but its files may not be redistributed on their own and its skeleton has no root bone.
- **Epic's samples and Fab packs.** Epic's sample animations may only be used in Unreal Engine projects. Read each Fab listing's licence and target skeleton before it enters the project.
- **Whose footage.** Capture only performers you have filmed yourselves, with their written release, or footage you have licensed for this use. Do not feed gameplay footage of another game or film fight scenes into a capture tool, and do not key over another game's attacks frame by frame.
- **Provenance sheet.** For every clip, record the source, tool, performer and licence.

## Size of the backlog

The shared set that every character needs is about as large as the moves of three or four elements.

| Set | Contents | Clips |
| --- | --- | --- |
| Shared, built once | Strafe locomotion, jump, double jump, fall and land, four dashes, guard and guard-hit, parry, flinches from four directions, heavy reactions, launched loop, knockdown, get-up, knockout, aim poses, select, win and lose | 35 to 45 |
| Per element | Light chain, heavy with charge start, loop and release, movement ability, two or three specials, ultimate | 10 to 12 |

Planning estimates, to adjust to your animator: two to four finished combat clips a week including revisions, so about a month per element, and five to ten animator-months for four elements plus a hand-made shared set. The milestone lengths hold only if the shared set starts as retargeted Epic or licensed animation and is replaced gradually.

---

Part of the build plan: [Plan](01-plan.md) · [Engineering notes](02-engineering-notes.md) · [Animation pipeline](03-animation-pipeline.md) · [Online, release and legal](04-online-release-legal.md) · [Review findings](appendix-review-findings.md)
