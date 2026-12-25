"""Sanity rules: the table loads, but is a number probably not what the designer meant?

Every rule gives a warning with its reason. None of them stops a play test.
The limits are either read from the plan and the code by ``loader`` or stated
here with the reason for the choice.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Dict, List, Optional, Tuple

from . import fmt, game
from .loader import Inputs
from .model import WARNING, Finding, MoveRow, MoveTable, is_dash, is_shot, weight

#: Columns in which a negative number has a meaning: behind, left of or below the middle of the body.
SIGNED_COLUMNS = frozenset({"MuzzleForward", "MuzzleRight", "MuzzleUp"})

PLAN_FILE = "docs/build-plan/01-plan.md"


def dash_limit(inputs: Inputs) -> Tuple[Fraction, Fraction, Fraction]:
    """The rule of thumb for 'a dash faster than is sensible to predict over a network'.

    Returns (round trip in seconds, distance in cm, speed limit in cm/s).

    Why this threshold. Two machines can disagree about a dash for about one network
    round trip: the server refuses a dash the player's machine has already started, or
    a position update is late. In that time the character moves dash speed x round
    trip. The round trip is twice the largest one-way delay the plan designs for
    (75 ms, so 150 ms, which is also the delay the spike is to be tested at). The
    distance is the engine's NetworkMaxSmoothUpdateDistance (256 cm unless the
    character's code changes it): the largest position error the engine still smooths
    on other players' screens. Above it a correction shows as a jump.

    This is a rule of thumb of this tool, not a limit in the engine. The test at
    150 ms on the team's machines decides.
    """
    round_trip = Fraction(2 * inputs.plan.one_way_delay[1], 1000)
    distance = inputs.value("smooth_update_distance")
    return round_trip, distance, distance / round_trip


def check(inputs: Inputs, table: MoveTable) -> List[Finding]:
    findings: List[Finding] = []
    # A row with a cell the tool could not read is left out: its errors come first.
    table = MoveTable(columns=table.columns, rows=[row for row in table.rows if not row.bad_columns])
    for row in table.rows:
        findings.extend(_negative(inputs, table, row))
    findings.extend(_plan_timing(inputs, table))
    for row in table.rows:
        if is_shot(row):
            findings.extend(_shot(inputs, table, row))
        if is_dash(row):
            findings.extend(_dash(inputs, table, row))
        findings.extend(_energy(inputs, table, row))
    return findings


def _warn(code: str, message: str, row: MoveRow, column: Optional[str] = None) -> Finding:
    return Finding(WARNING, code, message, row.name, column, row.line)


# ---- No negative numbers ---------------------------------------------------------------------

def _negative_reasons(inputs: Inputs) -> Dict[str, str]:
    value = lambda key: fmt.exact(inputs.value(key))  # noqa: E731
    return {
        "StartupTime": "The code would use its shortest wind-up, %s s." % value("min_startup"),
        "RecoveryTime": "The code would use its shortest recovery, %s s." % value("min_recovery"),
        "EnergyCost": "The code treats a cost of zero or less as free.",
        "Damage": "The code deals damage only when Damage is above zero.",
        "ProjectileSpeed": "The code would use its slowest shot speed, %s cm/s." % value("min_projectile_speed"),
        "ProjectileRadius": "The code would use its smallest shot radius, %s cm." % value("min_projectile_radius"),
        "ProjectileGravityScale": "The shot would rise instead of fall.",
        "MaxRange": "The code would keep the shot for its shortest flight time, %s s." % value("min_lifetime"),
        "PushbackDistance": "The code slides the target only when the distance is above %s cm, so there "
                            "would be no slide." % value("min_pushback_distance"),
        "PushbackDuration": "The code treats it as 0, so there would be no slide.",
        "HitStunTime": "The code ignores a stun time below zero.",
        "DashDistance": "The dash would go backwards.",
        "DashDuration": "The code would use its shortest dash, %s s." % value("min_dash_duration"),
    }


def _negative(inputs: Inputs, table: MoveTable, row: MoveRow) -> List[Finding]:
    findings: List[Finding] = []
    reasons = _negative_reasons(inputs)
    for column in table.columns:
        value = row.get(column)
        if column in SIGNED_COLUMNS or value >= 0:
            continue
        reason = reasons.get(column, "A negative number here is probably a typing mistake.")
        findings.append(_warn("negative", "the value is negative (%s). %s" % (fmt.exact(value), reason), row, column))
    return findings


# ---- The timing ranges of the plan -----------------------------------------------------------

def _plan_timing(inputs: Inputs, table: MoveTable) -> List[Finding]:
    if not table.has_columns("StartupTime", "RecoveryTime"):
        return []
    plan = inputs.plan
    findings: List[Finding] = []
    lights = [row for row in table.rows if weight(row) == "light"]
    heavies = [row for row in table.rows if weight(row) == "heavy"]

    def in_range(row: MoveRow, column: str, limits: Tuple[int, int], what: str, key: str) -> None:
        value = row.get(column)
        if value < 0:
            return  # already reported as negative
        milliseconds = value * 1000
        if limits[0] <= milliseconds <= limits[1]:
            return
        stale = ""
        if key in plan.not_found:
            stale = " The sentence was not found in the plan today; this is the range it held on 25 December 2026."
        findings.append(_warn(
            "plan-timing",
            "the value is %s. The plan gives %d to %d ms for %s (%s), as a starting range to tune by playtest.%s"
            % (fmt.ms(value), limits[0], limits[1], what, PLAN_FILE, stale), row, column))

    for row in lights:
        in_range(row, "StartupTime", plan.light_startup, "the start-up of a light attack", "light_startup")
        in_range(row, "RecoveryTime", plan.light_recovery, "the recovery of a light attack", "light_recovery")
    for row in heavies:
        in_range(row, "StartupTime", plan.heavy_startup, "the start-up of a heavy attack", "heavy_startup")
        if lights:
            longest = max(lights, key=lambda light: light.get("RecoveryTime"))
            if 0 <= row.get("RecoveryTime") <= longest.get("RecoveryTime"):
                findings.append(_warn(
                    "plan-timing",
                    "the value is %s, not longer than the %s of the light attack %s. The plan says a heavy "
                    "attack recovers for longer than a light one (%s)."
                    % (fmt.ms(row.get("RecoveryTime")), fmt.ms(longest.get("RecoveryTime")), longest.name,
                       PLAN_FILE), row, "RecoveryTime"))
    return findings


# ---- Shots -----------------------------------------------------------------------------------

def _shot(inputs: Inputs, table: MoveTable, row: MoveRow) -> List[Finding]:
    findings: List[Finding] = []
    if table.has_columns("ProjectileSpeed", "MaxRange"):
        speed = row.get("ProjectileSpeed")
        floor = inputs.value("min_projectile_speed")
        if 0 <= speed < floor:
            findings.append(_warn(
                "below-code-minimum",
                "the value is %s cm/s. The code launches no shot slower than %s cm/s, so that is the speed in play."
                % (fmt.exact(speed), fmt.exact(floor)), row, "ProjectileSpeed"))

        # A shot that would be removed before reaching its range, or that outlives it.
        max_range = row.get("MaxRange")
        used_speed = game.shot_speed(inputs, row)
        lifetime = game.shot_lifetime(inputs, row)
        reach = game.shot_reach(inputs, row)
        if max_range >= 0 and reach < max_range:
            findings.append(_warn(
                "range-not-reached",
                "the range is %s, but the code removes every shot after %s s. At %s cm/s the shot is gone "
                "after %s, before it reaches its range."
                % (fmt.metres(max_range), fmt.exact(lifetime), fmt.exact(used_speed), fmt.metres(reach)),
                row, "MaxRange"))
        elif max_range >= 0 and reach > max_range:
            findings.append(_warn(
                "range-overshoot",
                "the range is %s, but the code keeps every shot for at least %s s. At %s cm/s the shot flies "
                "%s, farther than its range."
                % (fmt.metres(max_range), fmt.exact(lifetime), fmt.exact(used_speed), fmt.metres(reach)),
                row, "MaxRange"))

    if table.has_columns("ProjectileRadius"):
        radius = row.get("ProjectileRadius")
        floor = inputs.value("min_projectile_radius")
        if 0 <= radius < floor:
            findings.append(_warn(
                "below-code-minimum",
                "the value is %s cm. The code makes no shot smaller than %s cm, so that is the size in play."
                % (fmt.exact(radius), fmt.exact(floor)), row, "ProjectileRadius"))

    if table.has_columns("PushbackDistance", "PushbackDuration", "HitStunTime"):
        distance = row.get("PushbackDistance")
        duration = row.get("PushbackDuration")
        stun = row.get("HitStunTime")
        reaction = game.hit_reaction(inputs, row)
        if distance > inputs.value("min_pushback_distance") and 0 <= duration <= inputs.value("min_pushback_duration"):
            findings.append(_warn(
                "slide-never-happens",
                "PushbackDistance is %s cm but the duration is %s s. The code slides the target only when the "
                "duration is above %s s, so there is no slide at all."
                % (fmt.exact(distance), fmt.exact(duration), fmt.exact(inputs.value("min_pushback_duration"))),
                row, "PushbackDuration"))
        if reaction > 0 and duration > stun and stun >= 0:
            findings.append(_warn(
                "slide-longer-than-stun",
                "the slide lasts %s, longer than HitStunTime (%s). The code keeps the target unable to act for "
                "the longer of the two, so the stun in play is %s, not the number in HitStunTime."
                % (fmt.ms(duration), fmt.ms(stun), fmt.ms(reaction)), row, "PushbackDuration"))
        if table.has_columns("StartupTime", "RecoveryTime") and reaction > 0:
            cycle = game.cycle(inputs, row)
            if reaction >= cycle:
                findings.append(_warn(
                    "stun-lock",
                    "a hit takes control away from the target for %s, and the next shot of the same kind can "
                    "land %s after the first (wind-up plus recovery). The target would never get free."
                    % (fmt.ms(reaction), fmt.ms(cycle)), row, "HitStunTime"))
    return findings


# ---- Dash ------------------------------------------------------------------------------------

def _dash(inputs: Inputs, table: MoveTable, row: MoveRow) -> List[Finding]:
    if not table.has_columns("DashDistance", "DashDuration"):
        return []
    findings: List[Finding] = []
    duration = row.get("DashDuration")
    floor = inputs.value("min_dash_duration")
    if 0 <= duration < floor:
        findings.append(_warn(
            "below-code-minimum",
            "the value is %s s. The code makes no dash shorter than %s s, so that is the duration in play."
            % (fmt.exact(duration), fmt.exact(floor)), row, "DashDuration"))

    speed = game.dash_speed(inputs, row)
    round_trip, distance, limit = dash_limit(inputs)
    if speed > limit:
        covered = speed * round_trip
        teleport = inputs.value("no_smooth_update_distance")
        beyond = " (and beyond %s cm it teleports the character)" % fmt.exact(teleport) if covered > teleport else ""
        findings.append(_warn(
            "dash-too-fast",
            "the dash moves at %s cm/s (%s cm in %s s), which is %s cm in one network round trip of %s. "
            "The engine smooths position errors of up to %s cm on other players' screens%s, so a late or "
            "refused dash would show as a jump. Rule of thumb of this tool, not an engine limit: keep the "
            "dash at or below %s cm/s, or accept the risk and let the test at %s decide."
            % (fmt.num(speed, 0), fmt.exact(row.get("DashDistance")), fmt.exact(game.dash_duration(inputs, row)),
               fmt.num(covered, 0), fmt.ms(round_trip), fmt.exact(distance), beyond, fmt.num(limit, 0),
               fmt.ms(round_trip)),
            row, "DashDuration"))
    return findings


# ---- Energy ----------------------------------------------------------------------------------

def _energy(inputs: Inputs, table: MoveTable, row: MoveRow) -> List[Finding]:
    if not table.has_columns("EnergyCost"):
        return []
    cost = row.get("EnergyCost")
    full = inputs.value("energy_max")
    if cost > full:
        return [_warn(
            "cost-above-full-bar",
            "the move costs %s energy but a full bar holds %s, so it could never be used."
            % (fmt.exact(cost), fmt.exact(full)), row, "EnergyCost")]
    return []
