# Free (CC0) library animation: how much of the shared set could start from it

Written on 25 December 2026 by a cloud session. The question came from the build plan: the schedule only holds if the shared animation set (the 35 to 45 clips every character needs before any element exists) starts from licensed or retargeted animation and is replaced gradually. This document looks at one free source for that: the animation libraries published by Quaternius.

## In short

- **The library exists, is large, and its pages say CC0.** Quaternius publishes two "Universal Animation Library" packs: 126 and 134 named clips on one shared humanoid rig, each with a free part and a paid full version. CC0 is a public-domain dedication: anyone may use, change and ship the material, with no credit required.
- **Nothing could be downloaded from this cloud session.** The packs are not stored on quaternius.com. The download buttons lead to itch.io (the recent packs) or Google Drive (the older ones), and neither can be reached from here. So **the inventory of the real files could not be run**: the skeleton (bone count, names, root bone, scale, height), clip lengths, frame rates, root motion and triangle counts are all unmeasured. A person has to download two free zip files first; the commands to do the rest are ready and tested.
- **Coverage, judged from clip names only.** Against a strict list of 32 needed clips: with the full (paid) libraries, 17 have a clip named for that purpose, 12 have a rough stand-in and 3 have nothing. With the free parts alone: 7, 12 and 13. Nobody has watched the motion yet, so these counts can only go down.
- **What the library does not have is the game's defence set.** There is no unarmed guard, no blocked-hit reaction, no parry, no back dash, no hit from behind. Those have to be made by the animator whatever is decided here.
- **Recommendation:** treat the library as a good candidate for placeholder locomotion, jumps and hit reactions, and take one hour to prove it before relying on it: a person downloads the two free parts, runs the inventory and the contact sheet, and sends one clip through the Unreal round-trip test. Buy the full versions (about 25 to 30 US dollars in total) only after that passes.

![Coverage chart](previews/animlib/animlib_coverage_chart.png)

## What was checked, and how

| Checked | How |
| --- | --- |
| What packs exist, their formats, licence and download link | All 84 pack pages on quaternius.com were fetched and read on 25 December 2026, plus the site's licence page and FAQ |
| The clip names of both libraries | Read from the author's own name-and-tag list inside the animation viewer on quaternius.com (`Art/AnimLibrary/read_published_clip_list.py`), and compared by eye with the clip lists printed on the pack pages' images |
| Which clips are free | The author's "standard" and "free" tags in that list; the count for the second library (42) matches the number printed on its pack page |
| Prices | Read from the price images on the pack pages |
| That the inventory and contact-sheet scripts work | Run on a generated test character with known contents: 15 of 15 checks pass (`Art/AnimLibrary/selftest.py`), and the rendered sheet was looked at |
| That a hand-downloaded zip can be registered | A dummy zip was pinned with the asset tools into scratch folders: manifest item, ledger row and unpacking all came out right |

Not checked, because it needs the files or Unreal Engine: everything listed under "What could not be verified" at the end.

One boundary was kept on purpose. The animation viewer on quaternius.com is a small web program whose data file contains both libraries in full, including the paid parts. Only the list of names and tags was read from it. No animation or model was extracted, converted or kept, because that would be a way around the download step that the author put on itch.io.

## What Quaternius offers

Quaternius is one artist who publishes low-poly game art packs. The site's FAQ says the packs are "handmade by a human using Blender" with no AI use. The full table is `Art/AnimLibrary/quaternius_packs.csv`; the packs that matter for a humanoid arena fighter are these.

| Pack | Released | What it contains (as published) | Formats | Licence on its page | Download comes from | Free part | Paid part |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) | March 2025 | A mannequin and "120+" animations (126 names in the viewer): locomotion in 8 directions, sprint, crouch, crawl, swim, jump, dodge, roll, hits, deaths, punches, sword, pistol, two spell-casting sets, emotes | FBX, GLB; Blender file in the paid Source version | CC0 | itch.io | "Standard": 44 clips | "Pro" 9.99 US dollars (all clips); "Source" 14.99 (all clips and the rigged Blender file) |
| [Universal Animation Library 2](https://quaternius.com/packs/universalanimationlibrary2.html) | January 2026 | "130+" animations (134 names) on the same rig: sword and melee chains split into hits and recoveries, block, shield, knockback, a "lifted into the air" set, double jump, kip-up, slide, wall run, zombie walks, farming, fishing | FBX, GLB; Blender file in Source | CC0 | itch.io | "Standard": 42 clips | "Source" 14.99 US dollars |
| [Universal Base Characters](https://quaternius.com/packs/universalbasecharacters.html) | August 2025 | 6 unclothed bodies in three proportions, 20 hairstyles, "Average 13k triangle count", same rig, "Compatible with the Universal Animation Library" | FBX, OBJ, glTF, Blender | CC0 | itch.io | 2 bodies, 5 hairstyles | "Source" 19.99 US dollars, includes an Unreal Engine 5.4.4 project |
| [Modular Character Outfits - Fantasy](https://quaternius.com/packs/modularcharacteroutfitsfantasy.html) | November 2025 | 12 outfits in 62 parts for the base characters | FBX, OBJ, glTF, Blender | CC0 | itch.io | 2 outfits | "Source" 19.99 US dollars |
| [Characters - Fantasy Races](https://quaternius.com/packs/charactersfantasyraces.html) | November 2026 | 12 player models on the same rig | FBX, OBJ, glTF, Blender | **QAL, not CC0** | itch.io | part | "Source" 19.99 US dollars |
| Older character packs (Ultimate Modular Men and Women, Ultimate Animated Character, RPG Character, Animated Men and Women) | 2019 to 2022 | Blocky characters with about 24 general clips each, on older rigs | FBX, OBJ, Blender | CC0 | Google Drive | whole pack | none |

Only the two animation libraries are worth the team's time. The base characters are useful as a second body to test the "universal rig" claim on. The costume packs are fantasy-themed and the game's identity is undecided, so they are left out. The older packs are superseded.

### Is there an Unreal-ready or mannequin-compatible version?

The pages say, for both libraries: "created using a universal humanoid rig, which is compatible with Unreal Engine, Godot and Unity, ready for retargeting", "Custom exported versions that work perfectly and were tested in Godot, Unity and Unreal Engine", "Two exported versions, one with full Root Motion and one with Root Motion disabled", and for the paid Source version "Works on any version of Godot and Unity, on Unreal Engine anything over 5".

So there is an export meant for Unreal. What the pages do **not** say is that the skeleton is Epic's mannequin skeleton. "Ready for retargeting" suggests it is a different skeleton that Unreal can retarget from. Which of the two it is decides how much work route A is (see below), and only the files can answer it.

### Licence, in the author's words

Read on 25 December 2026.

- On each of the two library pages, in the details panel: "License CC0", linked to `https://creativecommons.org/publicdomain/zero/1.0/`. In the feature list: **"Free to use in personal, educational and commercial projects. (CC0 License)"**.
- On the second library's "Standard" image: "42 completely free animations. Can be used in personal, educational and commercial projects. CC0".
- In the FAQ (`https://quaternius.com/faq.html`): "Each kit's license is listed in the details panel on the right of its page, and it's also included as a .txt file in the download." and "each kit uses either CC0 or the QAL License. The only difference is that QAL does not allow direct reselling."
- The QAL (`https://quaternius.com/license.html`, "Quaternius Asset License (QAL) v1.0, Last updated: 8/28/2026") is the author's own licence for new packs. Its summary: "You just can't resell or redistribute the assets themselves as assets." It is not CC0, and this project's asset rules allow CC0 only. Two packs use it today: Characters - Fantasy Races and Bestiary - Dungeon Monsters Kit. Of the 84 packs, the other 82 are marked CC0.

The paid versions are sold on pages that state CC0 for the whole kit. That the paid download carries the same licence should be confirmed from the licence text file inside it before anything from it is used.

### Where the downloads really are

None of the 84 pack pages links to a file on quaternius.com. Thirteen pages, including every pack in the table above except the older ones, open an itch.io purchase window ("Choose a free or paid version"); 71 link to a shared Google Drive folder. A cloud session can reach quaternius.com but not itch.io or Google Drive, and the instruction for this work was not to go around that. So:

**A person needs to download these, in a web browser:**

| File | Page | Cost |
| --- | --- | --- |
| Universal Animation Library, Standard | <https://quaternius.itch.io/universal-animation-library> (described at <https://quaternius.com/packs/universalanimationlibrary.html>) | free |
| Universal Animation Library 2, Standard | <https://quaternius.itch.io/universal-animation-library-2> (described at <https://quaternius.com/packs/universalanimationlibrary2.html>) | free |
| Optional: Universal Base Characters, Standard | <https://quaternius.itch.io/universal-base-characters> | free |

Whether itch.io asks for an account or an e-mail address for the free version was not seen. The steps after downloading are in `Art/AnimLibrary/README.md`.

`Art/ThirdParty/manifests/quaternius.json` is therefore empty (its note says why), `docs/legal/ledger/quaternius.csv` has only its header line, and the three files above are described in `Art/AnimLibrary/candidates/quaternius.json` so that the asset tools can register them the moment they exist.

## Coverage of the shared set

The plan lists the shared set in one sentence. Read strictly, it comes to 32 clips; the plan's figure of 35 to 45 leaves room for variants such as diagonal strafes, starts and stops. Each needed clip was matched against the published names and tags of both libraries.

- **good** means the library has a clip named and tagged for exactly this purpose.
- **usable placeholder** means the right kind of body motion with wrong details (a weapon in the hand, a roll where a dash is wanted), good enough for a grey-box build.
- **none** means nothing fits. Attacks were never counted as defence, and a death fall was not counted as a hit reaction.

| | Needed | Good | Usable placeholder | None |
| --- | --- | --- | --- | --- |
| Full libraries (free and paid parts) | 32 | 17 | 12 | 3 |
| Free downloads only | 32 | 7 | 12 | 13 |

| # | Needed clip | Full libraries | Clips | Free only | Clips |
| --- | --- | --- | --- | --- | --- |
| 1 | Idle in a combat-ready stance | usable placeholder | `Idle` | usable placeholder | `Idle` |
| 2 | Strafe forward | good | `Jog_Fwd` | good | `Jog_Fwd` |
| 3 | Strafe backward | good | `Jog_Bwd` (paid) | **none** | - |
| 4 | Strafe left | good | `Jog_Left` (paid) | **none** | - |
| 5 | Strafe right | good | `Jog_Right` (paid) | **none** | - |
| 6 | Jump take-off | good | `Jump_Start` | good | `Jump_Start` |
| 7 | Double jump | good | `DoubleJump` (paid) | usable placeholder | `Jump_Start` |
| 8 | Fall loop | good | `Jump` | good | `Jump` |
| 9 | Land | good | `Jump_Land` | good | `Jump_Land` |
| 10 | Dash forward | usable placeholder | `Roll`, `Slide_Start`, `Slide` | usable placeholder | `Roll`, `Slide_Start`, `Slide` |
| 11 | Dash backward | **none** | - | **none** | - |
| 12 | Dash left | good | `Dodge_Left` (paid) | **none** | - |
| 13 | Dash right | good | `Dodge_Right` (paid) | **none** | - |
| 14 | Guard (held) | usable placeholder | `Idle_Shield` | usable placeholder | `Idle_Shield` |
| 15 | Guard-hit (a blocked hit) | **none** | - | **none** | - |
| 16 | Parry | usable placeholder | `Sword_Block` | usable placeholder | `Sword_Block` |
| 17 | Flinch from the front | good | `Hit_Chest`, `Hit_Head` | good | `Hit_Chest`, `Hit_Head` |
| 18 | Flinch from behind | **none** | - | **none** | - |
| 19 | Flinch from the left | good | `Hit_Shoulder_L` (paid) | **none** | - |
| 20 | Flinch from the right | good | `Hit_Shoulder_R` (paid) | **none** | - |
| 21 | Heavy reaction: knocked back | good | `Hit_Knockback` | good | `Hit_Knockback` |
| 22 | Heavy reaction: second kind (crumple or spin) | usable placeholder | `Hit_Stomach` (paid) | **none** | - |
| 23 | Launched loop (helpless in the air) | usable placeholder | `LiftAir_Fall`, `LiftAir_Idle` (paid) | **none** | - |
| 24 | Knockdown (fall to the ground) | usable placeholder | `LiftAir_Fall_Impact` (paid) | usable placeholder | `Death01` |
| 25 | Get-up | good | `KipUp` (paid) | usable placeholder | `LayToIdle` |
| 26 | Knockout | good | `Death01`, `Death02` | good | `Death01` |
| 27 | Aim pose up | usable placeholder | `Pistol_Aim_Up` | usable placeholder | `Pistol_Aim_Up` |
| 28 | Aim pose level | usable placeholder | `Pistol_Aim_Neutral`, `Spell_Simple_Idle` | usable placeholder | `Pistol_Aim_Neutral`, `Spell_Simple_Idle` |
| 29 | Aim pose down | usable placeholder | `Pistol_Aim_Down` | usable placeholder | `Pistol_Aim_Down` |
| 30 | Select (character select) | usable placeholder | `Idle_FoldArms`, `Yes` | usable placeholder | `Idle_FoldArms`, `Yes` |
| 31 | Win | good | `Celebration` (paid) | usable placeholder | `Dance` |
| 32 | Lose | usable placeholder | `Crying`, `Idle_Tired` (paid) | **none** | - |

The reason for every rating is in the last column of `Art/AnimLibrary/coverage_shared_set.csv`.

What the totals mean:

- **Locomotion and jumping are covered by name**, but the backward and sideways jogs are in the paid part. With the free part alone there is only a forward jog, so strafing would need Epic's sample animations (as the plan already suggests) or the purchase.
- **Hit reactions are half covered.** Front, left, right and a knockback exist; a hit from behind does not.
- **Defence is the hole.** The only guard-like clips hold a shield or a sword. There is no blocked-hit reaction and no parry. These are also the clips whose timing the combat design depends on most, so they were always going to be hand-made early.
- **The launch and knockdown chain is uncertain.** The second library's "lifted into the air" clips were made for a character held in the air, not thrown on an arc, and whether the get-up starts from the pose the knockdown ends in is unknown.
- **Aim poses are stand-ins only.** They hold a pistol.

## How the files would enter the pipeline

The team has not chosen its skeleton route yet. The library clips are on the library's own skeleton, so on either route they pass through Unreal's IK Retargeter once. (The IK Retargeter copies motion from one skeleton to another by matching chains of bones, such as "left arm", instead of single bones.)

**Route A, Epic's mannequin skeleton.**
1. Import the library's own mannequin FBX into Unreal as its own skeletal mesh. This creates a skeleton asset for the library.
2. Import the wanted library clips against that skeleton.
3. Make an IK Rig for the library skeleton. Unreal can set one up automatically for skeletons whose bone names it recognises; whether it recognises this one is unknown.
4. Retarget onto Epic's skeleton (which already has an IK Rig) and export the result as new animation assets on Epic's skeleton.
5. If the inventory shows that the library skeleton has the same bone names and hierarchy as Epic's, steps 3 and 4 may be unnecessary. Do not assume it: equal names with a different rest pose give twisted limbs.

**Route B, an own skeleton.**
1. Steps 1 to 3 as above.
2. Retarget onto the project's skeleton and export as new assets. The project's skeleton needs its own IK Rig, which route B requires anyway to bring Epic's animations across.
3. An alternative that stays in Blender: import the library file into Blender, constrain the project's rig to it, bake, and export with `Art/Characters/export_character.py`. This keeps one export path but costs a retargeting set-up in Blender.

The library does not favour either route. It adds one skeleton and one IK Rig to the project on both.

On both routes, two rules keep the placeholders cheap to replace:

- **Bake every placeholder onto the project's skeleton and give it the project's name** (`A_Shared_JogFwd`, not the library's name). Animation Blueprints and montages then never refer to a library asset, and a replacement clip is a drop-in with the same name.
- **Use the in-place versions.** The plan drives dash, knockback and jump distance from move data. In the published list, 21 clip names end in `_RM` (root motion, meaning the clip itself moves the character). Nine of them are twins of an in-place clip with the same name, among them the roll, both dodges and the knockback: take the twin without `_RM`. The other twelve exist only with root motion (climbs, vaults, weapon dashes, 180-degree turns) and are not needed for the shared set. The pack pages also speak of "two exported versions, one with full Root Motion and one with Root Motion disabled"; how that relates to the `_RM` names is one more thing the files will show.

## Round-trip risks

Each of these is a column in the inventory, so the first run on the real files answers it.

| Risk | Why it matters | What the inventory reports | State today |
| --- | --- | --- | --- |
| **Root bone** | Unreal takes root motion only from one real root bone at the origin. A clip whose hips travel while the root stays still will slide or snap back. | `root_bones`, `root_at_origin`, and per clip `travel`: in place, root motion, or "hips move, root bone does not" | Unknown. The `_RM` names suggest a root bone that carries the motion. |
| **Scale** | A file written in metres with a scale-100 node above the skeleton is the usual cause of a root bone with scale 100, or a character 1.8 units tall. | `rest_height_m`, `height_in_unreal_units_at_100_per_m`, `fbx_unit_scale_factor`, `nodes_above_root_joint`, and a warning | Unknown, and may differ between the FBX and the GLB of the same pack. |
| **Naming** | Unreal changes some characters in bone names (a dot becomes an underscore). Two bones that then share a name break the import. Left and right naming decides whether mirroring works. | `naming_style`, `names_unreal_would_change`, per bone `name_in_unreal` | Unknown. The page's screenshot of the paid Blender file shows control bones named like `thigh_ik.L`; the exported skeleton may differ. |
| **Match with Epic's skeleton** | Decides whether route A needs a retarget at all. | `ue5_mannequin_match` and `unreal_auto_template`, when the script is given `IKRigAutoCharacterizer.cpp` from the team's engine install | Unknown. |
| **Frame rate** | glTF files store times in seconds and no frame rate; FBX files store one. Importing into a 24 frames-per-second Blender scene resamples the keys. The project works at 30 or 60. | `file_fps` and how it was found, `keys_on_whole_frames` | Unknown. |
| **Rest pose** | Retargeting compares rest poses. A T-pose source and an A-pose target need a retarget pose, or the arms sit wrong in every clip. | `rest_width_x_m` against height shows T-pose or A-pose | Unknown. The base characters are shown in a T-pose on their pack page. |
| **Loops** | A loop whose last frame repeats the first hitches once per cycle. | `first_and_last_pose_match`, `frames` | Unknown. |

`Art/Characters/inspect_fbx.py` can be pointed at the library's FBX files as a second opinion on unit, scale and root.

Nothing here can show how a clip looks after retargeting in Unreal. That is step 4 of the checklist below.

## What replacing them later costs

- **Animator time.** At the plan's rate of two to four finished clips a week, replacing 32 to 45 clips is roughly 8 to 22 animator-weeks, spread over the project. That is the plan's own estimate for a hand-made shared set; the library does not reduce it, it only moves it later.
- **Engineering time** is small if the two rules above were followed: same asset names, same skeleton, motion driven from data. It is large if montages, notifies or blend spaces were tuned to a placeholder's exact length. Keep timing in the move table, not in the clip.
- **Order of replacement.** The first to go should be the idle and the strafe set, because every attack must start and end near one shared combat-ready pose and the library's relaxed idle is not that pose. Reactions and falls can stay longest.
- **Style.** The library is one artist's general-purpose motion. Next to hand-keyed attacks with strong anticipation it will look soft. That is acceptable in a prototype and not in a vertical slice.
- **Lock-in.** None. CC0 material carries no obligation, and nothing of the library needs to remain in the shipped game.

## Does it fit the plan's rules on where motion may come from?

The plan allows hand keyframing, capture of the team's own performers, Mixamo for placeholders, and Epic's samples and Fab packs after reading their licences. It forbids taking motion from another game or from film, and asks for a provenance sheet: source, tool, performer and licence for every clip.

- **Licensed for this use:** yes, by the pack pages' CC0 statement. This is a wider permission than Mixamo's (whose files may not be redistributed) and than Epic's samples (Unreal Engine projects only).
- **Not taken from another game:** the library is the author's own published work, and the FAQ says it is hand-made. That is the author's statement; it cannot be checked independently.
- **Provenance sheet entry** for each clip used: source "Quaternius, Universal Animation Library (1 or 2), Standard or Source version, clip name"; tool "author's Blender rig, retargeted in Unreal Engine by (name)"; performer "none, keyframed by the author according to the site's FAQ"; licence "CC0-1.0, read on (date) at (page)"; plus the sha256 of the downloaded zip from the ledger.
- **One precaution.** Four clips in the second library (`NinjaJump_Start`, `NinjaJump_Idle`, `NinjaJump_Land`, `NinjaJump_Double`) carry an author's tag naming a well-known comic-book character. A pose that reads as that character's signature has no place in an original game, so leave those four out. They are not used in the coverage table.
- **Licence drift.** The author introduced a second, non-CC0 licence in August 2026 for new packs. The two libraries are still CC0 today. Keep the downloaded zip, its licence text file and its fingerprint, which the ledger records, as proof of the terms at the time of download.

## Recommendation

1. **Do the one-hour proof first** (steps below). Until someone has watched the clips and seen one play in Unreal, the library is a promising list of names, not an asset.
2. **If the proof passes, use the library for:** jump, fall and land, the forward jog, hit reactions from the front and sides, knockback, knockout, and as a stand-in for the forward dash, get-up and win. That is where it is strongest.
3. **Decide strafing separately.** Backward and sideways jogs need either the paid version of the first library or Epic's sample animations, which the plan already names. If the team buys, buy both full versions together; side dodges, side flinches, the double jump and the kip-up come with them.
4. **Have the animator make the defence set by hand from the start:** combat-ready idle, guard, guard-hit, parry, back dash, hit from behind. The library has none of them, and the combat design depends on their timing.
5. **Do not let the library choose the skeleton route.** It costs the same on both.
6. **Plan as if roughly half of the shared set can start from the library,** not all of it: 17 of 32 by name with the paid parts, 7 of 32 without. The plan's milestone lengths assumed the whole shared set starts from existing animation; the defence clips are extra hand work in the prototype phase.

### The one-hour proof, for a person on the team

1. Download the two free "Standard" zip files from the itch.io pages above. Do not rename what is inside them.
2. Register them and run the survey scripts (exact commands in `Art/AnimLibrary/README.md`). This fills the manifest and the ledger, writes the five inventory CSV files, and renders the contact sheets.
3. Look at the contact sheets. Is the motion quality acceptable for a prototype? Does the mannequin stand about 1.8 m tall?
4. In Unreal 5.9, in the spike project: import the library's mannequin and one in-place clip (`Jog_Fwd`) and one root-motion clip (`Roll_RM`). Check four of the plan's round-trip points: the bone count matches the inventory; the root bone's scale is 1.0; the mannequin measures about 180 units; the root-motion clip moves the capsule by the distance in the inventory's `root_path_m` column. Then retarget `Jog_Fwd` onto the character the spike uses and check for twisted limbs.
5. Open the licence text file inside each zip and compare it with the CC0 statement quoted above. Record any difference in the ledger.
6. Report the results; only then decide on the purchase.

## What could not be verified

- Anything inside the files: bone count, bone names, hierarchy depth, root bone, scale, height, rest pose, triangle counts, clip lengths, frame rates, which clips really travel, whether loops close.
- Whether the skeleton matches Epic's mannequin skeleton, and whether Unreal's automatic IK Rig set-up recognises it.
- The look and quality of any clip. Every coverage rating is from a name and a few tags.
- Whether the clips play correctly on the Universal Base Characters or on any other body.
- Whether the free "Standard" zip contains exactly the clips tagged free in the viewer's list. The first library's page image lists them slightly differently (for example it names the jump as start, loop and land where the list has `Jump_Start`, `Jump` and `Jump_Land`).
- Whether itch.io asks for an account, an e-mail address or a minimum payment for the free version, and the current prices on itch.io itself. The prices above are the ones shown on quaternius.com.
- That the paid versions carry the same CC0 text inside the download.
- The author's statement that the animation is hand-made.
- Anything in Unreal Engine: import, retargeting, root motion on the capsule, blend-space quality.

## Files

| File | What it is |
| --- | --- |
| `Art/AnimLibrary/README.md` | The commands |
| `Art/AnimLibrary/quaternius_packs.csv` | The pack survey: contents, formats, licence sentence, download host |
| `Art/AnimLibrary/published_clips.csv` | 260 clip names with the author's tags, free or paid, root-motion twins |
| `Art/AnimLibrary/coverage_shared_set.csv`, `coverage_totals.csv` | The coverage table and its totals |
| `Art/AnimLibrary/contact_sheet_clips.csv` | The 24 clips the contact sheet will show, most important first |
| `Art/AnimLibrary/candidates/quaternius.json` | The files a person must download, ready for the asset tools |
| `Art/ThirdParty/manifests/quaternius.json`, `docs/legal/ledger/quaternius.csv` | Empty until the files are pinned |
| `docs/art/previews/animlib/animlib_coverage_chart.png` | The coverage chart above |
| `docs/art/previews/animlib/animlib_tool_selftest_sheet_01.jpg` | What a contact sheet looks like, rendered from a generated block figure. It is **not** the library's art or motion. |
