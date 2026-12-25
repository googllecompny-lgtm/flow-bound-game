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

## 9. What it costs

**Animation clips.** The plan's figures are from `03-animation-pipeline.md`; mine are estimates.

| Set | Plan | This proposal | Where the difference comes from |
| --- | --- | --- | --- |
| Shared, built once | 35 to 45 | About 30 to 34 | No parry, knockdown, get-up or launched loop (nothing in the alpha knocks down or launches; a knockout is the plan's cosmetic ragdoll plus one short clip). Left and right dashes and flinches are one clip each, mirrored by the engine (a standard Unreal Engine 5 feature; from my own knowledge, not re-checked today). Five shared throwing clips are added: toss, heave start, hold and release, pull. |
| Per element | 10 to 12 | 5 or 6 | Light, heavy and pull are shared. Hail needs only Burst, Fan, Skate (two clips) and Hailfall (two clips). |
| Alpha, two elements | 55 to 69 | About 40 to 46 | |
| Full game, four elements | 75 to 93 | About 50 to 58 | |

At the plan's rate of two to four finished clips a week, the alpha saves roughly one to three months of animator time. I would spend part of it on making the five shared throws excellent, because every player sees them all match long.

**Effects.** The plan gives no count. A conventional kit needs roughly a cast, a trail and an impact for each of about eight moves, so about 24 effects per element (my estimate). Here a shared marker kit of about 8 (line, ring, landing mark, two rest marks, break, re-form, guard crack) serves every element, and each element adds about 8 of its own: about 24 in total for the alpha instead of about 48.

**Sounds.** The plan asks for a cast, a travel loop, an impact and an element layer per move: about 32 per element, 64 for the alpha. Here about 12 shared sounds plus about 10 per element make about 32. The pull tell and the burst tell get the highest priority, following the plan's rule that an opponent's tell is never the sound that gets dropped.

**Systems the alpha does not need.** Close-range hits, player-made walls, parry, and knockdown and launch are four pieces of the plan that this proposal leaves until after alpha. In exchange it needs three things the plan does not list: the piece life cycle (rack, flying, resting, returning, re-forming), the marker kit, and a small ring at the player's feet that points to pieces behind the camera.

**Mechanics that are risky over a network, and how the plan's latency policy (rules for who decides what when messages arrive late) covers them:**

- **Every hit is a flying piece or a marked area, decided on the server in server time and never rewound.** That is the policy's projectile rule, and here it covers all damage. The policy's rule for close-range hits, where the attacker's PC reports the hit and the attacker is favoured, is not used at all in the alpha.
- **No parry and no invulnerable dodge**, so the policy's 250 to 300 ms parry window has nothing to cover. Guard is a held state decided on the server; it starts one network trip late there, which matters little when a shot takes 0.4 seconds or more to arrive.
- **Dodging by moving is the real risk.** A defender acts on what their screen shows, and their step reaches the server late. At the policy's 150 ms cap a 20 m/s toss can be 1.5 to 3 m further along on the server than it looked. My suggestion, to test in the spike: draw an opponent's shot ahead by the viewer's own delay, so that what you see is what your dodge will meet. Straight shots already fly locally on each PC from a replicated start, so this is arithmetic, not new networking. It is not in the plan and is unproven.
- **Pull** sends pieces to a spot fixed on the server when the move starts, so the drawn lines are exact on every PC. It is one actor sweeping up to six paths, as the plan prescribes for barrages.
- **Resting pieces** replicate as a state (flying, resting, returning, broken), like the plan's breakable walls, so a lost message cannot leave two PCs with different boards. There are never more than twelve.
- **Skate to a piece that broke a moment ago** is the one predicted move that the server can refuse; the player would see a snap back. Starting rule: the server honours the slide if the piece existed within the last 150 ms.
- **The host's advantage** is unchanged and accepted for friendly play, as the policy says.

## 10. Reference study

Principles only; none of these games' moves, names or looks are used.

| Game | Genre | Principle taken |
| --- | --- | --- |
| *TowerFall* | 2D arena archery | Scarce ammunition that must be fetched turns every miss into a decision about position. |
| *ARMS* | Third-person 1v1 fighter | Slow, visible attacks move the skill from reflexes to footwork, and tolerate network delay. |
| *Final Fantasy XIV* raid fights | Online role-playing | A shape drawn on the ground before damage lands is fair at any connection quality. |
| *Splatoon* | Team shooter | What players leave on the ground is information the whole match can be read from. |
| *Knockout City* | Team dodgeball | One kind of thrown object as the only weapon keeps the screen readable. |
| *Rocket League* | Car football | Identical abilities for everyone; depth comes from position and timing, not from a long move list. |
| *Divekick* | Two-button fighter | A fighting game can be deep with almost no execution barrier. |
| *Dead Space* | Horror action | Status shown on the character's back needs no screen furniture. |

## 11. The one-game test on this proposal

- **The genre benchmark (*Flowbound: Masters of Four*).** Shared: the genre, the over-the-shoulder camera, one element per match. Different: no classical four, no energy resource, no flowing-element attacks, and a board of resting pieces that the benchmark, as far as the research file describes it, does not have. I have not played it and the research file does not list its moves, so this is a comparison against its public description only.
- ***League of Legends*, Xayah. The nearest miss.** If Hail shipped with only Toss and Pull, a player of that game would call it "Xayah in third person". What stops the mapping is everything around those two moves: six pieces as the whole economy, Burst, blocked pieces dropping at the defender's feet, breakable pieces, Skate, and a second element (Cinder) that shows the rule is the game's, not one character's.
- ***Knockout City*.** Shared: third person, thrown objects only. Different: owned pieces, not shared balls; no catching; pieces persist and return; duels, not teams.
- ***TowerFall*.** Shared: retrievable ammunition. Different: 3D, health pips, no one-hit kills, pieces are recalled as attacks, not picked up.
- **The sport in *The Legend of Korra*** (the Avatar franchise), where teams throw discs of earth in an arena. This is the franchise to stay clear of. Rules that follow: pieces are never flat discs, never rise from the floor, and no rule is about pushing an opponent back through zones. The fighters use throwing motions, not martial-arts forms.
- **Found by search:** a co-operative game, *33 Immortals*, has an ability that recalls arrows left in an area. I did not verify the details; it is not a PvP duel.

My judgement: a stranger could say "the recall idea is like Xayah" or "the ammunition idea is like TowerFall", but could not lay the move list, the screen or the arena over any one of them. The art rule that elements are never in their usual colours helps most with the screen.

## 12. Candidate internal code names

Each got one web search on 25 December 2026 for a game with that exact title. This is a quick screen from search extracts, not a trademark check.

| Name | What the search found |
| --- | --- |
| **Larch** | No game with this title. |
| **Dunlin** | No game with this title. |
| **Quince** | No game with this title. Nearest results were different words (*Quench*, *The Quinfall*). |
| **Teasel** | No game with this title. One Steam demo, *Tezzel: The Tilemaker's Tale*, sounds similar when spoken. |
| **Plover** | Weakest: three small itch.io jam games are called *Plover*, *Plover Parent* and *Plover Adventure*. It is also the name of a free stenography program (from my own knowledge). |

My first choice is Larch: five letters, one spelling, nothing found.

## 13. Open questions for the owner

1. **Is a game without streams of fire, water and air still the elemental fighter you want?** This is the largest departure, and the main reason the proposal is cheap.
2. **No punches or kicks in the alpha.** Acceptable, or is close combat part of what you want to play?
3. **No timed parry.** It is the genre's usual skill test and the hardest thing to make fair over the internet. Leave it out, or add a generous one after alpha?
4. **Counted health (8 pips) instead of a bar,** and no combos. Does that sound like a fighter to you?
5. **Faceless fighters and one body shape for the alpha.** It saves a facial rig and a second character. Too plain?
6. **Second alpha element: Cinder, or Slate?** Slate (cover) is the more obvious contrast but needs the wall system this proposal postpones.
7. **Colours:** fixed blue and orange sides, or "my pieces are always blue" on each player's own screen?

