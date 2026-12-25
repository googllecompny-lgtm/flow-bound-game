"""Writes the numbers report: a Markdown document for designers who do not program.

The text is built from the checked table and the derived numbers, so it stays
true when a number changes. "What stands out" is worked out from the numbers by
the small functions at the end of this file; nothing in it is typed in by hand
for one particular set of values.
"""

from __future__ import annotations

from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

from . import derive, fmt, loader, paths
from .checks import Checked
from .derive import FORMULAS, Dash, Numbers, Shot
from .model import ERROR, NOTE, WARNING

COMMAND = "python3 tools/numbers/moves.py"

#: What the tool reads from each input, for the list at the top of the report.
READ_FROM = {
    "csv": "The move table",
    "move_struct": "The fields of the row struct, which are the table's columns",
    "move_fallback": "The copy of the table that is built into the code",
    "effects": "Energy regeneration",
    "attributes": "Starting health, energy and walking speed",
    "character": "Body size, walking and jump numbers",
    "projectile": "The limits the code puts on a shot's speed, size and flight time",
    "attack": "The limits on wind-up and recovery, and which rows the shots read",
    "attack_header": "The head start the server gives a shot",
    "ability_base": "Whether one attack blocks another",
    "dash": "The limit on the dash's duration, and whether gravity is off during it",
    "hit_react": "How long a hit takes control away",
    "engine_config": "Gravity and the server's update rate, where the project sets them",
    "plan": "The timing ranges for attacks and the reaction time of a defender",
    "engineering_notes": "The network delay the plan designs for",
}


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]], left: int = 1) -> str:
    """A Markdown table. The first ``left`` columns are left-aligned, the others right-aligned."""
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" if i < left else "---:" for i in range(len(headers))) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _formulas(*keys: str) -> str:
    return "\n".join("- %s%s." % (FORMULAS[key][0].upper(), FORMULAS[key][1:]) for key in keys)


def _range(low: str, high: str) -> str:
    return low if low == high else "%s to %s" % (low, high)


def _and(items: Sequence[str]) -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _uses(kept: derive.Sustain, noun: str) -> Tuple[str, str, str]:
    """Cells for 'uses in a row', 'that lasts' and 'afterwards'."""
    if kept.forever:
        return "no limit", "for ever", "regeneration pays for every one"
    after = "none: there is no regeneration"
    if kept.wait_after is not None:
        after = "one %s every %s" % (noun, fmt.seconds(kept.wait_after))
    return fmt.plural(kept.uses or 0, noun, noun + "s" if noun != "dash" else "dashes"), \
        fmt.seconds(kept.seconds or 0), after


# ---- Sections --------------------------------------------------------------------------------

def _head(checked: Checked, date_text: str) -> List[str]:
    inputs = checked.inputs
    rows = []
    for key in paths.INPUT_FILES:
        item = inputs.files[key]
        rows.append(["`%s`" % item.relative, READ_FROM.get(key, ""), "`%s`" % item.digest()])
    return [
        "# Numbers report: what the move table means in play",
        "",
        "**Generated file. Do not edit it by hand.** It was written on %s by the command below. After changing "
        "a number in the table, run the command again and this file is rewritten." % date_text,
        "",
        "```bash",
        "%s report" % COMMAND,
        "```",
        "",
        "Designers tune the game in the move table, `%s`. This report says whether that table is sound and "
        "what its numbers mean in a fight: how much damage a second, how long the energy lasts, whether a "
        "defender can react, how far a jump goes." % inputs.files["csv"].relative,
        "",
        "Everything here is arithmetic on the table and on constants read from the spike's code. **Nothing was "
        "measured in a running game**: the spike has never been built or run. The numbers are starting values "
        "for the team to tune. Each section says how its numbers are worked out and what it assumes; the last "
        "two sections list where every number comes from and what the report cannot know.",
        "",
        "## Inputs",
        "",
        "The fingerprint is a short code that changes whenever the file's content changes. If a file's "
        "fingerprint today differs from the one below, this report is out of date.",
        "",
        _table(["File", "What is read from it", "Fingerprint"], rows, left=3),
        "",
    ]


def _soundness(checked: Checked) -> List[str]:
    out = ["## 1. Is the table sound?", ""]
    if checked.errors:
        out.append("**No. The table has %s.** Fix them before a play test." % fmt.plural(checked.errors, "error"))
    elif checked.warnings:
        out.append("**Yes, with %s to read.** The check found no errors: every column matches a field of the row "
                   "struct in the code, every value is a number, and every row name is unique."
                   % fmt.plural(checked.warnings, "warning"))
    else:
        out.append("**Yes.** The check found no errors and no warnings: every column matches a field of the row "
                   "struct in the code, every value is a number, and every row name is unique.")
    out.append("")
    for level, title in ((ERROR, "Errors"), (WARNING, "Warnings"), (NOTE, "Notes")):
        found = checked.of_level(level)
        if not found:
            continue
        out.append("%s:" % title)
        out.append("")
        out.extend("- %s" % finding.text() for finding in found)
        out.append("")
    out.extend([
        "A warning means the table loads but a number may not be what was meant. Run the check before every "
        "play test:",
        "",
        "```bash",
        "%s validate" % COMMAND,
        "```",
        "",
    ])
    return out


def _glance(numbers: Numbers) -> List[str]:
    out = ["## 2. The moves at a glance", ""]
    if numbers.shots:
        rows = []
        for shot in numbers.shots:
            slide = "none"
            if shot.pushback_distance > 0:
                slide = fmt.cm(shot.pushback_distance)
            rows.append([shot.name, fmt.ms(shot.startup), fmt.ms(shot.recovery), fmt.ms(shot.cycle),
                         fmt.exact(shot.cost), fmt.exact(shot.damage), "%s cm/s" % fmt.exact(shot.speed),
                         fmt.cm(shot.radius), fmt.metres(shot.max_range), slide, fmt.ms(shot.hit_reaction)])
        out.extend([
            _table(["Shot", "Wind-up", "Recovery", "Full cycle", "Energy", "Damage", "Shot speed", "Shot radius",
                    "Range", "Pushback", "Stun"], rows),
            "",
            "- **Wind-up** is the time from the button press to the shot leaving. **Recovery** is the time after "
            "that before the character can act again. **Full cycle** is the two together: the earliest moment "
            "the same shot can start again.",
            "- **Stun** is how long a hit takes control away from the target: the longest of the slide "
            "(PushbackDuration), HitStunTime and 0.05 s, which is how the code works it out.",
            "",
        ])
    if numbers.dashes:
        rows = [[dash.name, fmt.cm(dash.distance), fmt.ms(dash.duration), "%s cm/s" % fmt.num(dash.speed, 0),
                 fmt.exact(dash.cost)] for dash in numbers.dashes]
        out.extend([_table(["Dash", "Distance", "Duration", "Speed", "Energy"], rows), ""])
    if not numbers.shots and not numbers.dashes:
        out.extend(["The table holds no shot and no dash.", ""])
    return out


def _damage(numbers: Numbers) -> List[str]:
    if not numbers.shots:
        return []
    rows = []
    for shot in numbers.shots:
        per_energy = "free" if shot.damage_per_energy is None else fmt.fixed(shot.damage_per_energy, 2)
        rows.append([shot.name, fmt.fixed(shot.dps, 2), per_energy, fmt.fixed(shot.sustained_dps, 2)])
    return [
        "## 3. Damage",
        "",
        _table(["Shot", "Damage a second, firing without a pause", "Damage per energy",
                "Damage a second once the bar is empty"], rows),
        "",
        "How these are worked out:",
        "",
        _formulas("cycle", "dps", "damage_per_energy", "sustained_dps"),
        "",
        "Assumed: every shot hits, and the button is pressed again the moment the recovery ends. The frame or "
        "so between one shot ending and the next starting is left out, so real figures are slightly lower.",
        "",
    ]


def _energy(numbers: Numbers) -> List[str]:
    bar = numbers.energy
    refill = "It never refills." if bar.refill_time is None else \
        "An empty bar is full again after %s." % fmt.seconds(bar.refill_time)
    out = [
        "## 4. Energy",
        "",
        "A full bar holds %s energy. It refills at %s a second, in steps of %s every %s s. %s"
        % (fmt.exact(bar.full), fmt.exact(bar.regen_per_second), fmt.exact(bar.regen_step),
           fmt.exact(bar.regen_period), refill),
        "",
    ]
    rows = []
    for shot in numbers.shots:
        uses, lasts, after = _uses(shot.sustain, "shot")
        dealt = "no limit" if shot.damage_before_empty is None else fmt.exact(shot.damage_before_empty)
        rows.append([shot.name, fmt.exact(shot.cost), uses, lasts, dealt, after])
    for dash in numbers.dashes:
        uses, lasts, after = _uses(dash.sustain, "dash")
        rows.append([dash.name, fmt.exact(dash.cost), uses, lasts, "", after])
    if rows:
        out.extend([
            "Using one move again and again, without a pause, from a full bar:",
            "",
            _table(["Move", "Cost", "Uses in a row", "That lasts", "Damage dealt by then", "Afterwards"], rows),
            "",
            "How these are worked out:",
            "",
            _formulas("sustain", "refill"),
            "- The interval is the full cycle for a shot and the dash's duration for a dash.",
            "",
            "The game adds energy in small steps, and the tool treats it as a steady flow, so the true count "
            "can differ by one use.",
            "",
        ])
    return out


def _to_zero(numbers: Numbers) -> List[str]:
    if not numbers.shots:
        return []
    health = fmt.exact(numbers.health)
    rows = []
    waits = []
    for shot in numbers.shots:
        if shot.hits_to_zero is None:
            rows.append([shot.name, "never", "", "", "", ""])
            continue
        cells = [shot.name, str(shot.hits_to_zero), fmt.exact(shot.energy_to_zero)]
        for distance in (Fraction(0), Fraction(1000), Fraction(2000)):
            if shot.time_to_zero is None:
                cells.append("never")
            elif distance > shot.reach:
                cells.append("out of reach")
            else:
                cells.append(fmt.seconds(shot.time_to_zero + distance / shot.speed))
        rows.append(cells)
        if shot.waits_for_energy:
            waits.append(shot.name)
    out = [
        "## 5. Bringing %s health to zero" % health,
        "",
        _table(["Shot", "Hits", "Energy for those hits", "Time at point-blank range", "Time at 10 m",
                "Time at 20 m"], rows),
        "",
        "How these are worked out:",
        "",
        _formulas("hits_to_zero", "time_to_zero"),
        "",
        "Time runs from the first button press to the last hit. Assumed: every shot hits, the target starts "
        "with %s health, and the attacker starts with a full bar." % health,
    ]
    if waits:
        out.append("With %s the energy runs out on the way: the time includes waiting for it to come back."
                   % _and(waits))
    out.append("")
    return out


def _reaction(numbers: Numbers) -> List[str]:
    if not numbers.shots:
        return []
    r_low, r_high = numbers.reaction
    d_low, d_high = numbers.delay
    best, worst = r_low + d_low, r_high + d_high
    out = [
        "## 6. Can the defender react?",
        "",
        "A defender needs time to see a shot and time for the answer to count. This section takes two figures "
        "from the plan. Both are assumptions, not measurements:",
        "",
        "- **Reaction time, %s.** What the plan allows a person for reacting to something they see."
        % _range(fmt.ms(r_low), fmt.ms(r_high)),
        "- **Network delay, %s.** The plan's figure for one trip between a player's machine and the server."
        % _range(fmt.ms(d_low), fmt.ms(d_high)),
        "",
        "Best case for the defender: %s + %s = %s. Worst case: %s + %s = %s. The tables show what is left of "
        "the flight time after that. A minus sign means the shot arrives before the defender can do anything."
        % (fmt.num(r_low * 1000, 0), fmt.num(d_low * 1000, 0), fmt.ms(best),
           fmt.num(r_high * 1000, 0), fmt.num(d_high * 1000, 0), fmt.ms(worst)),
        "",
    ]
    for shot in numbers.shots:
        rows = []
        for travel in shot.travel:
            if not travel.reachable:
                rows.append([fmt.metres(travel.distance), "out of reach", "", "", "", ""])
                continue
            rows.append([fmt.metres(travel.distance), fmt.ms(travel.seconds),
                         fmt.signed_ms(travel.left_best), fmt.signed_ms(travel.left_worst),
                         fmt.signed_ms(travel.left_best_with_windup), fmt.signed_ms(travel.left_worst_with_windup)])
        out.extend([
            "**%s** (%s cm/s, wind-up %s)" % (shot.name, fmt.exact(shot.speed), fmt.ms(shot.startup)),
            "",
            _table(["Distance", "Flight time", "Left after the shot leaves: best", "worst",
                    "Left after the wind-up starts: best", "worst"], rows),
            "",
        ])
        if shot.no_reaction_worst_with_windup > 0:
            out.append(
                "Too close to react: inside %s when the defender reacts to the wind-up, inside %s when the "
                "defender reacts only to the shot leaving (best case to worst case)."
                % (_range(fmt.metres(shot.no_reaction_best_with_windup), fmt.metres(shot.no_reaction_worst_with_windup)),
                   _range(fmt.metres(shot.no_reaction_best), fmt.metres(shot.no_reaction_worst))))
        else:
            out.append(
                "The wind-up of %s is longer than the worst case of %s, so a defender who watches the attacker "
                "always has time to react. One who reacts only to the shot leaving is too late inside %s."
                % (fmt.ms(shot.startup), fmt.ms(worst),
                   _range(fmt.metres(shot.no_reaction_best), fmt.metres(shot.no_reaction_worst))))
        out.append("")

    has_dash = any(shot.dodge.by_dash is not None for shot in numbers.shots)
    headers = ["To get clear of", "Sideways distance"] + (["With a dash"] if has_dash else []) + \
        ["Already moving sideways at walking speed", "From a standstill"]
    rows = []
    for shot in numbers.shots:
        cells = [shot.name, fmt.cm(shot.dodge.clear)]
        if has_dash:
            cells.append("" if shot.dodge.by_dash is None else fmt.ms(shot.dodge.by_dash))
        cells.extend([fmt.ms(shot.dodge.strafing), fmt.ms(shot.dodge.from_standing)])
        rows.append(cells)
    out.extend([
        "What the defender still has to do in the time that is left, for a shot aimed at the middle of the body:",
        "",
        _table(headers, rows),
        "",
        "How these are worked out:",
        "",
        _formulas("travel", "left", "left_with_windup", "no_reaction", "dodge_clear", "dodge_standing"),
        "",
        "The delay is counted once, as the plan words it. A defender on a slow connection loses more: their "
        "machine shows the shot late, and their answer reaches the server late.",
        "",
    ])
    return out


def _drop(numbers: Numbers) -> List[str]:
    falling = [shot for shot in numbers.shots if shot.gravity > 0]
    out = ["## 7. Shots that fall", ""]
    if not falling:
        out.extend(["No shot in the table falls: ProjectileGravityScale is 0 in every row.", ""])
        return out
    move = numbers.movement
    for shot in falling:
        rows = [[fmt.metres(t.distance), fmt.ms(t.seconds), fmt.cm(t.drop)] for t in shot.travel if t.reachable]
        if all(t.distance != shot.reach for t in shot.travel):
            rows.append(["%s, where the shot is removed" % fmt.metres(shot.reach), fmt.ms(shot.reach / shot.speed),
                         fmt.cm(shot.drop_at_reach)])
        out.extend([
            "**%s** falls at %s cm/s2 (980 x its ProjectileGravityScale). A shot with gravity scale 1 falls like "
            "a dropped object." % (shot.name, fmt.exact(shot.gravity)),
            "",
            _table(["Distance", "Flight time", "Drop below a straight line"], rows),
            "",
        ])
        if shot.level_landing is not None:
            out.append(
                "Fired level by a standing character, the shot touches flat ground after %s, short of its range "
                "of %s. To reach farther the player has to aim above the target."
                % (fmt.metres(shot.level_landing), fmt.metres(shot.max_range)))
        else:
            out.append("Fired level by a standing character, the shot does not reach the ground within its "
                       "range of %s." % fmt.metres(shot.max_range))
        out.extend(["", "For scale: the body is %s tall." % fmt.cm(2 * move.capsule_half_height), ""])
    out.extend(["How these are worked out:", "", _formulas("drop", "landing"), ""])
    return out


def _dash(numbers: Numbers) -> List[str]:
    out = ["## 8. Dash", ""]
    if not numbers.dashes:
        out.extend(["The table holds no dash.", ""])
        return out
    for dash in numbers.dashes:
        times = "" if dash.times_walk_speed is None else ", %s walking speed" % fmt.times(dash.times_walk_speed)
        kept = dash.sustain
        if dash.per_full_bar is None:
            energy = "It costs no energy."
        elif kept.forever:
            energy = "It costs %s energy, and regeneration pays for one dash after another." % fmt.exact(dash.cost)
        else:
            after = "." if kept.wait_after is None else \
                ", and after that one dash every %s." % fmt.seconds(kept.wait_after)
            energy = ("It costs %s energy, so a full bar holds %s. Used back to back, with the energy that comes "
                      "back in between counted, a full bar gives %s (%s in %s)%s"
                      % (fmt.exact(dash.cost), fmt.plural(dash.per_full_bar, "dash", "dashes"),
                         fmt.plural(kept.uses or 0, "dash", "dashes"), fmt.metres((kept.uses or 0) * dash.distance),
                         fmt.seconds(kept.seconds or 0), after))
        level = ""
        if dash.level is True:
            level = " Gravity is off while it lasts, so a dash in the air stays level."
        elif dash.level is False:
            level = " Gravity stays on while it lasts, so a dash in the air falls."
        out.extend([
            "**%s** covers %s in %s: %s cm/s%s. A walking character covers %s in the same time.%s"
            % (dash.name, fmt.cm(dash.distance), fmt.ms(dash.duration), fmt.num(dash.speed, 0), times,
               fmt.cm(dash.walked_in_same_time), level),
            "",
            energy,
            "",
        ])
        verdict = "above" if dash.speed > dash.limit_speed else "within"
        out.extend([
            "Speed and the network. In one network round trip of %s this dash covers %s. That is %s this tool's "
            "rule of thumb of %s, which a dash of %s cm/s would just meet."
            % (fmt.ms(dash.round_trip), fmt.cm(dash.per_round_trip), verdict, fmt.cm(dash.limit_distance),
               fmt.num(dash.limit_speed, 0)),
            "",
            "Where the rule of thumb comes from: two machines can disagree about a dash for about one round "
            "trip, for example when the server refuses a dash the player's machine has already started, or when "
            "a position update arrives late. The engine smooths position errors of up to %s on other players' "
            "screens; a larger error shows as a jump. %s is twice the largest one-way delay the plan designs "
            "for. This is a rule of thumb, not a limit in the engine. The play test at that delay decides."
            % (fmt.cm(dash.limit_distance), fmt.ms(dash.round_trip)),
            "",
        ])
    out.extend(["How these are worked out:", "", _formulas("dash_speed", "dashes_per_bar"), ""])
    return out


def _movement(numbers: Numbers, inputs: loader.Inputs) -> List[str]:
    move = numbers.movement
    g = fmt.exact(move.gravity)
    rows = [
        ["Body", "%s wide, %s tall" % (fmt.cm(2 * move.capsule_radius), fmt.cm(2 * move.capsule_half_height)),
         "twice the capsule's radius and half height"],
        ["Walking speed", "%s cm/s" % fmt.exact(move.walk_speed), "the MoveSpeed attribute"],
    ]
    if move.time_to_full_speed is not None:
        rows.append(["Reaching walking speed from a standstill",
                     "%s, over %s" % (fmt.seconds(move.time_to_full_speed), fmt.cm(move.distance_to_full_speed)),
                     FORMULAS["time_to_full_speed"].split(" = ", 1)[1]])
    if move.stop_time is not None:
        rows.append(["Stopping from walking speed", "about %s, over about %s"
                     % (fmt.seconds(move.stop_time), fmt.cm(move.stop_distance)), "see below"])
    rows.extend([
        ["Gravity on the character", "%s cm/s2" % g, FORMULAS["gravity"].split(" = ", 1)[1]],
        ["Jump height", fmt.cm(move.jump_height), FORMULAS["jump_height"].split(" = ", 1)[1]],
        ["Time to the top of a jump", fmt.seconds(move.time_to_top), FORMULAS["time_to_top"].split(" = ", 1)[1]],
        ["Air time of a jump on flat ground", fmt.seconds(move.air_time), FORMULAS["air_time"].split(" = ", 1)[1]],
    ])
    if move.double_jump_height is not None:
        rows.append(["Double-jump height", fmt.cm(move.double_jump_height), "2 x jump height"])
        if move.jump_count > 2:
            rows.append(["Highest point with all %d jumps" % move.jump_count, fmt.cm(move.highest_point),
                         "%d x jump height" % move.jump_count])
    rows.append(["Longest flat jump, one jump", fmt.metres(move.flat_jump, 2), "walking speed x air time"])
    if move.flat_double_jump_top is not None:
        rows.append(["Flat double jump, second jump at the top", fmt.metres(move.flat_double_jump_top, 2),
                     "walking speed x (2 + square root of 2) x JumpZVelocity / gravity"])
        rows.append(["Flat double jump, second jump just before landing", fmt.metres(move.flat_double_jump_late, 2),
                     "walking speed x 2 x air time"])
    rows.append(["Tallest step walked up without a jump", fmt.cm(move.step_height), "MaxStepHeight"])
    out = [
        "## 9. Movement",
        "",
        "From the numbers in the character's constructor (`%s`)." % inputs.files["character"].relative,
        "",
        _table(["What", "Value", "How it is worked out"], rows, left=3),
        "",
        "- Unreal's character jump is a plain arc: it leaves the ground at JumpZVelocity (%s cm/s) and gravity "
        "(%s cm/s2) pulls it back. A jump in the air sets the upward speed to JumpZVelocity again, so a second "
        "jump made at the top of the first adds one more jump height."
        % (fmt.exact(move.jump_speed), g),
        "- Heights are how far the feet rise above the take-off point. Flat jumps assume full walking speed "
        "from take-off to landing.",
    ]
    if move.jump_count < 2:
        out.append("- The character has one jump only, so there is no double jump.")
    if move.jump_hold_time > 0:
        out.append("- JumpMaxHoldTime is %s s: holding the button makes a jump higher than these figures, which "
                   "are for a tap." % fmt.exact(move.jump_hold_time))
    if move.constructor_walk_speed != move.walk_speed:
        out.append("- The constructor sets MaxWalkSpeed to %s cm/s, but the MoveSpeed attribute is %s cm/s. The "
                   "game uses the attribute once it is linked; the two should agree."
                   % (fmt.exact(move.constructor_walk_speed), fmt.exact(move.walk_speed)))
    if move.stop_time is not None:
        braking = inputs.value("braking_deceleration_walking")
        naive = (" Dividing the speed by BrakingDecelerationWalking alone would give %s; the friction makes the "
                 "stop quicker than that." % fmt.seconds(move.walk_speed / braking)) if braking > 0 else ""
        out.append("- %s%s. The tool solves this exactly; the engine works in small steps, so its own figure "
                   "differs a little.%s"
                   % (FORMULAS["stop"][0].upper(), FORMULAS["stop"][1:], naive))
    out.append("")
    return out


# ---- What stands out -------------------------------------------------------------------------

def _more(new: Fraction, old: Fraction) -> str:
    """'12% more' or '26% less'."""
    change = fmt.percent_change(new, old)
    if change == "n/a":
        return "not comparable"
    if change in ("+0%", "-0%"):
        return "the same"
    return "%s %s" % (change[1:], "more" if change[0] == "+" else "less")


def _when_empty(shot: Shot) -> str:
    """One sentence on what happens to a shot's damage when the bar runs out."""
    kept = shot.sustain
    if kept.forever:
        return "%s never empties the bar." % shot.name
    return ("%s empties a full bar after %s and then falls to %s damage a second."
            % (shot.name, fmt.seconds(kept.seconds or 0), fmt.fixed(shot.sustained_dps, 2)))


def _stands_out_weights(numbers: Numbers) -> Optional[Tuple[str, str]]:
    light, heavy = numbers.by_weight("light"), numbers.by_weight("heavy")
    if light is None or heavy is None or light.dps <= 0 or heavy.dps <= 0:
        return None
    if light.damage_per_energy is None or heavy.damage_per_energy is None:
        return None
    burst_better = heavy.dps > light.dps
    energy_better = heavy.damage_per_energy > light.damage_per_energy
    facts = ("Firing without a pause, %s does %s damage a second, %s than the %s of %s. Per energy it gives %s "
             "damage, %s than the %s of %s. %s %s"
             % (heavy.name, fmt.fixed(heavy.dps, 2), _more(heavy.dps, light.dps), fmt.fixed(light.dps, 2),
                light.name, fmt.fixed(heavy.damage_per_energy, 2),
                _more(heavy.damage_per_energy, light.damage_per_energy), fmt.fixed(light.damage_per_energy, 2),
                light.name, _when_empty(heavy), _when_empty(light)))
    extras = ("What the heavy shot adds is the hit itself: %s of pushback and %s of stun, against %s and %s."
              % (fmt.cm(heavy.pushback_distance), fmt.ms(heavy.hit_reaction), fmt.cm(light.pushback_distance),
                 fmt.ms(light.hit_reaction)))
    if burst_better and not energy_better:
        title = "The heavy shot wins a short burst and loses a long exchange."
        verdict = ("So the heavy shot is ahead only while its bar lasts; over a longer exchange the light shot "
                   "does more damage for the same energy.")
    elif burst_better and energy_better:
        title = "The heavy shot beats the light shot on damage and on energy."
        verdict = "At these numbers there is little reason to fire the light shot except for its speed."
    elif not burst_better and energy_better:
        title = "The heavy shot is the thrifty one, the light shot the fast one."
        verdict = "The heavy shot does less damage a second but more per energy."
    else:
        title = "The heavy shot is weaker than the light shot on damage and on energy."
        verdict = "On damage alone it is not worth its cost; it has to earn its place with the hit itself."
    times = ""
    if light.time_to_zero is not None and heavy.time_to_zero is not None:
        times = (" Emptying a health bar takes %s with %s (%d hits) and %s with %s (%d hits)."
                 % (fmt.seconds(light.time_to_zero), light.name, light.hits_to_zero,
                    fmt.seconds(heavy.time_to_zero), heavy.name, heavy.hits_to_zero))
    return title, "%s %s %s%s" % (facts, verdict, extras, times)


def _stands_out_energy(numbers: Numbers) -> Optional[Tuple[str, str]]:
    shots = [shot for shot in numbers.shots if shot.hits_to_zero is not None]
    if not shots:
        return None
    sentences = []
    tight = []
    for shot in shots:
        kept = shot.sustain
        if kept.forever:
            sentences.append("%s never runs the bar down: regeneration pays for every shot." % shot.name)
            continue
        uses = kept.uses or 0
        spare = uses - shot.hits_to_zero
        if spare < 0:
            tight.append(shot.name)
            sentences.append(
                "%s: a full bar pays for %d in a row, fewer than the %d hits that empty a health bar, so the "
                "attacker has to wait for energy." % (shot.name, uses, shot.hits_to_zero))
        else:
            if spare <= 2:
                tight.append(shot.name)
            sentences.append(
                "%s: a full bar pays for %d in a row, and %d hits empty a health bar, which leaves room for %s."
                % (shot.name, uses, shot.hits_to_zero, fmt.plural(spare, "miss", "misses")))
    for dash in numbers.dashes:
        worth = ["%s %s" % (fmt.num(dash.cost / shot.cost, 1), shot.name) for shot in shots if shot.cost > 0]
        if dash.cost > 0 and worth:
            sentences.append("One %s costs as much as %s." % (dash.name, " or ".join(worth)))
    if tight and len(tight) < len(shots):
        title = "Energy limits %s and hardly matters for the rest." % _and(tight)
    elif tight:
        title = "Energy is tight for every shot."
    else:
        title = "Energy rarely runs out."
    return title, " ".join(sentences)


def _stands_out_reaction(numbers: Numbers) -> Optional[Tuple[str, str]]:
    if not numbers.shots:
        return None
    worst = numbers.reaction[1] + numbers.delay[1]
    best = numbers.reaction[0] + numbers.delay[0]
    always, never_close = [], []
    sentences = []
    for shot in numbers.shots:
        if shot.no_reaction_worst_with_windup <= 0:
            always.append(shot.name)
            sentences.append(
                "%s gives itself away: its wind-up of %s is longer than the %s a defender needs, so %s are left "
                "even at point-blank range."
                % (shot.name, fmt.ms(shot.startup), _range(fmt.ms(best), fmt.ms(worst)),
                   _range(fmt.ms(shot.startup - worst), fmt.ms(shot.startup - best))))
        else:
            never_close.append(shot.name)
            sentences.append(
                "%s leaves no time to react inside %s, even for a defender who watches the wind-up; for one who "
                "reacts to the shot leaving, inside %s."
                % (shot.name,
                   _range(fmt.metres(shot.no_reaction_best_with_windup), fmt.metres(shot.no_reaction_worst_with_windup)),
                   _range(fmt.metres(shot.no_reaction_best), fmt.metres(shot.no_reaction_worst))))
    first = numbers.shots[0]
    if first.dodge.by_dash is not None:
        sentences.append(
            "Reacting is not yet dodging: to get clear of %s the defender still has to move %s sideways, which "
            "takes %s with a dash and %s on foot from a standstill."
            % (first.name, fmt.cm(first.dodge.clear), fmt.ms(first.dodge.by_dash),
               fmt.ms(first.dodge.from_standing)))
    if always and never_close:
        title = "%s can always be reacted to; %s cannot at close range." % (_and(always), _and(never_close))
    elif always:
        title = "Every shot can be reacted to at any distance."
    else:
        title = "No shot can be reacted to at close range."
    return title, " ".join(sentences) + " The reaction time and the delay are the plan's assumptions."


def _stands_out_drop(numbers: Numbers) -> Optional[Tuple[str, str]]:
    falling = [shot for shot in numbers.shots if shot.gravity > 0]
    if not falling:
        return None
    shot = falling[0]
    body = 2 * numbers.movement.capsule_half_height
    reachable = [t for t in shot.travel if t.reachable]
    if not reachable:
        return None
    far = reachable[-1]
    middle = reachable[len(reachable) // 2] if len(reachable) > 2 else reachable[0]
    text = ("%s drops %s by %s and %s by %s; the body is %s tall."
            % (shot.name, fmt.cm(middle.drop), fmt.metres(middle.distance), fmt.cm(far.drop),
               fmt.metres(far.distance), fmt.cm(body)))
    if shot.level_landing is not None:
        text += (" Fired level it touches the ground after %s, short of its range of %s, so the last %s of the "
                 "range exist only for a player who aims above the target."
                 % (fmt.metres(shot.level_landing), fmt.metres(shot.max_range),
                    fmt.metres(shot.max_range - Fraction(shot.level_landing))))
    title = "%s has to be aimed high at long range." % shot.name
    if far.drop < body / 4:
        title = "%s barely drops within its range." % shot.name
    return title, text


def _stands_out_dash(numbers: Numbers) -> Optional[Tuple[str, str]]:
    if not numbers.dashes:
        return None
    dash: Dash = numbers.dashes[0]
    speed = "%s cm/s" % fmt.num(dash.speed, 0)
    if dash.times_walk_speed is not None:
        speed += ", %s walking speed" % fmt.times(dash.times_walk_speed)
    if dash.speed > dash.limit_speed:
        title = "The dash is fast for a game played over a network."
        text = ("%s moves at %s. In one round trip of %s it covers %s, above this tool's rule of thumb of %s "
                "(section 8). Whether that shows as rubber-banding is exactly what the test at %s is for; if it "
                "does, a longer DashDuration or a shorter DashDistance is the first thing to try."
                % (dash.name, speed, fmt.ms(dash.round_trip), fmt.cm(dash.per_round_trip),
                   fmt.cm(dash.limit_distance), fmt.ms(dash.round_trip)))
    else:
        title = "The dash is within the tool's rule of thumb for network play."
        text = ("%s moves at %s. In one round trip of %s it covers %s, within the rule of thumb of %s (section 8)."
                % (dash.name, speed, fmt.ms(dash.round_trip), fmt.cm(dash.per_round_trip),
                   fmt.cm(dash.limit_distance)))
    kept = dash.sustain
    if not kept.forever and kept.uses:
        text += (" Back to back, %s cross %s in %s and leave too little energy for another."
                 % (fmt.plural(kept.uses, "dash", "dashes"), fmt.metres(kept.uses * dash.distance),
                    fmt.seconds(kept.seconds or 0)))
    return title, text


def _stands_out_follow_up(numbers: Numbers) -> Optional[Tuple[str, str]]:
    pairs = [pair for pair in numbers.follow_ups if numbers.shot(pair.first).hit_reaction > 0]
    if not pairs:
        return None
    combos = [pair for pair in pairs if pair.combo is not None]
    closest = min(pairs, key=lambda pair: pair.free_at_close)
    text = ("A hit stuns, and the attacker can fire again after the recovery. At point-blank range the target "
            "gets at least %s to act between two hits (%s, then %s)."
            % (fmt.ms(closest.free_at_close), closest.first, closest.second)) if closest.free_at_close > 0 else \
           ("A hit stuns, and the attacker can fire again after the recovery.")
    how = " Worked out as: %s." % FORMULAS["follow_up"]
    if not combos:
        return ("No hit leads to a second hit the target cannot avoid.",
                text + " That holds at every distance, so the table has no combos yet." + how)
    parts = []
    for pair in combos:
        start, end = pair.combo
        if start <= 0:
            where = "at any distance up to %s" % fmt.metres(end)
        else:
            where = "from %s out to %s" % (fmt.metres(start), fmt.metres(end))
        parts.append("%s followed at once by %s, %s" % (pair.first, pair.second, where))
    first = combos[0]
    far = first.combo[0] > 0
    if far:
        why = (" The reason is flight time: %s flies faster than %s, so the farther away the target, the sooner "
               "the second shot arrives behind the first." % (first.second, first.first))
    else:
        why = ""
    text += (" But the second hit lands while the target is still stunned, and so cannot be dodged, with: %s.%s "
             "Check that this is meant. A shorter stun, a longer recovery of the first shot, or a shorter range "
             "works against it."
             % ("; ".join(parts), why))
    title = "A %s hit %sguarantees a %s hit." % (first.first, "at long range " if far else "", first.second)
    return title, text + how


def _stands_out_movement(numbers: Numbers) -> Optional[Tuple[str, str]]:
    move = numbers.movement
    if move.jump_height <= 0:
        return None
    body = 2 * move.capsule_half_height
    if move.double_jump_height is not None:
        high, far = move.double_jump_height, move.flat_double_jump_late
        text = ("One jump lifts the feet %s and lasts %s. A double jump reaches %s, %s the height of the body "
                "(%s). On flat ground one jump carries %s, and two carry up to %s when the second is made just "
                "before landing."
                % (fmt.cm(move.jump_height), fmt.seconds(move.air_time), fmt.cm(high), fmt.times(high / body),
                   fmt.cm(body), fmt.metres(move.flat_jump, 1), fmt.metres(far, 1)))
        title = "A double jump clears cover up to %s high and gaps up to %s wide." % (fmt.cm(high), fmt.metres(far, 1))
    else:
        high, far = move.jump_height, move.flat_jump
        text = ("The jump lifts the feet %s, %s the height of the body (%s), and lasts %s. On flat ground it "
                "carries %s." % (fmt.cm(high), fmt.times(high / body), fmt.cm(body), fmt.seconds(move.air_time),
                                 fmt.metres(far, 1)))
        title = "A jump clears cover up to %s high and gaps up to %s wide." % (fmt.cm(high), fmt.metres(far, 1))
    text += " An arena that wants a wall or a gap to stop a character has to make it bigger than that."
    return title, text


STANDS_OUT = (_stands_out_weights, _stands_out_energy, _stands_out_reaction, _stands_out_drop,
              _stands_out_follow_up, _stands_out_dash, _stands_out_movement)


def stands_out(numbers: Numbers) -> List[Tuple[str, str]]:
    """The observations as (headline, explanation), worked out from the numbers."""
    found = []
    for rule in STANDS_OUT:
        item = rule(numbers)
        if item is not None:
            found.append(item)
    return found


def _stands_out(numbers: Numbers) -> List[str]:
    out = [
        "## 10. What stands out",
        "",
        "The tool's own reading of the current numbers. Each point is worked out from the tables above and "
        "changes when the numbers change. They are observations for the designers to weigh, not rules.",
        "",
    ]
    items = stands_out(numbers)
    if not items:
        out.extend(["Nothing: the table holds no shot and no dash.", ""])
    for index, (title, text) in enumerate(items, 1):
        out.extend(["%d. **%s** %s" % (index, title, text), ""])
    return out


# ---- Sources and limits ----------------------------------------------------------------------

def _sources(checked: Checked) -> List[str]:
    inputs = checked.inputs
    rows = []
    for fact in inputs.facts.values():
        value = fmt.exact(fact.value) + (" " + fact.unit if fact.unit else "")
        rows.append([fact.label, value, fact.source()])
    plan = inputs.plan
    plan_file = inputs.files["plan"].relative.rsplit("/", 1)[-1]
    notes_file = inputs.files["engineering_notes"].relative.rsplit("/", 1)[-1]

    def from_plan(key: str, name: str) -> str:
        return "value known on 25 December 2026 (not found in %s)" % name if key in plan.not_found else name

    rows.extend([
        ["Start-up of a light attack (plan)", "%d to %d ms" % plan.light_startup, from_plan("light_startup", plan_file)],
        ["Recovery of a light attack (plan)", "%d to %d ms" % plan.light_recovery, from_plan("light_recovery", plan_file)],
        ["Start-up of a heavy attack (plan)", "%d to %d ms" % plan.heavy_startup, from_plan("heavy_startup", plan_file)],
        ["Reaction time of a defender (plan's assumption)", "%d to %d ms" % plan.reaction, from_plan("reaction", plan_file)],
        ["One-way network delay (plan's assumption)", "%d to %d ms" % plan.one_way_delay,
         from_plan("one_way_delay", notes_file)],
    ])
    out = [
        "## 11. Where each number comes from",
        "",
        "The move table gives the numbers of each move. Everything else is read from the files below. "
        "\"Engine default\" means the spike's code does not set the value, so Unreal Engine's own value applies "
        "(read in the engine's %s source)." % loader.ENGINE_VERSION_READ,
        "",
        _table(["Number", "Value", "Read from"], rows, left=3),
        "",
    ]
    stale = inputs.stale_facts()
    if stale:
        out.extend([
            "**%s could not be read from the code today.** The tool used the value it knew on 25 December 2026; "
            "the code has probably changed shape. Treat the sections that use these numbers with care."
            % fmt.plural(len(stale), "number"),
            "",
        ])
    return out


def _limits() -> List[str]:
    return [
        "## 12. What this report does not know",
        "",
        "- **Nothing was played.** The spike has never been built or run. Every figure is arithmetic on the "
        "table and the code as written.",
        "- **Every shot is assumed to hit.** Aiming, dodging, cover and the size of the arena are not modelled, "
        "so damage a second and time to zero health are upper limits.",
        "- **Reaction time and network delay are the plan's assumptions**, not measurements of this game or of "
        "its players.",
        "- **The dash threshold is a rule of thumb** chosen by this tool. Only a test over a real or simulated "
        "connection shows whether a dash rubber-bands.",
        "- **Timing is idealised.** Regeneration is treated as a steady flow, and the frame or so between one "
        "move ending and the next starting is left out.",
        "- **Engine behaviour was read, not observed.** How Unreal imports the table, shapes a jump, brakes a "
        "character and moves a shot was read in the Unreal Engine %s source." % loader.ENGINE_VERSION_READ,
        "- **Row kinds are inferred.** A row counts as a shot when it has a shot speed, a range or damage, as "
        "a dash when it has a dash distance or duration, and as light or heavy when its name begins with that "
        "word.",
        "",
    ]


def build(checked: Checked, date_text: str) -> str:
    """The whole report as Markdown text. The table must have passed the schema check."""
    numbers = derive.derive(checked.inputs, checked.table)
    lines: List[str] = []
    lines.extend(_head(checked, date_text))
    lines.extend(_soundness(checked))
    lines.extend(_glance(numbers))
    lines.extend(_damage(numbers))
    lines.extend(_energy(numbers))
    lines.extend(_to_zero(numbers))
    lines.extend(_reaction(numbers))
    lines.extend(_drop(numbers))
    lines.extend(_dash(numbers))
    lines.extend(_movement(numbers, checked.inputs))
    lines.extend(_stands_out(numbers))
    lines.extend(_sources(checked))
    lines.extend(_limits())
    return "\n".join(lines).rstrip("\n") + "\n"
