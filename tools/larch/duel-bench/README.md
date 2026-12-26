# duel-bench: bots play Larch without Unreal

```bash
python3 tools/larch/duel-bench/duel.py table
```

plays 120 rounds of every pairing of bot level and element in about 20 seconds.

```bash
python3 tools/larch/duel-bench/duel.py match --a Hard --b Normal --ea Coal --eb Burr
```

shows one pairing in detail; add `--verbose 1 --rounds 1` for every event of a round. `--set Throw.Damage=22` or `--set Hard.GuardChance=0.5` tries another number without changing a file, as often as you like. `Dummy` is an opponent that stands still.

## What is real and what is imitated

| Part | |
| --- | --- |
| The bot (`Bot/LarchBotController.cpp`, `LarchBotRules.cpp`) | The game's own file, unchanged |
| What pieces and zones do, whom they hit, guard and damage rules, which shape the R key makes | The game's own functions, cut out of the source by `duel.py` each time |
| All numbers | `LarchMoves.csv`, `LarchBotLevels.csv`, `Yard_01.json` |
| How long each move takes, what interrupts what, the dash, the input buffer | Imitated in `duel.cpp`, after `Abilities/LarchAbilities.cpp` |
| Walking, jumping, shots, walls | Imitated, simple |
| Network, animation, camera, sound, picture | Not there |

So it finds dead ends, bots that get stuck or play badly, moves nobody uses, and numbers that are far off. It does not prove that the game runs, and it does not say whether it is fun: two bots are not two people.

When a function that it cuts out is renamed, it stops and says so; correct the list `TAKEN` in `duel.py`. When the timing of a move changes in `LarchAbilities.cpp`, change it in `duel.cpp` too.

## What it found on 26 December 2026

The first version of the rules and the bot, before anybody could play it:

- The flick, the small shot, dealt half of all damage and stopped heavy throws in their wind-up. Calls, guards and shapes hardly mattered. Now a light hit does not stop a throw, a call or a shape, the flick deals 2 instead of 3, and call, line and point deal more. About 60 % of the damage comes from the pieces.
- The bot never travelled to a piece and never laid out a triangle. It does both now, guards when it sees a throw coming, and sometimes throws past its target to call the piece back through them.
- It took standing still on purpose for being stuck.

Results after that (share of rounds won by the better level: Normal against Easy 82 to 94 %, Hard against Normal 69 to 81 %, Hard against Easy 96 to 99 %; Burr against Coal of the same level 42 to 50 %; a round between two Normal bots lasts 55 s on average).
