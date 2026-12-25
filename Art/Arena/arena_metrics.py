"""Movement metrics for arena design.

Turns the character's tuning numbers (movement_metrics.json, copied from the learning spike)
into the heights, distances and times that the arena layout and its checker rely on.
Every formula used by the design document is in this file, so the document's table can be
regenerated whenever the numbers change.

Plain Python 3, no third-party packages, no Blender.

Run from anywhere:
    python3 Art/Arena/arena_metrics.py               prints the metrics table as text
    python3 Art/Arena/arena_metrics.py --markdown    prints it as a Markdown table
    python3 Art/Arena/arena_metrics.py --metrics other.json   uses another metrics file

Model (checked against the Unreal Engine 5.9.0 source on 25 December 2026):
  * A jump is a plain ballistic arc. Launch speed is JumpZVelocity and gravity is
    980 cm/s^2 times GravityScale. The engine integrates the fall with the average of the old
    and new velocity, which is exact for constant gravity, so frame rate does not change it.
  * A second jump in the air sets the upward speed to JumpZVelocity again
    (bDontFallBelowJumpZVelocityDuringJump is true by default).
  * Walking off a ledge uses up the first jump, so one air jump is left.
  * The dash is level: it has no vertical part and gravity is off while it lasts.
  * A shot flies at constant speed; gravity on it is 980 cm/s^2 times ProjectileGravityScale.
    The spike removes a shot after MaxRange / ProjectileSpeed seconds.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_METRICS_PATH = os.path.join(HERE, "movement_metrics.json")

_REQUIRED = {
    "Character": (
        "CapsuleRadius",
        "CapsuleHalfHeight",
        "WalkSpeed",
        "MaxAcceleration",
        "GravityScale",
        "JumpZVelocity",
        "JumpMaxCount",
        "AirControl",
    ),
    "EngineDefaults": ("WorldGravityZ", "MaxStepHeight", "WalkableFloorAngle", "CameraFieldOfView"),
    "Camera": ("ArmLength", "ShoulderRight", "ShoulderUp"),
    "Energy": ("Max",),
    "Moves": ("LightShot", "HeavyShot", "Dash"),
}


class MetricsError(ValueError):
    """The metrics file is missing a value or holds one that makes no physical sense."""


def load_metrics(path: str | None = None) -> "Metrics":
    """Reads a metrics file and returns it wrapped in a Metrics object."""
    path = path or DEFAULT_METRICS_PATH
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return Metrics(data)


class Metrics:
    """The tuning numbers plus the formulas built on them. All lengths in cm, times in s."""

    def __init__(self, data: dict):
        for section, keys in _REQUIRED.items():
            if section not in data:
                raise MetricsError("metrics file has no section '%s'" % section)
            for key in keys:
                if key not in data[section]:
                    raise MetricsError("metrics file has no value '%s.%s'" % (section, key))
        self.data = data
        char = data["Character"]
        eng = data["EngineDefaults"]
        cam = data["Camera"]

        self.capsule_radius = float(char["CapsuleRadius"])
        self.capsule_half_height = float(char["CapsuleHalfHeight"])
        self.walk_speed = float(char["WalkSpeed"])
        self.max_acceleration = float(char["MaxAcceleration"])
        self.gravity_scale = float(char["GravityScale"])
        self.jump_velocity = float(char["JumpZVelocity"])
        self.jump_max_count = int(char["JumpMaxCount"])
        self.air_control = float(char["AirControl"])

        self.world_gravity = abs(float(eng["WorldGravityZ"]))
        self.max_step_height = float(eng["MaxStepHeight"])
        self.walkable_floor_angle = float(eng["WalkableFloorAngle"])
        self.camera_fov = float(eng["CameraFieldOfView"])

        self.camera_arm_length = float(cam["ArmLength"])
        self.camera_shoulder_right = float(cam["ShoulderRight"])
        self.camera_shoulder_up = float(cam["ShoulderUp"])

        self.energy_max = float(data["Energy"]["Max"])
        self.moves = data["Moves"]

        positive = {
            "CapsuleRadius": self.capsule_radius,
            "CapsuleHalfHeight": self.capsule_half_height,
            "WalkSpeed": self.walk_speed,
            "MaxAcceleration": self.max_acceleration,
            "GravityScale": self.gravity_scale,
            "JumpZVelocity": self.jump_velocity,
            "WorldGravityZ": self.world_gravity,
        }
        for name, value in positive.items():
            if not value > 0.0:
                raise MetricsError("%s must be greater than zero, got %r" % (name, value))
        if self.jump_max_count < 1:
            raise MetricsError("JumpMaxCount must be at least 1")
        if self.capsule_half_height < self.capsule_radius:
            raise MetricsError("CapsuleHalfHeight cannot be smaller than CapsuleRadius")

    # ------------------------------------------------------------------ character size

    @property
    def capsule_diameter(self) -> float:
        return 2.0 * self.capsule_radius

    @property
    def capsule_height(self) -> float:
        return 2.0 * self.capsule_half_height

    @property
    def muzzle_height(self) -> float:
        """Height above the feet at which the light shot leaves the character."""
        return self.capsule_half_height + float(self.moves["LightShot"]["MuzzleUp"])

    @property
    def camera_height(self) -> float:
        """Height of the camera above the feet when the player looks level."""
        return self.capsule_half_height + self.camera_shoulder_up

    # ------------------------------------------------------------------ jumping

    @property
    def gravity(self) -> float:
        """Downward acceleration on the character: g = 980 * GravityScale."""
        return self.world_gravity * self.gravity_scale

    def jump_apex(self) -> float:
        """Height gained by one jump: h1 = v^2 / (2 g)."""
        return self.jump_velocity ** 2 / (2.0 * self.gravity)

    def jump_time_to_apex(self) -> float:
        """t_up = v / g."""
        return self.jump_velocity / self.gravity

    def jump_air_time(self) -> float:
        """Air time of one jump that lands at take-off height: t = 2 v / g."""
        return 2.0 * self.jump_velocity / self.gravity

    def max_jump_height(self, jumps: int | None = None) -> float:
        """Highest point the feet can reach with n jumps: n * h1 (each new jump at the last apex)."""
        jumps = self.jump_max_count if jumps is None else jumps
        return jumps * self.jump_apex()

    def max_air_time(self, rise: float = 0.0, jumps: int | None = None) -> float:
        """Longest time from take-off until the feet come back down to `rise` above take-off.

        With n jumps the best timing is to jump again each time the feet fall through an equal
        share of the rise, which gives  T = n * (v + sqrt(v^2 - 2 g rise / n)) / g.
        For one jump this is the usual (v + sqrt(v^2 - 2 g rise)) / g; for two jumps on level
        ground it is 4 v / g (jump again at the last moment before landing).
        `rise` may be negative (landing lower than take-off). Returns 0 if the rise is too high.
        """
        jumps = self.jump_max_count if jumps is None else jumps
        v, g = self.jump_velocity, self.gravity
        under_root = v * v - 2.0 * g * rise / jumps
        if under_root < 0.0:
            return 0.0
        return jumps * (v + math.sqrt(under_root)) / g

    def jump_distance(self, rise: float = 0.0, jumps: int | None = None, speed: float | None = None) -> float:
        """Longest horizontal distance covered at constant speed before falling below `rise`."""
        speed = self.walk_speed if speed is None else speed
        return speed * self.max_air_time(rise, jumps)

    def double_jump_distance_via_apex(self) -> float:
        """Flat double jump with the second jump at the top of the first: (2 + sqrt 2) v / g of air."""
        v, g = self.jump_velocity, self.gravity
        return self.walk_speed * (2.0 + math.sqrt(2.0)) * v / g

    def window_above(self, rise: float, jumps: int | None = None) -> float:
        """Longest unbroken time the feet stay above `rise` (needed to move onto a ledge).

        Jumps that are needed just to climb are made at the top of the previous one; the next
        jump carries the feet past `rise`; each jump still left is made at the moment of
        falling back through `rise`.

        One jump:   W = 2 sqrt(v^2 - 2 g rise) / g                 for rise < h1
        Two jumps:  W = one-jump window + 2 v / g                    for rise < h1
                    W = 2 sqrt(2 (2 h1 - rise) / g)                  for h1 <= rise < 2 h1
        """
        jumps = self.jump_max_count if jumps is None else jumps
        v, g = self.jump_velocity, self.gravity
        h1 = self.jump_apex()
        if rise <= 0.0:
            return self.max_air_time(rise, jumps)
        climbing_jumps = int(rise // h1)
        if climbing_jumps >= jumps:
            return 0.0
        left = rise - climbing_jumps * h1
        spare = jumps - climbing_jumps - 1
        return 2.0 * math.sqrt(max(0.0, v * v - 2.0 * g * left)) / g + spare * 2.0 * v / g

    @property
    def air_acceleration(self) -> float:
        """Sideways acceleration in the air: MaxAcceleration * AirControl."""
        return self.max_acceleration * self.air_control

    def standing_start_distance(self, seconds: float, in_air: bool = True) -> float:
        """Distance covered from rest in `seconds`, accelerating up to walking speed."""
        if seconds <= 0.0:
            return 0.0
        accel = self.air_acceleration if in_air else self.max_acceleration
        t_full = self.walk_speed / accel
        if seconds <= t_full:
            return 0.5 * accel * seconds * seconds
        return 0.5 * accel * t_full * t_full + self.walk_speed * (seconds - t_full)

    # ------------------------------------------------------------------ walking and dashing

    def walk_time(self, distance: float) -> float:
        """Time to cover `distance` on foot from a standing start: d / v + v / (2 a)."""
        if distance <= 0.0:
            return 0.0
        run_up = self.walk_speed ** 2 / (2.0 * self.max_acceleration)
        if distance <= run_up:
            return math.sqrt(2.0 * distance / self.max_acceleration)
        return distance / self.walk_speed + self.walk_speed / (2.0 * self.max_acceleration)

    @property
    def dash_distance(self) -> float:
        return float(self.moves["Dash"]["DashDistance"])

    @property
    def dash_duration(self) -> float:
        return float(self.moves["Dash"]["DashDuration"])

    @property
    def dash_speed(self) -> float:
        return self.dash_distance / self.dash_duration

    @property
    def dashes_per_full_bar(self) -> int:
        cost = float(self.moves["Dash"].get("EnergyCost", 0.0))
        if cost <= 0.0:
            return 1
        return max(1, int(self.energy_max // cost))

    # ------------------------------------------------------------------ shots

    def shot(self, name: str) -> dict:
        if name not in self.moves:
            raise MetricsError("metrics file has no move '%s'" % name)
        return self.moves[name]

    def shot_time(self, name: str, distance: float) -> float:
        """Flight time over `distance`: t = d / speed."""
        return distance / float(self.shot(name)["ProjectileSpeed"])

    def shot_time_with_startup(self, name: str, distance: float) -> float:
        return float(self.shot(name)["StartupTime"]) + self.shot_time(name, distance)

    def shot_lifetime(self, name: str) -> float:
        """The spike removes a shot after MaxRange / ProjectileSpeed seconds."""
        move = self.shot(name)
        return float(move["MaxRange"]) / float(move["ProjectileSpeed"])

    def shot_gravity(self, name: str) -> float:
        return self.world_gravity * float(self.shot(name)["ProjectileGravityScale"])

    def shot_drop(self, name: str, distance: float) -> float:
        """How far a shot fired level has fallen after `distance`: drop = g_p (d / speed)^2 / 2."""
        t = self.shot_time(name, distance)
        return 0.5 * self.shot_gravity(name) * t * t

    def shot_drop_at_range(self, name: str) -> float:
        return self.shot_drop(name, float(self.shot(name)["MaxRange"]))

    def shot_level_ground_range(self, name: str) -> float | None:
        """Distance at which a shot fired level from a standing character touches flat ground.

        None if the shot has no gravity or runs out of range first.
        """
        move = self.shot(name)
        g_p = self.shot_gravity(name)
        if g_p <= 0.0:
            return None
        fall = self.capsule_half_height + float(move["MuzzleUp"]) - float(move["ProjectileRadius"])
        if fall <= 0.0:
            return 0.0
        distance = float(move["ProjectileSpeed"]) * math.sqrt(2.0 * fall / g_p)
        return distance if distance <= float(move["MaxRange"]) else None

    def shot_arc_rise(self, name: str, distance: float) -> float:
        """Highest point above the straight aim line of a shot that lands at muzzle height
        `distance` away (small-angle arc): rise = g_p d^2 / (8 speed^2)."""
        speed = float(self.shot(name)["ProjectileSpeed"])
        return self.shot_gravity(name) * distance * distance / (8.0 * speed * speed)

    # ------------------------------------------------------------------ table

    def table(self) -> list[tuple[str, str, str]]:
        """Rows of (quantity, formula with numbers, result) for the design document."""
        v, g = self.jump_velocity, self.gravity
        h1 = self.jump_apex()
        rows: list[tuple[str, str, str]] = []

        def add(name: str, formula: str, value: str) -> None:
            rows.append((name, formula, value))

        add("Character capsule", "2 x radius %.0f; 2 x half-height %.0f" % (self.capsule_radius, self.capsule_half_height),
            "%.0f cm wide, %.0f cm tall" % (self.capsule_diameter, self.capsule_height))
        add("Walking speed", "MoveSpeed attribute", "%.0f cm/s (%.1f m/s)" % (self.walk_speed, self.walk_speed / 100.0))
        add("Gravity on the character", "g = %.0f x GravityScale %.2g" % (self.world_gravity, self.gravity_scale),
            "%.0f cm/s^2" % g)
        add("Single jump: height", "h1 = v^2 / (2 g) = %.0f^2 / (2 x %.0f)" % (v, g), "%.1f cm" % h1)
        add("Single jump: time up", "t_up = v / g = %.0f / %.0f" % (v, g), "%.3f s" % self.jump_time_to_apex())
        add("Single jump: air time on flat ground", "t_air = 2 v / g", "%.3f s" % self.jump_air_time())
        if self.jump_max_count >= 2:
            add("Double jump: highest point", "h2 = 2 x h1 (second jump at the top of the first)",
                "%.1f cm" % self.max_jump_height(2))
        add("Longest flat single jump", "d = speed x t_air = %.0f x %.3f" % (self.walk_speed, self.jump_air_time()),
            "%.0f cm" % self.jump_distance(0.0, 1))
        if self.jump_max_count >= 2:
            add("Longest flat double jump", "d = speed x 4 v / g (second jump just before landing)",
                "%.0f cm" % self.jump_distance(0.0, 2))
            add("Flat double jump through the highest point", "d = speed x (2 + sqrt 2) v / g (second jump at the top)",
                "%.0f cm" % self.double_jump_distance_via_apex())
        add("Dash", "DashDistance in DashDuration: %.0f cm in %.2f s" % (self.dash_distance, self.dash_duration),
            "%.0f cm at %.0f cm/s; %d per full energy bar" % (self.dash_distance, self.dash_speed, self.dashes_per_full_bar))
        add("Camera when looking level", "%.0f cm behind, %.0f cm right, half-height %.0f + %.0f up" % (
            self.camera_arm_length, self.camera_shoulder_right, self.capsule_half_height, self.camera_shoulder_up),
            "eye %.0f cm above the floor" % self.camera_height)
        add("Height a shot leaves from", "half-height %.0f + MuzzleUp %.0f" % (
            self.capsule_half_height, float(self.moves["LightShot"]["MuzzleUp"])), "%.0f cm above the floor" % self.muzzle_height)
        for name in ("LightShot", "HeavyShot"):
            move = self.shot(name)
            speed = float(move["ProjectileSpeed"])
            times = ", ".join("%d m: %.2f s" % (d, self.shot_time(name, d * 100.0)) for d in (5, 10, 20, 40))
            add("%s: time to cross" % name, "t = d / %.0f" % speed, times)
            add("%s: range and life" % name, "life = MaxRange / speed = %.0f / %.0f" % (float(move["MaxRange"]), speed),
                "%.0f m in %.2f s" % (float(move["MaxRange"]) / 100.0, self.shot_lifetime(name)))
        heavy_g = self.shot_gravity("HeavyShot")
        if heavy_g > 0.0:
            drops = ", ".join("%d m: %.0f cm" % (d, self.shot_drop("HeavyShot", d * 100.0)) for d in (5, 10, 20, 40))
            add("HeavyShot: drop when fired level", "drop = g_p (d / speed)^2 / 2, g_p = %.0f x %.2g = %.0f cm/s^2" % (
                self.world_gravity, float(self.shot("HeavyShot")["ProjectileGravityScale"]), heavy_g), drops)
            add("HeavyShot: drop over its full range", "drop at %.0f m" % (float(self.shot("HeavyShot")["MaxRange"]) / 100.0),
                "%.0f cm" % self.shot_drop_at_range("HeavyShot"))
            ground = self.shot_level_ground_range("HeavyShot")
            if ground is not None:
                add("HeavyShot: fired level, touches flat ground at", "speed x sqrt(2 x (muzzle height - radius) / g_p)",
                    "%.1f m" % (ground / 100.0))
        return rows


def format_table(rows: list[tuple[str, str, str]], markdown: bool) -> str:
    if markdown:
        lines = ["| Quantity | Formula | Result |", "| --- | --- | --- |"]
        lines += ["| %s | %s | %s |" % row for row in rows]
        return "\n".join(lines)
    width_a = max(len(r[0]) for r in rows)
    width_b = max(len(r[1]) for r in rows)
    return "\n".join("%-*s  %-*s  %s" % (width_a, a, width_b, b, c) for a, b, c in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the movement metrics table.")
    parser.add_argument("--metrics", default=DEFAULT_METRICS_PATH, help="metrics JSON file")
    parser.add_argument("--markdown", action="store_true", help="print a Markdown table")
    args = parser.parse_args(argv)
    metrics = load_metrics(args.metrics)
    print(format_table(metrics.table(), args.markdown))
    return 0


if __name__ == "__main__":
    sys.exit(main())
