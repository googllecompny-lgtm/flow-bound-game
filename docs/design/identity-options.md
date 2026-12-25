# The game's identity: three options to choose from

As of 25 December 2026. **This is a set of options drafted by AI agents in one day. Nothing here is decided: the owner decides.** Nobody has played any of these designs. The names and code names below have only been through quick web searches; the Steam and trade-mark searches and the lawyer's review in the [build plan](../build-plan/04-online-release-legal.md) still have to be done before any name is used in public.

The build plan asks for a **differentiation sheet** before any move is animated: one page that says what makes this game its own (its world, its elements, three design rules and the moves of the first element). Three agents each drafted one, and two judges reviewed all three: one for **originality** (how close is it to something that exists), one for **production and play** (what it costs this team, and how good a duel it would be). This page is the comparison.

Words used below: an **element** is the kind of power a fighter picks for a match. A **kit** is the list of moves of one element. A **tell** is the visible warning before a hit lands. The **alpha** is the first public version: one against one, two elements, one arena.

## The choice in three paragraphs

**Option A, "three pieces".** Each fighter owns exactly three lumps of their element. A lump you hold is your guard; a lump you throw is your attack, and it stays where it lands, joined to you by a line, until you pull it back through whoever stands on that line. Two lumps out make a line, three make a triangle. It is the nearest of the three to the elemental fighter you asked for, and the judges agree its rule is the freshest idea on the table. **Main cost:** it is the most expensive to build, and as first written it looks too much like stone against fire, so it needs the most changes before it is safe to make.

**Option B, "the drawing floor".** No fire, water, earth or air at all. Fighters are builders who duel with drawing instruments on a huge pale floor: one snaps straight lines with a cord, the other swings arcs with a compass. Every hit is drawn as a dashed shape before it becomes solid. It is the most original and the safest to program. **Main cost:** it is the furthest from an elemental game, and the play judge doubts that its lines and arcs would actually decide a fight.

**Option C, "pieces in play".** A leaner cousin of A: six stones a fighter, thrown, left lying and pulled back, with no energy bar, no punches, no split-second parry and one set of throwing animations for every element. It is by far the cheapest: about a third fewer animations. **Main cost:** it gets cheap by cutting things players expect from a fighter, and its first element's moves sit too close to one existing character in another game.

**In short:** I recommend **A with changes**, with **B as a close second**. The reasons, and what would tip it the other way, are in [the recommendation](#my-recommendation).

## How to read the scores

Each judge scored from 0 to 10 and marked hard: a 7 means "I would be content to build this as written". The two judges looked at different things, so the total out of 20 is only a rough guide. Scores are for the proposals **as written**; each judge also listed changes that would raise them.

| | A: three pieces | B: the drawing floor | C: pieces in play |
| --- | --- | --- | --- |
| Originality | 5 | **7.5** | 5.5 |
| Production and play | **6.5** | 5.5 | 6 |
| Total out of 20 | 11.5 | **13** | 11.5 |
| Originality after its required changes | 7 to 7.5 | 8 | 6.5 to 7 |
| Animation clips for the alpha (plan: 55 to 69) | 61 to 77 | 60 to 70 | 40 to 46 |

The palette boards below were made by a [script in this repository](identity/make_palette_boards.py). It simulates the three common kinds of colour-blindness with a published model (Machado, Oliveira and Fernandes, 2009) and measures how far apart the two side colours stay (CIEDE2000 colour difference: about 2 is the smallest step an eye can see; I set 20 as the pass mark). **All three options pass in every simulation and no colour had to be changed.** A simulation is not a test with colour-blind players.

## Option A: three pieces

Full text: [proposal-A.md](identity/proposal-A.md)

**What a match feels like.** You start with three dark lumps circling your waist. You hurl one like a shot-putter; it lands and stays, and a line now runs across the floor from it to your feet. Throw all three and your guard button does nothing. So you plant your feet and haul, and the lumps fly home along their lines, hitting whoever is in the way. Every second you are counting: how many do I hold, how many do they hold, and who is standing on whose line.

**What makes it its own.** One purse: the same three pieces are attack, guard and reach, with no energy bar. Where a piece lands, it stays. One piece is a point, two a line, three a triangle, each a stronger move that leaves less to guard with.

**The two alpha elements, as written.** Basalt, whose pieces stand as stone posts, and Ember, whose pieces lie as burning ground.

**The look.** A pale, flat lake bed that the fight draws on like a diagram; near-black fighters and pieces; colour says whose a thing is, never which element it is, so blue fire exists. Fighters move like throwers, not martial artists.

![Palette board for option A](img/identity-A.png)

Measured: the two side colours differ by 49 in normal vision and by 51, 61 and 59 in the three simulations (the same figures proposal A reported). Side one's brightness contrast with the floor drops to just under 3 to 1 in one simulation, so it needs its dark outline.

**What the judges liked.** "The most original idea in any of the three proposals" (originality). The most real decisions in every exchange, network delay sums done properly, and the best first-minute teaching (production and play).

**What they require to be changed.**

- Do not ship stone against fire as the alpha pair, and let nothing rise out of the floor. Beside a fire thrower, that is the signature picture of Avatar and of its arena sport, pro-bending.
- Rename Ember and Static: with Basalt they line up with three linked characters in Dota 2.
- Drop the ring sport with clubs and seasons, and ring-outs for good.
- Build the burning-ground element first and the posts second; cut the two-post wall and standing on posts from the alpha. The judge expects 4 to 8 extra programmer-weeks otherwise, not the 2 to 4 claimed.
- Make warnings stand upright: a line painted on the floor 20 m away is a third of a pixel thick.
- Share the throwing animations between elements to get back inside the plan's clip count.
- Run a one-to-two-week test with network delay before signing.

## Option B: the drawing floor

Full text: [proposal-B.md](identity/proposal-B.md)

**What a match feels like.** A row of upright dashes appears across your path: that is where a line will strike. You have a moment to step off it or jump it. Your opponent has planted a peg behind you, and the dashed line from the peg to them sweeps across the floor as they move. You raise a screen to cut the floor in two, which ties up part of your one pool of effort until it falls. Nothing ever hits you that was not drawn first.

**What makes it its own.** Drawn before it is real. One pool, called span, that is held by what you leave standing, not spent. The shape is the element: you dodge a line by stepping sideways and an arc by stepping in or out.

**The two alpha elements.** Cord (straight lines) and Compass (arcs around a planted point). No classical elements at all.

**The look.** A pale plaster floor in a ship-building loft, dark figures, two side colours, upright dashed marks. No fire, water, smoke or glow anywhere.

![Palette board for option B](img/identity-B.png)

Measured: the two side colours differ by 50 in normal vision and by 50, 57 and 55 in the simulations. They are almost the same brightness as each other, so each side's pattern (dashes and stripes against dots) is doing real work.

**What the judges liked.** The only proposal the originality judge would build as written: nothing in it maps onto a game. The safest engineering, the cheapest effects and the best on-screen reading; it is the only proposal that worked out what can be seen at 20 m (production and play).

**What they require to be changed.**

- Ask the lawyer early about *The Rithmatist*, a 2013 novel about duels fought with drawn lines. Until then: the word "chalk" nowhere, no drawn creatures, no school.
- No closed ring may ever surround a fighter (the Compass sketch breaks this once).
- Weaken the free light attack. As written it is probably the best move, so strong players would ignore the lines and just shoot.
- Decide whether a line is a warning you can react to (then it needs 0.6 seconds or more) or a check of where you already stood (then widen it). As written the short ones cannot be reacted to over the internet.
- Give a missed parry a cost, and write the Compass kit before signing.

## Option C: pieces in play

Full text: [proposal-C.md](identity/proposal-C.md)

**What a match feels like.** Six stones ride on a rack on your back. You toss them one at a time or heave three as a lump. Misses lie where they fell. Later you pull them all home through your opponent, or burst them where they lie, and the opponent has to guess which. There is no parry, no punch and no safe dodge: you live by not standing on a line or in a circle.

**What makes it its own.** Your misses stay in play. Read shapes, not split seconds. Same hands for every element: one set of throwing moves, and only the stones differ.

**The two alpha elements.** Hail (a faceted ball that flies straight) and Cinder (a wedge that is lobbed and gets stronger the longer it lies).

**The look.** A worked-out quarry of flat cut planes; masked field workers; each element owns one shape; the two side colours are the only strong colours on screen.

![Palette board for option C](img/identity-C.png)

Measured: the two side colours differ by 59 in normal vision and by 63, 70 and 61 in the simulations, the widest gap of the three. But both are close to the grey floor in brightness (1.1 to 1.9 to 1 in every case), so the dark outline is carrying them. If C is chosen, lighten or darken the floor.

**What the judges liked.** Cheapest by a wide margin, saving one to three months of animation; the smallest network risk; honest about what it cuts. The only proposal that spotted pro-bending and wrote rules against it.

**What they require to be changed.**

- Four of Hail's seven moves match one character in League of Legends (Xayah), not two as the proposal says. Redesign two of them and give the pull something of its own.
- Rename Cinder, which is a fighter's name in another game.
- Lengthen the warnings: two of them cannot be escaped at the plan's network limit.
- Make the stones bigger (30 to 40 cm) so they can be seen at range, and try 12 to 16 health marks instead of 8.
- Write the second element and the screen layout, and do the search work the other two did.

*(Recommendation and the remaining sections follow.)*
