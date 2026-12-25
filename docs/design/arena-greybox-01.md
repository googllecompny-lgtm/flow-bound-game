# Arena grey-box 01: the first 1v1 arena

Written on 25 December 2026. Working name of the arena: `Arena_Greybox_01`.

A grey-box is a level made of plain blocks, used to test a layout before any real art exists. This document explains how the first arena was sized from the character's movement numbers, why each part is where it is, what was checked, and what to look for when the team plays it.

The arena is identity-neutral on purpose. The game's setting, elements and style are not decided, so there is no theme here: greys for height, and one orange and one blue marker colour to tell the two sides apart. The layout is this project's own. It was worked out from the numbers below and from the plan's request for "small, readable, mostly symmetrical maps"; no existing game's arena was used as a model. The team should still apply the plan's one-game test to it at the next milestone review.

**Status.** The layout exists as data, passes its checker, and has been built and drawn in Blender. It has not been played. Nothing in this document has been confirmed inside Unreal Engine; the numbers are a model of the engine's movement, not a measurement.

The tools and the file formats are described in [Art/Arena/README.md](../../Art/Arena/README.md).

## The arena at a glance

![Overview of the arena from above and to one side](../art/previews/arena/arena_greybox_01_overview.jpg)

![Map of the arena from above with a 4 m grid](../art/previews/arena/arena_greybox_01_topdown.jpg)

![What the player at spawn A sees](../art/previews/arena/arena_greybox_01_spawn_view.jpg)

![The ten kit pieces with a 180 cm figure](../art/previews/arena/arena_kit_sheet.jpg)

![The collision hulls of the kit pieces](../art/previews/arena/arena_kit_hulls.jpg)

In words: a rectangular floor of 48 m by 28 m inside an 8 m wall. The two players start 40 m apart on the long axis, facing each other. A tall slab in the middle hides them from each other. Each player has, on the right, a low terrace along the wall that ends in a tall tower, and on the left, an open yard with one round pillar and two low walls. A low wall stands 7 m in front of each start point. Side B is side A turned half a turn about the centre.

## Movement metrics

These are the starting values in the learning spike on 25 December 2026 (`SpikeCharacter.cpp`, `SpikeAttributeSet.cpp`, `SpikeMoves.csv`). They will be tuned. All arena tools read them from one file, `Art/Arena/movement_metrics.json`; `sync_metrics.py --check` compared its 33 numbers with the spike's source and found them all the same.

The capsule is the invisible pill shape Unreal uses for a character's collision. The muzzle is the point a shot leaves from.

The model: a jump is a plain arc. The character leaves the ground at the jump speed v and gravity g pulls it back. A second jump in the air sets the upward speed to v again. Walking off a ledge uses up the first jump. A shot flies at constant speed and, for the heavy shot, drops under a quarter of normal gravity.

| Quantity | Formula | Result |
| --- | --- | --- |
| Character capsule | 2 x radius 38; 2 x half-height 92 | 76 cm wide, 184 cm tall |
| Walking speed | MoveSpeed attribute | 620 cm/s (6.2 m/s) |
| Gravity on the character | g = 980 x GravityScale 2 | 1960 cm/s^2 |
| Single jump: height | h1 = v^2 / (2 g) = 760^2 / (2 x 1960) | 147.3 cm |
| Single jump: time up | t_up = v / g = 760 / 1960 | 0.388 s |
| Single jump: air time on flat ground | t_air = 2 v / g | 0.776 s |
| Double jump: highest point | h2 = 2 x h1 (second jump at the top of the first) | 294.7 cm |
| Longest flat single jump | d = speed x t_air = 620 x 0.776 | 481 cm |
| Longest flat double jump | d = speed x 4 v / g (second jump just before landing) | 962 cm |
| Flat double jump through the highest point | d = speed x (2 + sqrt 2) v / g (second jump at the top) | 821 cm |
| Dash | DashDistance in DashDuration: 520 cm in 0.20 s | 520 cm at 2600 cm/s; 4 per full energy bar |
| Camera when looking level | 330 cm behind, 55 cm right, half-height 92 + 62 up | eye 154 cm above the floor |
| Height a shot leaves from | half-height 92 + MuzzleUp 38 | 130 cm above the floor |
| LightShot: time to cross | t = d / 5200 | 5 m: 0.10 s, 10 m: 0.19 s, 20 m: 0.38 s, 40 m: 0.77 s |
| LightShot: range and life | life = MaxRange / speed = 6000 / 5200 | 60 m in 1.15 s |
| HeavyShot: time to cross | t = d / 3400 | 5 m: 0.15 s, 10 m: 0.29 s, 20 m: 0.59 s, 40 m: 1.18 s |
| HeavyShot: range and life | life = MaxRange / speed = 5000 / 3400 | 50 m in 1.47 s |
| HeavyShot: drop when fired level | drop = g_p (d / speed)^2 / 2, g_p = 980 x 0.25 = 245 cm/s^2 | 5 m: 3 cm, 10 m: 11 cm, 20 m: 42 cm, 40 m: 170 cm |
| HeavyShot: drop over its full range | drop at 50 m | 265 cm |
| HeavyShot: fired level, touches flat ground at | speed x sqrt(2 x (muzzle height - radius) / g_p) | 31.9 m |

The table is printed by `python3 Art/Arena/arena_metrics.py --markdown`. Shot times do not include the wind-up before a shot leaves (0.13 s for the light shot, 0.48 s for the heavy shot).

Two more numbers matter for ledges. To get onto a ledge the feet must stay above it long enough to move forward onto it. With the best timing, the feet stay above an 80 cm ledge for 0.52 s on a single jump, and above a 260 cm ledge for 0.38 s on a double jump. The checker counts a jump as possible only if that time is at least 0.25 s.

## From the numbers to the arena

| Number | Chosen value | Why |
| --- | --- | --- |
| Low level | 80 cm | A single jump (147 cm) clears it with 67 cm to spare, so it is easy. It is below the muzzle (130 cm) and the camera (154 cm), so a player can see and shoot over it. |
| High level | 260 cm | 113 cm above a single jump, so one jump never reaches it from the floor. 35 cm below the best double jump (295 cm), so it can be reached, but only with a well-timed second jump. |
| Step from low to high | 180 cm | 33 cm more than a single jump, so a high piece needs a double jump from a low piece too. |
| Boundary wall | 800 cm | The best jump from the highest surface reaches 260 + 295 = 555 cm. The wall top is 245 cm above that. |
| Distance between the start points | 40 m | With the detour around the centre slab the walk is 41.3 m and takes 6.7 s, inside the 6 to 9 s asked for. |
| Grid | 4 m floor tiles; footprints on 1 m; heights on 20 cm | Everything snaps, so the layout is easy to edit and to rebuild from cubes. |

The low level was 100 cm in the first draft of the data. The checker showed that low to high was then 160 cm, only 13 cm more than a single jump, so a small increase of the jump would have let players reach the high pieces with one jump from any low piece. It was lowered to 80 cm.

## The layout, choice by choice

| Choice | Reason, in one line |
| --- | --- |
| Floor 48 m x 28 m | Long enough for a 6.7 s walk between the start points, wide enough for two flanking lanes of 10 m beside the centre slab. |
| Half-turn symmetry, not a mirror image | Both players get the same things on the same hand (terrace right, yard left), which matters because the camera sits over the right shoulder. |
| Two start points 40 m apart, facing each other, 4 m in front of the back wall | Each player sees the whole arena at the start; nothing stands within 4 m of a start point. |
| Centre slab, 4 m x 8 m, 2.6 m tall, across the line between the start points | Breaks every straight line between the two start points and forces a first choice: left or right. |
| The slab's top is a double-jump perch | It overlooks both halves but has no cover, so holding it is a risk, not a safe spot. |
| Low wall 4 m wide, 7 m in front of each start point | First cover about 1.2 s from the start, low enough to see and shoot over. |
| Terrace on the right, 12 m x 4 m, low level, against the wall | An elevated lane with its back to the wall; one long side is open, so a player can drop off anywhere. |
| Ramp at the start-point end of the terrace, steps in its middle | Two ways up without jumping, so the terrace is never a dead end and jumps stay free for fighting. |
| Tower at the far end of each terrace, high level, touching the centre line | Ends the long sight line along the wall, narrows that lane to a 6 m throat, and gives a second double-jump perch. |
| Yard on the left with one round pillar, 2 m wide, high level | The only cover on that side that hides a whole character; round, so there is no corner to hold. |
| Two low walls in the yard, staggered | Cover on the way to the centre that never fully hides a standing player. |
| Boundary wall 8 m, plain, with no ledges | Cannot be climbed; keeps the fight inside. |
| Orange pyramids on side A's walls, blue balls on side B's | A player always knows which half they are in, by colour and by shape. |
| 10 piece types | Small enough to rebuild by hand in the editor and to replace one by one with real art later. |

## What was asked for, and how it was checked

All checks are made by `python3 Art/Arena/check_layout.py`, which reads the movement numbers and the limits from `movement_metrics.json`. Result on 25 December 2026: PASS, 0 errors, 1 warning. `python3 -m unittest discover -s Art/Arena/tests` runs 52 tests of the tools; all pass. Most of those tests break the real layout in one way and confirm that the checker names the problem.

| Asked for | In this arena | How it was checked |
| --- | --- | --- |
| Two start points facing each other | Spawn A at (-20 m, 0), spawn B at (+20 m, 0) | Each spawn's facing direction points at the other within 1 degree. |
| Cover that breaks the direct line between them | The centre slab | Six straight lines from one spawn's muzzle to three heights on the other's body: 0 of 6 are open. |
| One height reached with a single jump | 80 cm: low walls and terraces | Every low surface is found reachable with one jump at most. |
| One height reached only with a double jump | 260 cm: centre slab, towers, pillars | Every high surface needs two jumps from the floor and from every low surface nearby. |
| No dead ends | None found | No 1 m spot is enclosed on three sides within 3 m, counting a walk, a drop or a single jump as a way out. |
| No spot to hit the other spawn from without being exposed | None found | From every 1 m standing spot with a clear line to a spawn, the player at that spawn has a clear line back to at least half of the shooter's body. |
| Everything on a grid | 1 m in plan, 20 cm in height | Every footprint edge, height and spawn is tested. |
| 6 to 9 s between the start points on foot | 6.7 s (41.3 m) | Shortest path around the pieces for a 76 cm wide capsule, at walking speed from a standing start. |
| A boundary too high to jump | 8 m | No gap on any edge; the top is 245 cm above the best jump from the highest surface. |
| Neither side favoured | Half-turn symmetry | Every piece has its partner on the other side; markers are swapped. |

Other facts the checker reports:

- Of the 1 m standing spots in a player's own half, 315 have a clear straight line to the other player's start point. The nearest is 20.5 m away. From there a light shot arrives 0.52 s after the button press and a heavy shot after 1.08 s. This matters only if players can be hit at their start point; at the start of a round both are hidden from each other by the slab.
- The heavy shot's arc is shallow: aimed to land 40 m away, it rises 42 cm above the straight line. The slab stands 130 cm above the muzzle, so a heavy shot cannot be lobbed over it onto the other start point.

## How much tuning the layout survives

The movement numbers will change. The checker was run with one number changed at a time to see where the layout stops passing:

| Number | Now | The layout passes from | to |
| --- | --- | --- | --- |
| JumpZVelocity (cm/s) | 760 | 728 | 816 |
| GravityScale | 2.0 | 1.74 | 2.12 |
| Walking speed (cm/s) | 620 | 470 | 690 |

Below a jump speed of about 735 the high pieces can no longer be reached from the floor directly, only by way of a low piece. Above 816 a single jump from a low piece comes within 10 cm of a high piece. Outside the walking range the walk between the start points leaves the 6 to 9 s window. After any tuning, run `sync_metrics.py --check`, update `movement_metrics.json`, and run the checker again.

## Weaknesses to look for in play tests

1. **The double jump onto the high pieces may be too hard.** It leaves 35 cm to spare and needs the second jump near the top of the first. With network delay it may fail often. If so, lower the high level to 240 cm (and the low level to 60 cm to keep the gap), or raise the jump.
2. **A single jump from a low piece to a high one may work in the engine.** On paper it misses by 33 cm. Unreal's capsule has a round bottom and may catch a ledge a little above the arc. Try terrace to tower, and low wall to pillar. This is the checker's one warning.
3. **The top of the centre slab.** It sees both halves. It is exposed, but if holding it wins rounds, make it smaller, lower its sight lines with a raised rim, or split it.
4. **The terrace as a fortress.** Its back is against the wall and it looks down on the lane. See whether a player can sit there and whether the ramp, the steps and the open side are enough ways in.
5. **Long sight lines on the yard side.** A light shot crosses 40 m in 0.77 s. If long-range fire decides rounds, add a piece of cover in each yard.
6. **The pillar.** Two players circling one round pillar can stall a round.
7. **Size.** A 6.7 s walk may feel slow to engage. Four dashes in a row cover 20.8 m, which the walking time ignores. If rounds start slowly, remove one row of floor tiles at each end.
8. **Start points.** There is no cover within 7 m of a start point and 315 spots in the far half can see it. If players can be attacked while they appear, this needs a rule (for example a short protection) or more cover.
9. **Camera.** With the camera 330 cm behind the character, standing with the back to a wall, a tower or the terrace will push the camera in. Check that it does not jump, also after a shoulder swap.
10. **Seams.** The floor is 84 tiles and the terrace is three platforms, each with its own collision box. Check that characters and shots do not catch on the seams.
11. **Reading the sides.** Check that a player can tell at a glance which half they are in, also with the colours seen through a colour-vision filter.

## What the checker assumes

- Jumps follow the arc described above. The note in `arena_metrics.py` says the model was compared with the Unreal Engine 5.9.0 source when it was written; it was not compared again in this session, and it has never been compared with the running game.
- A round pillar counts as a 16-sided prism for sight lines and as its square box for walking. Steps count as a ramp of the same size for sight lines.
- Walking time ignores the time lost turning corners, and dashes.
- Sight lines are straight. The heavy shot's arc is not followed (see the note on its arc above).
- "Exposed" means that the player at the start point has a clear line from the muzzle to at least one of four points on the shooter (three heights on the body and the muzzle). The lowest share found was two of four.
- A dead end is a 1 m floor or platform spot from which, in three of the four grid directions, a player cannot move 3 m by walking, dropping or one jump.
- Reaching a surface is tested from the floor and from other surfaces. Pieces standing on top of other pieces, and moving parts, are outside what it understands.

## Decisions for the team

- Accept the three levels (80, 260, 800 cm), or change them after the first play test.
- Should a high piece be reachable with one jump from a low piece? Now it is not, by 33 cm on paper.
- Accept the size (48 m x 28 m, 6.7 s on foot), or ask for a smaller or larger first arena.
- Half-turn symmetry or a mirror image. Half-turn is used here because of the right-shoulder camera.
- Baked or fully dynamic lighting for arenas. The kit has a lightmap channel in case lighting is baked.
- The marker colours stand for sides, not for elements. Replace them when the game's identity is chosen.
- Whether players can be hit at their start point, which decides weakness 8.
