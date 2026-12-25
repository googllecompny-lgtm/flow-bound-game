# Identity proposal A: three pieces

As of 25 December 2026. One of three rival drafts of the differentiation sheet that the [build plan](../../build-plan/01-plan.md) wants signed off before any move is animated. This draft starts from a rule of play and works outwards to the setting and the look. Nothing here is decided. The owner chooses one proposal, or takes parts of several.

**How to read this**

- **Checked** means I looked the fact up by web search on 25 December 2026. I read search-engine extracts, not the pages themselves, so re-check anything you rely on. **From memory** means I did not look it up today.
- Everything about this game is a proposal and my own judgement. **Nobody has played this design.** Section 13 asks for a short test before sign-off.
- Times, distances and damage are starting values inside the plan's ranges, to be tuned by playtest.

**At a glance**

| | |
| --- | --- |
| The rule in six words | Three pieces: throw them or guard. |
| Still the genre the owner asked for | A third-person duel with over-the-shoulder aim, light and heavy attacks, guard, dash, double jump, special moves, one biggest move and rounds |
| What is new | No energy bar for attacks. Thrown pieces become posts or burning ground and stay. Lines on the floor show every threat. Two pieces make a line and three make a triangle. |
| Alpha elements | Basalt, whose pieces stand as posts, and Ember, whose pieces spread fire on the ground |
| Biggest risk | The three-piece rule is untested and could feel stop-start. Test it in the spike project before signing. |
| Cost against the plan | About 6 to 8 more shared animation clips and 2 to 4 more weeks of programming in the prototype, against a cheaper arena and simpler effects |

## 1. The pitch

Each fighter has exactly three pieces of their element, and a piece you keep is your guard while a piece you throw is your attack. A thrown piece stays where it lands, tied to you by a line on the floor, until you pull it back through whoever is standing on that line. One piece on the field makes a point, two make a line and three make a triangle, each stronger than the last, but a fighter with all three out has nothing left to block with.

## 2. The setting

A wide, dry lake bed: flat, pale, cracked into plates, under a big sky. In this place certain lumps of raw material keep to whoever picks them up. They circle their carrier, three at most, and come back when pulled. Nobody in the game explains this; it is as ordinary there as magnets are here. The people around the lake made a sport of it: two players, three pieces each, a chalked ring and a horn to start. Different grounds around the lake give different kinds of piece, and a player picks a kind the way a tennis player picks a racket. No kind belongs to a people, a place or a belief. Fights are matches, with clubs, seasons and rivalries, and nobody is saving the world.

The setting was chosen after the rule, to explain it:

- **It explains the rule.** Why three, why they circle you, why they come back: that is simply what these pieces do.
- **It makes the arena cheap.** The ground is flat and nearly empty on purpose, because the players put the cover and the hazards there themselves.
- **It stays clear of existing franchises.** There are no element nations, no chosen hero and no martial-arts spell-casting. Fighters are athletes who throw.

## 3. The element set

### The rule every element shares

A fighter owns three pieces for the whole match, no more and no fewer. Each piece is always in one of five states, and both players can see which.

| State | Where the piece is | What it gives its owner |
| --- | --- | --- |
| Held | Circling the owner at waist height | Guard, and quick light attacks |
| Flying | In the air after a throw | A heavy hit if it connects |
| Lodged | Resting where it landed, tied to its owner by a tether drawn on the floor | Its element's effect on that spot, and somewhere to pull from or travel to |
| Returning | Flying home along its tether after its owner calls it | A hit on an opponent standing on the tether |
| Re-forming | Gone for five seconds after being broken or parried, then back in the owner's ring | Nothing, which is the penalty |

A parry is a guard pressed just before a hit lands. A tether is the straight line on the floor between a lodged piece and its owner.

### What makes one element different from another

One thing only: **what a piece does when it lands.**

| Element | When a piece lands, it... | So the element is about | When |
| --- | --- | --- | --- |
| Basalt | **stands**: it grows into a head-high six-sided post that blocks movement and shots and can be stood on | Cover, walls and high ground | Alpha, element one |
| Ember | **spreads**: it lies as a live coal in a burning patch about four metres across that hurts the opponent | Denying ground and forcing movement | Alpha, element two |
| Static | **hangs**: it stops in mid-air where its flight ends and stings an opponent who passes close | Controlling the air and jump routes | After alpha |
| Thorn | **grows**: it roots as a thorn clump that gets larger the longer it is left | Patience, and punishing an opponent who ignores it | After alpha |

Those four are the full game, matching the plan's full scope of four elements. Two more are on the bench in case one of the four fails in testing: Hail, which bounces once before it settles, and Glass, which splits into three small shards.

### One, two, three

The more pieces a fighter has lodged, the more they can do with them.

```
  one lodged piece        two lodged pieces        three lodged pieces
      a POINT                  a LINE                  a TRIANGLE

         o                  o-----------o                  o
                                                          / \
                                                         /   \
                                                        o-----o
```

| Lodged pieces | Basalt | Ember |
| --- | --- | --- |
| One: a point | The post falls over onto the opponent | The burning patch bursts outwards |
| Two: a line | The two posts join into a wall | The floor between the two coals burns |
| Three: a triangle, the biggest move | The ground inside the triangle strikes upward | The ground inside the triangle burns |

Each step needs more pieces on the field, so each step leaves fewer to guard with. The biggest move needs all three, so the fighter who uses it has no guard at that moment, and everyone can see it.

### The structural difference, stated plainly

"Four classical elements, pick one per match" usually means: choose a list of spells, pay for them from an energy bar that refills, and learn which element beats which. This proposal changes four things.

1. **An element is three objects, not a list of spells.** There is no energy bar for attacks. What limits a fighter is where their three pieces are.
2. **Attack and defence come out of the same three pieces.** Every piece thrown is a piece that cannot block.
3. **Thrown pieces stay.** A miss is not wasted: it becomes a post or a fire, and a tether that threatens whoever stands on it.
4. **Pieces combine by position, not by recipe.** Point, line, triangle. There is no table of which element beats which. Three physical rules apply to everyone: solid things block everybody, harmful ground hurts only the other side, and any lodged piece can be broken.

Two things stay as the plan has them: one element per player per match, and two elements at alpha.

### What a new player feels in the first minute

You start with three dark lumps circling your waist. You hold the heavy attack: your fighter winds up like a shot-putter and a ring on the ground shows where the lump will land. You let go. It lands short of the opponent and a stone post comes up out of it. Two lumps are left around you, and a line now runs across the floor from the post to your feet. You throw the other two. Now you have none, your guard button does nothing, and the opponent is walking towards you. You hold the call button. Your fighter plants both feet and hauls, like the last man on a tug-of-war rope. All three posts tear loose and fly home along their lines, and one of them hits the opponent in the back on its way.

That is the whole game in about forty seconds: what I throw stays there, I can pull it back through you, and while it is out I cannot block.

## 4. Three design pillars

A design pillar is a short rule the team uses to say yes or no to every later idea.

**Pillar 1. One purse.** The same three pieces are your attack, your guard and your reach. Nothing is paid for from a separate bar.

**Pillar 2. Where it lands, it stays.** Every throw leaves something on the field: a post or a fire, and a tether back to its owner. The players build the arena as they fight, and missing on purpose is a real play.

**Pillar 3. Read it from the back row.** Everything that decides the fight is visible in the world: how many pieces each fighter holds, where the tethers run, and a clear wind-up before every strong move. A wind-up is the visible preparation before an attack leaves. Nothing rests on a hidden number, a memorised counter table, or a reaction faster than the internet between two homes allows.

Who else has each pillar. The facts behind this table are in section 10; the yes and no marks are my judgement.

| Game | 1. One purse | 2. Where it lands, it stays | 3. Read it from the back row |
| --- | --- | --- | --- |
| ARMS (3D arena fighter, 2017) | Yes, in a weaker form: a fist that is out cannot protect you, but it comes back by itself | No | Yes |
| Sparc (virtual-reality sport, 2017) | Yes, with one ball: the shield only works while you hold it | No | Yes |
| TowerFall (2D archery party game) | Partly: arrows are few and must be fetched, but they are not the defence | Partly: arrows stay where they stick, only as pick-ups | Yes |
| Nidhogg (2D fencing game, 2014) | Partly: a thrown sword leaves you unarmed | No | Yes |
| Splatoon (team shooter) | No | Yes: ink stays and changes the ground for both sides | Partly |
| League of Legends, one character, Xayah | No | Yes: feathers stay and are recalled through enemies | No: cooldowns, items and statistics |
| Dota 2, one character, Earth Spirit | No | Yes: placed stones that his other moves act on | No |
| Knockout City (third-person dodgeball, 2021 to 2023) | No | No | Yes |

No game in the table has all three. TowerFall comes closest, with pillar 3 in full and weaker forms of the other two, and it is a 2D party game where one arrow ends a life. I also searched for a game built on this exact combination and found none; section 11 says what the search did find. That is evidence, not proof.

## 5. How a match works

### Round structure and how a round is won

- **Match.** One against one. First to win three rounds.
- **Round.** Both fighters start on marks at opposite sides, holding all three pieces. A horn starts the round. The round clock is 90 seconds.
- **Winning a round.** Bring the opponent's health to zero. If the clock runs out, the fighter with more health wins; if health is equal, a short deciding round is played.
- **Between rounds.** Health and pieces reset. Charge for the biggest move carries over.

The way to win is deliberately ordinary. The new part is how the hits are made, not what counts as winning.

### What a player manages

| Resource | Amount | How it changes |
| --- | --- | --- |
| Health | 100 | Lost to hits. Does not come back during a round. |
| Pieces | 3 | Never lost for good. They move between the five states in section 3. |
| Dash stamina | Enough for two dashes | Refills over a few seconds. This is the plan's Energy attribute, now used for dashes only. |
| Triangle charge | Fills about once or twice a match | Filled by damage dealt, damage taken and parries. It pays for the biggest move. This is the plan's UltimateCharge attribute. |

### What every fighter can do

These actions are the same for every element. An element changes how they look and what a lodged piece does.

| Action | What happens | Speed | Needs or costs |
| --- | --- | --- | --- |
| Flick, the light attack | Each held piece snaps off one small fast shot. Three held pieces give a chain of three shots; one gives a single shot. | Fast | At least one held piece. Costs nothing. |
| Throw, the heavy attack | One held piece is hurled. It hits hard, then lodges where it comes down, hit or miss. | Slow, with a visible wind-up | One held piece, which is now on the field |
| Call | Tap: the lodged piece nearest your aim flies home along its tether. Hold: all of them do. A returning piece hits an opponent on its tether, harder the longer the tether. A piece within arm's reach is simply picked up. | Slow, with a visible wind-up, and you stand still until the pieces arrive | No piece and no bar. The cost is standing still. |
| Go, the element's movement ability | You travel along a tether to one of your lodged pieces | Fast | A lodged piece, and a wait of several seconds before the next use |
| Guard | Your held pieces close up in front of you. Light hits are stopped at no cost. Each heavy hit you stop knocks one held piece out of your ring; it lands a few metres behind you and lodges there. | Instant | At least one held piece |
| Parry | The attacking piece shatters and is gone for five seconds | A window of about 0.25 to 0.3 seconds, as the plan's latency policy sets | At least one held piece |
| Dash | A short burst in any direction. For its first quarter second you cannot be hit. | Fast | Dash stamina |
| Shove | When you hold no pieces, the light attack button becomes a short push that makes space | Fast | Only when holding nothing |

Two more rules complete the system.

- **Lodged pieces can be broken.** One heavy hit or four light hits break a lodged piece. It is gone for five seconds, then re-forms in its owner's ring. Breaking pieces is how you take away an opponent's posts, fires and tethers.
- **Solid things block everybody, harmful ground hurts only the other side.** A post stops both players and both players' shots. A burning patch hurts only the opponent of the player who made it.

### Tethers

```
      o   your lodged piece
      |
      |   your tether: Call brings the piece home along it,
      |                Go takes you to the piece along it
     (X)  an opponent standing on it is hit when you call
      |
      Y   you
```

A tether only threatens someone who is between a piece and its owner. So pieces are most dangerous when they are behind the opponent, and they get there in three ways: a throw that misses on purpose, an opponent who walks forward past them, or the owner moving round to the other side.

### What a player decides, second by second

Four questions run all the time, and all four are answered by looking at the field, not at a meter.

1. How many pieces am I holding, and how many is the opponent holding?
2. Where are my tethers, and is the opponent standing on one?
3. Where are their tethers, and am I standing on one?
4. Is my next throw meant to hit, or to land behind them?

A ten-second example. You hold three; the opponent holds three and is guarding. You throw past their shoulder on purpose. The piece lands six metres behind them and your tether now runs under their feet. They see it and step left. You throw again, straight at them. They guard: your piece drops beside them, and one of their pieces is knocked out of their ring and lands behind them. You now hold one and they hold two. You call. Both of your pieces fly home, and the far one clips them from behind. They answer with a throw while you are still catching, and you have exactly one piece to guard it with.

### Holding nothing is exposed, not helpless

A fighter with no held pieces cannot guard, parry or flick. In exchange they have the most tethers, the line and triangle moves, the call and the dash. Every tether ends at the caller, so an opponent who rushes straight in is walking to the spot where the returning pieces meet. I expect this to keep the empty-handed state tense and not hopeless, and it is the first thing the test in section 13 should check.

## 6. The first element's kit: Basalt

Mechanics only. The names are plain working names of my own and can all change.

A cooldown is a wait before a move can be used again. An ultimate is a fighter's one biggest move.

| Move | Purpose | Speed class | Range | Cost |
| --- | --- | --- | --- | --- |
| **Chip**, the light attack | Poke at range, interrupt a wind-up, finish a low opponent, wear down a lodged enemy piece | Fast: starts in about 0.13 s | Up to about 25 m, flying straight | Nothing. Needs a held piece, and gives one chip per held piece in each chain. |
| **Heave**, the heavy attack | The main hit. It also places a post: cover, a blocked path, or a tether set behind the opponent. | Slow with a visible wind-up of at least 0.45 s, which can be held longer to delay the release. The piece is then in the air for 0.45 to 0.9 s. | A low arc that lands 6 to 28 m away. A ring on the ground shows where. | One held piece. It stands as a post until it is called, broken or used. |
| **Haul**, the movement ability | Change the angle of your tethers, escape, take high ground, get off burning ground | Fast: starts in about 0.15 s, and the trip takes 0.35 s whatever the distance | To one of your own posts within 20 m. You land on top of it. | No piece. A 7-second cooldown. Needs a standing post. |
| **Topple**, a special that uses one post | Punish an opponent who stands near your post or hides behind it | Slow with a visible wind-up: the post cracks and leans for 0.5 s before it falls | Any standing post of yours within 25 m. It falls away from you onto a strip about 4 m long. | No piece: the fallen post stays yours, lying as a knee-high block. An 8-second cooldown. |
| **Span**, a special that uses two posts | Cut the arena: block an escape, split the opponent from their own pieces, or shield yourself from their returning pieces | Slow with a visible wind-up: the floor between the posts lights for 0.6 s, then the posts grow together into a wall | Two standing posts of yours, up to 14 m apart | Both pieces are locked in the wall for its 5 seconds. A 12-second cooldown. |
| **Capstone**, the ultimate, which uses three posts | End a round by closing a triangle around the opponent | Very slow, with the loudest warning in the game: 1.2 s | The triangle between your three standing posts, each side 6 to 22 m | A full triangle charge. Afterwards all three pieces shatter and re-form after five seconds, so you hold nothing in between. |

Starting damage, out of 100 health: Chip 3 each; Heave 18 with a push of 3.5 m; a returning piece 6 to 14, by the length of its tether; Topple 16 and a knock-down; Span 8 and a push off the line; Capstone 34 and a launch into the air.

A Basalt post is about 2 m tall and 1.1 m across. A single jump does not reach the top; a double jump does.

### How guarding and dodging interact with it

| Situation | What happens |
| --- | --- |
| The opponent guards a Heave | No damage. Your piece drops beside them and stands as a post there. One of their held pieces is knocked out and lodges behind them. |
| The opponent parries a Heave | Your piece shatters, and you are one piece down for five seconds |
| The opponent dashes past a Heave | The piece flies on and stands behind them, so your tether now runs through where they stand. The dodge is not the end of it. |
| The opponent guards or parries a returning piece | A guard stops it at no cost if they are facing it, and a parry shatters it. A guard covers only the front, so a tether from behind has to be stepped off or turned towards. |
| Topple | It counts as a heavy hit. It can be guarded at the cost of a held piece, or avoided by leaving the strip that lights up on the floor. |
| Span | It moves you more than it hurts you. Anyone on the line is pushed to the nearer side before the wall becomes solid. |
| Capstone | It cannot be guarded or parried. The answers are to leave the triangle, to break one of the three posts, or to land a heavy hit during the warning on the Basalt player, who has no guard. |
| The Basalt player guards a heavy hit | The piece knocked out of their ring lands behind them as a post. Sometimes that is cover for a retreat and sometimes it is a wall at their own back. |
| Dashes and posts | A dash cannot pass through a post, so posts shape where both players can dodge |

### Nearest existing kits, and how this one differs

- **Dota 2, Earth Spirit.** He places stone remnants and his other moves kick, roll through and pull them (checked). His stones come from a supply that refills with time, they are not his defence, and he fights from a top-down camera with a mana bar and cooldowns. Basalt has three pieces for ever, and each one out is a third of the guard gone.
- **League of Legends, Xayah.** Her thrown feathers stay on the ground and one move recalls them all, hurting enemies in their path (checked). She makes new feathers constantly and loses nothing by having them out. Call does resemble her recall, and I say so plainly. The difference is that here it is every fighter's rule, the pieces number three, and they are also the guard.
- **Super Smash Bros., Olimar.** He is followed by at most three small creatures, throws them, and whistles them back (checked). They are creatures that cling to the target and can be lost; they do not stay as terrain, and his shield does not depend on them.
- **RUMBLE, a virtual-reality duel.** Players summon rocks with body poses and launch them (checked). There is no fixed number of rocks, no calling them back, and the game is built on physical gestures in a headset.
- **A stone or earth kit as the genre usually builds it.** This is my judgement, and I did not study the benchmark game's move list, as the project's rules require. The usual kit conjures rock from the ground at will, raises a wall on a button and puts on stone armour. Basalt never makes new stone. Every post, wall and strike is made of the same three pieces, and using them costs guard.

## 7. Art direction

### Shape language

- **The arena is a diagram.** A pale, flat floor, and on it the fight draws itself in three marks: rings around the fighters, straight tethers from each lodged piece to its owner, and a triangle when three pieces are out. Anyone can pause on any frame and read who threatens what.
- **Each element owns one solid shape.** Basalt is upright six-sided columns with flat tops: tall and narrow. Ember is low, wide and ragged: a lump of coal in a patch with a jagged edge. Later, Static is thin zigzags hanging in the air and Thorn is curved hooks.
- **Colour says whose it is. Shape says what it is.** Stone and coal are nearly black. Every glow, seam and tether takes its owner's side colour. So when both players pick the same element the two sides still read apart, and no player ever needs to tell two hues apart to know which element they are looking at. A side-two Ember player's coals glow blue.
- **Bodies move like throwers, not like spell-casters.** Animation reference is filmed sport, as the plan's reference rule asks: shot put, discus, handball, bowls, tug of war and vaulting. Wind-ups in throwing sports are large and honest, which is what an opponent needs in order to react.

### Palette

| Use | Hex | Note |
| --- | --- | --- |
| Floor, the pale lake bed | `#E8E2D4` | The lightest large surface, so dark fighters stand out on it |
| Floor cracks and the shadow side | `#C9BFAE` | |
| Sky and far hills | `#D5DADB` | Pale and low in colour, so neither side colour is lost against it |
| Fighters' base: suits, straps, hair | `#2B2A2E` | The darkest large shape on screen |
| Warning marks, dark | `#1B1B1F` | Also the outline colour |
| Warning marks, light | `#FFF7E0` | With the dark: black-and-white dashes around any area about to be hit |
| Basalt body | `#30343A` | Blue-black stone |
| Ember crust | `#5A463C` | Brown-grey coal |
| **Side one**, on the floor | `#D4470E` | Warm vermilion. Shape cue: a single solid tether and a solid ring. |
| Side one, glow on dark material | `#FFB05C` | |
| **Side two**, on the floor | `#173F85` | Cool deep blue. Shape cue: a double tether, like rails, and a broken ring. |
| Side two, glow on dark material | `#62B0FF` | |
| A re-forming piece | `#8F8B84` | A grey hollow outline that fills over five seconds |

Each side has a dark tone for marks on the pale floor and a light tone for glow on dark stone, because no single colour stands out against both.

**What I checked, and how.** I ran the two side colours through a standard computer model of the three common kinds of colour-vision deficiency (Machado, Oliveira and Fernandes, 2009, at full strength) and measured how different they still look, using the CIEDE2000 colour-difference formula. On that scale about 1 to 2 is the smallest difference an eye can see and values above about 20 are plainly different colours (from memory). This is a simulation, not a test with colour-blind players, and the plan's rule still stands: colour is always backed by a shape.

| Pair | Normal vision | Protan | Deutan | Tritan |
| --- | --- | --- | --- | --- |
| Side one against side two, floor tones | 49 | 51 | 61 | 59 |
| Side one against side two, glow tones | 48 | 51 | 55 | 65 |
| For scale: an ordinary red `#D32F2F` against an ordinary green `#388E3C` | 66 | 17 | 5 | 61 |

Contrast, by the web-accessibility formula, where 3 to 1 is the usual minimum for graphics: side one on the floor 3.5 to 1; side two on the floor 7.8 to 1; the glow tones on Basalt 6.9 and 5.5 to 1; on Ember 4.9 and 3.9 to 1; fighters on the floor 11 to 1.

Red-green deficiency is the common kind: about 8% of men and 0.5% of women of European descent, with lower figures in a 2025 worldwide study of children (checked).

### Materials

- Matte surfaces only: chalk, salt, stone, canvas, leather and painted wood. No mirrors, glass, water or polished metal.
- Models are faceted and low in detail, coloured with flat tones and simple gradients, not photographic textures.
- Three master materials cover almost everything: characters, environment, and pieces with their effects. A master material is a shared recipe that many surfaces reuse, which the plan asks for to keep loading smooth.

### Silhouette rules for characters

A silhouette is the outline of a character seen as a flat dark shape.

1. **One body, one skeleton.** At alpha every fighter is the same athletic build on the same skeleton, with one outfit per element. Elements differ in outfit, never in body proportions.
2. **The throwing arm is the loudest part.** One arm carries a heavy sleeve or glove in the side colour; the other arm is plain. An opponent watches that arm.
3. **Three places may change per element, no more:** the shoulder, the forearm and the hip. Basalt is heavy and low, with one large shoulder guard and a thick forearm wrap. Ember is light and tall, with bare arms and a long sash from the hip.
4. **Nothing hides the arms or the waist.** No capes or long sleeves. Cloth hangs below the hip only, where it cannot cover a wind-up or the ring of pieces.
5. **Three values.** Fighters are the darkest thing on screen, the floor is the lightest, and pieces and tethers carry the strongest colour.
6. **The ring of pieces is part of the silhouette.** Three lumps at waist height, never a halo of orbs behind the back, which is a look that belongs to others (section 11).

### Effect language of each alpha element

The plan's two-layer rule: the gameplay layer of an effect is identical on every quality setting and is never hidden; the decoration layer may shrink to nothing.

| Element | Gameplay layer, always shown | Decoration layer, may be switched off |
| --- | --- | --- |
| Basalt | The piece itself as a solid dark lump with glowing seams. A solid tapered streak behind it in flight. The landing ring on the ground. The post as a solid six-sided column, exactly the size of what it blocks. Its tether. For Topple, the post leaning and a dashed strip where it will fall. For Span, the floor line thickening to the wall's footprint. For Capstone, the three edges and a hatched floor inside. | Dust puffs, small stone chips, crack marks that fade, camera shake |
| Ember | The coal as a solid lump with a bright core. A solid streak in flight. The burning patch as a flat disc with a hard jagged edge in the side colour, exactly the size of what it hurts, ringed by low solid flame shapes. Its tether. The same warning marks for its point, line and triangle moves. | Sparks, thin smoke, one small flickering light on the largest moves only |

Every hit area equals a solid shape the player can see. Nothing in either element depends on transparency, heat shimmer or bending of light, which the plan warns are the first things low settings switch off.

### What is on the screen besides the fight

Very little, by design. Two health bars and the round count at the top. Beside each bar, three small piece icons that show each piece's state by shape as well as colour, and a small triangle that fills as the biggest move charges. A dash marker by the crosshair. Ping, as the plan requires. No energy bar and no row of cooldown clocks: a special is ready when its pieces are in place and its icon is lit.

### Why this look is cheap for a small team, and holds up on the minimum PC

- **The arena is a flat plane and a kerb.** One tiling floor material, a painted sky and a handful of props.
- **Pieces and posts are solid objects.** They are ordinary small meshes, the kind of thing Blender and Unreal handle best. The plan's worst frame-rate risk is stacked see-through effects, and this design has almost none.
- **One body with two outfits** instead of two characters.
- **The same piece does many jobs.** Flight, post, wall, falling post and triangle are one mesh family in different states, not seven unrelated effects.
- **No hot spots for the graphics card.** At most six pieces, six tethers and a few warning marks are on the field. The plan's lighting baseline (no Lumen, ordinary shadow maps, one sun) suits a flat matte scene.
- **Low settings and high settings show the same fight.** Everything that matters is in the gameplay layer.

## 8. The alpha arena

A chalked ring 40 metres across on the open lake bed, perfectly flat, edged by a knee-high kerb of pale stone that stops fighters and pieces. Two short fixed walls stand opposite each other at mid-distance, so there is something to play around before the first pieces are out; everything else that blocks or burns is put there by the players. Beyond the kerb are simple stands, the far hills as flat shapes under a still sky, and three tall marker poles of different shapes, so a player always knows which way they are facing. Crossing the ring at a run takes about six and a half seconds with the spike project's current speed.

## 9. What it costs

### Against the plan's estimates

| Item | The plan's estimate | This proposal | Why |
| --- | --- | --- | --- |
| Shared animation clips | 35 to 45 | 41 to 53 | Six to eight new clips every element uses: call one, call all (wind-up and pull), pick up, shove, the stance with no pieces, and the stagger when the last piece is knocked out |
| Clips per element | 10 to 12 | 10 to 12 | Basalt needs 11: three chips, heave start, hold and release, haul start and landing, topple, span, capstone |
| Clips at alpha | 55 to 69 | 61 to 77 | About two to four more animator-weeks at the plan's rate of two to four clips a week |
| Effects per element | No number; one cast, trail and impact per move, so about 20 small effects for a seven-move kit | About 10 groups, most of them the same piece in another state, plus 7 shared ones (tethers, guard, knock-out, shatter, re-form, warning marks, pick-up) | Fewer unrelated effects, and they are solid meshes |
| Sounds per element | Cast, travel, impact and an element layer per move | The same, plus 10 to 12 shared piece sounds: lodge, call wind-up, return, return hit, pick-up, knock-out, shatter, re-form, triangle armed | The call wind-up is the most important sound in the game, because it warns of hits from behind |
| Arena | 4 to 6 weeks per arena after alpha | Less than a typical arena, in my judgement | A flat ring with few props |
| Programming in the prototype | 10 to 14 weeks | Plan for the top of that range, or 2 to 4 weeks more | See below |

Programming, as my estimate for the programmer to correct:

- **New:** the piece and its five states, the ring of held pieces, calling and returning, tethers on the floor, guard that depends on held pieces, and simple piece rules for the practice bot.
- **Pulled forward:** the plan's "walls and solid objects" system. Every element needs a lodged piece, so this system is needed in the prototype, not later.
- **Saved:** no energy economy for attacks to tune, no cooldown display, fewer kinds of projectile, and no spawning of projectiles for heavy attacks. The six pieces exist for the whole round and only change state, which avoids the plan's hardest projectile problem (a newly spawned object cannot be predicted by the engine's ability system).

One more saving matters for a small player base. Tethers and triangles make good single-player drills, such as hitting three targets with one call. That gives the training room something to do when nobody else is online, which the plan asks for.

### What is risky over a network, and how the plan's latency policy handles it

Latency is the delay between two players' computers. The plan's policy: the server decides every hit; shots are decided in the server's own time; guard, parry and dodge are decided on the server with generous windows of 0.25 to 0.3 seconds; nothing is compensated beyond a 150 millisecond round trip.

| Mechanic | The risk | How it is handled |
| --- | --- | --- |
| Where a thrown piece lands | The thrower's screen and the server can disagree, most often when the opponent moved into the path. The spike project already lists this gap. | The server decides. The post or fire only appears a quarter second after the server's answer, on a rising curve, which hides a small correction. |
| Returning pieces | Fast objects, sometimes from behind | The caller stands still, so each piece flies a straight path to a known spot in a fixed 0.45 s. Every computer can work that out from the start time, as the plan asks for moving objects. The server checks hits in its own time. The warning is 0.55 s for one piece and 0.75 s for all. |
| Reacting to a call | A defender needs time to see it and move | With the spike's movement numbers, stepping clear of a tether takes about 0.52 s from the warning at an ordinary 60 ms round trip and about 0.61 s at the plan's 150 ms cap (reaction 0.25 s, the network delay, and 0.21 s to move 83 cm). So at the cap a player standing right beside an enemy piece must dash or guard; a player further along the tether has up to 0.45 s more. This is arithmetic, not a playtest. |
| Guard and parry that need held pieces | Timing, and the count of held pieces | Decided on the server with the plan's windows. The count is the server's. Rarely, a player's screen will start a flick that the server refuses because a piece had just been knocked out. |
| Posts as solid objects | A solid thing appearing inside a fighter | The plan's placement rule: the server moves the landing spot so the finished post is clear of every fighter, and the post becomes solid at a fixed point of its rise. After that it never moves. |
| Haul and the other Go moves | A predicted move to a spot | The plan's predicted dash method, aimed at a piece the server has already confirmed as lodged. If the post breaks during the trip, the trip still ends at the same spot. |
| Span | A wall forming across a fighter | The server pushes the fighter off the line with the plan's rule-driven pushback before the wall is solid. A section that is still blocked does not form. This is the hardest move in the kit to build. If it gives trouble, the fallback is a low kerb that trips. |
| Capstone | A large hit at one instant | One check on the server at a known time: is the fighter inside the triangle. With a 1.2 s warning and the plan's 150 ms cap, a fighter at the centre can walk out of a triangle up to about 15 m a side and needs the dash for a larger one. Arithmetic again. |
| Player-hosted matches | The host sees the true state and has an edge in parries and dodges | The plan accepts this for friendly play and not for ranked play. This proposal changes nothing there. |

Nothing in the design needs a timing window under 100 milliseconds, rewinding of time, or chained hits that depend on exact frames.

## 10. Reference study

Principles only. Nothing below is a move, a name or a look to copy.

| Reference | Genre | The principle taken | Not taken |
| --- | --- | --- | --- |
| ARMS, 2017 | 3D arena fighter | An attack that takes time to come back is a promise the opponent can read: what is out cannot protect you. Checked: fists take time to extend and retract, and throwing both leaves the fighter open until they return. | Stretching arms, grabs, motion controls, its characters and stages |
| Sparc, 2017 | Virtual-reality sport | Holding is defending. Checked: a player's shield works only while they hold their own ball. | One ball, the court, the headset |
| TowerFall | 2D archery party game | Scarce ammunition that must be fetched turns every shot into a decision and every miss into a scramble. Checked: players start with about three arrows, recover them from walls, and can catch one with a dash. | One-hit kills, catching the other player's ammunition |
| Splatoon | Team shooter | A miss should still do something, and the ground should keep a record of the fight. Checked: ink on the ground refills and speeds up its own side and slows the other. | Painted area as the way to win; any paint system |
| God of War, 2018 | Single-player action | The trip home is half the attack, and the wait for it must be capped. Checked: its designers called hitting enemies on the return "basically mandatory", capped the return at 1.5 seconds by raising the speed, and gave the weapon a 0.1 second shake before it leaves. | The weapon, its curved path, its sound |
| Knockout City, 2021 to 2023 | Third-person dodgeball | Big honest wind-ups and a timed catch make a third-person throwing duel readable, and a sport tone keeps a player-versus-player game friendly. Checked: timed catches, curved and lobbed throws, fake throws. | Shared balls lying around the map, catching the opponent's throw, its city look |
| Divekick, 2013 | 2D fighter | Cut the list of actions until spacing and timing are the whole game. Checked: two buttons and no stick. | One-hit rounds, parody characters |
| Persona 5 Tactica, 2023 | Turn-based tactics | A triangle as a finishing move, drawn on the ground so the trap is visible before it closes. Checked: three party members form the triangle and enemies inside are hit. | Turns, allies as the corners |
| League of Legends, the character Xayah | Top-down team game | Objects that stay and can be recalled through enemies make the recall itself the threat. Checked. | The character, feathers, a supply that never runs out |
| Bowls, curling, shot put and tug of war | Real sports | Where a thing comes to rest matters as much as whether it hit, and a throw is a whole-body act with a wind-up anyone can read. My judgement. These are also the animation reference. | |

Two cautionary facts from the same search, about games near this genre: Knockout City closed on 6 June 2023 and Spellbreak, an elemental battle royale with six elements, closed in January 2023 (both checked). The plan's warning about too few players online applies to this proposal as much as to any other.

## 11. The one-game test, applied to this proposal

The test in the plan: if a stranger could map the move list, the screen layout or an arena onto a single existing game, change it.

**Closest by rule: ARMS.** A stranger watching for ten seconds could say "a duel seen from behind, where you throw parts of yourself and you are open while they are out". That is the nearest miss on the rule, and it is real. The mapping stops there. In ARMS a fist comes back by itself within about a second and leaves nothing behind (checked for the return; "leaves nothing behind" is from memory). Lodging, calling, tethers, posts, burning ground, the line and the triangle have no counterpart, so the move lists cannot be laid side by side. Its screen shows health and a gauge for its rush attack (checked); ours shows three piece icons and a triangle. Its stages are themed places with their own tricks (from memory); ours is a bare ring that the players fill.

**Closest by first look: any earth-and-fire fighter, including the benchmark game and Avatar: The Last Airbender.** This is the other honest near miss. Basalt against Ember will read as "rock against fire" at a glance. Four things separate it: stone and fire never appear from nowhere, only from three pieces; colour belongs to the player, so fire can be blue; bodies throw like athletes with no martial-arts forms; and the floor is covered in tethers that no other game in the genre has. If the owner wants more distance, section 13 offers Static in place of Ember as the second alpha element. The benchmark game, as far as our research file shows, is four classical elements with one picked per match and ranked team modes; I did not study its moves and nothing here is taken from it.

**Closest by pillars: TowerFall.** It shares one pillar fully and two partly (section 4). It is a 2D party game for four with one-hit kills, and nothing in its move list, screen or stages maps onto a 3D duel with health, guard and posts.

**Closest single kits: Xayah, Olimar and Earth Spirit.** Each is one character in a large cast, and each has one of this game's ideas: recall through enemies, three thrown followers, placed stones (section 6). A fan of any of them will recognise a principle. None of the three games is built on it.

**Other things the search found.**

- One result described a small single-player project called Orbs Arena, on a personal website, in which a ring of orbs is the player's ammunition and protection, and sending an orb out "opens a gap in your defence". I could not open the page from this session and a second search did not find it again, so treat it as unconfirmed. If it is as described, it is the same first principle in a solo wave-survival game.
- A browser game, ORBz.io, gives each player three orbs circling them, with no throwing or recalling in the description I saw.
- The triangle as a finishing move exists in Persona 5 Tactica, a turn-based game (section 10).
- A ring of orbs floating behind a character's back, used to attack and to shield, is a well-known image from the Naruto series (checked). Our pieces are three rough lumps at waist height, and silhouette rule 6 keeps them that way.

**Spellbreak** let a player carry two elemental gauntlets and combine them (checked). This proposal does not combine elements at all, so the map fails at the first step.

**My judgement.** A stranger could not map this move list, screen or arena onto any one of these games. The risk that remains is the first-glance read of "earth against fire", which is about the alpha pair and not about the rule. The plan asks for this test at every milestone review with a real stranger, and that should happen here too.

## 12. Five candidate internal code names

The plan asks for a neutral name for the repository, the project and the executable. These are ordinary words for birds, a tree and a fruit. None describes the game.

| Name | What the word means | What a web search found on 25 December 2026 |
| --- | --- | --- |
| **Dunlin** | A small wading bird | No game, studio or software with this name in two searches. Nearest names: Dunly, a to-do app, and Dunbel, an inspection app. |
| **Hornbeam** | A tree | No game, studio or software in two searches. Nearest name: Team Hornbuckle, a small studio. |
| **Siskin** | A small finch | No game or software in two searches. Nearest name: Siscia Games, a one-person studio. |
| **Greengage** | A green plum | Nothing with this name in two searches. Several studios begin with "Green", none close. |
| **Fieldfare** | A thrush | Nothing with this name in two searches |

Words I tried and dropped: Tamarack, because a game called Tamarak Trail was released in 2024; Parsnip, because a free game of that name is on itch.io; Trivet, because it means a three-legged stand and so describes this proposal; and Medlar, because it is one letter away from Medal, a game-clip app.

These searches are a first filter only. They are not a search of Steam itself or of the trademark registers, which the plan's legal checklist requires before a name is used in public.

## 13. Open questions for the owner

1. **Is this the game you want to make?** It keeps the elemental duel you asked for, but it takes away the energy bar and free casting and puts three pieces in their place.
2. **Will you allow one to two weeks to test the rule before deciding?** The test fits the spike project's next steps: spheres for pieces, cylinders for posts, throw, lodge, call, and a guard that needs held pieces. Two people play twenty rounds. It passes if both want another round, if the player holding nothing still feels they have choices, and if tethers from behind are seen in time. If it fails, drop this proposal or take the softer version in question 6.
3. **Which second element at alpha: Ember or Static?** Ember is cheaper and gives the plainest contrast with Basalt. Static makes the alpha look less like "earth against fire" and adds play in the air, at the price of harder aiming and an untested idea.
4. **A sport, or something grander?** I chose clubs and seasons because it suits rounds and rematches and keeps the tone friendly. The rule would also survive a more mythic setting.
5. **One body with an outfit per element, or a different character per element?** One body is far cheaper. Different characters are easier to love and to sell.
6. **How strict should the rule be?** The strict version is as written: no held pieces, no guard and no flick. A softer version lets a fighter with no pieces guard weakly, or keeps the flick always available. I recommend testing the strict version first, because it is the one a player feels.
7. **Whose colour is whose?** Either each player always sees themselves in the cool colour and the opponent in the warm one, so that warm always means danger, or sides are fixed for everyone. Spectators need fixed sides in both cases.
8. **Only knock-outs, or also ring-outs?** Pushing a fighter over the kerb could win a round. It would suit Basalt and the sport setting, and it would change how every push is tuned.
9. **After alpha, may a player mix kinds?** For example two Basalt pieces and one Ember. Four elements give twenty different sets of three from the same art, which is cheap variety, but every mixed line and triangle needs a rule.
10. **What are the pieces called in the world, and are the element names right?** "Pieces", Basalt, Ember, Static and Thorn are working names. I avoided Cinder and Briar because a fire fighter in Killer Instinct and a League of Legends character already have those names (checked).
11. **Free to play or paid?** The plan leaves this open. One point from this proposal: the three pieces are on screen all match, so they are the natural thing to offer as cosmetic items without selling power.

## Sources

Read on 25 December 2026 through search-engine extracts, not by opening the pages. One page, guillemserra.cat, could not be opened because it is outside this session's allowed network hosts.

- **ARMS:** [Nintendo UK, ARMS 101](https://www.nintendo.co.uk/News/2017/August/Get-fighting-fit-with-our-ARMS-101-1249313.html), [GameSpot review](https://www.gamespot.com/reviews/arms-review/1900-6416696/), [ARMS Wiki, attributes](https://armswiki.org/wiki/ARMS_(equipment))
- **Sparc:** [Tom's Hardware hands-on](https://www.tomshardware.com/news/sparc-vr-cross-platform-ccp-games,33780.html), [UploadVR review](https://uploadvr.com/sparc-review-tron-battle-arena/), [PlayStation Blog](https://blog.playstation.com/2017/06/12/fast-paced-virtual-sport-sparc-coming-to-ps-vr-in-2017/)
- **TowerFall:** [GameSpot review](https://www.gamespot.com/reviews/towerfall-ascension-review/1900-6415688/), [Giant Bomb](https://www.giantbomb.com/tower-fall/3030-42848/)
- **Nidhogg:** [GameSpot review](https://gamespot.com/reviews/nidhogg-review/1900-6415634/), [Wikipedia](https://en.wikipedia.com/wiki/Nidhogg_(video_game))
- **Splatoon:** [Nintendo, gameplay](https://splatoon.nintendo.com/en/gameplay/), [Inkipedia](https://www.splatoonwiki.org/wiki/Splatoon_series)
- **Xayah:** [League of Legends Wiki](https://wiki.leagueoflegends.com/Xayah)
- **Earth Spirit:** [Strafe guide](https://www.strafe.com/articles/read/earth-spirit-guide/), [Dota 2 Wiki](https://dota2.fandom.com/pt/wiki/Earth_Spirit)
- **Olimar:** [SmashWiki, Olimar](https://www.ssbwiki.com/Olimar_(SSBU)), [SmashWiki, Whistle](https://www.ssbwiki.com/Whistle)
- **RUMBLE:** [Steam page](https://store.steampowered.com/app/890550/RUMBLE), [UploadVR](https://www.uploadvr.com/rumble-delivers-demanding-earthbending-duels-on-quest/)
- **Knockout City:** [Gematsu on the closure](https://gematsu.com/2023/02/knockout-city-to-end-service-on-june-6-private-hosted-server-edition-to-be-released-for-pc), [Push Square beginner guide](https://www.pushsquare.com/guides/knockout-city-tips-and-tricks-for-beginners), [PC Gamer review](https://www.pcgamer.com/knockout-city-review/)
- **Spellbreak:** [Wikipedia](https://en.wikipedia.org/wiki/Spellbreak), [PC Gamer on the closure](https://www.pcgamer.com/wizard-royale-spellbreak-is-shutting-down-next-year/)
- **God of War, 2018:** [Game Developer, Recalling the Leviathan Axe](https://gamedeveloper.com/design/recalling-the-leviathan-axe), [PowerUp Gaming](https://powerup-gaming.com/2018/05/03/recalling-leviathan-axe-god-of-war)
- **Divekick:** [PlayStation Blog](https://blog.playstation.com/2013/04/03/divekick-a-tale-of-two-buttons/), [Steam page](https://store.steampowered.com/app/244730/)
- **Persona 5 Tactica:** [Samurai Gamers, Triple Threat](https://samurai-gamers.com/persona-5-tactica/p5t-triple-threat-guide/), [Gamer Guides, basics](https://www.gamerguides.com/persona-5-tactica/guide/getting-started/basics)
- **Other finds:** [Orbs Arena, not opened](https://guillemserra.cat/projects/orbs-arena), [ORBz.io](https://orbz.io/), [Truth-Seeking Ball, Naruto wiki](https://naruto.fandom.com/wiki/Expansive_Truth-Seeking_Ball)
- **Names avoided:** [Cinder, Giant Bomb](https://giantbomb.com/wiki/Characters/Cinder), [Briar, GameSpot](https://gamespot.com/articles/league-of-legends-reveals-new-champion-briar-the-restrained-hunger/1100-6517410/), [Tamarak Trail on Steam](https://store.steampowered.com/app/1591220/), [Parsnip on itch.io](https://bunbirb.itch.io/parsnip)
- **Colour vision:** [Nature Eye](https://www.nature.com/articles/eye2009251), [worldwide prevalence review, 2012](https://pubmed.ncbi.nlm.nih.gov/22472762/), [global meta-analysis, 2025](https://pubmed.ncbi.nlm.nih.gov/40769301/), [Rocket League colour-blind mode](https://www.epicgames.com/help/c-202300000001622/c-202300000001682/how-do-i-enable-color-blind-mode-in-rocket-league-a202300000014419)
- **In this repository:** [build plan](../../build-plan/01-plan.md), [engineering notes](../../build-plan/02-engineering-notes.md), [animation pipeline](../../build-plan/03-animation-pipeline.md), [benchmark research](../../research/flowbound-org.md), [spike project](../../../Spike/README.md)
