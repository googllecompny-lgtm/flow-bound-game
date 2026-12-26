# The bot bench

Plays matches with the spike's practice bot in a second or less, without Unreal Engine. Made on 26 December 2026, because a cloud session cannot run Unreal and the bot had been tried in one situation only.

```bash
tools/bot-bench/bench.py table
```

plays the standard cases, 24 matches of 90 seconds each, and prints one line per case. It takes about a quarter of a minute.

```bash
tools/bot-bench/bench.py match --level Hard --person bot --seed 3 --verbose 1
```

plays one match and prints the bot's own log lines. The head of [bench.py](bench.py) lists the options. It needs `clang++` or `g++` with C++20 and nothing else.

## What is real and what is a stand-in

| Real, from the spike | Stand-in, in `FakeUnreal.h` and `bench.cpp` |
| --- | --- |
| `Bot/SpikeBotController.cpp` and `.h`, `Bot/SpikeBotRules.cpp`, compiled unchanged | Every Unreal type and function they use |
| `SpikeMoves.csv` and `SpikeBotLevels.csv` | Abilities: start-up, recovery, cost, dash, push and stun as plain timers |
| The arena's layout file | Traces against boxes; a round pillar is a square one, as in the spike without the kit meshes |
| | Walking: sliding along walls, 45 cm steps, plain jump arcs, simple acceleration |

The person at the other end is a script: `still`, `hold` (goes back to its place when a hit pushes it), `strafe`, `circle` (runs round the centre slab), or a second `bot`. Except for the bot it never shoots.

## How far to trust it

It agrees with the one match that was played in the real engine: Hard against a host who stood still, 90 seconds. For the bot as it was then:

| | Real engine, 25 December 2026 | Bench, average of 24 matches |
| --- | --- | --- |
| Shots fired | 122 | 118 |
| Knockouts | 8 | 7.9 |
| Target first seen after | 5 s | 3.6 s |
| Lost sight of the target | 19 times | 4 times |

So it is good for comparing one version of the bot with another, and for finding a bot that gets stuck, circles or walks off the floor. It flatters the bot at the edges of cover, as the last line shows. It says nothing about the network, about how the bot looks or feels, or about anything in the engine that the stand-in leaves out. **A result here is not a test in Unreal.** After a change to the bot, the checks under "Bot checks" in [Spike/README.md](../../Spike/README.md) are still to be done.

## What it found on its first day

| Found | Before | After the correction |
| --- | --- | --- |
| Two bots chased each other round the centre slab for ever, always on opposite sides. The same with one bot and a target standing on the slab | Out of sight for up to 88 of 90 seconds; standing at the foot of the slab the bot never saw a target on top of it | At most 11.5 seconds |
| At the edge of cover the bot turned on the spot, because each tick with a blocked shot changed its mind | 83 changes of movement and 28 about-turns a minute (Normal, target stands still) | 22 and 12 |
| On the bare level (`?Arena=0`) the bot walked off the edge of the floor when the target stood near it | 22 to 51 of 60 matches, by case, on a floor of 40 m by 40 m | 0 of 60 in every case |

Easy is still easier than Normal, and Normal easier than Hard: 1.7, 6.1 and 8.5 knockouts in 90 seconds against a target that stands still.

## Reading the table

`open %` is the share of the match in which the bot had a clear shot, `worst` the same in the worst match. `lost/m` counts how often a minute it lost sight, `hidden` is the longest time in seconds without seeing the target in any match. `moves/m` counts changes between coming closer, strafing and backing off, `turns/m` counts about-turns. `KO` and `KO'd` are knockouts given and taken in a match.
