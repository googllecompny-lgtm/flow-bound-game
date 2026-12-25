# Identity proposal C: the production-first option

Working label: **"Pieces in play"** (a description, not a name). Drafted on 25 December 2026 by one agent, without sight of proposals A and B. Not reviewed. The owner decides.

This proposal starts from one question: what can four people who are new to Unreal multiplayer finish to a high standard? It then tries to make that small game one that nobody else has made. Every number below is a starting value to tune in playtests. Where something is a checked fact I say so; the rest is my judgement.

## 1. The pitch

A one-on-one duel fought with six stones. Each fighter carries a rack of six elemental pieces; a throw that misses stays where it landed, and its owner can later pull it back through the opponent or burst it where it lies. There is no energy bar and no split-second parry: you win by where you stand, and the board is whatever both players have left lying on it.

## 2. The setting

A high, cold plateau of worked-out open-pit mines, their lower terraces flooded with meltwater. The seams that are left hold rock in which a natural force has soaked in and stayed: hail, heat, pressure, growth. Survey crews cut it into fist-sized pieces called cores and carry them on back racks. A core always answers the rack it was cut for, which is why a thrown one can be called home. Rival crews settle claims in the old sorting yards by formal duel, and those duels are the game. Fighters are field workers in padded gear with goggles and dust masks. The place and its trade are invented; nothing is taken from a real people, period or faith.

## 3. The element set

An element here is a solid material you can hold, not a stream of fire or water. Each one owns a single shape, and differs from the others in three ways only: how its pieces fly, what they do while they lie in the arena, and how they come back.

| Element | Shape | In flight | At rest | On return | When |
| --- | --- | --- | --- | --- | --- |
| **Hail** | Faceted ball | Straight | Lies still | All pieces come back at once, in straight lines | Alpha, first element |
| **Cinder** | Wedge | Lobbed in an arc | "Ripens" over about 3 seconds and then hits harder | One chosen piece at a time | Alpha, second element |
| **Slate** | Upright slab | Straight, slow | Stands as cover that stops shots | Slides back along the ground and pushes | After alpha (needs the plan's wall system) |
| **Burr** | Spiked star | Straight, short | Two burrs near each other join with a line that slows whoever crosses | Drags along the line | After alpha |

**The structural differences** from "four classical elements, pick one per match":

1. **A different resource.** There is no energy bar. Your resource is six physical pieces, and each is always in one of four visible places: on your rack, in the air, lying in the arena, or re-forming on the rack after it broke. Where your pieces are is both your ammunition and your position.
2. **Not the classical four.** The set is four solid materials. Fire, water and air as flowing streams are left out on purpose; section 7 explains why that is also the cheap choice.
3. **One set of hands.** Every element uses the same five body actions (throw, heavy throw, pull, guard, dash). Changing element changes what the pieces do, not what the buttons do.

Players still pick one element per match in the alpha. Because the hands are shared, a later version could let a player rack three pieces each of two elements with no new animation. That is an option for after alpha, not part of this proposal's scope.

## 4. Three design pillars

**Pillar 1: your misses stay in play.** Ammunition is scarce and physical, and a miss becomes a piece on the board. Games that share it: *TowerFall* (arrows stick and must be picked up), *Knockout City* (a few balls are the only weapons), *Boomerang Fu*, and one character in *League of Legends* (Xayah, who leaves feathers and recalls them).

**Pillar 2: read shapes, not frames.** Every hit is announced by a line or a circle on the ground, or by a visible piece in flight, about 400 milliseconds or more before it lands at fighting range. There is no timed parry, no invulnerable dodge and no combo that needs frame-tight timing. Games that share it: *ARMS* (slow, visible punches), raid fights in *Final Fantasy XIV* (ground markers before damage), *Battlerite* (aimed shots you sidestep), *Divekick* (depth without execution).

**Pillar 3: same hands, different stones.** One control scheme and one body-move set for every element. Games that share it: *Super Smash Bros.* (one input scheme for every fighter), *Rocket League* (everyone drives the same car), *Splatoon* (every weapon is shoot, sub-weapon, special).

**No single game has all three (my judgement).** *TowerFall* has pillars 1 and 3 but is a 2D game of one-hit kills decided by reflex catches, the opposite of pillar 2. *Knockout City* has 3 and part of 1, but its core is a timed catch, its balls are shared rather than owned, and nothing stays placed. *ARMS* has 2 and part of 3 and no ammunition at all. *Splatoon* has 3 and leaves marks on the ground, but its marks are area paint in a team shooter, not counted pieces in a duel. Xayah is one kit inside a top-down team game.

## 5. How a match works

**Rounds.** Best of five rounds, 75 seconds each. Both players start with 8 health pips (a pip is one counted unit of health, shown as a mark, not a bar) and a full rack.

**Winning a round.** Remove all 8 of the opponent's pips. If time runs out, the player with more pips wins the round; on a tie, the next hit wins.

**Resources, all small whole numbers a spectator can count:**

- **Pieces: 6.** A piece that hits breaks and re-forms on the rack about 3 seconds later. A piece that misses lies where it landed until its owner pulls it back or the opponent breaks it with a throw.
- **Health: 8 pips.** A light hit takes 1, a heavy hit 2, the ultimate up to 3.
- **Guard: 3 cracks.** Each blocked piece cracks the guard once; the third breaks it for about 4 seconds. Cracks mend when you stop guarding.
- **Dashes: 2 charges**, each returning after a few seconds.
- **Ultimate charge**, filled by landing and taking hits; about one use per match.

**What a player decides, second by second:**

- *Where am I standing?* A pull brings each piece to its owner in a straight line. If the opponent stands between you and one of your pieces, they are in danger; if you stand between them and one of theirs, you are.
- *Throw or keep?* Pieces on the rack are needed for the heavy throw. Pieces in the arena are threats, but they leave you with less to throw.
- *Pull, burst or wait?* The same resting pieces can hit along lines or in circles. The opponent has to guess which and move.
- *Guard or move?* Guard only covers the direction you face, and a blocked piece drops at your feet, where it can be burst. Guarding buys time; it never ends the danger.
- *Hit them or clean up?* A throw can break an opponent's resting piece instead of going for damage.

## 6. The first element's kit: Hail

Hail is the plain one: straight lines and round areas, and nothing hidden. "Shared" marks an action whose body animation every element reuses. Speed classes: fast (released in about 0.15 to 0.2 seconds), medium, slow (a wind-up the opponent can see and answer).

| Move | Purpose | Speed | Range | Cost |
| --- | --- | --- | --- | --- |
| **Toss** (light, shared) | Poke, place a piece, break an enemy piece. 1 pip. Usable while moving. | Fast; flies at about 20 m/s | 25 m, then drops and rests | 1 piece |
| **Heave** (heavy, shared) | Three pieces thrown as one big lump. 2 pips, pushback, 2 guard cracks. On a miss it splits into three resting pieces across its path. | Slow: at least 0.45 s wind-up with the lump held overhead; flies at about 12 m/s | 18 m | 3 pieces |
| **Pull** (special, shared) | Every resting piece flies in a straight line to the spot where you stood when you pressed. 1 pip per piece, at most 2 per pull; a hit tugs the victim a step towards that spot. | Medium: lines show on the ground for 0.35 s first; pieces fly at about 25 m/s | Whole arena | No pieces; 2 s before the next pull |
| **Burst** (special) | Every resting piece bursts in a circle 2.5 m in radius. 1 pip and a push away. Cannot be guarded. | Medium to slow: a closing ring shows for 0.5 s | Around each piece | Each burst piece is gone for 3 s |
| **Fan** (special) | Up to three pieces in a flat spread: the close-range answer, and the catch for a sideways dash. 1 pip at most. | Fast | 10 m, then the pieces rest | 2 or 3 pieces; 5 s cooldown |
| **Skate** (movement) | Slide in a straight line to one of your resting pieces and pick it up. Escapes, re-stocks, and changes where your next pull will come from. No protection while sliding. | Medium, about 0.35 s of travel | A piece within 15 m | 6 s cooldown |
| **Hailfall** (ultimate) | All six pieces, wherever they are, fall on an aimed spot: 3 pips in a centre circle, 1 pip in a ring of six circles around it. The pieces then rest in that ring. | Slow: 1.2 s of ground marks; the caster stands still for 0.8 s | Aim within 20 m; about 7 m across | Full ultimate charge |

**Guarding.** Guard is held, not timed. It stops pieces that arrive from the front half of the character: a toss costs one crack, a heave two. A blocked piece drops at the defender's feet and stays its thrower's piece, so the next question is a burst the guard cannot stop. A pull usually arrives from the side or behind, so the defender must turn to face the line or step off it.

**Dodging.** A dash covers about 5 m in a quarter of a second and gives no invulnerability. You dodge by leaving the line or the circle, which is why every line and circle is drawn first.

**When pieces meet.** Two tosses that collide both drop and rest where they met. A heave goes through a toss. A toss that hits an opponent's resting piece breaks it and rests in its place.

**No close-range strikes in the alpha.** There are no punches or kicks. Fan and a burst at your own feet cover point-blank range. This is a deliberate cut (section 9).

**Nearest existing kits (my judgement).** *Xayah* in *League of Legends* is the closest: she leaves feathers and recalls them. Hail differs in that the six pieces are the fighter's only resource; they can also burst where they lie, be slid to, be broken by the opponent and be blocked into a new position; the pull goes to a fixed spot, not to the moving character; and nothing roots or stuns. Ice kits such as *Mei* in *Overwatch* are about freezing, slowing and walls; Hail has none of those. An axe or boomerang recall (*God of War*, *Boomerang Fu*) is one object, not a board of six.

## 7. Art direction

**Shape language: cut and counted.** The world is flat planes and hard bevels: terraced slabs, sawn blocks, painted survey marks. Curves are kept for gameplay, so a ring on the ground always means danger. Each element owns one shape (ball, wedge, slab, star) and can be told apart in grey.

**Palette.**

| Use | Hex | Shape cue |
| --- | --- | --- |
| Side one, signal blue | `#1F6FEB` | Solid lines, unbroken rings, round mark under a resting piece |
| Side two, signal orange | `#FF9A1F` | Dashed lines, segmented rings, square mark under a resting piece |
| Quarry stone (floor) | `#8C8578` | |
| Deep shadow, outlines | `#35353B` | |
| Chalk (survey paint, health pips) | `#EDE6D6` | |
| Far haze | `#AEB9BD` | |
| Hail body | `#F1F5F6` | Faceted ball |
| Cinder body | `#2B2624` | Wedge |
| Slate body (later) | `#5E6670` | Slab |
| Burr body (later) | `#9C8355` | Spiked star |

Two rules do most of the work. **The two side colours are the only saturated colours on screen**; the world and every body stay dull. **An element is its shape and its light or dark body; the glow inside a piece is its owner's colour.** So hail lit orange and blue-hot cinder both exist, which no fire-is-red, ice-is-blue game looks like. Each player can be shown their own pieces in blue and the opponent's in orange; that is a local, cosmetic setting.

*Checked:* I ran the blue and orange through a standard simulation of the three common colour-vision deficiencies (Machado 2009 model, full severity). They stay far apart in all three: a colour difference of 84 to 148, where about 2 is the smallest visible step. The weak spot is blue against the grey floor for people with the rare blue-yellow deficiency (difference 37 and nearly equal brightness), so every side-coloured mark also carries a dark outline and the shape cue above. A simulation is not a test with real players; the plan asks for one.

**Materials.** Matte painted stone, canvas, rubber and enamelled metal. Flat colour, a gradient and one tiling grain; no sculpted detail maps. One master material for the world, one for characters, one unlit one for effects.

**Character silhouettes.** The back rack is the largest shape on the body and shows the six pieces, so the camera behind you always shows your stock and your opponent's rack shows theirs. Goggles and a mask in place of a face, so there is no facial rig. No loose cloth or hair to simulate. The throwing arm has a contrasting sleeve so a wind-up reads at 25 m. Side colour sits on the rack frame, the sleeve and one chest stripe.

**Effect language under the two-layer rule** (a gameplay layer that never changes with settings, and a decoration layer that may scale to nothing):

- *Hail, gameplay layer:* the piece itself, drawn about a third larger than its hit size, with an owner-coloured band; a solid tapered trail; ground lines for a pull; a closing ring for a burst; pieces lifting off the rack as the wind-up tell. *Decoration:* ice chips as small meshes, a few short mist puffs, a frost mark where a piece lands.
- *Cinder, gameplay layer:* the wedge with owner-coloured cracks; a landing ring on the ground from the moment of release; ripening shown by shape (the wedge splits open into three petals while a ground ring fills), not by brightness alone. *Decoration:* spark streaks, brief smoke, an ash mark. No heat shimmer.

**Why it is cheap and holds on the minimum PC (my judgement).** Almost everything that matters is a small opaque mesh or a flat masked marker, which is the cheapest thing a graphics card draws and exactly what the plan's effects budget asks for. Nothing depends on distortion, refraction or large see-through sheets, which the lowest settings switch off or which cost the most. The lines, rings and trails are one shared marker kit made once for all elements. Low-detail, flat-coloured models skip the sculpting and baking step, the slowest part of realistic art.

## 8. The alpha arena

The sorting yard: a flat floor about 32 m across on a quarry terrace, with a low kerb all round, so nobody falls out. Survey lines are painted on the floor every 4 m, which lets both players judge range and see lines and circles against a regular grid. Four chest-high cut blocks stand in a mirrored layout; they stop shots, and a piece that hits one rests at its foot. Behind the kerb are flooded terraces and gantry outlines fading into haze, all in the dull world colours. It fits inside the grey-box footprint already in `Art/Arena` (48 by 28 m) if the yard is made an oval.

