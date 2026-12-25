"""The movement numbers as data for other tools, and a comparison with the arena's copy of them.

``build`` gives the numbers the character's movement rests on (read from the
spike) and what follows from them (worked out by ``derive``), as a dictionary
that is printed as JSON.

``compare`` reads ``Art/Arena/movement_metrics.json``, the copy of the spike's
numbers that the arena tools work from, and lists every number in it next to the
value this tool reads from the spike today. It never writes that file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from . import derive
from .checks import Checked
from .derive import FORMULAS

#: Where the arena tools keep their copy, relative to the repository root.
ARENA_METRICS = "Art/Arena/movement_metrics.json"

#: Facts printed under "inputs", in this order.
INPUT_FACTS = (
    "capsule_radius", "capsule_half_height", "move_speed", "max_walk_speed", "max_acceleration",
    "braking_deceleration_walking", "ground_friction", "braking_friction_factor", "gravity_scale",
    "jump_z_velocity", "jump_max_count", "jump_max_hold_time", "air_control", "braking_deceleration_falling",
    "max_step_height", "gravity_z", "energy_max", "energy_regen_per_second",
)

#: Name in the arena's file -> the fact of this tool that holds the same number.
ARENA_TO_FACT = {
    "Character.CapsuleRadius": "capsule_radius",
    "Character.CapsuleHalfHeight": "capsule_half_height",
    "Character.WalkSpeed": "move_speed",
    "Character.MaxAcceleration": "max_acceleration",
    "Character.BrakingDecelerationWalking": "braking_deceleration_walking",
    "Character.GravityScale": "gravity_scale",
    "Character.JumpZVelocity": "jump_z_velocity",
    "Character.JumpMaxCount": "jump_max_count",
    "Character.AirControl": "air_control",
    "EngineDefaults.WorldGravityZ": "gravity_z",
    "EngineDefaults.MaxStepHeight": "max_step_height",
    "Energy.Max": "energy_max",
    "Energy.RegenPerSecond": "energy_regen_per_second",
}

#: Sections of the arena's file that hold numbers copied from the spike. Other sections
#: (the arena's own design rules, notes, sources) are not this tool's business.
ARENA_SECTIONS = ("Character", "EngineDefaults", "Camera", "Energy", "Moves")

Number = Union[int, float]


def plain(value: Union[Fraction, float, int, None]) -> Optional[Number]:
    """A number for JSON: whole numbers as integers, everything else rounded to six decimals."""
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, Fraction) and value.denominator == 1:
        return int(value)
    return round(float(value), 6)


def build(checked: Checked) -> Dict[str, Any]:
    """The movement numbers of the spike, and what follows from them."""
    inputs = checked.inputs
    numbers = derive.derive(inputs, checked.table)
    move = numbers.movement
    facts = {}
    for key in INPUT_FACTS:
        fact = inputs.fact(key)
        facts[key] = {"value": plain(fact.value), "unit": fact.unit, "what": fact.label, "source": fact.source()}
    result: Dict[str, Any] = {
        "schema": "spike-movement-metrics",
        "version": 1,
        "units": "centimetres, seconds",
        "note": "Worked out from the learning spike's code and move table as written. Nothing was measured in a "
                "running game. Printed by tools/numbers/moves.py metrics.",
        "inputs": facts,
        "derived": {
            "body_width": plain(2 * move.capsule_radius),
            "body_height": plain(2 * move.capsule_half_height),
            "walk_speed": plain(move.walk_speed),
            "time_to_full_speed": plain(move.time_to_full_speed),
            "distance_to_full_speed": plain(move.distance_to_full_speed),
            "stop_time": plain(move.stop_time),
            "stop_distance": plain(move.stop_distance),
            "gravity": plain(move.gravity),
            "jump_height": plain(move.jump_height),
            "time_to_top": plain(move.time_to_top),
            "air_time": plain(move.air_time),
            "jump_count": move.jump_count,
            "double_jump_height": plain(move.double_jump_height),
            "highest_point": plain(move.highest_point),
            "flat_jump": plain(move.flat_jump),
            "flat_double_jump_second_at_top": plain(move.flat_double_jump_top),
            "flat_double_jump_second_before_landing": plain(move.flat_double_jump_late),
        },
        "dashes": [{
            "row": dash.name,
            "distance": plain(dash.distance),
            "duration": plain(dash.duration),
            "speed": plain(dash.speed),
            "times_walk_speed": plain(dash.times_walk_speed),
            "energy_cost": plain(dash.cost),
            "per_full_bar": dash.per_full_bar,
            "back_to_back_from_full_bar": None if dash.sustain.forever else dash.sustain.uses,
            "level_in_the_air": dash.level,
        } for dash in numbers.dashes],
        "formulas": {key: FORMULAS[key] for key in (
            "gravity", "jump_height", "time_to_top", "air_time", "double_jump_height", "flat_jump",
            "flat_double_jump_top", "flat_double_jump_late", "time_to_full_speed", "stop", "dash_speed",
            "dashes_per_bar")},
    }
    return result


def to_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=True) + "\n"


# ---- Comparison with the arena's copy --------------------------------------------------------

@dataclass(frozen=True)
class Compared:
    name: str                       # the name in the arena's file, such as Character.JumpZVelocity
    status: str                     # "same", "different", "not compared" or "missing in the spike"
    arena: Any                      # the value in the arena's file
    spike: Optional[Number]         # the value this tool reads from the spike today
    source: str = ""                # where this tool read it


class ArenaFileError(Exception):
    """The arena's file is missing or is not the JSON this tool expects."""


def read_arena_file(path: Path) -> Dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as error:
        raise ArenaFileError("%s could not be read (%s)" % (path, error.strerror or error)) from None
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ArenaFileError("%s is not valid JSON (%s)" % (path, error)) from None
    if not isinstance(data, dict):
        raise ArenaFileError("%s does not hold a JSON object" % path)
    return data


def _same(arena: Any, spike: Fraction) -> bool:
    if isinstance(arena, bool) or not isinstance(arena, (int, float)):
        return False
    return abs(float(arena) - float(spike)) <= 1e-9 * max(1.0, abs(float(spike)))


def compare(checked: Checked, arena: Dict[str, Any]) -> List[Compared]:
    """Every number of the arena's file that is copied from the spike, next to the spike's value today."""
    inputs = checked.inputs
    table = checked.table
    rows: List[Compared] = []
    for section in ARENA_SECTIONS:
        values = arena.get(section)
        if not isinstance(values, dict):
            continue
        for key, held in values.items():
            if section == "Moves":
                if not isinstance(held, dict):
                    continue
                move = table.row(key)
                for column, number in held.items():
                    name = "Moves.%s.%s" % (key, column)
                    if move is None:
                        rows.append(Compared(name, "missing in the spike", number, None, "the table has no row %s" % key))
                    elif column not in table.columns:
                        rows.append(Compared(name, "missing in the spike", number, None,
                                             "the table has no column %s" % column))
                    else:
                        value = move.get(column)
                        status = "same" if _same(number, value) else "different"
                        rows.append(Compared(name, status, number, plain(value),
                                             "%s, line %d" % (inputs.files["csv"].relative.rsplit("/", 1)[-1], move.line)))
                continue
            if isinstance(held, (str, list, dict)) or held is None:
                continue  # a note, not a number
            name = "%s.%s" % (section, key)
            fact_key = ARENA_TO_FACT.get(name)
            if fact_key is None:
                rows.append(Compared(name, "not compared", held, None, "this tool does not read it"))
                continue
            fact = inputs.fact(fact_key)
            status = "same" if _same(held, fact.value) else "different"
            rows.append(Compared(name, status, held, plain(fact.value), fact.source()))
    return rows


def count(rows: List[Compared], status: str) -> int:
    return sum(1 for row in rows if row.status == status)


def comparison_text(rows: List[Compared], arena_path: str) -> str:
    """The comparison as lines of text for the screen."""
    width = max([len(row.name) for row in rows] + [10])
    lines = ["Compared %s with the spike as this tool reads it today." % arena_path, ""]
    lines.append("  %-20s  %-*s  %12s  %12s  %s" % ("", width, "number", "arena file", "spike", "read from"))
    for row in rows:
        mark = row.status.upper() if row.status in ("different", "missing in the spike") else row.status
        spike = "" if row.spike is None else json.dumps(row.spike)
        lines.append("  %-20s  %-*s  %12s  %12s  %s" % (mark, width, row.name, json.dumps(row.arena), spike, row.source))
    compared = count(rows, "same") + count(rows, "different")
    problems = count(rows, "different") + count(rows, "missing in the spike")
    lines.append("")
    lines.append("Result: %d numbers compared, %d the same, %d different, %d not in the spike, %d not compared."
                 % (compared, count(rows, "same"), count(rows, "different"), count(rows, "missing in the spike"),
                    count(rows, "not compared")))
    if problems:
        lines.append("The arena's file no longer matches the spike. The arena tools should be told; this tool "
                     "does not change their file.")
    return "\n".join(lines) + "\n"
