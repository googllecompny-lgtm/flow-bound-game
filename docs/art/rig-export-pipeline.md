# Rig export pipeline: the Blender half, proven with a placeholder

Written 25 December 2026. Track: characters. Commands are in [Art/Characters/README.md](../../Art/Characters/README.md).

## In short

The build plan says the route from a Blender rig to Unreal Engine has to be proven with one character before any production animation exists ([03-animation-pipeline.md](../build-plan/03-animation-pipeline.md)). This document covers the Blender half of that proof.

What now exists:

- a neutral **placeholder mannequin**, 180 cm tall, built by a script;
- a **test skeleton** of 23 bones under one `root` bone, clearly labelled as a test;
- three **test clips**: a root-motion clip that moves exactly 300 cm, a limb sweep that turns every major joint through a known angle, and a short ready idle;
- a **validator** that checks a rig against the export rules and says in plain words what is wrong;
- an **export tool** that writes the FBX files (FBX is the file format Unreal imports) with one command, for the mannequin or for a rig an animator made by hand;
- a **round-trip check** that reads the exported files back and compares them with the source rig;
- an **inspector** for FBX files written by any other exporter.

What was checked: the exported files were read back two independent ways and 113 of 113 checks pass; 57 automated tests pass, among them rigs deliberately broken in code and two wrong files the round-trip check has to reject.

What was **not** checked: anything inside Unreal Engine. Unreal does not run on the machine this was made on. The second half of the proof is the [checklist below](#the-five-point-test-in-unreal-59), which the team runs in Unreal 5.9. Until that is done, the pipeline is not proven.

Two decisions are deliberately left open because they belong to the team: which skeleton the game uses (Epic's mannequin skeleton, or an own skeleton), and which rig tool. The tools here serve both.

## Pictures

| Picture | What it shows |
| --- | --- |
| ![Turnaround](previews/characters/mannequin_turnaround.jpg) | The mannequin from the front, the side, the back and three-quarter, with a height ruler. |
| ![Skeleton](previews/characters/mannequin_skeleton.jpg) | The test skeleton drawn over the mesh, with bone names and bone axes. |
| ![Limb sweep](previews/characters/limb_sweep_strip.jpg) | The peak pose of each of the 12 beats of the limb-sweep clip. This is the picture to hold next to Unreal after import. |
| ![Ready idle](previews/characters/ready_idle.jpg) | The ready-idle clip's pose from four sides. |
| ![Root motion](previews/characters/root_motion.jpg) | The root-motion clip at its first, middle and last frame on a floor ruler. |
| ![Distance](previews/characters/distance_read.jpg) | How the mannequin reads from behind the shoulder at 6 m and 12 m. |

## The placeholder mannequin

The mannequin is a stand-in. It has no face, no costume and no theme, because the game's setting and art style are not decided. It exists so the pipeline can be tested and so the programmer has something better than a capsule to look at.

- **Size.** 180 cm from sole to top of head, feet on the ground, origin between the feet. 5,320 triangles, 2,732 vertices.
- **Built from separate rigid segments,** like a wooden artist's figure. Every vertex follows exactly one bone, so nothing has to be weight-painted and nothing can smear at a joint. The dark balls at the joints hide the gaps when a limb bends.
- **Readable at a distance.** The game is aimed from over the shoulder and attacks come from the arms, so the design makes two things obvious: which way it faces (a lighter plate on the chest and on the front of the head) and where the hands are (coloured mitts with thumbs).
- **Left and right are colour-coded.** Blue hand and toes are its left, orange its right. These are the only colours, and they carry information: if a file is ever imported mirrored, the colours swap sides and the mistake is visible at once.
- **Five materials,** as empty named slots: body, front, joint, left, right. No textures.
- **Rest pose:** T-pose with the palms down. A T-pose keeps the bone directions simple for this test. The team may prefer an A-pose for the real character; that is part of the skeleton decision.

## The test skeleton

This is a **test** skeleton. It is not Epic's skeleton and it is not a proposal for the game's skeleton. It has no fingers, no twist bones and no helper bones for inverse kinematics, which a production skeleton would probably have.

All 23 bones are deform bones (bones that move the mesh). There are no control bones, because the clips are keyed directly on the skeleton by code.

Positions below are in centimetres as they arrive in the Unreal mesh asset: +X is the character's left, +Y is its front, +Z is up (see the note on axes). "Front" roll means the bone's local Z axis points to the character's front; "up" means it points up.

| Bone | Parent | Head position (cm) | Length (cm) | Roll |
| --- | --- | --- | --- | --- |
| `root` | none | 0, 0, 0 | 25 | same axes as the armature |
| `pelvis` | `root` | 0, 0, 96 | 10 | front |
| `spine_01` | `pelvis` | 0, 0, 106 | 12 | front |
| `spine_02` | `spine_01` | 0, 0, 118 | 12 | front |
| `spine_03` | `spine_02` | 0, 0, 130 | 20 | front |
| `neck_01` | `spine_03` | 0, 0, 150 | 6 | front |
| `head` | `neck_01` | 0, 0, 156 | 24 | front |
| `clavicle_l` | `spine_03` | 3, 0, 144 | 17 | front |
| `upperarm_l` | `clavicle_l` | 20, 0, 144 | 28 | front |
| `lowerarm_l` | `upperarm_l` | 48, 0, 144 | 26 | front |
| `hand_l` | `lowerarm_l` | 74, 0, 144 | 19 | front |
| `thigh_l` | `pelvis` | 10, 0, 93 | 43 | front |
| `calf_l` | `thigh_l` | 10, 0, 50 | 41 | front |
| `foot_l` | `calf_l` | 10, 0, 9 | 14 | up |
| `ball_l` | `foot_l` | 10, 12.5, 2 | 8.5 | up |

The right side is the mirror image, with `_r` in place of `_l` and the first number negative.

**Naming rule.** Lower case, words joined with `_`, sides as `_l` and `_r` at the end, numbered chains as `_01`, `_02`. No spaces and no dots: Unreal replaces those characters on import, so a bone called `hand.L` in Blender gets another name in Unreal.

**Roll rule.** Blender bones point along their own Y axis. Roll is the turn about that axis, and it decides which way the bone's X and Z axes face. The rule here is one sentence: local Z faces the character's front (up for the feet and toes). It follows that a positive turn about a bone's local X axis swings the bone's tip forward (upward for the feet), on both sides of the body. The `root` bone has the same axes as the armature, so its location values are plain left-right, front-back and up-down.

**Axes.** The Blender scene is in metres with Z up, and the character faces Blender's -Y. Unreal's importer flips Y when it reads a Blender FBX, so a point (x, y, z) metres in Blender arrives at (100x, -100y, 100z) units. The character therefore faces +Y in its Unreal mesh asset, which is the engine's convention for character meshes (a character Blueprint turns the mesh a quarter turn so that it faces the actor's +X).

**How the names relate to mannequin-style naming.** Unreal's retargeter (the tool that moves an animation from one skeleton to another) can set itself up automatically for skeletons whose bone names it recognises. The Unreal Engine 5.9.0 source lists the name sets it knows in `IKRigAutoCharacterizer.cpp`. The names used here are the ones that source lists for the older, UE4-style mannequin, minus the fingers: `root`, `pelvis`, `spine_01` to `spine_03`, `neck_01`, `head`, `clavicle`, `upperarm`, `lowerarm`, `hand`, `thigh`, `calf`, `foot`, `ball`, each side with `_l` or `_r`. The current UE5 mannequin has more bones (`spine_04`, `spine_05`, `neck_02`, finger bones and others).

That is a statement about names only. This skeleton does **not** match Epic's: the bone orientations, the proportions, the rest pose and the bone count differ, so Epic's animations cannot play on it directly. Whether the retargeter's automatic set-up accepts a skeleton with these names and no fingers has to be tried in Unreal; it is step 4 of the checklist.

## The test clips

All three are pipeline tests. None is production animation, and none was made by looking at any game.

| Clip | Frames | What it is for |
| --- | --- | --- |
| `A_TestMannequin_RootMotion300` | 0 to 30 (1 second) | The `root` bone travels exactly 300 cm straight ahead at constant speed; the body stays in the rest pose. Tests that character travel survives the export and arrives at the right size. |
| `A_TestMannequin_LimbSweep` | 0 to 240 (8 seconds) | Twelve beats of 20 frames. In each, one group of joints turns through a known angle and returns. A limb that arrives twisted, mirrored or bent the wrong way shows in the beat that moves it. |
| `A_TestMannequin_ReadyIdle` | 0 to 60 (2 seconds) | A neutral, symmetric ready pose with a slow breath, looping. Something to leave playing. |

The frame rate is 30, set before the first key is made. The beats of the limb sweep, with the frame of each peak:

| # | Beat | Peak frame | What must be seen |
| --- | --- | --- | --- |
| 1 | ArmsForward | 10 | Both arms point straight ahead |
| 2 | ElbowsBend | 30 | Upper arms stay out, both forearms point straight ahead |
| 3 | ArmsUp | 50 | Both arms point straight up |
| 4 | ForearmTwist | 70 | Arms stay out, palms turn to face forward, thumbs up |
| 5 | WristsUp | 90 | Both hands bend 45 degrees upward |
| 6 | Shrug | 110 | Both shoulders rise, arms tilt 20 degrees upward |
| 7 | LeftKneeLift | 130 | Left thigh points straight ahead, left shin hangs straight down |
| 8 | RightKneeLift | 150 | Right thigh points straight ahead, right shin hangs straight down |
| 9 | ToesUp | 170 | Both feet tip up 30 degrees at the ankle, toes a further 30 |
| 10 | SpineTwist | 190 | Chest turned 90 degrees to the character's left: left arm points back |
| 11 | SpineBow | 210 | Upper body bows 60 degrees forward |
| 12 | HeadTurn | 230 | Head turned 80 degrees to the character's left |

## The export rules and how the tool meets each one

The rules come from the Export section of the animation pipeline document. The export tool does not edit the animator's file. It builds a temporary copy that obeys the rules by construction, exports the copy and deletes it.

| Rule in the plan | What the tool does | How it is checked |
| --- | --- | --- |
| The armature object is named exactly `Armature`. | The copy is created with that name. The source object can be called anything. | Round-trip: one top-level node named `Armature`. |
| Units: work in centimetres, or use an exporter that rescales. | The tool is the exporter that rescales; see the next section. | Round-trip: file unit is 1 cm, every node has scale 1, the character is 180 units tall. |
| Armature and meshes at location 0, rotation 0, scale 1, applied. | The copy is built that way from where things really are in the scene. The validator still reports unapplied transforms in the source as errors, because they bite the animator later. | Validator; round-trip: scale 1 everywhere. |
| One real bone named `root` at the origin, parent of all bones. Travel is keyed on it, never on the armature object. | The validator enforces all of it. The file has `root` directly under `Armature`. | Validator; round-trip: hierarchy, and no animation on the `Armature` node. |
| Add Leaf Bones off. | Off. | Round-trip: bone names equal the deform bones, none extra. |
| Only Deform Bones on. | The copy contains only deform bones, each parented to its nearest deform ancestor. | Round-trip: bone count equals the deform-bone count. |
| Simplify 0. | 0, and one key per frame. | Round-trip: key count equals frame count; key spacing is 1/30 s. |
| NLA Strips and All Actions off; one action per file over its exact frame range. | One file per action. The length is the action's exact range. The file's clock starts at zero whatever the action's first frame is. | Round-trip: one take per file, its start and its length. |
| The mesh file is separate from the animation files. | `SK_*.fbx` has no animation; `A_*.fbx` has no mesh. | Round-trip. |
| Frame rate 30 or 60, set before the first key. | The validator refuses a scene with another frame rate (Blender's default is 24). | Validator; round-trip: frame rate in the file. |
| Keep bone scale at 1; limb stretch off. | Only location and rotation are written. The validator reports scale keys, stretch constraints and any bone that ends up scaled while an action plays. | Validator; round-trip: all scale keys are exactly 1. |

Two more things the tool does that the plan does not spell out:

- **Each action is sampled from the rig as it really moves,** frame by frame, with constraints and drivers applied, and written as plain keys. This is what lets it export a deform-only skeleton that follows a control rig.
- **A channel that an action does not key is exported at its rest value.** In Blender such a channel keeps whatever value the pose had when the action was assigned, so the result would otherwise depend on which clip the animator last looked at. (This was a real bug in the first version of this tool, found by the inspector; see "What went wrong on the way".) The animator's own pose, action and frame are put back afterwards.

### Units: which of the two approaches, and why

The plan allows two ways to arrive in Unreal at the right size without a scale of 100 on the root bone: work in centimetres from day one (Blender's Unit Scale set to 0.01, a character about 180 units tall), or use an exporter that rescales the rig.

**The default here is the second: artists work in metres with Blender's default units, and the export tool rescales its temporary copy to centimetres.** Reasons:

1. Blender's defaults stay untouched. A scene with Unit Scale 0.01 needs changed camera clipping, changed grid, and care with physics, modifiers with distance values, and every asset or add-on that assumes metres. Each of those is a small trap for an artist, on every file, forever.
2. The rest of this project's art is built in metres (the arena and effects tracks follow the same convention), so one character in centimetres would be the odd one out.
3. The rescale happens in one place, in code, on a copy, and its result is checked by the round-trip check every time. A convention that lives in every artist's scene settings cannot be checked that way.
4. Third-party rigs and animation sources (Rigify, most downloaded rigs) arrive in metres.

The first approach is not shut out. If the scene's Unit Scale is already 0.01, the tool exports it as it is, and a test covers that case. So a team that prefers centimetres, or a rig tool that insists on them, still works.

The validator catches the common mix-up: a character built 1.8 units tall in a centimetre scene, or 180 units tall in a metre scene, is reported as 1.8 cm or 18,000 cm tall.

## The validator

`validate_rig.py` checks a rig without exporting. `export_character.py` runs the same check first and refuses to export when a rule is broken.

Every problem is reported with a short code, a sentence that says what is wrong with the actual names and numbers, and a suggested fix. Example, from a rig whose scale was never applied and whose scene was left at Blender's default frame rate:

    Rig check of 'Hero_Rig': 4 error(s), 1 warning(s)
      ERROR   [frame-rate] The scene's frame rate is 24, but the project's is 30. Blender's default is 24.
              Fix: Set 30 in Output properties > Format > Frame Rate before the first key is made. ...
      ERROR   [armature-transform] The armature object 'Hero_Rig' has transforms that are not applied: scale is (100, 100, 100) instead of 1.
              Fix: In Object Mode select the armature and its meshes, then Object > Apply > All Transforms. ...

An error stops the export. A warning does not; it marks something that works but is likely to cause trouble, or something the export tool repairs silently and another exporter would not (a wrong armature name is the main example).

The rules:

| Code | Rule |
| --- | --- |
| `armature-name` | The armature object is named exactly 'Armature'. (Warning; an error with `--strict`.) |
| `armature-transform` | The armature object has location 0, rotation 0 and scale 1 (transforms applied). |
| `armature-parent` | The armature object is not moved by a parent object. |
| `armature-rest-position` | The armature is in Pose Position, not Rest Position. |
| `mesh-missing` | At least one mesh is skinned to the armature. (Warning.) |
| `mesh-transform` | Every skinned mesh has location 0, rotation 0 and scale 1 (transforms applied). |
| `mesh-modifier` | Every skinned mesh has exactly one Armature modifier, aimed at this armature, using vertex groups. |
| `mesh-shape-keys` | Shape keys are not exported by this tool. (Warning.) |
| `root-missing` | There is a bone named 'root'. |
| `root-not-deform` | The root bone has the Deform flag, so it is exported. |
| `root-has-parent` | The root bone has no parent. |
| `root-not-at-origin` | The root bone's head is at the origin. |
| `root-rotated` | The root bone's rest axes are the armature's own axes. (Warning.) |
| `bone-outside-root` | Every deform bone descends from the root bone. |
| `bone-broken-chain` | Every deform bone's parent is a deform bone (no mechanism bones inside the chain). |
| `bone-name-clash` | No two bones have names that differ only in upper and lower case. Unreal treats such names as one. |
| `bone-name-characters` | Bone names use only letters, digits, '_' and '-'. (Warning.) |
| `bone-stretch` | Limb stretch is off: no Stretch To constraints, no IK stretch on deform bones. (Warning.) |
| `bone-scale-keys` | No action has scale keys on bones. (Error if a key changes the size; warning if all are 1.) |
| `bone-scale-animated` | No deform bone is scaled at any frame of any action. Every action is played to find out. |
| `frame-rate` | The scene's frame rate is the project's frame rate (30 or 60), with base 1. |
| `units` | The scene's Unit Scale is 1.0 (metres) or 0.01 (centimetres). |
| `height` | The character's height is plausible, between 30 cm and 10 m. |
| `weights-non-deform` | No vertex is weighted to a bone without the Deform flag. |
| `weights-unknown-group` | Every weighted vertex group belongs to a bone. (Warning.) |
| `weights-missing` | Every vertex is weighted to at least one deform bone. |
| `weights-too-many` | No vertex has more bone influences than the limit. (Error above 8, warning above 4; both numbers can be changed.) |
| `weights-not-normalised` | The weights of every vertex add up to 1. (Warning.) |
| `action-none` | At least one action animates the rig. (Warning.) |
| `action-not-found` | Every action asked for exists and animates the rig. |
| `action-no-frames` | Every action has keys and is at least two frames long. |
| `action-fractional-range` | Every action starts and ends on a whole frame. |
| `action-object-motion` | Character travel is keyed on the root bone, never on the armature object. |
| `action-unknown-bones` | Actions do not animate bones that the armature does not have. (Warning.) |
| `action-file-clash` | No two actions would be written to the same file name. |

The limits of 8 and 4 bone influences per vertex are placeholders. Unreal's default limit and the cost on the minimum-spec graphics card should decide the real numbers; that is an open decision below.

**How the validator was tested.** 45 tests build a small correct rig in code, break one thing, and expect the validator to name it: unapplied scale, rotation and location; a parent that moves the armature; a missing, non-deform, parented, off-origin or rotated root; a second top-level bone; a mechanism bone inside the deform chain; bone names that clash; frame rate 24 and a fractional frame rate; a wrong unit scale; a metre-sized character in a centimetre scene; weights on a non-deform bone; unweighted vertices; nine influences on one vertex; weights that do not add up; scale keys; a stretch constraint; an action with no length; an empty and a missing action; an action that ends between frames; travel keyed on the armature object; and more. One test generates a real Rigify rig and expects it to be refused (see below). One test confirms the validator leaves the file exactly as it found it.

## The round-trip check

`roundtrip_check.py` reads every exported file back and compares it with `export_manifest.json`, the record the export tool writes of what it measured in the source rig. It uses two readers that share no code:

1. **A small FBX reader written for this project** (`charpipe/fbx_reader.py`). It reads the file format directly and answers "what is literally in the file": the unit, node names and types, scales, the bone list and hierarchy, skin weights, takes, key counts and key times.
2. **Blender's own FBX importer,** into an empty scene. It answers "what does a real importer make of the file": where every bone rests, where every bone is at the first, middle and last frame of each clip, and which way the bones point at each peak of the limb sweep.

### Result

Run on 25 December 2026 with Blender 5.2.6 on the test mannequin's export.

| File | Checks | Passed |
| --- | --- | --- |
| `SK_TestMannequin.fbx` | 26 | 26 |
| `A_TestMannequin_LimbSweep.fbx` | 29 | 29 |
| `A_TestMannequin_ReadyIdle.fbx` | 27 | 27 |
| `A_TestMannequin_RootMotion300.fbx` | 30 | 30 |
| Test skeleton bone count | 1 | 1 |
| **Total** | **113** | **113** |

The checks the task asked for, with what was found:

| Question | Expected | Found |
| --- | --- | --- |
| Does the bone count equal the deform-bone count? | 23 | 23 in all four files, by both readers |
| Is the root bone's scale 1? | 1, 1, 1 | 1, 1, 1; and every other node (the `Armature` node, the mesh, all bones) also has scale 1 |
| Does the character measure 180 units in the file's units? | 180 | 180 file units; the file states 1 unit = 1 cm; Blender's importer measures 180 cm |
| Does the root travel 300 cm in the root-motion clip? | 300 | 300 file units in the file's keys; after re-import the root moves by (0, -300, 0) cm in Blender's axes, which is straight ahead, and is at -150 at the middle frame |
| Are there extra leaf bones? | none | none; the 23 names are exactly the deform bones |
| Are the frame ranges intact? | 30, 240 and 60 frames at 30 frames per second | 1 s, 8 s and 2 s; 31, 241 and 61 keys on every bone; each take starts at 0 |
| Are the limbs where they were authored? | within 0.5 degrees | worst error 0.02 degrees over 40 bone directions in 12 beats |
| Is every bone where the source rig had it? | within 0.02 cm | worst error 0.0001 cm, at the first, middle and last frame of each clip |

The full table of 113 rows is in the [appendix](#appendix-the-full-round-trip-table).

### Is the check itself any good?

A check that always passes proves nothing, so three tests feed it wrong files:

- The mesh file is overwritten with what Blender writes when File > Export > FBX is used with nothing changed. The check fails it on bone count and bone names (leaf bones), on scale (the `Armature` and mesh nodes carry a scale of 100) and on animation inside the mesh file.
- The manifest is edited to claim 300 cm of travel and one more frame than the file holds. The check fails on travel, by both readers, and on key count and frame range.
- An action is exported after the animator last looked at another clip with the root 2 m ahead. The exported clip must start at the origin anyway.

### What the Blender-side checks prove

- The files obey every rule in the Export section of the plan, as far as a file can show it.
- What is in the files equals what was in the Blender scene: same bones, same hierarchy, same rest positions, same motion, same size, in centimetres, with no scale on any node.
- The export does not depend on what the artist named the armature, on what clip was last on screen, or on whether the scene is in metres or centimetres.
- It works on rigs other than the mannequin: a rig with a control bone and a constraint under another object name; a deform-only skeleton that follows a separate control rig; a clip that starts at frame 10; a scene in centimetres. These are small rigs built in code for the tests, which is weaker evidence than an animator's real file.

### What they cannot prove

Blender's importer is not Unreal's. None of the following is known until someone does it in Unreal 5.9:

- **That Unreal leaves out the `Armature` node.** The 5.9.0 source of both importers does this when the file's creator string starts with "Blender" and the top node is named "armature" (any letter case). The files meet both conditions. Reading source is not running it.
- **The root bone's scale and rotation in the Skeleton asset.** The file has scale 1 on every node, so there is nothing for Unreal to carry over, but only the asset shows what it did.
- **Left and right.** Unreal converts the file's axes to its own. The colour coding exists to make a mirrored result obvious.
- **That the capsule moves 300 units.** Root motion in Unreal goes through the Skeleton, the animation asset's root-motion settings, the Animation Blueprint and the movement component. The file only carries the keys.
- **That an Epic animation plays without twisted limbs.** That depends on bone orientations and the retarget set-up, and needs Epic's content, which only exists inside Unreal.
- **How Unreal resamples the keys,** and whether it reports 30 frames per second and the right length for each clip.
- **Skin weights, normals and smoothing as Unreal rebuilds them,** and whether the material slots arrive with usable names.
- **That the scripts run in a normal Blender program.** They were only run with Blender as a Python module. They are written for both, but the second way was not tried.

## The five-point test in Unreal 5.9

This is the plan's round-trip test as a checklist. It needs about an hour. Please report back each line as passed or failed, with a screenshot where it fails, and the exact engine version.

The option names below were read from the Unreal Engine 5.9.0 source (the Interchange import pipeline headers), not from the running editor. The dialog may word them slightly differently.

### Before you start

1. Build the files: run steps 1, 3 and 4 of the README on any machine with Blender 5.2. You get `Art/Export/Characters/TestMannequin/` with one `SK_` file and three `A_` files, and a table that must say 113 passed.
2. Open any Unreal 5.9 project that has the Third Person template content (it has Epic's mannequin and its animations, which step 4 needs). The spike project in `Spike/ArenaSpike` has no content of its own; add the Third Person content pack to it, or use a fresh Third Person project.

### Import

3. Import `SK_TestMannequin.fbx` on its own. In the import dialog:
   - Skeleton: leave empty, so a new Skeleton asset is made.
   - Import Animations: off (the file has none).
   - Convert Scene: on. Force Front X Axis: off. Convert Scene Unit: on (the file already says 1 unit = 1 cm, so nothing should be scaled).
   - Use T0 As Ref Pose: off.
   - Leave everything else at its default, and write down anything you change.
4. Read the import log (Window > Output Log, and any message window that opens). **Expected: no warning about scale, about the bind pose, about multiple roots, or about bones.** Copy any warning into your report word for word.
5. Rename the new Skeleton asset to `SKEL_TestMannequin`.
6. Import the three `A_TestMannequin_*.fbx` files. In the dialog:
   - Skeleton: `SKEL_TestMannequin`.
   - Import Only Animations: on, if the dialog offers it.
   - Animation Length: Source Timeline (the range written at export).
   - Use 30Hz To Bake Bone Animation: off. Custom Bone Animation Sample Rate: 0 (automatic).
7. **Expected: three Animation Sequence assets,** 1.0, 8.0 and 2.0 seconds long, at 30 frames per second.

### The five points

| # | Test from the plan | How to check | Expected | Passed? |
| --- | --- | --- | --- | --- |
| 1 | Unreal shows the same bone count as Blender's deform skeleton. | Open `SKEL_TestMannequin`. Look at the Skeleton Tree. | 23 bones. The top bone is `root`. There is **no** bone called `Armature`. No bone name ends in `_end`. | |
| 2 | The root bone's scale is 1.0. | In the Skeleton Tree select `root` and read its transform in the Details panel. | Scale 1, 1, 1. Not 100 and not 0.01. Please also note the rotation shown. | |
| 3 | A 1.8 m character measures 180 units. | Open `SK_TestMannequin`; the viewport's display info shows an approximate size. Or drag the mesh into a level next to a cube scaled to 1.8 on Z (a default cube is 100 units). | 180 units tall, about 186 wide (fingertip to fingertip). Feet on the floor at Z = 0. | |
| 4a | No twisted limbs: our own clip. | Open `A_TestMannequin_LimbSweep` and step through it next to the limb-sweep picture above. Peaks are at frames 10, 30, 50 and so on. | Every beat matches the picture and the table. Blue hand on the character's left, orange on its right. The chest plate faces the same way the toes point. | |
| 4b | One Epic animation plays on the mesh without twisted limbs. | The test skeleton is not Epic's, so this needs a retarget. Make an IK Rig for `SK_TestMannequin` and let it set up its chains automatically. Make an IK Retargeter from Epic's mannequin (the template has an IK Rig for it) to this one. Our rest pose is a T-pose and Epic's is an A-pose, so align the retarget pose first. Preview the template's run and jump. | Limbs are not twisted and do not cross. Report whether the automatic chain set-up recognised the bones or had to be done by hand. | |
| 5 | A root-motion clip moves the capsule the authored distance. | Open `A_TestMannequin_RootMotion300` and turn Enable Root Motion on. Make an Animation Montage from it. On a Character whose Animation Blueprint has Root Motion Mode set to Root Motion from Montages Only, print the actor's location, play the montage, and print the location again when it ends. Run it with Net Mode set to Play As Listen Server and again with Play As Client. | The actor ends 300 units (within 1) from where it started, in the direction it faces, in both net modes, with no snapping back on the client. | |

If point 4b needs hand work, that is information for the skeleton decision, not a failure of the export.

### If something fails

- A bone called `Armature` at the top, or a root scale of 100: check that the file is the one this tool wrote (`python3 Art/Characters/inspect_fbx.py FILE` passes) and which importer was used. Report the engine version and whether the project uses Interchange or the legacy FBX importer.
- The character is 1.8 or 18,000 units tall: Convert Scene Unit, or a file from another exporter.
- Colours on the wrong sides: an axis option in the import dialog. Report which.
- The capsule moves 0 units: Enable Root Motion on the sequence, or the Root Motion Mode of the Animation Blueprint.
- The capsule moves 300 units sideways or backwards: the character Blueprint's mesh rotation. Report the direction.

## Using the tools with a real rig

The mannequin's skeleton is keyed directly. A real character has a control rig (the handles an animator moves) on top of the skeleton that is exported. The export tool exports the skeleton, not the control rig. How the two meet depends on the rig tool, which the team has not chosen.

### Rigify with a game-rig step

Rigify is bundled with Blender. Its generated rig is an animation rig, and the plan warns that its deform bones hang off mechanism bones. This was confirmed here: a human Rigify rig generated in Blender 5.2.6 has 706 bones, 160 of them deform bones, and the arm and leg deform chains hang off `ORG-` bones whose top is not `root`. The validator refuses it with `root-not-deform`, `bone-outside-root` and `bone-broken-chain`, and says that it looks like a Rigify rig.

So a second armature is needed, the **game rig**: only the deform bones, in one unbroken hierarchy under a `root` bone, with game-style names, each bone following its Rigify bone through a Copy Transforms constraint. The add-on Game Rig Tools makes one; it can also be made by hand once. The mesh is skinned to the game rig, not to the Rigify rig. Then:

    PY Art/Characters/export_character.py -- --blend Hero.blend --armature GameRig --anim-object rig --out Art/Export/Characters/Hero

`--armature` names the game rig. `--anim-object` names the Rigify rig, because that is the object the animator's actions belong to. The tool plays each action on the Rigify rig, reads where the game rig's bones end up on every frame, and writes plain keys.

What was tested: a stand-in built in code, with a deform-only skeleton that follows a separate control armature through Copy Transforms and Copy Rotation constraints, exported and round-tripped. What was not tested: a real Rigify rig with a real game rig made by Game Rig Tools, because building that takes an artist. Things to watch when the team tries it: Rigify's limbs stretch by default (turn IK Stretch off; the validator reports scaled bones), Rigify splits each upper arm, forearm, thigh and shin into two deform bones (the game rig decides whether those become twist bones), and Rigify's bone names contain dots (the game rig renames them).

### Auto-Rig Pro

Auto-Rig Pro is a paid add-on with its own exporter, which builds a clean deform-only skeleton and has an Unreal preset. It was not available here and nothing below was tested.

- The simplest route is its own exporter. Set the armature name, units, frame rate and the "one action per file" options there once, save them as the team's preset, and check every file it writes with the inspector, which needs no manifest and no Blender:

      python3 Art/Characters/inspect_fbx.py path/to/exported/folder

  The inspector checks the unit, the scale of every node, the single `root` bone, what sits above it, leaf bones, name clashes, skin weights, and for animation files the take, its start, its length, one key per frame and bone scale. It cannot compare the file with the source rig, so it is a weaker check than the round trip.
- `validate_rig.py` is meant for a deform-only skeleton. Run on an Auto-Rig Pro control rig it will report the same kind of errors as on Rigify, for the same reason.
- If the team would rather have one exporter for every rig, the Rigify route above works for Auto-Rig Pro as well, given a deform-only skeleton that follows the rig.

### Route A, Epic's skeleton

If the team chooses Epic's mannequin skeleton, the skeleton has to be exported from Unreal and brought into Blender, and its bone names, hierarchy and orientations must never change. Nothing about that could be tried here, because Epic's skeleton only exists inside Unreal. The tools should serve as follows, and each point needs confirming:

- The export tool copies bone orientations exactly and tells Blender's exporter not to re-orient bones, so a skeleton that arrives intact should leave intact. The risk is on the way **in**: Blender's FBX importer can re-orient bones, and it brings a centimetre file in as an armature with scale 0.01, which the validator reports. Getting Epic's skeleton into Blender cleanly is a known piece of work that an add-on such as Auto-Rig Pro or Blender for Unreal Engine normally does.
- The acid test is simple: import Epic's mannequin into Blender, export it again with nothing changed, import that into Unreal against Epic's own Skeleton asset, and play an Epic animation on it. If Unreal accepts the file for that Skeleton and nothing twists, the route works.

### The other exporters the plan names

Blender for Unreal Engine, Send to Unreal and Auto-Rig Pro's exporter can all replace `export_character.py`. Whichever the team picks, `validate_rig.py --strict` before export and `inspect_fbx.py` after it still apply, and the mannequin with its three clips is a ready test case for any of them.

## What went wrong on the way

Recorded because the same mistakes are easy to make again.

- **Leftover poses.** The first version of the export tool assigned each action and sampled it. A channel with no keys in that action kept its value from the action played before, so the limb-sweep clip was exported with the pelvis 5 cm low (left over from the idle) and with the root 300 cm away (left over from the validator having just played the root-motion clip). The round-trip check did not see it, because the manifest was measured from the same wrong pose. The inspector did, because it looks at the file alone. The fix is described above; three tests now cover it, and the round-trip check gained a rule that the mannequin's sweep and root-motion clips must start in the rest pose. The lesson: a check that compares a file with its own source cannot see a mistake made in reading the source.
- **Clips that do not start at frame 0.** Blender's exporter writes key times as they are, so a clip authored on frames 10 to 40 started at one third of a second in the file. The tool now moves every clip to start at zero.
- **Unit Scale 0.01 is stored as 0.0099999998.** The rescale factor is rounded so a centimetre scene is not rescaled by 0.99999998.

## Open decisions

For the team, not for this track:

- [ ] **Skeleton route:** Epic's mannequin skeleton (route A) or an own skeleton with retargeting (route B). Point 4b of the checklist gives a first feel for route B.
- [ ] **Rig tool:** Auto-Rig Pro, or Rigify with a game-rig step. And with either: this export tool, or the rig tool's own exporter checked by the inspector.
- [ ] **Frame rate:** 30 or 60. The tools default to 30 and take `--fps 60`.
- [ ] **Rest pose** of the real character: T-pose or A-pose.
- [ ] **Bone influence limit** per vertex. The validator's 8 (error) and 4 (warning) are placeholders.
- [ ] **Bone names** for an own skeleton, including fingers, twist bones and inverse-kinematics helper bones. Freeze them before production animation.
- [ ] **Whether generated files are stored.** `Art/Export/` and `Art/Source/` are not in Git today; everything is rebuilt by script.
- [ ] **Whether the mannequin moves into the spike project** as its stand-in character once the checklist passes.

## Known limits of the tools

- Shape keys (morph targets) are not exported.
- Custom split normals were not tested.
- Materials are exported as named empty slots; textures are out of scope here.
- Bone scale is never exported.
- The tests use rigs built in code. No file made by an animator has been through the tools yet.
- Custom properties and their animation curves (for example a curve that drives a material) are not exported.

## Appendix: the full round-trip table

Produced by `roundtrip_check.py` on 25 December 2026 (Blender 5.2.6, test mannequin).

| Result | File | Check | Expected | Found |
| --- | --- | --- | --- | --- |
| pass | `SK_TestMannequin.fbx` | File unit (centimetres per unit) | 1 | 1 |
| pass | `SK_TestMannequin.fbx` | Written by (Unreal looks for 'Blender' to drop the Armature node) | starts with 'Blender' | Blender (stable FBX IO) |
| pass | `SK_TestMannequin.fbx` | Frame rate in the file | 30 | 30 |
| pass | `SK_TestMannequin.fbx` | Top-level skeleton node | one Null named 'Armature' | Null 'Armature' |
| pass | `SK_TestMannequin.fbx` | Bone count = deform bones in Blender | 23 | 23 |
| pass | `SK_TestMannequin.fbx` | Bone names (no leaf bones, none missing) | same 23 names | same names |
| pass | `SK_TestMannequin.fbx` | Bone hierarchy (root under Armature, every parent as in Blender) | as in Blender | as in Blender |
| pass | `SK_TestMannequin.fbx` | Root bone scale | 1, 1, 1 | 1, 1, 1 |
| pass | `SK_TestMannequin.fbx` | Scale of every node (Armature, mesh, all bones) | 1 everywhere | 1 everywhere |
| pass | `SK_TestMannequin.fbx` | Mesh nodes in the mesh file | 1 | 1 |
| pass | `SK_TestMannequin.fbx` | Animation in the mesh file | none | none |
| pass | `SK_TestMannequin.fbx` | Up axis of the file | +Y | +Y |
| pass | `SK_TestMannequin.fbx` | Character height in file units | 180 | 180 |
| pass | `SK_TestMannequin.fbx` | Character height in centimetres (file units x file unit) | 180 | 180 |
| pass | `SK_TestMannequin.fbx` | Lowest point of the mesh (feet on the ground plane) | 0 | 0 |
| pass | `SK_TestMannequin.fbx` | Triangles (everything triangulated) | 5320, no other polygons | 5320, 0 other polygons |
| pass | `SK_TestMannequin.fbx` | Skin: every cluster belongs to a bone | yes | yes |
| pass | `SK_TestMannequin.fbx` | Skin: vertices without weights | 0 | 0 |
| pass | `SK_TestMannequin.fbx` | Skin: weights of each vertex add up to 1 | off by < 0.001 | off by 0 at most |
| pass | `SK_TestMannequin.fbx` | Skin: most bones on one vertex | <= 8 | 1 |
| pass | `SK_TestMannequin.fbx` | Re-import: armature objects | 1 | 1 |
| pass | `SK_TestMannequin.fbx` | Re-import: bone count | 23 | 23 |
| pass | `SK_TestMannequin.fbx` | Re-import: top bone | root | root |
| pass | `SK_TestMannequin.fbx` | Re-import: rest position of every bone | within 0.02 cm of Blender source | worst 0 cm (spine_02) |
| pass | `SK_TestMannequin.fbx` | Re-import: character height | 180 cm | 180 cm |
| pass | `SK_TestMannequin.fbx` | Re-import: test mannequin is 180 cm tall | 180 cm | 180 cm |
| pass | `A_TestMannequin_LimbSweep.fbx` | File unit (centimetres per unit) | 1 | 1 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Written by (Unreal looks for 'Blender' to drop the Armature node) | starts with 'Blender' | Blender (stable FBX IO) |
| pass | `A_TestMannequin_LimbSweep.fbx` | Frame rate in the file | 30 | 30 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Top-level skeleton node | one Null named 'Armature' | Null 'Armature' |
| pass | `A_TestMannequin_LimbSweep.fbx` | Bone count = deform bones in Blender | 23 | 23 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Bone names (no leaf bones, none missing) | same 23 names | same names |
| pass | `A_TestMannequin_LimbSweep.fbx` | Bone hierarchy (root under Armature, every parent as in Blender) | as in Blender | as in Blender |
| pass | `A_TestMannequin_LimbSweep.fbx` | Root bone scale | 1, 1, 1 | 1, 1, 1 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Scale of every node (Armature, mesh, all bones) | 1 everywhere | 1 everywhere |
| pass | `A_TestMannequin_LimbSweep.fbx` | Mesh in the animation file | none | none |
| pass | `A_TestMannequin_LimbSweep.fbx` | Takes (actions) in the file | 1, named 'A_TestMannequin_LimbSweep' | 'A_TestMannequin_LimbSweep' |
| pass | `A_TestMannequin_LimbSweep.fbx` | Take start | 0 s | 0 s |
| pass | `A_TestMannequin_LimbSweep.fbx` | Take length | 8 s = 240 frames at 30 fps | 8 s = 240 frames |
| pass | `A_TestMannequin_LimbSweep.fbx` | Keys on the root bone (one per frame, no key removed) | 241 | 241 |
| pass | `A_TestMannequin_LimbSweep.fbx` | First key of the root bone (the file's clock starts at 0) | 0 s | 0 s |
| pass | `A_TestMannequin_LimbSweep.fbx` | Key spacing | 1/30 s | 1/30 s, worst error 2.17e-11 s |
| pass | `A_TestMannequin_LimbSweep.fbx` | Root bone travel in file units | 0 | 0 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Bone scale keys | all exactly 1 | largest deviation 0 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Animation on the Armature node itself | none | none |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: armature objects | 1 | 1 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: bone count | 23 | 23 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: top bone | root | root |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: action on the armature | 1 | 1 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: frame range (the file starts its clock at 0) | 0 to 240 | 0 to 240 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: scene frame rate after import | 30 | 30 |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: every bone at the first, middle and last frame | within 0.02 cm of Blender source | worst 0.0001 cm (head at frame 240) |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: root bone travel | 0 cm | 0 cm |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: first frame is the rest pose (nothing left over from another clip) | within 0.02 cm of the rest pose | worst 0.0001 cm (head) |
| pass | `A_TestMannequin_LimbSweep.fbx` | Re-import: limb sweep: bone directions at the peak of all 12 beats | within 0.5 degrees of the authored angles | worst 0.0198 degrees (hand_r Y at WristsUp) |
| pass | `A_TestMannequin_ReadyIdle.fbx` | File unit (centimetres per unit) | 1 | 1 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Written by (Unreal looks for 'Blender' to drop the Armature node) | starts with 'Blender' | Blender (stable FBX IO) |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Frame rate in the file | 30 | 30 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Top-level skeleton node | one Null named 'Armature' | Null 'Armature' |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Bone count = deform bones in Blender | 23 | 23 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Bone names (no leaf bones, none missing) | same 23 names | same names |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Bone hierarchy (root under Armature, every parent as in Blender) | as in Blender | as in Blender |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Root bone scale | 1, 1, 1 | 1, 1, 1 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Scale of every node (Armature, mesh, all bones) | 1 everywhere | 1 everywhere |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Mesh in the animation file | none | none |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Takes (actions) in the file | 1, named 'A_TestMannequin_ReadyIdle' | 'A_TestMannequin_ReadyIdle' |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Take start | 0 s | 0 s |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Take length | 2 s = 60 frames at 30 fps | 2 s = 60 frames |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Keys on the root bone (one per frame, no key removed) | 61 | 61 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | First key of the root bone (the file's clock starts at 0) | 0 s | 0 s |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Key spacing | 1/30 s | 1/30 s, worst error 2.17e-11 s |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Root bone travel in file units | 0 | 0 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Bone scale keys | all exactly 1 | largest deviation 0 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Animation on the Armature node itself | none | none |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: armature objects | 1 | 1 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: bone count | 23 | 23 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: top bone | root | root |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: action on the armature | 1 | 1 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: frame range (the file starts its clock at 0) | 0 to 60 | 0 to 60 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: scene frame rate after import | 30 | 30 |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: every bone at the first, middle and last frame | within 0.02 cm of Blender source | worst 0.0001 cm (spine_03 at frame 60) |
| pass | `A_TestMannequin_ReadyIdle.fbx` | Re-import: root bone travel | 0 cm | 0 cm |
| pass | `A_TestMannequin_RootMotion300.fbx` | File unit (centimetres per unit) | 1 | 1 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Written by (Unreal looks for 'Blender' to drop the Armature node) | starts with 'Blender' | Blender (stable FBX IO) |
| pass | `A_TestMannequin_RootMotion300.fbx` | Frame rate in the file | 30 | 30 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Top-level skeleton node | one Null named 'Armature' | Null 'Armature' |
| pass | `A_TestMannequin_RootMotion300.fbx` | Bone count = deform bones in Blender | 23 | 23 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Bone names (no leaf bones, none missing) | same 23 names | same names |
| pass | `A_TestMannequin_RootMotion300.fbx` | Bone hierarchy (root under Armature, every parent as in Blender) | as in Blender | as in Blender |
| pass | `A_TestMannequin_RootMotion300.fbx` | Root bone scale | 1, 1, 1 | 1, 1, 1 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Scale of every node (Armature, mesh, all bones) | 1 everywhere | 1 everywhere |
| pass | `A_TestMannequin_RootMotion300.fbx` | Mesh in the animation file | none | none |
| pass | `A_TestMannequin_RootMotion300.fbx` | Takes (actions) in the file | 1, named 'A_TestMannequin_RootMotion300' | 'A_TestMannequin_RootMotion300' |
| pass | `A_TestMannequin_RootMotion300.fbx` | Take start | 0 s | 0 s |
| pass | `A_TestMannequin_RootMotion300.fbx` | Take length | 1 s = 30 frames at 30 fps | 1 s = 30 frames |
| pass | `A_TestMannequin_RootMotion300.fbx` | Keys on the root bone (one per frame, no key removed) | 31 | 31 |
| pass | `A_TestMannequin_RootMotion300.fbx` | First key of the root bone (the file's clock starts at 0) | 0 s | 0 s |
| pass | `A_TestMannequin_RootMotion300.fbx` | Key spacing | 1/30 s | 1/30 s, worst error 2.17e-11 s |
| pass | `A_TestMannequin_RootMotion300.fbx` | Root bone travel in file units | 300 | 300 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Bone scale keys | all exactly 1 | largest deviation 0 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Animation on the Armature node itself | none | none |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: armature objects | 1 | 1 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: bone count | 23 | 23 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: top bone | root | root |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: action on the armature | 1 | 1 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: frame range (the file starts its clock at 0) | 0 to 30 | 0 to 30 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: scene frame rate after import | 30 | 30 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: every bone at the first, middle and last frame | within 0.02 cm of Blender source | worst 0.0001 cm (hand_r at frame 30) |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: root bone travel | 300 cm | 300 cm |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: root travels exactly 300 cm, straight ahead (Blender -Y, Unreal +Y) | 0, -300, 0 | 0, -300, 0 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: root is half-way at the middle frame (constant speed) | 0, -150, 0 | 0, -150, 0 |
| pass | `A_TestMannequin_RootMotion300.fbx` | Re-import: first frame is the rest pose (nothing left over from another clip) | within 0.02 cm of the rest pose | worst 0.0001 cm (head) |
| pass | `(all)` | Test skeleton bone count | 23 | 23 |

113 checks, 113 passed, 0 failed.
