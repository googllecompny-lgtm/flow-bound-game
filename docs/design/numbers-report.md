# Numbers report: what the move table means in play

**Generated file. Do not edit it by hand.** It was written on 25 December 2026 by the command below. After changing a number in the table, run the command again and this file is rewritten.

```bash
python3 tools/numbers/moves.py report
```

Designers tune the game in the move table, `Spike/ArenaSpike/Content/Data/SpikeMoves.csv`. This report says whether that table is sound and what its numbers mean in a fight: how much damage a second, how long the energy lasts, whether a defender can react, how far a jump goes.

Everything here is arithmetic on the table and on constants read from the spike's code. **Nothing was measured in a running game**: the spike has never been built or run. The numbers are starting values for the team to tune. Each section says how its numbers are worked out and what it assumes; the last two sections list where every number comes from and what the report cannot know.

## Inputs

The fingerprint is a short code that changes whenever the file's content changes. If a file's fingerprint today differs from the one below, this report is out of date.

| File | What is read from it | Fingerprint |
| --- | --- | --- |
| `Spike/ArenaSpike/Content/Data/SpikeMoves.csv` | The move table | `ce9398d43da3` |
| `Spike/ArenaSpike/Source/ArenaSpike/Combat/SpikeMoveData.h` | The fields of the row struct, which are the table's columns | `1fd6252e75df` |
| `Spike/ArenaSpike/Source/ArenaSpike/Combat/SpikeMoveData.cpp` | The copy of the table that is built into the code | `e62365de576e` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeGameplayEffects.cpp` | Energy regeneration | `b4f107d4db2a` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeAttributeSet.cpp` | Starting health, energy and walking speed | `97d7cfe52e66` |
| `Spike/ArenaSpike/Source/ArenaSpike/Character/SpikeCharacter.cpp` | Body size, walking and jump numbers | `06e0b2a1fa4c` |
| `Spike/ArenaSpike/Source/ArenaSpike/Combat/SpikeProjectile.cpp` | The limits the code puts on a shot's speed, size and flight time | `cf5771b0d4a5` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeAbility_ProjectileAttack.cpp` | The limits on wind-up and recovery, and which rows the shots read | `e8df09f7fa7f` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeAbility_ProjectileAttack.h` | The head start the server gives a shot | `9e991f81a9ee` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeGameplayAbility.cpp` | Whether one attack blocks another | `c53df667e2d0` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeAbility_Dash.cpp` | The limit on the dash's duration, and whether gravity is off during it | `422fa1bc4fdc` |
| `Spike/ArenaSpike/Source/ArenaSpike/Abilities/SpikeAbility_HitReact.cpp` | How long a hit takes control away | `b10312cd7f2e` |
| `Spike/ArenaSpike/Config/DefaultEngine.ini` | Gravity and the server's update rate, where the project sets them | `04faeb06a883` |
| `docs/build-plan/01-plan.md` | The timing ranges for attacks and the reaction time of a defender | `502a10906807` |
| `docs/build-plan/02-engineering-notes.md` | The network delay the plan designs for | `1708843d1c04` |

## 1. Is the table sound?

**Yes, with 1 warning to read.** The check found no errors: every column matches a field of the row struct in the code, every value is a number, and every row name is unique.

Warnings:

- line 4, Dash, column DashDuration: the dash moves at 2600 cm/s (520 cm in 0.2 s), which is 390 cm in one network round trip of 150 ms. The engine smooths position errors of up to 256 cm on other players' screens (and beyond 384 cm it teleports the character), so a late or refused dash would show as a jump. Rule of thumb of this tool, not an engine limit: keep the dash at or below 1707 cm/s, or accept the risk and let the test at 150 ms decide.

A warning means the table loads but a number may not be what was meant. Run the check before every play test:

```bash
python3 tools/numbers/moves.py validate
```

## 2. The moves at a glance

| Shot | Wind-up | Recovery | Full cycle | Energy | Damage | Shot speed | Shot radius | Range | Pushback | Stun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LightShot | 130 ms | 240 ms | 370 ms | 6 | 7 | 5200 cm/s | 10 cm | 60 m | 45 cm | 140 ms |
| HeavyShot | 480 ms | 420 ms | 900 ms | 22 | 19 | 3400 cm/s | 22 cm | 50 m | 190 cm | 320 ms |

- **Wind-up** is the time from the button press to the shot leaving. **Recovery** is the time after that before the character can act again. **Full cycle** is the two together: the earliest moment the same shot can start again.
- **Stun** is how long a hit takes control away from the target: the longest of the slide (PushbackDuration), HitStunTime and 0.05 s, which is how the code works it out.

| Dash | Distance | Duration | Speed | Energy |
| --- | ---: | ---: | ---: | ---: |
| Dash | 520 cm | 200 ms | 2600 cm/s | 25 |

## 3. Damage

| Shot | Damage a second, firing without a pause | Damage per energy | Damage a second once the bar is empty |
| --- | ---: | ---: | ---: |
| LightShot | 18.92 | 1.17 | 14.00 |
| HeavyShot | 21.11 | 0.86 | 10.36 |

How these are worked out:

- Full cycle = wind-up + recovery (the earliest moment the next shot of the same kind can start).
- Damage per second = Damage / full cycle.
- Damage per energy = Damage / EnergyCost.
- Damage per second once the bar is empty = Damage x regeneration / EnergyCost.

Assumed: every shot hits, and the button is pressed again the moment the recovery ends. The frame or so between one shot ending and the next starting is left out, so real figures are slightly lower.

## 4. Energy

A full bar holds 100 energy. It refills at 12 a second, in steps of 1.2 every 0.1 s. An empty bar is full again after 8.33 s.

Using one move again and again, without a pause, from a full bar:

| Move | Cost | Uses in a row | That lasts | Damage dealt by then | Afterwards |
| --- | ---: | ---: | ---: | ---: | ---: |
| LightShot | 6 | 61 shots | 22.57 s | 427 | one shot every 0.5 s |
| HeavyShot | 22 | 7 shots | 6.3 s | 133 | one shot every 1.83 s |
| Dash | 25 | 4 dashes | 0.8 s |  | one dash every 2.08 s |

How these are worked out:

- The n-th press in a row (counting from 0) can be paid while full bar - n x cost + regeneration x n x interval is at least the cost.
- Time to refill an empty bar = full bar / regeneration per second.
- The interval is the full cycle for a shot and the dash's duration for a dash.

The game adds energy in small steps, and the tool treats it as a steady flow, so the true count can differ by one use.

## 5. Bringing 100 health to zero

| Shot | Hits | Energy for those hits | Time at point-blank range | Time at 10 m | Time at 20 m |
| --- | ---: | ---: | ---: | ---: | ---: |
| LightShot | 15 | 90 | 5.31 s | 5.5 s | 5.69 s |
| HeavyShot | 6 | 132 | 4.98 s | 5.27 s | 5.57 s |

How these are worked out:

- Hits = health / Damage, rounded up.
- Time = wind-up + (hits - 1) x full cycle, plus the flight time at the distance, plus any wait for energy.

Time runs from the first button press to the last hit. Assumed: every shot hits, the target starts with 100 health, and the attacker starts with a full bar.

## 6. Can the defender react?

A defender needs time to see a shot and time for the answer to count. This section takes two figures from the plan. Both are assumptions, not measurements:

- **Reaction time, 200 ms to 250 ms.** What the plan allows a person for reacting to something they see.
- **Network delay, 60 ms to 75 ms.** The plan's figure for one trip between a player's machine and the server.

Best case for the defender: 200 + 60 = 260 ms. Worst case: 250 + 75 = 325 ms. The tables show what is left of the flight time after that. A minus sign means the shot arrives before the defender can do anything.

**LightShot** (5200 cm/s, wind-up 130 ms)

| Distance | Flight time | Left after the shot leaves: best | worst | Left after the wind-up starts: best | worst |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 m | 96 ms | -164 ms | -229 ms | -34 ms | -99 ms |
| 10 m | 192 ms | -68 ms | -133 ms | +62 ms | -3 ms |
| 20 m | 385 ms | +125 ms | +60 ms | +255 ms | +190 ms |
| 40 m | 769 ms | +509 ms | +444 ms | +639 ms | +574 ms |

Too close to react: inside 6.8 m to 10.1 m when the defender reacts to the wind-up, inside 13.5 m to 16.9 m when the defender reacts only to the shot leaving (best case to worst case).

**HeavyShot** (3400 cm/s, wind-up 480 ms)

| Distance | Flight time | Left after the shot leaves: best | worst | Left after the wind-up starts: best | worst |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 m | 147 ms | -113 ms | -178 ms | +367 ms | +302 ms |
| 10 m | 294 ms | +34 ms | -31 ms | +514 ms | +449 ms |
| 20 m | 588 ms | +328 ms | +263 ms | +808 ms | +743 ms |
| 40 m | 1176 ms | +916 ms | +851 ms | +1396 ms | +1331 ms |

The wind-up of 480 ms is longer than the worst case of 325 ms, so a defender who watches the attacker always has time to react. One who reacts only to the shot leaving is too late inside 8.8 m to 11.1 m.

What the defender still has to do in the time that is left, for a shot aimed at the middle of the body:

| To get clear of | Sideways distance | With a dash | Already moving sideways at walking speed | From a standstill |
| --- | ---: | ---: | ---: | ---: |
| LightShot | 48 cm | 18 ms | 77 ms | 151 ms |
| HeavyShot | 60 cm | 23 ms | 97 ms | 171 ms |

How these are worked out:

- Flight time = distance / ProjectileSpeed.
- Time left for the defender = flight time - reaction time - one-way delay.
- Counting the wind-up: time left = wind-up + flight time - reaction time - one-way delay.
- Distance inside which there is no time to react = ProjectileSpeed x (reaction time + one-way delay).
- Sideways distance to get clear of a shot aimed at the middle of the body = capsule radius + ProjectileRadius.
- Time to cover a distance from a standstill = square root of (2 x distance / MaxAcceleration) until walking speed is reached, then distance / speed.

The delay is counted once, as the plan words it. A defender on a slow connection loses more: their machine shows the shot late, and their answer reaches the server late.

## 7. Shots that fall

**HeavyShot** falls at 245 cm/s2 (980 x its ProjectileGravityScale). A shot with gravity scale 1 falls like a dropped object.

| Distance | Flight time | Drop below a straight line |
| --- | ---: | ---: |
| 5 m | 147 ms | 3 cm |
| 10 m | 294 ms | 11 cm |
| 20 m | 588 ms | 42 cm |
| 40 m | 1176 ms | 170 cm |
| 50 m, where the shot is removed | 1471 ms | 265 cm |

Fired level by a standing character, the shot touches flat ground after 31.9 m, short of its range of 50 m. To reach farther the player has to aim above the target.

For scale: the body is 184 cm tall.

How these are worked out:

- Drop = 1/2 x 980 x ProjectileGravityScale x flight time squared.
- A level shot from a standing character touches flat ground after ProjectileSpeed x square root of (2 x (capsule half height + MuzzleUp - ProjectileRadius) / (980 x ProjectileGravityScale)).

## 8. Dash

**Dash** covers 520 cm in 200 ms: 2600 cm/s, 4.2 times walking speed. A walking character covers 124 cm in the same time. Gravity is off while it lasts, so a dash in the air stays level.

It costs 25 energy, so a full bar holds 4 dashes. Used back to back, with the energy that comes back in between counted, a full bar gives 4 dashes (20.8 m in 0.8 s), and after that one dash every 2.08 s.

Speed and the network. In one network round trip of 150 ms this dash covers 390 cm. That is above this tool's rule of thumb of 256 cm, which a dash of 1707 cm/s would just meet.

Where the rule of thumb comes from: two machines can disagree about a dash for about one round trip, for example when the server refuses a dash the player's machine has already started, or when a position update arrives late. The engine smooths position errors of up to 256 cm on other players' screens; a larger error shows as a jump. 150 ms is twice the largest one-way delay the plan designs for. This is a rule of thumb, not a limit in the engine. The play test at that delay decides.

How these are worked out:

- Dash speed = DashDistance / DashDuration.
- Dashes from a full bar = full bar / EnergyCost, rounded down.

## 9. Movement

From the numbers in the character's constructor (`Spike/ArenaSpike/Source/ArenaSpike/Character/SpikeCharacter.cpp`).

| What | Value | How it is worked out |
| --- | --- | --- |
| Body | 76 cm wide, 184 cm tall | twice the capsule's radius and half height |
| Walking speed | 620 cm/s | the MoveSpeed attribute |
| Reaching walking speed from a standstill | 0.15 s, over 46 cm | walking speed / MaxAcceleration |
| Stopping from walking speed | about 0.08 s, over about 19 cm | see below |
| Gravity on the character | 1960 cm/s2 | 980 x GravityScale |
| Jump height | 147 cm | JumpZVelocity squared / (2 x gravity) |
| Time to the top of a jump | 0.39 s | JumpZVelocity / gravity |
| Air time of a jump on flat ground | 0.78 s | 2 x JumpZVelocity / gravity |
| Double-jump height | 295 cm | 2 x jump height |
| Longest flat jump, one jump | 4.81 m | walking speed x air time |
| Flat double jump, second jump at the top | 8.21 m | walking speed x (2 + square root of 2) x JumpZVelocity / gravity |
| Flat double jump, second jump just before landing | 9.62 m | walking speed x 2 x air time |
| Tallest step walked up without a jump | 45 cm | MaxStepHeight |

- Unreal's character jump is a plain arc: it leaves the ground at JumpZVelocity (760 cm/s) and gravity (1960 cm/s2) pulls it back. A jump in the air sets the upward speed to JumpZVelocity again, so a second jump made at the top of the first adds one more jump height.
- Heights are how far the feet rise above the take-off point. Flat jumps assume full walking speed from take-off to landing.
- Stopping from walking speed with no input: speed falls at (GroundFriction x BrakingFrictionFactor) x speed + BrakingDecelerationWalking, so time = ln(1 + F x v / B) / F and distance = v / F - B / F squared x ln(1 + F x v / B). The tool solves this exactly; the engine works in small steps, so its own figure differs a little. Dividing the speed by BrakingDecelerationWalking alone would give 0.18 s; the friction makes the stop quicker than that.

## 10. What stands out

The tool's own reading of the current numbers. Each point is worked out from the tables above and changes when the numbers change. They are observations for the designers to weigh, not rules.

1. **The heavy shot wins a short burst and loses a long exchange.** Firing without a pause, HeavyShot does 21.11 damage a second, 12% more than the 18.92 of LightShot. Per energy it gives 0.86 damage, 26% less than the 1.17 of LightShot. HeavyShot empties a full bar after 6.3 s and then falls to 10.36 damage a second. LightShot empties a full bar after 22.57 s and then falls to 14.00 damage a second. So the heavy shot is ahead only while its bar lasts; over a longer exchange the light shot does more damage for the same energy. What the heavy shot adds is the hit itself: 190 cm of pushback and 320 ms of stun, against 45 cm and 140 ms. Emptying a health bar takes 5.31 s with LightShot (15 hits) and 4.98 s with HeavyShot (6 hits).

2. **Energy limits HeavyShot and hardly matters for the rest.** LightShot: a full bar pays for 61 in a row, and 15 hits empty a health bar, which leaves room for 46 misses. HeavyShot: a full bar pays for 7 in a row, and 6 hits empty a health bar, which leaves room for 1 miss. One Dash costs as much as 4.2 LightShot or 1.1 HeavyShot.

3. **HeavyShot can always be reacted to; LightShot cannot at close range.** LightShot leaves no time to react inside 6.8 m to 10.1 m, even for a defender who watches the wind-up; for one who reacts to the shot leaving, inside 13.5 m to 16.9 m. HeavyShot gives itself away: its wind-up of 480 ms is longer than the 260 ms to 325 ms a defender needs, so 155 ms to 220 ms are left even at point-blank range. Reacting is not yet dodging: to get clear of LightShot the defender still has to move 48 cm sideways, which takes 18 ms with a dash and 151 ms on foot from a standstill. The reaction time and the delay are the plan's assumptions.

4. **HeavyShot has to be aimed high at long range.** HeavyShot drops 42 cm by 20 m and 170 cm by 40 m; the body is 184 cm tall. Fired level it touches the ground after 31.9 m, short of its range of 50 m, so the last 18.1 m of the range exist only for a player who aims above the target.

5. **A HeavyShot hit at long range guarantees a LightShot hit.** A hit stuns, and the attacker can fire again after the recovery. At point-blank range the target gets at least 230 ms to act between two hits (LightShot, then LightShot). But the second hit lands while the target is still stunned, and so cannot be dodged, with: HeavyShot followed at once by LightShot, from 22.6 m out to 50 m. The reason is flight time: LightShot flies faster than HeavyShot, so the farther away the target, the sooner the second shot arrives behind the first. Check that this is meant. A shorter stun, a longer recovery of the first shot, or a shorter range works against it. Worked out as: time between two hits = recovery of the first shot + wind-up of the second + flight time of the second - flight time of the first; the target can act for that time minus the first hit's stun.

6. **The dash is fast for a game played over a network.** Dash moves at 2600 cm/s, 4.2 times walking speed. In one round trip of 150 ms it covers 390 cm, above this tool's rule of thumb of 256 cm (section 8). Whether that shows as rubber-banding is exactly what the test at 150 ms is for; if it does, a longer DashDuration or a shorter DashDistance is the first thing to try. Back to back, 4 dashes cross 20.8 m in 0.8 s and leave too little energy for another.

7. **A double jump clears cover up to 295 cm high and gaps up to 9.6 m wide.** One jump lifts the feet 147 cm and lasts 0.78 s. A double jump reaches 295 cm, 1.6 times the height of the body (184 cm). On flat ground one jump carries 4.8 m, and two carry up to 9.6 m when the second is made just before landing. An arena that wants a wall or a gap to stop a character has to make it bigger than that.

## 11. Where each number comes from

The move table gives the numbers of each move. Everything else is read from the files below. "Engine default" means the spike's code does not set the value, so Unreal Engine's own value applies (read in the engine's 5.9.0 source).

| Number | Value | Read from |
| --- | --- | --- |
| Energy returned per second | 12 energy/s | SpikeGameplayEffects.cpp, line 8 |
| Time between two energy refills | 0.1 s | SpikeGameplayEffects.cpp, line 9 |
| Starting health | 100 | SpikeAttributeSet.cpp, line 8 |
| Largest health | 100 | SpikeAttributeSet.cpp, line 9 |
| Starting energy | 100 | SpikeAttributeSet.cpp, line 10 |
| Largest energy (a full bar) | 100 | SpikeAttributeSet.cpp, line 11 |
| Walking speed (the MoveSpeed attribute) | 620 cm/s | SpikeAttributeSet.cpp, line 13 |
| Body capsule radius | 38 cm | SpikeCharacter.cpp, line 38 |
| Body capsule half height | 92 cm | SpikeCharacter.cpp, line 38 |
| Walking speed before the attribute is linked | 620 cm/s | SpikeCharacter.cpp, line 57 |
| Walk acceleration | 4200 cm/s2 | SpikeCharacter.cpp, line 58 |
| Braking on the ground | 3400 cm/s2 | SpikeCharacter.cpp, line 59 |
| Ground friction | 9 | SpikeCharacter.cpp, line 60 |
| Braking friction factor | 2 | engine default (not set in SpikeCharacter.cpp) |
| Gravity scale of the character | 2 | SpikeCharacter.cpp, line 61 |
| Jump launch speed | 760 cm/s | SpikeCharacter.cpp, line 62 |
| Air control | 0.55 | SpikeCharacter.cpp, line 63 |
| Braking in the air | 300 cm/s2 | SpikeCharacter.cpp, line 64 |
| Jumps before landing | 2 | SpikeCharacter.cpp, line 65 |
| Time the jump button can be held for extra height | 0 s | SpikeCharacter.cpp, line 66 |
| Tallest step walked up without jumping | 45 cm | engine default (not set in SpikeCharacter.cpp) |
| Farthest jump in position another player's machine still smooths | 256 cm | engine default (not set in SpikeCharacter.cpp) |
| Jump in position beyond which another player's machine teleports the character | 384 cm | engine default (not set in SpikeCharacter.cpp) |
| Shortest wind-up the code allows | 0.01 s | SpikeAbility_ProjectileAttack.cpp, line 92 |
| Shortest recovery the code allows | 0.01 s | SpikeAbility_ProjectileAttack.cpp, line 211 |
| Slowest shot the code allows | 100 cm/s | SpikeProjectile.cpp, line 76 |
| Smallest shot the code allows | 2 cm | SpikeProjectile.cpp, line 78 |
| Shortest flight time the code allows | 0.1 s | SpikeProjectile.cpp, line 80 |
| Longest flight time the code allows | 10 s | SpikeProjectile.cpp, line 80 |
| Shortest dash the code allows | 0.05 s | SpikeAbility_Dash.cpp, line 127 |
| Shortest hit reaction the code allows | 0.05 s | SpikeAbility_HitReact.cpp, line 44 |
| A slide must be longer than this to happen | 1 cm | SpikeAbility_HitReact.cpp, line 49 |
| A slide must last longer than this to happen | 0.01 s | SpikeAbility_HitReact.cpp, line 49 |
| Largest head start the server gives a remote player's shot | 0.075 s | SpikeAbility_ProjectileAttack.h, line 64 |
| World gravity | -980 cm/s2 | engine default (not set in DefaultEngine.ini) |
| Dedicated-server updates per second | 60 per second | DefaultEngine.ini, line 30 |
| Start-up of a light attack (plan) | 100 to 170 ms | 01-plan.md |
| Recovery of a light attack (plan) | 200 to 300 ms | 01-plan.md |
| Start-up of a heavy attack (plan) | 330 to 670 ms | 01-plan.md |
| Reaction time of a defender (plan's assumption) | 200 to 250 ms | 01-plan.md |
| One-way network delay (plan's assumption) | 60 to 75 ms | 02-engineering-notes.md |

## 12. What this report does not know

- **Nothing was played.** The spike has never been built or run. Every figure is arithmetic on the table and the code as written.
- **Every shot is assumed to hit.** Aiming, dodging, cover and the size of the arena are not modelled, so damage a second and time to zero health are upper limits.
- **Reaction time and network delay are the plan's assumptions**, not measurements of this game or of its players.
- **The dash threshold is a rule of thumb** chosen by this tool. Only a test over a real or simulated connection shows whether a dash rubber-bands.
- **Timing is idealised.** Regeneration is treated as a steady flow, and the frame or so between one move ending and the next starting is left out.
- **Engine behaviour was read, not observed.** How Unreal imports the table, shapes a jump, brakes a character and moves a shot was read in the Unreal Engine 5.9.0 source.
- **Row kinds are inferred.** A row counts as a shot when it has a shot speed, a range or damage, as a dash when it has a dash distance or duration, and as light or heavy when its name begins with that word.
