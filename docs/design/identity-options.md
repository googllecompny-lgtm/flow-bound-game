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

Measured: the two side colours differ by 50 in normal vision and by 50, 57 and 55 in the simulations. They are almost the same brightness as each other, so each side's pattern (dashes and stripes against dots) is doing real work. Side one's contrast with the floor drops to 2.7 to 1 in one simulation, so it needs its dark outline.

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

## My recommendation

**Take A's rule (three pieces: throw them or guard), with the changes below. Keep B as the fallback.** This is my judgement, not a finding.

Why A:

1. **Both judges point at it.** The play judge ranks A first and sums up the best version as "A's rule, at C's size, drawn B's way". The originality judge ranks A last as written, but calls its rule "the strongest original idea on the table" and puts it at 7 to 7.5 once changed.
2. **It is the nearest to what you asked for.** It is still an elemental duel seen over the shoulder, with light and heavy attacks, guard, dash, double jump, special moves and one biggest move.
3. **Its faults can be fixed on paper.** They are about which elements come first, what things are called, the setting and how warnings are drawn. B's main doubt, whether its lines would decide a fight or only decorate it, can only be settled by playing.

**It is close.** B has the higher total as written (13 against 11.5) and is the safer pick. What would tip it to B:

- You would be happy to make a game with no fire, stone or ice in it at all.
- The short test below fails for the three-piece rule.
- Programmer time is tighter than the plan assumes. B is the simplest to program.

C is not my pick as a whole, but its best ideas are used below.

### Exactly what I changed in A

| # | Change | Where it comes from |
| --- | --- | --- |
| 1 | **Stone against fire is gone from the alpha.** The first element is **Burr**: a spiny seed case that opens where it lands and grows the longer it is left. Suggested second element: **Coal**, the old Ember renamed, hottest when it lands and dying down. Stone posts come after the alpha as **Slate**, a slab stood on end | Originality judge (no stone against fire; rename Ember). Play judge (no solid objects in the first prototype) |
| 2 | Static is dropped. **Hail**, which bounces once before settling, takes the fourth place | Originality judge |
| 3 | **Nothing rises out of the floor.** A lodged piece is the same object, opened out. Line and triangle moves are made of the pieces and the lines between them | Originality judge; B's and C's own rules |
| 4 | Same dry lake bed, but **no ring sport**: no clubs, seasons, stands or ring-outs. Crews settle claims by duel, as in C. Pieces are never flat discs | Originality judge; C |
| 5 | **Warnings stand up**, about 0.8 m tall, in one grammar for everything: dashed (not real yet), solid (locked), struck. Each side has a pattern as well as a colour. Range lines every 4 m on the floor | B, through the play judge |
| 6 | **Same hands for every element**: throw, heavy throw and call are one set of animations; left and right dashes and flinches are mirrored by the engine. Clip count back to about 53 to 69 (the play judge's estimate) | C, through the play judge |
| 7 | **No cooldown clocks.** A special costs a piece for five seconds or a dash charge instead of a timer | A's own promise, which its kit broke; originality judge |
| 8 | Cut from the alpha: the two-post wall, standing on posts, launches into the air. No parry in the first prototype; when it is added, a missed parry leaves you without guard for 0.6 s. Light hits do not interrupt a call | Play judge; C |
| 9 | A ring at your feet points to pieces behind the camera. The triangle is capped at 15 m a side so it can be walked out of at the plan's network limit | C; play judge's sum |
| 10 | Every move records its warning time, the intended answer and the distance to safety, so the delay sum can be checked. A stall-breaker is tested. Walking speed is fixed before anything is tuned | Play judge |
| 11 | Code name Dunlin dropped | Proposal B's search; originality judge |

**One change is mine and goes against a judge.** The play judge asked for the burning-ground element to be built first. I kept the reason (no solid objects in the first prototype) but put Burr first. A search today confirmed what the originality judge had only from memory: one Dota 2 character has exactly three fire "remnants" that he sends out, travels to and explodes ([wiki](https://dota2.fandom.com/wiki/Ember_Spirit), read through search extracts). Three fire pieces you travel to should not be the first face of this game.

**What the changes cost.** The cover-against-burning-ground matchup the play judge liked is postponed with the posts. And nobody has reviewed the combined version: the judges read A, B and C, not this. It needs its own originality check, and the test below.

**The test before signing** (one to two weeks, in the existing spike project): spheres for pieces; throw, lodge, call, and a guard that needs held pieces. Two people play twenty rounds at 120 to 150 ms of simulated delay. It passes if both want another round, if the fighter holding nothing still has choices and can get pieces back while being shot at, and if lines from behind are seen in time. Add one line strike and one pin from option B to the same spike, so the fallback is tested in the same fortnight.

The full draft for the recommended version is in [differentiation-sheet-DRAFT.md](differentiation-sheet-DRAFT.md).

## What you need to decide

| # | Question | Suggested answer |
| --- | --- | --- |
| 1 | Which option? | A with the changes above; B if the test fails or you prefer it |
| 2 | Two weeks to test before signing? | Yes. It is the cheapest way to find out |
| 3 | Is a first element that is not fire acceptable? | Yes, with a heat element second. If fire must come first, say so and it gets a redesign to keep clear of the Dota character |
| 4 | Second alpha element: Coal (cheap, no walls) or Slate (cover; a sharper contrast; needs the wall system and extra weeks)? | Coal. Decide at the end of the prototype, when the cost of walls is known |
| 5 | Strict rule (holding nothing means no guard) or a softer one? | Test the strict one first; it is the one players will feel |
| 6 | One body with an outfit per element, or a character per element? | One body for the alpha |
| 7 | Side colours fixed, or "you are always the cool colour"? | Fixed, with a setting to swap them |
| 8 | Ask the lawyer now, not at the later title review? | Yes, whichever option wins: the Avatar and pro-bending distance for A, *The Rithmatist* for B |
| 9 | Code name | Larch |

Still open from the build plan and not settled here: free to play or paid, the skeleton route, the rig tool, the store and version control.

## Code names that survived the checks

A code name is the neutral internal name for the repository, the project and the program file. The three drafts' searches contradicted one another, and the originality judge sorted them out.

- **Cleanest on today's evidence:** Larch, Hornbeam, Fieldfare, Cobnut.
- **Nothing found, checked less:** Siskin, Greengage, Pumice. **Not re-checked:** Fescue, Comfrey.
- **Dropped:** Dunlin (an existing studio), Teasel (sounds like a 1997 game, *Teazle*), Plover (three small games). **Avoid:** Quince (two developers of that name), Medlar (one letter from Medal, a game-clip app).

My suggestion is **Larch**: five letters, one spelling, nothing found by two separate agents. That is weak evidence: a few web searches read as extracts. It is fine for an internal name. Anything shown in public still needs the Steam search, the trade-mark search and the lawyer's review that the plan lists.

## What this page is and is not

- Options drafted and reviewed by AI agents on 25 December 2026. **The owner decides.**
- Facts about other games came from web searches read as extracts, on that day. The judges' reviews say which are checked and which are from memory: [originality](identity/review-originality.md), [production and play](identity/review-production-and-play.md).
- Every number is a starting value. Nobody has played any of this.
- Whatever is chosen has to pass the plan's one-game test again at every milestone, with a real stranger.
