# Review of the identity proposals: production and play

As of 25 December 2026. One judge's review of [proposal A](proposal-A.md), [proposal B](proposal-B.md) and [proposal C](proposal-C.md), through one lens only: what each would cost this team to build, and how good a one-against-one competitive game it would be. Originality, the setting and how well each fits what the owner asked for are other judges' work. Nothing here is decided. The owner decides.

## How to read this

- **Scores** are 0 to 10 and marked hard. A 7 means I would be content to build the proposal as written.
- **Checked** means I read it in this repository or worked it out from the learning spike's numbers (walking speed 6.2 m a second, full speed after 0.15 s, a dash of 5.2 m in 0.2 s). Two outside facts were checked by web search and are marked. Everything else is my judgement.
- **Nobody has played any of these designs.** Every remark about how a fight would go is a prediction.
- A **tell** is the visible warning before a hit. A **round trip** is the time a message takes to go from a player's PC to the server and back.

## The one sum this review leans on

The plan's latency policy says the server decides every hit in its own time and nothing is rewound. A defender therefore sees a tell half a round trip late, and their answer reaches the server half a round trip late. So:

**time left to act = tell − one round trip − reaction time**

I used 0.25 s for reaction, the plan's upper figure, and two round trips: 60 ms (ordinary) and 150 ms (the plan's cap).

- If the answer is a **button**, such as guard, the time left only has to be above zero.
- If the answer is **walking off the shape**, the time left must also cover the walk. With the spike's numbers that is about 0.2 s to leave a line 1 m wide from its middle, and about 0.5 s to leave a circle of 2.5 m radius from its centre.

Two of the three proposals take away the protected dash (a dash during which you cannot be hit), and one also takes away the parry. That is good for the network, but it turns every tell into a question of walking distance.

## Verdict in one table

| | A: three pieces | B: the drawing floor | C: pieces in play |
| --- | --- | --- | --- |
| **Score** | **6.5** | **5.5** | **6** |
| Animation clips at alpha (plan: 55 to 69) | 61 to 77 | 60 to 70 | 40 to 46 |
| Largest production risk | Solid posts in the first prototype | A curved movement for the second element | Little; the smallest build |
| Largest play risk | Many rules; floor marks cannot be seen at range | The free light attack beats the geometry | Tells too short to answer online; pieces too small to read |
| Needs rollback networking, physics-driven play or windows under 100 ms | No | No | No |

None reaches 7. Each has faults I would want fixed before building it.

## Proposal A: three pieces

**Score: 6.5.** The best game of the three on paper and the most expensive to build. With the changes below I would be content to build it.

### What it costs

| Item | What A claims | My reading |
| --- | --- | --- |
| Clips at alpha | 61 to 77 | Believable. It is 6 to 8 over the plan, and the excess can be removed (change 5). |
| Effects | About 10 groups an element, plus 7 shared | Agreed, and cheap: solid meshes, almost nothing see-through. |
| Sound | The plan's set, plus 10 to 12 shared | The call warning carries gameplay, because it announces a hit from behind. It has to be right in the prototype; the plan brings audio in at the vertical slice. |
| Interface | Three piece icons a side, a triangle, a dash marker | Light. The cooldowns of 7, 8 and 12 seconds still need showing. |
| Prototype programming | Top of the plan's 10 to 14 weeks, or 2 to 4 more | I would plan 4 to 8 more. |

Why more programming than A says (my judgement):

- **The plan's wall system moves into the first prototype.** The plan's prototype is light and heavy attack, guard and dash. Basalt adds solid objects that appear mid-fight, block dashes, fall over, join into walls and can be stood on.
- **"No spawning" saves less than claimed.** A piece still has to leave the thrower's hand at once on the thrower's own screen and then agree with the server's flight. That is the same work as the plan's cosmetic twin projectile.
- **New solid objects against predicted movement.** A player's PC runs its own movement about half a round trip ahead of the server. A post that turns solid at the same clock time on both machines blocks a step on the server that the player's PC allowed, and the player snaps back. The cure is known but is custom work, and A can have six posts standing.

### How each mechanic behaves at 120 to 150 ms

| Mechanic | Behaviour | Verdict |
| --- | --- | --- |
| Heave | At least 0.9 s from wind-up to landing, with a ring on the ground | Safe |
| Call | I re-ran A's sums and they hold. At 150 ms a defender halfway along a tether has 0.38 s and needs 0.21 s to step off. Beside the piece they have 0.15 s, so they dash or guard. | Safe, and the best-argued mechanic in the three documents |
| Topple | 0.5 s tell. At 150 ms, 0.10 s is left: enough to dash or guard, not to walk. | Acceptable, because A's dash protects |
| Capstone | One server check at a known time. At 150 ms a defender can walk 4.5 m; the edge of a 15 m triangle is 4.3 m from its centre. | Safe |
| Posts | See above | The main risk |
| Haul | Up to 20 m in 0.35 s, ending on a top 1.1 m across | Predictable, but landing on so small a top is fiddly |
| Span | A wall forming across a fighter | The hardest move, as A says |
| Guard needing held pieces; parry | The server's count rules; the plan's parry window | Fits the policy. No cost for a missed parry is stated. |

Six pieces is few actors, and nothing needs physics or a tight window.

### Play quality

- **Decisions per exchange: the most of the three.** Every throw has two purposes (hit, or place), every piece out is guard given up, and both players can see the trade.
- **Answers.** Section 6 names two or three for every strong move.
- **Reading at 20 m: the weak point.** The design depends on lines on the floor. Proposal B worked out, and I confirmed, that a line 10 cm wide lying across the view 20 m away is a third of a pixel thick at 1080p from the spike's camera. The most dangerous piece is the one behind you, which the camera does not show; A relies on a sound for it.
- **Snowball** (a lead that feeds itself): low, because pieces always return within five seconds. One hole: Chip is meant to "interrupt a wind-up", Call is a wind-up of a second or more, and a fighter with no pieces cannot guard. If chips interrupt Call, that fighter may never get a piece back.
- **Five minutes.** The first-minute script in section 3 is the best teaching in the three documents. The full rule set is large: five piece states, a guard that sheds pieces, three post moves.
- **The matchup.** Solid things that block both players against burning ground that hurts one is a real asymmetry, worth replaying. Ember has no written kit yet.

### Changes without which A should not go ahead

1. **Run the test in A's own question 2 first,** at 120 to 150 ms simulated delay, and add one question: can the fighter with nothing in hand get pieces back while being chipped?
2. **Build Ember first and Basalt second.** Burning ground needs no solid objects, so the rule is proven without the riskiest system, and walls arrive where the plan already puts them.
3. **For the alpha, cut Span and standing on posts.** Haul lands beside a post.
4. **Stand the marks up** (see B), and add a marker at the player's feet pointing to pieces behind the camera (see C).
5. **Share the throw, heavy throw and call body clips between elements** (see C). That brings the alpha to about 53 to 69 clips, inside the plan.
6. **Write two missing rules:** what a missed parry costs, and that light hits do not interrupt a Call.

## Proposal B: the drawing floor

**Score: 5.5.** The safest to engineer and the easiest to read on screen. My doubt is whether the lines and arcs would decide fights or only decorate them.

### What it costs

| Item | What B claims | My reading |
| --- | --- | --- |
| Clips at alpha | 60 to 70 | On plan |
| Effects | About 10 small effects and 6 meshes for Cord | The cheapest of the three: one line at different lengths, and no fire, water, smoke or glow |
| Sound | Set, taut, strike, impact, largely shared | Cheap, and the team can record it |
| Interface | A tape of ten segments with a picture on each held one | A custom widget; moderate |
| Programming | A "mark" part, one to two weeks; the pool, small | Agreed. The mark part, which draws a shape and tests the hit from the same numbers, is worth building whichever proposal wins. |

Two costs B understates (my judgement). Cord's Fence is the plan's wall system, in element one, though only one stands at a time. Compass's swing round a planted point is sustained movement along a curve, which the engineering notes say needs its own movement mode in C++; B's fallback, a straight dash, should be the plan of record.

### How each mechanic behaves at 120 to 150 ms

| Mechanic | Behaviour | Verdict |
| --- | --- | --- |
| Line strikes as a hit type | One server test at a time set in advance. No projectile, no bones, nothing to predict. | The simplest hit type in the three proposals |
| Long strike after the lock (0.2 s), Pluck (0.3 s), Fence strike (0.35 s) | Time left is about zero at 60 ms and below zero at 150 ms | Cannot be reacted to online. B's example says the opponent "has 0.3 seconds to guard, jump or get off the line". Over the internet they do not. |
| The attacker's view | The attacker's picture of the defender is 150 to 200 ms old at the cap. A walking defender covers about a metre in that time, and the strip is a metre wide. | "It went through him" will be common. B's alternative, letting the attacker's PC report the hit, would hit defenders who had left the line on their own screen. Wider strips are the better cure. |
| Parry | A parry has to be pressed before the lock is seen. It costs no span, and no cost for missing is stated. | A guess, and possibly a free one |
| Ruled floor | 0.9 s tells; 0.5 s left at the cap, 0.2 s needed | Safe and fair |
| Haul, Fence, the pool returning late | As B describes | Fits the policy |

The short locks are not tight windows; they are checks of where the defender already stood. That is robust over a network, to B's credit, but it is not what pillar 1 promises.

### Play quality

- **The marks are either easy to leave or impossible to answer.** A walking defender clears a 1 m line in 0.22 s. With a long tell they walk out; with a short lock the result depends on where they already stood. For scale: a typical line shot in League of Legends is 140 units wide against a character 65 units in radius (checked) moving at about 330 units a second (from memory), so walking clear takes about 0.4 s. B's lines are roughly twice as easy to leave.
- **The free light attack is the best move in the kit.** A flick chain does 21 damage in 1.2 s, reaches 30 m at 50 m a second, costs nothing and works while moving. Every other attack costs span, announces itself and can be walked out of. My prediction: strong players strafe and flick, and the geometry becomes scenery. That is a difference that is not better to play.
- **The pool is a stamina bar.** Dash, heavy attack and guard take span and return it on a timer. Only a pin and a fence "hold" it, four segments of ten at most. One shared pool is a proven idea and the guard-break rule is good; it is not new.
- **The board is thin.** At most one pin and one fence stand. A and C leave far more on the floor to think about.
- **Reading at 20 m: the best of the three,** and the only proposal that did the sum. Marks stand 0.8 m tall, 38 pixels at 20 m, and each side has a pattern as well as a colour.
- **Snowball:** low. **Five minutes:** the easiest to teach ("leave the dashed shapes").
- **The matchup.** Straight against round is the clearest contrast in the three documents, but Compass is a five-line sketch.

### Changes without which B should not go ahead

1. **Weaken the light attack:** about half the damage, or a span cost.
2. **Decide what a line is:** a tell that can be answered (0.6 s or more at this width), or a check of position (then say so, and widen strips to 1.5 to 2 m). Settle it with B's own third test at 120 to 150 ms.
3. **Give a missed parry a cost.**
4. **Write the Compass kit before sign-off,** with the straight dash as its movement.
5. **Correct the worked example in section 5.**

## Proposal C: pieces in play

**Score: 6.** By far the cheapest, and honest about what it cuts. As written, its numbers do not deliver its own second pillar at the plan's latency cap, and it is the least worked-out of the three.

### What it costs

| Item | What C claims | My reading |
| --- | --- | --- |
| Clips at alpha | 40 to 46, saving one to three animator-months | Believable. Light, heavy and pull are one set of body clips for every element; there is no parry, knockdown or launch; and left and right dashes and flinches are mirrored by the engine, a feature Unreal does have (checked: Epic documents a Mirror Data Table). |
| Effects and sound | About 24 effects and 32 sounds | Roughly half a conventional kit; plausible with one shared marker kit |
| Interface | Not described | A gap; see "reading" below |
| Programming | Piece life cycle, marker kit, a ring pointing to pieces behind you | The smallest build: no walls, close-range hits, parry or knockdown in the alpha |

### How each mechanic behaves at 120 to 150 ms

| Mechanic | Behaviour | Verdict |
| --- | --- | --- |
| All damage | A flying piece or a marked area, decided in the server's time | Exactly the plan's projectile rule; the close-range rule and the parry window are not needed |
| Dodging a thrown piece | C alone says plainly that a 20 m a second shot is up to 3 m further along on the server than on the defender's screen at the cap. My sum agrees. | Honest. Its cure, drawing an opponent's shot ahead by the viewer's own delay, is cheap for straight shots and unproven. |
| Pull | 0.35 s of lines, then pieces at 25 m a second. At 150 ms it can be walked off only if the piece is more than about 5.7 m away. The lines are not drawn until the pull starts. | Too short. Guard helps only a defender already facing the piece. |
| Burst | 0.5 s ring, 2.5 m radius, cannot be guarded. At 150 ms, 0.10 s is left: walking covers 0.2 m, a dash about 2 m. | Every burst costs one of the defender's two dashes. A blocked piece drops at the defender's feet, and from there nothing gets out at the cap. Each hit is an eighth of their health. |
| Two tosses that collide | Each PC flies its shots locally; the server decides that they met | Players will see shots pass through each other and jump back. Cut it. |
| Skate, resting pieces, Hailfall | As C describes | Fits the policy |

### Play quality

- **Decisions per exchange: good.** Pull or burst from the same resting pieces is a real guess with different answers (leave the line, or leave the circle). Throw or keep, and hit or clean up, are real too.
- **Answers are thin.** Guard covers the front only and breaks on the third block; there is no parry and no protected dash. That is sound for the network only if tells are long enough to walk out of, and two are not.
- **Reading at 20 m: the weakest of the three.** A fist-sized piece is about six pixels across at 20 m, so a ball cannot be told from a wedge. Flat rings and lines have A's problem. The lines a defender must stay off are invisible until 0.35 s before the hit: up to six, some from behind. The opponent's stock is on a rack on their back, which faces away from you in a duel.
- **Eight health pips** are easy to read and hard to tune: the smallest change to any hit is an eighth of a round.
- **Snowball:** low. **Five minutes:** yes; the same hands for every element helps.
- **The matchup: the least evidence.** Sharing the body moves is the saving and also the risk. Hail and Cinder differ in arc, ripening and recall, and Cinder is one row of a table. Ripening does give the opponent a job (clear the piece within three seconds), which is promising.
- **Against A:** guard here is separate from the pieces, so A's sharpest idea, that a thrown piece is guard given up, is missing.

### Changes without which C should not go ahead

1. **Apply the sum at the top of this review to every tell.** Burst: about 0.8 s, or a radius near 1.5 m, or let guard stop it. Pull: draw the lines all the time, as A does, or lengthen the tell to 0.6 s or more.
2. **Make pieces readable:** 30 to 40 cm with an upright marker, and the opponent's stock on screen.
3. **Cut colliding tosses.**
4. **Write Cinder's kit and the screen layout** before sign-off.
5. **Try 12 to 16 pips against 8** in the first playtest.

## Ranking

| Place | Proposal | Score | In one line |
| --- | --- | --- | --- |
| 1 | A: three pieces | 6.5 | The most to decide in every exchange, with the delay sums done properly. Costs the most, and its floor marks do not read at range. |
| 2 | C: pieces in play | 6 | The cheapest build by one to three animator-months. Its tells are too short and its pieces too small as written; both are numbers that can be fixed. |
| 3 | B: the drawing floor | 5.5 | Safest engineering and best on-screen reading. Weakest case that its new parts make a better fight. |

The scores are close and all three are untested. Read together:

- **A and C are the same family:** pieces you own stay where they land and come back through the opponent. A is the better game and C the better budget.
- **B is the other family,** marks drawn and then struck. Its best parts are rules of presentation and can be lifted out.

**My recommendation: A's rule, at C's size, drawn B's way.**

### Ideas the strongest proposal should adopt

From C:

- **Same hands for every element:** one set of throw, heavy throw and call clips. A already says an element differs in "one thing only: what a piece does when it lands".
- **Mirrored left and right clips** for dashes and flinches.
- **The ring at the player's feet** that points to pieces behind the camera.
- **Drawing an opponent's shot ahead by the viewer's own delay,** as one spike experiment.
- **No parry in the first prototype.** Prove throw, lodge, call and guard first.

From B:

- **Marks stand up.** Nothing that decides a hit is only paint on the floor; warnings are upright, about 0.8 m tall.
- **One grammar for every warning:** dashed (not real yet), solid (locked), struck.
- **The mark part** that draws a shape and tests the hit from the same numbers.
- **Range lines every 4 m** on the arena floor, and **side by pattern as well as colour.**
- **The four cheap tests** in B's section 13.

### What all three leave open

- **Stalling.** All three give a timed-out round to the fighter with more health, and none stops the leader from running or hiding. One cheap, network-safe answer is an arena edge that closes in over the last 30 seconds on a fixed timetable. Whichever proposal wins should test one.
- **A tell budget in the move table.** Each move should record its tell, its intended answer (button or walk) and the distance to safety, so the sum at the top of this review can be checked for every move.
- **Walking speed.** All three did their sums with the spike's 6.2 m a second. That number decides every tell and every shape, so fix it before tuning anything else.

## Sources

- In this repository: [build plan](../../build-plan/01-plan.md), [engineering notes](../../build-plan/02-engineering-notes.md) (latency policy, walls, effects), [animation pipeline](../../build-plan/03-animation-pipeline.md) (clip counts and rates), and the spike's source for movement numbers (`Spike/ArenaSpike/Source/ArenaSpike/Character/SpikeCharacter.cpp`, `Abilities/SpikeAttributeSet.cpp`, `Content/Data/SpikeMoves.csv`).
- Checked by web search on 25 December 2026, from search extracts and not the pages themselves: [Epic, Mirroring Animation in Unreal Engine](https://dev.epicgames.com/documentation/unreal-engine/mirroring-animation-in-unreal-engine); [League of Legends Wiki, Dark Binding data](https://wiki.leagueoflegends.com/en-us/Template:Data_Morgana/Dark_Binding) (width 140, character radius 65).
- The sums can be redone by hand from the formula in the second section. The scratch script is not in the repository.
