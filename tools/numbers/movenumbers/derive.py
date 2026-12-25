"""Derived numbers: what the table and the code's constants mean in play.

Every number is worked out from the table and the code as written; nothing is
measured in a running game. The formulas are collected in ``FORMULAS`` so the
report can print them next to the numbers.

Exact fractions are used wherever the arithmetic is exact. Floats appear only
where a square root or a logarithm is needed. Times are in seconds, distances
in centimetres.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, Optional, Tuple

from . import game, rules
from .loader import Inputs
from .model import MoveRow, MoveTable, is_dash, is_shot, weight

ZERO = Fraction(0)

#: Distances at which travel time and drop are listed: 5, 10, 20 and 40 m.
DISTANCES = (Fraction(500), Fraction(1000), Fraction(2000), Fraction(4000))

FORMULAS: Dict[str, str] = {
    "cycle": "full cycle = wind-up + recovery (the earliest moment the next shot of the same kind can start)",
    "dps": "damage per second = Damage / full cycle",
    "damage_per_energy": "damage per energy = Damage / EnergyCost",
    "sustain": "the n-th press in a row (counting from 0) can be paid while "
               "full bar - n x cost + regeneration x n x interval is at least the cost",
    "sustained_dps": "damage per second once the bar is empty = Damage x regeneration / EnergyCost",
    "refill": "time to refill an empty bar = full bar / regeneration per second",
    "hits_to_zero": "hits = health / Damage, rounded up",
    "time_to_zero": "time = wind-up + (hits - 1) x full cycle, plus the flight time at the distance, "
                    "plus any wait for energy",
    "travel": "flight time = distance / ProjectileSpeed",
    "left": "time left for the defender = flight time - reaction time - one-way delay",
    "left_with_windup": "counting the wind-up: time left = wind-up + flight time - reaction time - one-way delay",
    "no_reaction": "distance inside which there is no time to react = ProjectileSpeed x (reaction time + one-way delay)",
    "drop": "drop = 1/2 x 980 x ProjectileGravityScale x flight time squared",
    "landing": "a level shot from a standing character touches flat ground after "
               "ProjectileSpeed x square root of (2 x (capsule half height + MuzzleUp - ProjectileRadius) "
               "/ (980 x ProjectileGravityScale))",
    "reach": "reach = ProjectileSpeed x flight time allowed, where the code allows MaxRange / ProjectileSpeed "
             "seconds (never less than 0.1 s, never more than 10 s)",
    "hit_reaction": "time a hit takes control away = the longest of PushbackDuration, HitStunTime and 0.05 s",
    "follow_up": "time between two hits = recovery of the first shot + wind-up of the second + flight time of the "
                 "second - flight time of the first; the target can act for that time minus the first hit's stun",
    "dodge_clear": "sideways distance to get clear of a shot aimed at the middle of the body = "
                   "capsule radius + ProjectileRadius",
    "dodge_standing": "time to cover a distance from a standstill = square root of (2 x distance / MaxAcceleration) "
                      "until walking speed is reached, then distance / speed",
    "dash_speed": "dash speed = DashDistance / DashDuration",
    "dashes_per_bar": "dashes from a full bar = full bar / EnergyCost, rounded down",
    "gravity": "gravity on the character = 980 x GravityScale",
    "jump_height": "jump height = JumpZVelocity squared / (2 x gravity)",
    "time_to_top": "time to the top = JumpZVelocity / gravity",
    "air_time": "air time on flat ground = 2 x JumpZVelocity / gravity",
    "double_jump_height": "double-jump height = 2 x jump height (second jump at the top of the first, where the "
                          "upward speed is set to JumpZVelocity again)",
    "flat_jump": "longest flat jump = walking speed x air time",
    "flat_double_jump_top": "flat double jump, second jump at the top = walking speed x (2 + square root of 2) x "
                            "JumpZVelocity / gravity",
    "flat_double_jump_late": "flat double jump, second jump just before landing = walking speed x 2 x air time",
    "time_to_full_speed": "time to reach walking speed from a standstill = walking speed / MaxAcceleration",
    "stop": "stopping from walking speed with no input: speed falls at (GroundFriction x BrakingFrictionFactor) "
            "x speed + BrakingDecelerationWalking, so time = ln(1 + F x v / B) / F and "
            "distance = v / F - B / F squared x ln(1 + F x v / B)",
}


# ---- Energy ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Energy:
    full: Fraction                    # the largest energy, a full bar
    start: Fraction                   # energy at the start of a life
    regen_per_second: Fraction
    regen_period: Fraction            # the game adds energy in steps, this far apart
    regen_step: Fraction              # energy added by one step
    refill_time: Optional[Fraction]   # empty to full; None with no regeneration


@dataclass(frozen=True)
class Sustain:
    """Using one move again and again, without a pause, from a full bar."""

    interval: Fraction                # time from one use to the next when nothing holds it back
    cost: Fraction
    forever: bool                     # regeneration pays for every use
    uses: Optional[int]               # uses before the first that cannot be paid on time; None when forever
    seconds: Optional[Fraction]       # from the first press to the first press that cannot be paid
    wait_after: Optional[Fraction]    # afterwards, one use every this many seconds; None with no regeneration


def energy(inputs: Inputs) -> Energy:
    full = inputs.value("energy_max")
    regen = inputs.value("energy_regen_per_second")
    period = inputs.value("energy_regen_period")
    return Energy(full=full, start=inputs.value("energy_start"), regen_per_second=regen, regen_period=period,
                  regen_step=regen * period, refill_time=(full / regen) if regen > 0 else None)


def sustain(full: Fraction, regen: Fraction, cost: Fraction, interval: Fraction) -> Sustain:
    """How long a full bar pays for one move used again and again.

    Presses come at 0, interval, 2 x interval and so on. The energy just before the
    n-th press is full - n x cost + regen x n x interval, and the press is paid when
    that is at least the cost. Regeneration is treated as a steady flow; the game adds
    it in small steps, so the true count can differ by one use.
    """
    if cost <= 0:
        return Sustain(interval, cost, True, None, None, None)
    wait_after = (cost / regen) if regen > 0 else None
    if cost > full:
        return Sustain(interval, cost, False, 0, ZERO, wait_after)
    gained = regen * interval
    if gained >= cost:
        return Sustain(interval, cost, True, None, None, wait_after)
    uses = math.floor((full - cost) / (cost - gained)) + 1
    return Sustain(interval, cost, False, uses, uses * interval, wait_after)


def time_to_zero(health: Fraction, damage: Fraction, startup: Fraction, cycle: Fraction, cost: Fraction,
                 full: Fraction, regen: Fraction) -> Tuple[Optional[int], Optional[Fraction], Optional[Fraction], bool]:
    """Hits, energy and time to bring ``health`` to zero at point-blank range, every shot hitting.

    Returns (hits, energy spent, seconds, waited). ``seconds`` runs from the first
    press to the last hit: wind-up + (hits - 1) x cycle, plus any wait for energy
    (``waited`` is then True). ``seconds`` is None when the energy can never be paid.
    """
    if damage <= 0:
        return None, None, None, False
    hits = math.ceil(health / damage)
    clock = ZERO
    bar = full
    waited = False
    for number in range(hits):
        if cost > bar:
            if regen <= 0 or cost > full:
                return hits, hits * cost, None, True
            clock += (cost - bar) / regen
            bar = cost
            waited = True
        bar -= cost
        if number < hits - 1:
            clock += cycle
            bar = min(full, bar + regen * cycle)
    return hits, hits * cost, clock + startup, waited


# ---- Shots -----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Travel:
    distance: Fraction
    reachable: bool                   # the shot is not removed before this distance
    seconds: Fraction                 # flight time
    left_best: Fraction               # flight time - shortest reaction - shortest delay
    left_worst: Fraction              # flight time - longest reaction - longest delay
    left_best_with_windup: Fraction   # the same, when the defender reacts to the start of the wind-up
    left_worst_with_windup: Fraction
    drop: Fraction                    # how far a shot has fallen below a straight line at this distance


@dataclass(frozen=True)
class Dodge:
    """What a defender needs to get out of the path of a shot aimed at the middle of the body."""

    clear: Fraction                   # sideways distance: capsule radius + shot radius
    strafing: Fraction                # already moving sideways at walking speed
    from_standing: float              # starting from a standstill
    by_dash: Optional[Fraction]       # with a dash; None when the table has no dash


@dataclass(frozen=True)
class Shot:
    name: str
    weight: Optional[str]             # "light", "heavy" or None
    startup: Fraction
    recovery: Fraction
    cycle: Fraction
    damage: Fraction
    cost: Fraction
    dps: Fraction
    damage_per_energy: Optional[Fraction]   # None when the shot is free
    sustain: Sustain
    damage_before_empty: Optional[Fraction]  # damage of the shots a full bar pays for; None when forever
    sustained_dps: Fraction           # damage per second once the bar is empty (equal to dps when forever)
    hits_to_zero: Optional[int]
    energy_to_zero: Optional[Fraction]
    time_to_zero: Optional[Fraction]  # at point-blank range
    waits_for_energy: bool
    speed: Fraction
    radius: Fraction
    max_range: Fraction
    lifetime: Fraction
    reach: Fraction
    gravity: Fraction                 # downward acceleration of the shot, cm/s2
    travel: Tuple[Travel, ...]
    drop_at_reach: Fraction
    level_landing: Optional[float]    # where a level shot touches flat ground; None when it never does in its reach
    no_reaction_best: Fraction        # inside this distance: no time to react after the release, best case
    no_reaction_worst: Fraction
    no_reaction_best_with_windup: Fraction
    no_reaction_worst_with_windup: Fraction
    pushback_distance: Fraction       # 0 when the slide does not happen
    hit_reaction: Fraction            # time a hit takes control away from the target
    free_between_hits: Fraction       # cycle - hit_reaction: time the target can act between two hits
    dodge: Dodge


def _travel(distance: Fraction, startup: Fraction, speed: Fraction, reach: Fraction, gravity: Fraction,
            need_best: Fraction, need_worst: Fraction) -> Travel:
    seconds = distance / speed
    return Travel(
        distance=distance, reachable=distance <= reach, seconds=seconds,
        left_best=seconds - need_best, left_worst=seconds - need_worst,
        left_best_with_windup=startup + seconds - need_best,
        left_worst_with_windup=startup + seconds - need_worst,
        drop=gravity * seconds * seconds / 2)


def time_from_standing(distance: Fraction, speed: Fraction, acceleration: Fraction) -> float:
    """Time to cover a distance from rest: constant acceleration up to ``speed``, then constant speed."""
    if distance <= 0:
        return 0.0
    if acceleration <= 0 or speed <= 0:
        return math.inf
    run_up = speed * speed / (2 * acceleration)
    if distance <= run_up:
        return math.sqrt(float(2 * distance / acceleration))
    return float(speed / acceleration + (distance - run_up) / speed)


def shot(inputs: Inputs, row: MoveRow, dash_speed: Optional[Fraction] = None) -> Shot:
    bar = energy(inputs)
    startup = game.startup(inputs, row)
    recovery = game.recovery(inputs, row)
    cycle = startup + recovery
    damage = max(row.get("Damage"), ZERO)
    cost = game.energy_cost(row)
    speed = game.shot_speed(inputs, row)
    radius = game.shot_radius(inputs, row)
    reach = game.shot_reach(inputs, row)
    gravity = abs(inputs.value("gravity_z")) * row.get("ProjectileGravityScale")
    reaction = inputs.plan.reaction
    delay = inputs.plan.one_way_delay
    need_best = Fraction(reaction[0] + delay[0], 1000)
    need_worst = Fraction(reaction[1] + delay[1], 1000)

    kept = sustain(bar.full, bar.regen_per_second, cost, cycle)
    dps = damage / cycle
    if kept.forever:
        sustained = dps
    else:
        sustained = min(dps, damage * bar.regen_per_second / cost)
    hits, spent, seconds, waited = time_to_zero(
        inputs.value("health_max"), damage, startup, cycle, cost, bar.full, bar.regen_per_second)

    landing: Optional[float] = None
    fall = inputs.value("capsule_half_height") + row.get("MuzzleUp") - radius
    if gravity > 0 and fall > 0:
        distance = float(speed) * math.sqrt(float(2 * fall / gravity))
        landing = distance if distance <= float(reach) else None

    walk = inputs.value("move_speed")
    clear = inputs.value("capsule_radius") + radius
    reaction_time = game.hit_reaction(inputs, row)
    return Shot(
        name=row.name, weight=weight(row), startup=startup, recovery=recovery, cycle=cycle,
        damage=damage, cost=cost, dps=dps,
        damage_per_energy=(damage / cost) if cost > 0 else None,
        sustain=kept,
        damage_before_empty=None if kept.forever else kept.uses * damage,
        sustained_dps=sustained,
        hits_to_zero=hits, energy_to_zero=spent, time_to_zero=seconds, waits_for_energy=waited,
        speed=speed, radius=radius, max_range=row.get("MaxRange"),
        lifetime=game.shot_lifetime(inputs, row), reach=reach, gravity=gravity,
        travel=tuple(_travel(d, startup, speed, reach, gravity, need_best, need_worst) for d in DISTANCES),
        drop_at_reach=gravity * (reach / speed) ** 2 / 2,
        level_landing=landing,
        no_reaction_best=speed * need_best, no_reaction_worst=speed * need_worst,
        no_reaction_best_with_windup=max(speed * (need_best - startup), ZERO),
        no_reaction_worst_with_windup=max(speed * (need_worst - startup), ZERO),
        pushback_distance=row.get("PushbackDistance") if game.slide_happens(inputs, row) else ZERO,
        hit_reaction=reaction_time, free_between_hits=cycle - reaction_time,
        dodge=Dodge(
            clear=clear,
            strafing=(clear / walk) if walk > 0 else ZERO,
            from_standing=time_from_standing(clear, walk, inputs.value("max_acceleration")),
            by_dash=(clear / dash_speed) if dash_speed and dash_speed > 0 else None))


@dataclass(frozen=True)
class FollowUp:
    """One shot fired as soon as possible after another has hit: can the second hit be avoided?

    The attacker recovers from the first shot, winds up the second and the second
    flies. Measured from the first hit, the second lands after
    recovery of the first + wind-up of the second + flight of the second - flight of the first.
    The target can act again when the first hit's stun ends.
    """

    first: str
    second: str
    free_at_close: Fraction                           # time the target can act between the two hits at point-blank range
    combo: Optional[Tuple[Fraction, Fraction]]        # distances (from, to) at which the second hit lands during the stun


def follow_up(first: Shot, second: Shot) -> FollowUp:
    free = first.recovery + second.startup - first.hit_reaction      # at point-blank range
    per_cm = 1 / second.speed - 1 / first.speed                      # change of that time per cm of distance
    reach = min(first.reach, second.reach)
    combo: Optional[Tuple[Fraction, Fraction]] = None
    if first.hit_reaction > 0:
        if per_cm == 0:
            combo = (ZERO, reach) if free <= 0 else None
        elif per_cm < 0:                                             # the second shot is faster: worse with distance
            start = max(free / -per_cm, ZERO)
            combo = (start, reach) if start <= reach else None
        elif free <= 0:                                              # the second shot is slower: better with distance
            combo = (ZERO, min(-free / per_cm, reach))
    return FollowUp(first.name, second.name, free, combo)


# ---- Dash ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Dash:
    name: str
    distance: Fraction
    duration: Fraction
    speed: Fraction
    times_walk_speed: Optional[Fraction]
    walked_in_same_time: Fraction     # how far walking gets in the time of one dash
    cost: Fraction
    per_full_bar: Optional[int]       # None when the dash is free
    sustain: Sustain                  # dashes back to back, with regeneration
    round_trip: Fraction              # the rule of thumb of rules.dash_limit
    per_round_trip: Fraction          # distance covered in one round trip
    limit_distance: Fraction
    limit_speed: Fraction
    level: Optional[bool]             # True when gravity is off during the dash; None when the code could not be read


def dash(inputs: Inputs, row: MoveRow) -> Dash:
    bar = energy(inputs)
    duration = game.dash_duration(inputs, row)
    speed = game.dash_speed(inputs, row)
    cost = game.energy_cost(row)
    walk = inputs.value("move_speed")
    round_trip, limit_distance, limit_speed = rules.dash_limit(inputs)
    return Dash(
        name=row.name, distance=row.get("DashDistance"), duration=duration, speed=speed,
        times_walk_speed=(speed / walk) if walk > 0 else None,
        walked_in_same_time=walk * duration, cost=cost,
        per_full_bar=math.floor(bar.full / cost) if cost > 0 else None,
        sustain=sustain(bar.full, bar.regen_per_second, cost, duration),
        round_trip=round_trip, per_round_trip=speed * round_trip,
        limit_distance=limit_distance, limit_speed=limit_speed, level=inputs.dash_ignores_gravity)


# ---- Movement --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Movement:
    walk_speed: Fraction              # the MoveSpeed attribute, which the game uses once it is linked
    constructor_walk_speed: Fraction  # MaxWalkSpeed in the character's constructor, used until then
    capsule_radius: Fraction
    capsule_half_height: Fraction
    step_height: Fraction
    gravity: Fraction                 # downward acceleration of the character
    jump_speed: Fraction
    jump_count: int
    jump_hold_time: Fraction          # above 0, holding the button makes a jump higher than the numbers here
    jump_height: Fraction
    time_to_top: Fraction
    air_time: Fraction
    double_jump_height: Optional[Fraction]      # None when only one jump is allowed
    highest_point: Fraction                     # every allowed jump, each made at the top of the one before
    flat_jump: Fraction
    flat_double_jump_top: Optional[float]       # second jump at the top of the first
    flat_double_jump_late: Optional[Fraction]   # second jump just before landing: the longest
    air_control: Fraction
    time_to_full_speed: Optional[Fraction]
    distance_to_full_speed: Optional[Fraction]
    stop_time: Optional[float]
    stop_distance: Optional[float]


def stopping(speed: Fraction, friction: Fraction, braking: Fraction) -> Tuple[Optional[float], Optional[float]]:
    """Time and distance to stop from ``speed`` with no input.

    The engine lowers the speed at the rate friction x speed + braking, where
    friction is GroundFriction x BrakingFrictionFactor. Solved exactly; the engine
    works in small steps and stops at 10 cm/s, so its own figures differ slightly.
    """
    v, f, b = float(speed), float(friction), float(braking)
    if v <= 0:
        return 0.0, 0.0
    if f <= 0 and b <= 0:
        return None, None
    if f <= 0:
        return v / b, v * v / (2 * b)
    if b <= 0:
        return None, v / f          # never quite stops; the distance has a limit
    log = math.log(1 + f * v / b)
    return log / f, v / f - b / (f * f) * log


def movement(inputs: Inputs) -> Movement:
    walk = inputs.value("move_speed")
    gravity = abs(inputs.value("gravity_z")) * inputs.value("gravity_scale")
    speed = inputs.value("jump_z_velocity")
    count = int(inputs.value("jump_max_count"))
    acceleration = inputs.value("max_acceleration")
    if gravity > 0:
        height = speed * speed / (2 * gravity)
        to_top = speed / gravity
    else:
        height = to_top = ZERO
    air = 2 * to_top
    double = count >= 2
    stop_time, stop_distance = stopping(
        walk, inputs.value("ground_friction") * inputs.value("braking_friction_factor"),
        inputs.value("braking_deceleration_walking"))
    return Movement(
        walk_speed=walk, constructor_walk_speed=inputs.value("max_walk_speed"),
        capsule_radius=inputs.value("capsule_radius"), capsule_half_height=inputs.value("capsule_half_height"),
        step_height=inputs.value("max_step_height"),
        gravity=gravity, jump_speed=speed, jump_count=count, jump_hold_time=inputs.value("jump_max_hold_time"),
        jump_height=height, time_to_top=to_top, air_time=air,
        double_jump_height=2 * height if double else None,
        highest_point=max(count, 1) * height,
        flat_jump=walk * air,
        flat_double_jump_top=float(walk) * (2 + math.sqrt(2)) * float(to_top) if double else None,
        flat_double_jump_late=walk * 2 * air if double else None,
        air_control=inputs.value("air_control"),
        time_to_full_speed=(walk / acceleration) if acceleration > 0 else None,
        distance_to_full_speed=(walk * walk / (2 * acceleration)) if acceleration > 0 else None,
        stop_time=stop_time, stop_distance=stop_distance)


# ---- Everything ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Numbers:
    energy: Energy
    health: Fraction
    reaction: Tuple[Fraction, Fraction]        # shortest and longest human reaction the plan assumes
    delay: Tuple[Fraction, Fraction]           # shortest and longest one-way delay the plan assumes
    shots: Tuple[Shot, ...]
    dashes: Tuple[Dash, ...]
    movement: Movement
    follow_ups: Tuple[FollowUp, ...] = ()      # every ordered pair of shots, the same shot twice included

    def shot(self, name: str) -> Optional[Shot]:
        return next((item for item in self.shots if item.name.lower() == name.lower()), None)

    def by_weight(self, kind: str) -> Optional[Shot]:
        return next((item for item in self.shots if item.weight == kind), None)


def derive(inputs: Inputs, table: MoveTable) -> Numbers:
    """Works out every derived number for a table that passed the schema check."""
    dashes = tuple(dash(inputs, row) for row in table.rows if is_dash(row))
    dash_speed = dashes[0].speed if dashes else None
    plan = inputs.plan
    shots = tuple(shot(inputs, row, dash_speed) for row in table.rows if is_shot(row))
    return Numbers(
        energy=energy(inputs),
        health=inputs.value("health_max"),
        reaction=(Fraction(plan.reaction[0], 1000), Fraction(plan.reaction[1], 1000)),
        delay=(Fraction(plan.one_way_delay[0], 1000), Fraction(plan.one_way_delay[1], 1000)),
        shots=shots,
        dashes=dashes,
        movement=movement(inputs),
        follow_ups=tuple(follow_up(a, b) for a in shots for b in shots))
