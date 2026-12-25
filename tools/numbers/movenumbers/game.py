"""What the spike's code does with the numbers of one row.

The table holds what the designer typed. The code applies a few floors and caps
before it uses a number, so the game can behave differently from the table. Each
function here repeats one such line of the C++; the limits themselves are read
from the code by ``loader`` (the ``min_...`` and ``max_...`` facts).

All values are exact fractions. Times in seconds, distances in centimetres.
"""

from __future__ import annotations

from fractions import Fraction

from .loader import Inputs
from .model import MoveRow

ZERO = Fraction(0)


def startup(inputs: Inputs, row: MoveRow) -> Fraction:
    """Wind-up as the code waits it: max(StartupTime, 0.01)."""
    return max(row.get("StartupTime"), inputs.value("min_startup"))


def recovery(inputs: Inputs, row: MoveRow) -> Fraction:
    """Recovery as the code waits it: max(RecoveryTime, 0.01)."""
    return max(row.get("RecoveryTime"), inputs.value("min_recovery"))


def cycle(inputs: Inputs, row: MoveRow) -> Fraction:
    """Time from one button press to the moment the next press can start a shot: wind-up + recovery."""
    return startup(inputs, row) + recovery(inputs, row)


def shot_speed(inputs: Inputs, row: MoveRow) -> Fraction:
    """Shot speed as the code launches it: max(ProjectileSpeed, 100)."""
    return max(row.get("ProjectileSpeed"), inputs.value("min_projectile_speed"))


def shot_radius(inputs: Inputs, row: MoveRow) -> Fraction:
    """Shot radius as the code sets it: max(ProjectileRadius, 2)."""
    return max(row.get("ProjectileRadius"), inputs.value("min_projectile_radius"))


def shot_lifetime(inputs: Inputs, row: MoveRow) -> Fraction:
    """How long the code keeps a shot: MaxRange / speed, but never under 0.1 s or over 10 s."""
    raw = row.get("MaxRange") / shot_speed(inputs, row)
    return min(max(raw, inputs.value("min_lifetime")), inputs.value("max_lifetime"))


def shot_reach(inputs: Inputs, row: MoveRow) -> Fraction:
    """How far a shot flies before the code removes it: speed x lifetime."""
    return shot_speed(inputs, row) * shot_lifetime(inputs, row)


def slide_time(row: MoveRow) -> Fraction:
    """Pushback duration as the code uses it: max(PushbackDuration, 0)."""
    return max(row.get("PushbackDuration"), ZERO)


def slide_happens(inputs: Inputs, row: MoveRow) -> bool:
    """The code slides the target only when the distance is above 1 cm and the duration above 0.01 s."""
    return (row.get("PushbackDistance") > inputs.value("min_pushback_distance")
            and slide_time(row) > inputs.value("min_pushback_duration"))


def hit_reaction(inputs: Inputs, row: MoveRow) -> Fraction:
    """How long a hit takes control away from the target.

    The shot starts a hit reaction only when PushbackDistance or HitStunTime is above
    zero. The reaction then lasts max(PushbackDuration, HitStunTime, 0.05).
    """
    if row.get("PushbackDistance") <= 0 and row.get("HitStunTime") <= 0:
        return ZERO
    return max(slide_time(row), row.get("HitStunTime"), inputs.value("min_hit_reaction"))


def dash_duration(inputs: Inputs, row: MoveRow) -> Fraction:
    """Dash duration as the code uses it: max(DashDuration, 0.05)."""
    return max(row.get("DashDuration"), inputs.value("min_dash_duration"))


def dash_speed(inputs: Inputs, row: MoveRow) -> Fraction:
    """Dash speed: DashDistance / duration."""
    return row.get("DashDistance") / dash_duration(inputs, row)


def energy_cost(row: MoveRow) -> Fraction:
    """Energy a use costs. The code treats a cost of zero or less as free."""
    return max(row.get("EnergyCost"), ZERO)
