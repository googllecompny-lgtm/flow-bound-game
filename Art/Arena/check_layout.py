"""Checks an arena layout file against its schema, its own rules and the movement metrics.

Reads   layouts/Arena_Greybox_01.json   (the full layout, written by generate_layout.py)
        layouts/arena_layout.schema.json
        movement_metrics.json           (the character's numbers and the design limits)
        arena_kit.json                  (optional: to see that the layout's kit table is current)
Writes  nothing. Prints a report and exits with 0 (no errors), 1 (errors) or 2 (cannot read).

What it checks
  schema       the file has the documented shape (a small built-in JSON Schema validator)
  kit          every placement names a piece of the kit table; the table matches arena_kit.json
  grid         quarter-turn yaws; footprint edges on GridXY; heights on GridZ; spawns on the grid
  symmetry     turning the arena 180 degrees gives the same arena (pieces swapped for partners)
  overlap      no two pieces occupy the same space
  boundary     the floor fills the bounds, the wall has no gap and cannot be jumped
  spawns       each stands on the floor with free space around it and faces the other
  cover        no straight line from one spawn to the other
  route        shortest walking path between the spawns, and the time it takes
  reach        each raised surface is reached the way the kit says (walk, one jump, two jumps, never)
  dead ends    no floor spot enclosed on three sides
  exposure     nobody can hit a spawn from a spot the spawn cannot hit back

Plain Python 3, no third-party packages, no Blender.

Run from anywhere:
    python3 Art/Arena/check_layout.py
    python3 Art/Arena/check_layout.py --layout other.json --metrics other_metrics.json
    python3 Art/Arena/check_layout.py --json      (facts and findings as JSON, for other tools)

Simplifications (also listed in docs/design/arena-greybox-01.md)
  * A round pillar is treated as a 16-sided prism for sight lines and as its square box for walking.
  * Steps are treated as a ramp of the same size for sight lines.
  * Walking time ignores the time lost turning corners.
  * A jump onto a ledge counts as possible only if the feet stay above the ledge for at least
    ArenaRules.LedgeWindowMin seconds; "cannot be reached" needs a margin of JumpMarginMin cm.
  * Sight lines are straight; the heavy shot's arc is not followed.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import arena_layout as al  # noqa: E402
import arena_metrics as am  # noqa: E402

DEFAULT_RULES = {
    "WalkTimeMin": 6.0,
    "WalkTimeMax": 9.0,
    "SpawnClearRadius": 200.0,
    "LedgeWindowMin": 0.25,
    "JumpMarginMin": 10.0,
    "JumpMarginWarn": 38.0,
    "BoundaryMarginMin": 100.0,
    "DeadEndDepth": 300.0,
}

FINE_CELL = 20.0  # cm; walking grid
COARSE_CELL = 100.0  # cm; grid for dead ends and exposure samples
BODY_FRACTIONS = (0.2, 0.5, 0.9)  # heights on the capsule used as targets, as fractions of its height
EPS = 1e-6


# ---------------------------------------------------------------------------- report


class Report:
    """Findings (errors, warnings) and facts (numbers worth quoting) from one run."""

    def __init__(self) -> None:
        self.findings: list[tuple[str, str, str]] = []
        self.facts: dict = {}
        self.sections: list[tuple[str, list[str]]] = []

    def error(self, code: str, text: str) -> None:
        self.findings.append(("ERROR", code, text))

    def warn(self, code: str, text: str) -> None:
        self.findings.append(("WARN", code, text))

    def section(self, title: str, lines: list[str]) -> None:
        self.sections.append((title, lines))

    @property
    def errors(self) -> list[tuple[str, str, str]]:
        return [f for f in self.findings if f[0] == "ERROR"]

    @property
    def warnings(self) -> list[tuple[str, str, str]]:
        return [f for f in self.findings if f[0] == "WARN"]

    def codes(self, level: str | None = None) -> set[str]:
        return {f[1] for f in self.findings if level is None or f[0] == level}

    def text(self) -> str:
        out: list[str] = []
        for title, lines in self.sections:
            out.append(title)
            out += ["  " + line for line in lines]
        out.append("Findings")
        if not self.findings:
            out.append("  none")
        for level, code, text in self.findings:
            out.append("  %-5s %-22s %s" % (level, code, text))
        out.append("RESULT: %s (%d errors, %d warnings)" % (
            "FAIL" if self.errors else "PASS", len(self.errors), len(self.warnings)))
        return "\n".join(out)

    def as_json(self) -> str:
        return json.dumps(
            {
                "Result": "FAIL" if self.errors else "PASS",
                "Facts": self.facts,
                "Findings": [{"Level": a, "Code": b, "Text": c} for a, b, c in self.findings],
            },
            indent=2,
        )


# ---------------------------------------------------------------------------- schema


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


_TYPE_TESTS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "number": _is_number,
    "integer": lambda v: _is_number(v) and float(v) == int(v),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _json_equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_number(a) and _is_number(b):
        return float(a) == float(b)
    return type(a) is type(b) and a == b


def validate_schema(instance, schema: dict, root: dict | None = None, path: str = "$") -> list[str]:
    """Validates `instance` against the subset of JSON Schema that the layout schema uses.

    Returns a list of messages, empty when the instance is valid. Supported keywords are listed
    in the description of arena_layout.schema.json.
    """
    root = schema if root is None else root
    errors: list[str] = []
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            return ["%s: unsupported $ref '%s'" % (path, ref)]
        target = root.get("$defs", {}).get(ref[len("#/$defs/"):])
        if target is None:
            return ["%s: $ref '%s' not found" % (path, ref)]
        errors += validate_schema(instance, target, root, path)
    if "type" in schema:
        wanted = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPE_TESTS[name](instance) for name in wanted):
            errors.append("%s: expected %s, got %s" % (path, " or ".join(wanted), type(instance).__name__))
            return errors
    if "const" in schema and not _json_equal(instance, schema["const"]):
        errors.append("%s: must be %r, got %r" % (path, schema["const"], instance))
    if "enum" in schema and not any(_json_equal(instance, option) for option in schema["enum"]):
        errors.append("%s: %r is not one of %r" % (path, instance, schema["enum"]))
    if _is_number(instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append("%s: %r is below the minimum %r" % (path, instance, schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append("%s: %r is above the maximum %r" % (path, instance, schema["maximum"]))
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append("%s: %r must be greater than %r" % (path, instance, schema["exclusiveMinimum"]))
        if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
            errors.append("%s: %r must be less than %r" % (path, instance, schema["exclusiveMaximum"]))
        if "multipleOf" in schema:
            ratio = instance / schema["multipleOf"]
            if abs(ratio - round(ratio)) > 1e-9:
                errors.append("%s: %r is not a multiple of %r" % (path, instance, schema["multipleOf"]))
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append("%s: shorter than %d characters" % (path, schema["minLength"]))
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append("%s: %r does not match the pattern %s" % (path, instance, schema["pattern"]))
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append("%s: needs at least %d items, has %d" % (path, schema["minItems"], len(instance)))
        if schema.get("uniqueItems"):
            seen = [json.dumps(item, sort_keys=True) for item in instance]
            if len(set(seen)) != len(seen):
                errors.append("%s: items are not unique" % path)
        if "items" in schema:
            for index, item in enumerate(instance):
                errors += validate_schema(item, schema["items"], root, "%s[%d]" % (path, index))
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append("%s: missing '%s'" % (path, key))
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors += validate_schema(value, properties[key], root, "%s.%s" % (path, key))
            elif schema.get("additionalProperties") is False:
                errors.append("%s: unknown field '%s'" % (path, key))
    return errors


# ---------------------------------------------------------------------------- geometry


class Solid:
    """One placed piece: its bounding box and, if it has collision, its convex shape as planes."""

    def __init__(self, index: int, placement: dict, piece: dict):
        self.index = index
        self.placement = placement
        self.piece = piece
        self.box = al.box(piece, placement)
        self.rect = self.box[0], self.box[1], self.box[3], self.box[4]
        self.z0, self.z1 = self.box[2], self.box[5]
        self.top = self.z1
        self.solid = al.is_solid(piece)
        self.planes = self._planes() if self.solid else []

    @property
    def name(self) -> str:
        p = self.placement
        return "%s at (%g, %g, %g)" % (p["Piece"], p["X"], p["Y"], p["Z"])

    def _planes(self) -> list[tuple[float, float, float, float]]:
        """Half-spaces n . p <= d whose intersection is the piece, in world space."""
        sx, sy, sz = (float(self.piece[k]) for k in ("SizeX", "SizeY", "SizeZ"))
        shape = self.piece["Shape"]
        local: list[tuple[float, float, float, float]] = [(0.0, 0.0, 1.0, sz), (0.0, 0.0, -1.0, 0.0)]
        if shape == "Cylinder":
            sides = 16
            apothem = 0.5 * min(sx, sy) * math.cos(math.pi / sides)
            for i in range(sides):
                angle = 2.0 * math.pi * (i + 0.5) / sides
                local.append((math.cos(angle), math.sin(angle), 0.0, apothem))
        else:
            local += [(1.0, 0.0, 0.0, sx / 2.0), (-1.0, 0.0, 0.0, sx / 2.0),
                      (0.0, 1.0, 0.0, sy / 2.0), (0.0, -1.0, 0.0, sy / 2.0)]
            if shape in ("Ramp", "Steps"):
                length = math.hypot(sx, sz)
                local.append((-sz / length, 0.0, sx / length, (sz * sx / 2.0) / length))
        angle = math.radians(float(self.placement["Yaw"]))
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        ox, oy, oz = (float(self.placement[k]) for k in ("X", "Y", "Z"))
        world = []
        for nx, ny, nz, d in local:
            wx, wy = nx * cos_a - ny * sin_a, nx * sin_a + ny * cos_a
            world.append((wx, wy, nz, d + wx * ox + wy * oy + nz * oz))
        return world

    def blocks_segment(self, p: tuple[float, float, float], q: tuple[float, float, float]) -> bool:
        """True if the straight line from p to q passes through the piece for more than 0.5 cm."""
        b = self.box
        for axis in range(3):
            if max(p[axis], q[axis]) < b[axis] - EPS or min(p[axis], q[axis]) > b[axis + 3] + EPS:
                return False
        dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length < EPS:
            return False
        t_in, t_out = 0.0, 1.0
        for nx, ny, nz, d in self.planes:
            slack = d - (nx * p[0] + ny * p[1] + nz * p[2])
            rate = nx * dx + ny * dy + nz * dz
            if abs(rate) < 1e-12:
                # A line that lies in a face counts as inside, so that a line along the seam
                # between two touching blocks is blocked, as it is in the built arena.
                if slack < -0.01:
                    return False
                continue
            t = slack / rate
            if rate > 0.0:
                t_out = min(t_out, t)
            else:
                t_in = max(t_in, t)
            if t_out - t_in <= 0.0:
                return False
        return (t_out - t_in) * length > 0.5

    def surface_height_at(self, x: float, y: float) -> float:
        """Height of the top at a point of the footprint (sloping for a ramp or steps)."""
        if self.piece["Top"] != "Ramp":
            return self.top
        angle = math.radians(float(self.placement["Yaw"]))
        along = (x - float(self.placement["X"])) * math.cos(angle) + (y - float(self.placement["Y"])) * math.sin(angle)
        fraction = min(1.0, max(0.0, along / float(self.piece["SizeX"]) + 0.5))
        return self.z0 + fraction * float(self.piece["SizeZ"])


def make_solids(layout: dict) -> list[Solid]:
    kit = al.kit_by_name(layout["Kit"])
    return [Solid(i, p, kit[p["Piece"]]) for i, p in enumerate(layout["Placements"]) if p["Piece"] in kit]


def sight_blocked(p, q, solids: list[Solid]) -> bool:
    return any(s.blocks_segment(p, q) for s in solids)


def segment_crosses_rect(p, q, rect) -> bool:
    """True if the 2D segment p-q passes through the open inside of the rectangle."""
    x0, y0, x1, y1 = rect
    t_in, t_out = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for start, delta, low, high in ((p[0], dx, x0, x1), (p[1], dy, y0, y1)):
        if abs(delta) < 1e-12:
            if start <= low + EPS or start >= high - EPS:
                return False
            continue
        t_a, t_b = (low - start) / delta, (high - start) / delta
        if t_a > t_b:
            t_a, t_b = t_b, t_a
        t_in, t_out = max(t_in, t_a), min(t_out, t_b)
        if t_out - t_in <= 0.0:
            return False
    return (t_out - t_in) * math.hypot(dx, dy) > 0.5


def shared_edge(a, b) -> float:
    """Length of the edge two touching footprints share; 0 if they do not touch along an edge."""
    overlap_x = min(a[2], b[2]) - max(a[0], b[0])
    overlap_y = min(a[3], b[3]) - max(a[1], b[1])
    if abs(a[2] - b[0]) < EPS or abs(b[2] - a[0]) < EPS:
        return max(0.0, overlap_y)
    if abs(a[3] - b[1]) < EPS or abs(b[3] - a[1]) < EPS:
        return max(0.0, overlap_x)
    return 0.0


def jumps_needed(metrics: am.Metrics, rules: dict, rise: float, gap: float = 0.0) -> int | None:
    """Fewest jumps to get onto a surface `rise` cm higher across a level gap of `gap` cm.

    0 means walking or dropping is enough. None means it cannot be done within the rules.
    """
    travel = gap + (metrics.capsule_diameter if gap > 0.0 else metrics.capsule_radius)
    if rise <= 0.0:
        if gap <= 0.0:
            return 0
        if metrics.walk_speed * math.sqrt(2.0 * -rise / metrics.gravity) >= travel:
            return 0
    for jumps in range(1, metrics.jump_max_count + 1):
        if rise > 0.0:
            window = metrics.window_above(rise, jumps)
            if window < float(rules["LedgeWindowMin"]):
                continue
        else:
            window = metrics.max_air_time(rise, jumps)
        if metrics.walk_speed * window >= travel:
            return jumps
    return None


# ---------------------------------------------------------------------------- grids


class WalkGrid:
    """The floor as small cells: which can be stood on, and which can be walked to from a spawn."""

    def __init__(self, layout: dict, solids: list[Solid], metrics: am.Metrics, floor_z: float):
        self.cell = FINE_CELL
        margin = 400.0
        self.x0 = float(layout["BoundsMinX"]) - margin
        self.y0 = float(layout["BoundsMinY"]) - margin
        self.nx = int(round((float(layout["BoundsMaxX"]) + margin - self.x0) / self.cell))
        self.ny = int(round((float(layout["BoundsMaxY"]) + margin - self.y0) / self.cell))
        self.floor = [[False] * self.ny for _ in range(self.nx)]
        self.blocked = [[False] * self.ny for _ in range(self.nx)]
        self.reached = [[False] * self.ny for _ in range(self.nx)]
        radius = metrics.capsule_radius
        self.obstacles: list[Solid] = []
        for s in solids:
            if s.piece["Access"] == "Floor" and abs(s.top - floor_z) < EPS:
                self._mark(self.floor, s.rect, 0.0)
            elif s.solid and s.z0 < floor_z + metrics.capsule_height and s.z1 > floor_z + metrics.max_step_height:
                self.obstacles.append(s)
                self._mark(self.blocked, s.rect, radius)

    def _mark(self, grid, rect, grow: float) -> None:
        """Marks the cells whose centre lies inside the rectangle grown by `grow`."""
        i0 = max(0, int(math.ceil((rect[0] - grow - self.x0) / self.cell - 0.5 + EPS)))
        i1 = min(self.nx - 1, int(math.floor((rect[2] + grow - self.x0) / self.cell - 0.5 - EPS)))
        j0 = max(0, int(math.ceil((rect[1] - grow - self.y0) / self.cell - 0.5 + EPS)))
        j1 = min(self.ny - 1, int(math.floor((rect[3] + grow - self.y0) / self.cell - 0.5 - EPS)))
        for i in range(i0, i1 + 1):
            column = grid[i]
            for j in range(j0, j1 + 1):
                column[j] = True

    def index(self, x: float, y: float) -> tuple[int, int]:
        return int((x - self.x0) // self.cell), int((y - self.y0) // self.cell)

    def centre(self, i: int, j: int) -> tuple[float, float]:
        return self.x0 + (i + 0.5) * self.cell, self.y0 + (j + 0.5) * self.cell

    def flood(self, x: float, y: float) -> list[tuple[int, int]]:
        """Marks everything that can be walked to from (x, y). Returns cells where walking leaves the floor."""
        leaks = []
        start = self.index(x, y)
        if not (0 <= start[0] < self.nx and 0 <= start[1] < self.ny):
            return leaks
        if self.blocked[start[0]][start[1]] or not self.floor[start[0]][start[1]]:
            return leaks
        stack = [start]
        self.reached[start[0]][start[1]] = True
        while stack:
            i, j = stack.pop()
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if not (0 <= a < self.nx and 0 <= b < self.ny) or self.blocked[a][b] or self.reached[a][b]:
                    continue
                if not self.floor[a][b]:
                    leaks.append((a, b))
                    continue
                self.reached[a][b] = True
                stack.append((a, b))
        return leaks

    def is_reached(self, x: float, y: float) -> bool:
        i, j = self.index(x, y)
        return 0 <= i < self.nx and 0 <= j < self.ny and self.reached[i][j]

    def gap_to_rect(self, rect, limit: float) -> float | None:
        """Shortest distance from the rectangle to floor that can be walked to, less the capsule
        radius (0 when a player can stand right against it). None if farther than `limit`."""
        best = None
        i0, j0 = self.index(rect[0] - limit, rect[1] - limit)
        i1, j1 = self.index(rect[2] + limit, rect[3] + limit)
        for i in range(max(0, i0), min(self.nx - 1, i1) + 1):
            for j in range(max(0, j0), min(self.ny - 1, j1) + 1):
                if not self.reached[i][j]:
                    continue
                x, y = self.centre(i, j)
                distance = math.hypot(max(rect[0] - x, x - rect[2], 0.0), max(rect[1] - y, y - rect[3], 0.0))
                if distance <= limit and (best is None or distance < best):
                    best = distance
        if best is None:
            return None
        return max(0.0, best - self.cell - self.radius_hint)

    radius_hint = 38.0


def shortest_walk(start, goal, obstacles: list[Solid], bounds, radius: float) -> tuple[float, list] | None:
    """Shortest path on the floor between two points, around the obstacles' boxes grown by the
    capsule radius (a visibility graph). Returns (length, corner points) or None."""
    grown = [(s.rect[0] - radius, s.rect[1] - radius, s.rect[2] + radius, s.rect[3] + radius) for s in obstacles]
    inner = (bounds[0] + radius, bounds[1] + radius, bounds[2] - radius, bounds[3] - radius)
    nodes = [tuple(start), tuple(goal)]
    for rect in grown:
        for corner in ((rect[0] - 1, rect[1] - 1), (rect[0] - 1, rect[3] + 1), (rect[2] + 1, rect[1] - 1), (rect[2] + 1, rect[3] + 1)):
            if inner[0] <= corner[0] <= inner[2] and inner[1] <= corner[1] <= inner[3]:
                nodes.append(corner)
    count = len(nodes)
    links: list[list[tuple[int, float]]] = [[] for _ in range(count)]
    for a in range(count):
        for b in range(a + 1, count):
            if any(segment_crosses_rect(nodes[a], nodes[b], rect) for rect in grown):
                continue
            distance = math.hypot(nodes[a][0] - nodes[b][0], nodes[a][1] - nodes[b][1])
            links[a].append((b, distance))
            links[b].append((a, distance))
    best = [math.inf] * count
    previous = [-1] * count
    best[0] = 0.0
    queue = [(0.0, 0)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance > best[node]:
            continue
        if node == 1:
            break
        for other, step in links[node]:
            if distance + step < best[other]:
                best[other] = distance + step
                previous[other] = node
                heapq.heappush(queue, (best[other], other))
    if math.isinf(best[1]):
        return None
    path = []
    node = 1
    while node != -1:
        path.append(nodes[node])
        node = previous[node]
    return best[1], path[::-1]


# ---------------------------------------------------------------------------- the checks


def check_schema(layout, schema: dict, report: Report) -> bool:
    problems = validate_schema(layout, schema)
    for problem in problems[:20]:
        report.error("schema", problem)
    if len(problems) > 20:
        report.error("schema", "... and %d more" % (len(problems) - 20))
    return not problems


def check_kit(layout: dict, kit_file: dict | None, report: Report) -> bool:
    kit = al.kit_by_name(layout["Kit"])
    ok = True
    if len(kit) != len(layout["Kit"]):
        report.error("kit-duplicate", "the Kit table lists a piece twice")
        ok = False
    for index, placement in enumerate(layout["Placements"]):
        if placement["Piece"] not in kit:
            report.error("kit-unknown-piece", "placement %d uses '%s', which is not in the Kit table" % (index, placement["Piece"]))
            ok = False
    for piece in layout["Kit"]:
        if piece["Partner"] not in kit:
            report.error("kit-unknown-partner", "'%s' names the partner '%s', which is not in the Kit table" % (piece["Piece"], piece["Partner"]))
            ok = False
    used = {p["Piece"] for p in layout["Placements"]}
    for name in kit:
        if name not in used:
            report.warn("kit-unused-piece", "'%s' is in the Kit table but never placed" % name)
    if kit_file is not None:
        current = al.kit_by_name(al.consumer_kit(kit_file))
        for name, piece in kit.items():
            if name not in current:
                report.error("kit-stale", "'%s' is not in arena_kit.json" % name)
            elif current[name] != piece:
                report.error("kit-stale", "'%s' differs from arena_kit.json; run generate_layout.py" % name)
    return ok


def check_grid(layout: dict, solids: list[Solid], report: Report) -> None:
    grid_xy, grid_z = float(layout["GridXY"]), float(layout["GridZ"])

    def off(value: float, grid: float) -> bool:
        return abs(value / grid - round(value / grid)) > 1e-6

    for s in solids:
        if not al.is_right_angle(s.placement["Yaw"]):
            report.error("grid-yaw", "%s has a yaw of %g; only quarter turns are allowed" % (s.name, s.placement["Yaw"]))
            continue
        if any(off(v, grid_xy) for v in s.rect):
            report.error("grid-xy", "%s: footprint %s is not on the %g cm grid" % (s.name, tuple(al.tidy_number(v) for v in s.rect), grid_xy))
        if off(s.z0, grid_z) or off(s.z1, grid_z):
            report.error("grid-z", "%s: bottom %g or top %g is not on the %g cm height grid" % (s.name, s.z0, s.z1, grid_z))
    for spawn in layout["Spawns"]:
        if off(float(spawn["X"]), grid_xy) or off(float(spawn["Y"]), grid_xy):
            report.error("grid-spawn", "spawn %s at (%g, %g) is not on the %g cm grid" % (spawn["Id"], spawn["X"], spawn["Y"], grid_xy))


def check_symmetry(layout: dict, report: Report) -> None:
    if layout["Symmetry"] != "Rotate180":
        report.warn("symmetry-none", "the layout declares no symmetry, so fairness is not checked")
        return
    kit = al.kit_by_name(layout["Kit"])
    keys: dict[tuple, int] = {}
    for placement in layout["Placements"]:
        key = al.placement_key(placement, kit[placement["Piece"]])
        keys[key] = keys.get(key, 0) + 1
    missing = 0
    for placement in layout["Placements"]:
        image = al.rotate180(placement)
        image["Piece"] = kit[placement["Piece"]]["Partner"]
        if al.placement_key(image, kit[image["Piece"]]) not in keys:
            missing += 1
            if missing <= 5:
                report.error("symmetry-piece", "%s at (%g, %g, %g) yaw %g has no partner %s at (%g, %g, %g)" % (
                    placement["Piece"], placement["X"], placement["Y"], placement["Z"], placement["Yaw"],
                    image["Piece"], image["X"], image["Y"], image["Z"]))
    if missing > 5:
        report.error("symmetry-piece", "... and %d more pieces without a partner" % (missing - 5))
    spawns = layout["Spawns"]
    if len(spawns) != 2:
        report.error("symmetry-spawn", "a 1v1 arena needs exactly 2 spawns, found %d" % len(spawns))
        return
    image = al.rotate180(spawns[0])
    other = spawns[1]
    if any(abs(float(image[k]) - float(other[k])) > 1e-6 for k in ("X", "Y", "Z")) or al.norm_yaw(image["Yaw"]) != al.norm_yaw(other["Yaw"]):
        report.error("symmetry-spawn", "spawn %s is not spawn %s turned 180 degrees" % (other["Id"], spawns[0]["Id"]))
    report.facts["Symmetry"] = "Rotate180"


def check_overlap(solids: list[Solid], report: Report) -> None:
    count = 0
    ordered = sorted(solids, key=lambda s: s.box[0])
    for a_index, a in enumerate(ordered):
        for b in ordered[a_index + 1:]:
            if b.box[0] >= a.box[3] - EPS:
                break
            if all(min(a.box[k + 3], b.box[k + 3]) - max(a.box[k], b.box[k]) > EPS for k in (1, 2)):
                count += 1
                if count <= 5:
                    report.error("overlap", "%s and %s occupy the same space" % (a.name, b.name))
    if count > 5:
        report.error("overlap", "... and %d more overlapping pairs" % (count - 5))


def find_floor_z(layout: dict, solids: list[Solid]) -> float:
    spawn = layout["Spawns"][0]
    return float(spawn["Z"])


def check_boundary(layout: dict, solids: list[Solid], grid: WalkGrid, leaks: list, floor_z: float,
                   metrics: am.Metrics, rules: dict, report: Report) -> None:
    bounds = (float(layout["BoundsMinX"]), float(layout["BoundsMinY"]), float(layout["BoundsMaxX"]), float(layout["BoundsMaxY"]))
    holes = 0
    for i in range(grid.nx):
        for j in range(grid.ny):
            x, y = grid.centre(i, j)
            inside = bounds[0] < x < bounds[2] and bounds[1] < y < bounds[3]
            if inside != grid.floor[i][j]:
                holes += 1
    if holes:
        report.error("boundary-floor", "the floor pieces do not fill the bounds exactly (%d cells of %g cm differ)" % (holes, grid.cell))
    if leaks:
        x, y = grid.centre(*leaks[0])
        report.error("boundary-leak", "a player can walk off the floor, for example near (%.0f, %.0f)" % (x, y))
    standable = [s.top for s in solids if s.solid and s.piece["Top"] != "None" and s.piece["Access"] not in ("Unreachable", "Decor")]
    highest = max(standable + [floor_z])
    walls = [s for s in solids if s.piece["Access"] == "Unreachable"]
    if not walls:
        report.error("boundary-missing", "the layout has no boundary pieces (Access Unreachable)")
        return
    # Every stretch of all four edges needs a boundary piece standing against it from outside.
    for axis, side, edge in ((0, "min X", bounds[0]), (0, "max X", bounds[2]), (1, "min Y", bounds[1]), (1, "max Y", bounds[3])):
        along = 1 - axis
        spans = sorted((s.rect[along], s.rect[along + 2]) for s in walls
                       if s.z0 <= floor_z + EPS and s.rect[axis] <= edge + EPS and s.rect[axis + 2] >= edge - EPS)
        covered = bounds[along]
        for low, high in spans:
            if low > covered + EPS:
                break
            covered = max(covered, high)
        if covered < bounds[along + 2] - EPS:
            report.error("boundary-gap", "the boundary has a gap on the %s edge at %s = %g" % (side, "XY"[along], covered))
    lowest_wall = min(s.top for s in walls)
    spare = lowest_wall - (highest + metrics.max_jump_height())
    report.facts["BoundaryTop"] = lowest_wall
    report.facts["HighestSurface"] = highest
    report.facts["BoundarySpare"] = round(spare, 1)
    if spare < float(rules["BoundaryMarginMin"]):
        report.error("boundary-low", "the boundary top at %g cm is only %.0f cm above the best jump from the highest surface (%g + %.0f cm); the rule asks for %g" % (
            lowest_wall, spare, highest, metrics.max_jump_height(), rules["BoundaryMarginMin"]))


def check_spawns(layout: dict, solids: list[Solid], grid: WalkGrid, floor_z: float, metrics: am.Metrics,
                 rules: dict, report: Report) -> None:
    spawns = layout["Spawns"]
    clear = float(rules["SpawnClearRadius"])
    for spawn in spawns:
        x, y, z = float(spawn["X"]), float(spawn["Y"]), float(spawn["Z"])
        i, j = grid.index(x, y)
        on_floor = 0 <= i < grid.nx and 0 <= j < grid.ny and grid.floor[i][j] and abs(z - floor_z) < EPS
        if not on_floor:
            report.error("spawn-off-floor", "spawn %s at (%g, %g, %g) is not on the floor" % (spawn["Id"], x, y, z))
        point = (x, y, x, y)
        for s in solids:
            if not s.solid or s.piece["Access"] == "Floor":
                continue
            if s.z0 < z + metrics.capsule_height and s.z1 > z and al.rect_gap(point, s.rect) < clear - EPS:
                report.error("spawn-blocked", "spawn %s has %s only %.0f cm away; the rule asks for %g cm of free floor" % (
                    spawn["Id"], s.name, al.rect_gap(point, s.rect), clear))
    if len(spawns) == 2:
        a, b = spawns
        distance = math.hypot(float(b["X"]) - float(a["X"]), float(b["Y"]) - float(a["Y"]))
        report.facts["SpawnDistance"] = round(distance, 1)
        for me, other in ((a, b), (b, a)):
            forward = al.forward_vector(me["Yaw"])
            to_other = ((float(other["X"]) - float(me["X"])) / distance, (float(other["Y"]) - float(me["Y"])) / distance)
            if forward[0] * to_other[0] + forward[1] * to_other[1] < math.cos(math.radians(1.0)):
                report.error("spawn-facing", "spawn %s does not face spawn %s" % (me["Id"], other["Id"]))


def body_points(x: float, y: float, z: float, metrics: am.Metrics) -> list[tuple[float, float, float]]:
    return [(x, y, z + fraction * metrics.capsule_height) for fraction in BODY_FRACTIONS]


def check_cover(layout: dict, solids: list[Solid], metrics: am.Metrics, report: Report) -> None:
    spawns = layout["Spawns"]
    if len(spawns) != 2:
        return
    blockers = [s for s in solids if s.solid]
    open_lines = 0
    for me, other in ((spawns[0], spawns[1]), (spawns[1], spawns[0])):
        muzzle = (float(me["X"]), float(me["Y"]), float(me["Z"]) + metrics.muzzle_height)
        for point in body_points(float(other["X"]), float(other["Y"]), float(other["Z"]), metrics):
            if not sight_blocked(muzzle, point, blockers):
                open_lines += 1
    report.facts["SpawnSightLinesOpen"] = open_lines
    if open_lines:
        report.error("cover-spawn-line", "%d of 6 straight lines between the spawns are open; cover must break all of them" % open_lines)


def check_route(layout: dict, grid: WalkGrid, metrics: am.Metrics, rules: dict, report: Report) -> None:
    spawns = layout["Spawns"]
    if len(spawns) != 2:
        return
    a, b = spawns
    if not grid.is_reached(float(b["X"]), float(b["Y"])):
        report.error("route-none", "spawn %s cannot be walked to from spawn %s" % (b["Id"], a["Id"]))
        return
    bounds = (float(layout["BoundsMinX"]), float(layout["BoundsMinY"]), float(layout["BoundsMaxX"]), float(layout["BoundsMaxY"]))
    inside = [s for s in grid.obstacles if al.rect_overlap_area(s.rect, bounds) > 0.0]
    result = shortest_walk((float(a["X"]), float(a["Y"])), (float(b["X"]), float(b["Y"])), inside, bounds, metrics.capsule_radius)
    if result is None:
        report.error("route-none", "no walking path found between the spawns")
        return
    length, path = result
    seconds = metrics.walk_time(length)
    report.facts["WalkPathLength"] = round(length, 1)
    report.facts["WalkTime"] = round(seconds, 2)
    report.facts["WalkPath"] = [[round(x, 1), round(y, 1)] for x, y in path]
    if not float(rules["WalkTimeMin"]) <= seconds <= float(rules["WalkTimeMax"]):
        report.error("route-time", "walking between the spawns takes %.2f s (%.1f m); the rule asks for %g to %g s" % (
            seconds, length / 100.0, rules["WalkTimeMin"], rules["WalkTimeMax"]))


class Region:
    """Flat tops of the same height that touch each other: one surface to stand on."""

    def __init__(self, solids: list[Solid]):
        self.solids = solids
        self.height = solids[0].top
        self.access = {s.piece["Access"] for s in solids}
        self.entry: dict[str, int] = {}

    @property
    def name(self) -> str:
        tags = sorted({s.placement.get("Tag", s.placement["Piece"]) for s in self.solids})
        xs = [s.rect[0] for s in self.solids] + [s.rect[2] for s in self.solids]
        ys = [s.rect[1] for s in self.solids] + [s.rect[3] for s in self.solids]
        return "%s (top %g cm, X %g..%g, Y %g..%g)" % ("/".join(tags), self.height, min(xs), max(xs), min(ys), max(ys))

    def gap_to(self, other: "Region") -> float:
        return min(al.rect_gap(a.rect, b.rect) for a in self.solids for b in other.solids)

    def touches(self, other: "Region", width: float) -> bool:
        return any(shared_edge(a.rect, b.rect) >= width - EPS for a in self.solids for b in other.solids)


def build_regions(solids: list[Solid], metrics: am.Metrics) -> list[Region]:
    flats = [s for s in solids if s.solid and s.piece["Top"] == "Flat" and s.piece["Access"] != "Floor"]
    parent = list(range(len(flats)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(flats):
        for j in range(i + 1, len(flats)):
            b = flats[j]
            if abs(a.top - b.top) < EPS and a.piece["Access"] == b.piece["Access"] and shared_edge(a.rect, b.rect) >= metrics.capsule_diameter - EPS:
                parent[find(i)] = find(j)
    groups: dict[int, list[Solid]] = {}
    for i, s in enumerate(flats):
        groups.setdefault(find(i), []).append(s)
    return [Region(group) for _, group in sorted(groups.items())]


def check_reach(layout: dict, solids: list[Solid], grid: WalkGrid, floor_z: float, metrics: am.Metrics,
                rules: dict, kit_file: dict | None, report: Report) -> list[Region]:
    """Works out how each raised surface can be reached and compares it with the kit's Access."""
    regions = build_regions(solids, metrics)
    h1 = metrics.jump_apex()
    single_reach = metrics.jump_distance(0.0, 1)
    max_reach = metrics.jump_distance(0.0, metrics.jump_max_count)
    build = {p["Piece"]: p.get("Build", {}) for p in kit_file["Pieces"]} if kit_file else {}

    # Headroom: nothing may sit in the space a player needs on top of a surface.
    for region in regions:
        for s in region.solids:
            if s.piece["Access"] == "Unreachable":
                continue
            for other in solids:
                if other is s or not other.solid:
                    continue
                if al.rect_overlap_area(s.rect, other.rect) > 0.0 and other.z0 < s.top + metrics.capsule_height - EPS and other.z1 > s.top + EPS:
                    report.error("reach-headroom", "%s sits in the standing room on top of %s" % (other.name, s.name))

    # Ramps and steps: slope, and what they join.
    connectors = []
    for s in solids:
        if not s.solid or s.piece["Top"] != "Ramp":
            continue
        size_x, size_z = float(s.piece["SizeX"]), float(s.piece["SizeZ"])
        if s.piece["Shape"] == "Steps":
            steps = int(build.get(s.piece["Piece"], {}).get("StepCount", 0))
            if steps > 0:
                riser = size_z / steps
                if riser > metrics.max_step_height + EPS:
                    report.error("reach-step-height", "%s has risers of %.0f cm; the character steps up %.0f cm at most" % (s.name, riser, metrics.max_step_height))
                angle = math.degrees(math.atan2(size_z - riser, size_x - size_x / steps)) if steps > 1 else 0.0
            else:
                angle = math.degrees(math.atan2(size_z, size_x))
        else:
            angle = math.degrees(math.atan2(size_z, size_x))
        if angle > metrics.walkable_floor_angle - 1.0:
            report.error("reach-slope", "%s slopes at %.1f degrees; the character walks up %.1f at most" % (s.name, angle, metrics.walkable_floor_angle))
        reach = size_x / 2.0 + metrics.capsule_radius + 5.0
        high_point = al.local_to_world(s.placement, reach, 0.0)
        low_point = al.local_to_world(s.placement, -reach, 0.0)
        top_region = None
        for region in regions:
            if abs(region.height - s.top) > EPS:
                continue
            # The landing may be the seam between two platforms, so add up the edge shared with each.
            joined = sum(shared_edge(r.rect, s.rect) for r in region.solids
                         if r.rect[0] - EPS <= high_point[0] <= r.rect[2] + EPS and r.rect[1] - EPS <= high_point[1] <= r.rect[3] + EPS)
            if joined >= metrics.capsule_diameter - EPS:
                top_region = region
        if top_region is None:
            report.error("reach-ramp-top", "%s does not end at a surface %g cm high" % (s.name, s.top))
        low_ok = abs(s.z0 - floor_z) < EPS and grid.is_reached(*low_point)
        low_region = None
        if not low_ok:
            for region in regions:
                if abs(region.height - s.z0) < EPS and any(
                        r.rect[0] - EPS <= low_point[0] <= r.rect[2] + EPS and r.rect[1] - EPS <= low_point[1] <= r.rect[3] + EPS for r in region.solids):
                    low_region = region
            if low_region is None:
                report.error("reach-ramp-foot", "the foot of %s cannot be walked to" % s.name)
        connectors.append((s, top_region, low_ok, low_region))

    # Which surfaces can be reached at all, and with how many jumps at least.
    floor_gap = {id(r): min((g for g in (grid.gap_to_rect(s.rect, max_reach) for s in r.solids) if g is not None), default=None) for r in regions}
    reachable: dict[int, int] = {}
    changed = True
    while changed:
        changed = False
        for region in regions:
            options = []
            gap = floor_gap[id(region)]
            if gap is not None:
                options.append(jumps_needed(metrics, rules, region.height - floor_z, gap))
            for s, top_region, low_ok, low_region in connectors:
                if top_region is region and (low_ok or (low_region is not None and id(low_region) in reachable)):
                    options.append(0)
            for other in regions:
                if other is not region and id(other) in reachable:
                    options.append(jumps_needed(metrics, rules, region.height - other.height, region.gap_to(other)))
            options = [o for o in options if o is not None]
            if options and reachable.get(id(region), 99) > min(options):
                reachable[id(region)] = min(options)
                changed = True

    lines = []
    near_misses: list[tuple[float, str, str]] = []
    tight: list[tuple[float, str]] = []
    seen_single = seen_double = False
    for region in regions:
        jumps = reachable.get(id(region))
        access = sorted(region.access)[0]
        how = {None: "cannot be reached", 0: "walk", 1: "single jump", 2: "double jump"}.get(jumps, "%s jumps" % jumps)
        lines.append("%-12s %-14s %s" % (access, how, region.name))
        # Sources a jump could start from: the floor and every reachable surface, with the rise from each.
        sources = []
        if floor_gap[id(region)] is not None:
            sources.append(("the floor", region.height - floor_z, floor_gap[id(region)]))
        for other in regions:
            if other is not region and id(other) in reachable:
                sources.append((other.name, region.height - other.height, region.gap_to(other)))
        if access == "SingleJump":
            from_floor = jumps_needed(metrics, rules, region.height - floor_z, floor_gap[id(region)] or 0.0) if floor_gap[id(region)] is not None else None
            if jumps is None or jumps > 1:
                report.error("reach-single", "%s should need one jump at most but %s" % (region.name, how if jumps is None else "needs " + how))
            elif from_floor == 1:
                seen_single = True
        elif access == "DoubleJump":
            if jumps is None:
                report.error("reach-double", "%s cannot be reached even with a double jump (best height %.0f cm)" % (region.name, metrics.max_jump_height()))
            elif jumps < 2:
                report.error("reach-double", "%s should need a double jump but can be reached by: %s" % (region.name, how))
            else:
                seen_double = True
            for name, rise, gap in sources:
                if gap > single_reach or rise <= 0.0:
                    continue
                over = rise - h1
                if jumps is not None and jumps >= 2 and over < float(rules["JumpMarginMin"]):
                    report.error("reach-double-margin", "%s is only %.0f cm above a single jump from %s; the rule asks for %g cm" % (
                        region.name, over, name, rules["JumpMarginMin"]))
                elif jumps is not None and jumps >= 2 and over < float(rules["JumpMarginWarn"]):
                    near_misses.append((over, region.name, name))
            spare = max((metrics.max_jump_height() - rise for _, rise, _ in sources if rise > 0.0), default=None)
            if spare is not None and jumps == 2 and spare < float(rules["JumpMarginWarn"]):
                tight.append((spare, region.name))
        elif access == "Unreachable":
            if jumps is not None:
                report.error("reach-unreachable", "%s should be out of reach but can be reached by: %s" % (region.name, how))
    if near_misses:
        near_misses.sort()
        report.warn("reach-double-margin", "%d pairs of surfaces: the higher one is only %.0f cm above a single jump from the lower one (rule: warn below %g cm), for example %s from %s. Try it in the engine." % (
            len(near_misses), near_misses[0][0], rules["JumpMarginWarn"], near_misses[0][1], near_misses[0][2]))
        report.facts["SingleJumpNearMiss"] = round(near_misses[0][0], 1)
    if tight:
        tight.sort()
        report.warn("reach-double-tight", "%d surfaces leave less than %g cm of spare double-jump height; the tightest is %s with %.0f cm" % (
            len(tight), rules["JumpMarginWarn"], tight[0][1], tight[0][0]))
        report.facts["DoubleJumpSpare"] = round(tight[0][0], 1)
    if regions and not seen_single:
        report.error("reach-no-single", "no surface is reached from the floor with exactly one jump")
    if regions and not seen_double:
        report.error("reach-no-double", "no surface needs a double jump")
    for s, top_region, low_ok, low_region in connectors:
        lines.append("%-12s %-14s %s" % ("Walk", "walk", s.name))
    heights = sorted({r.height for r in regions if id(r) in reachable})
    report.facts["ReachableHeights"] = heights
    report.facts["Surfaces"] = [
        {"Name": r.name, "Access": sorted(r.access)[0], "Jumps": reachable.get(id(r))} for r in regions if "Unreachable" not in r.access]
    report.section("Raised surfaces (declared, found, where)", [l for l in lines if not l.startswith("Unreachable")] + [
        "Unreachable  %d of %d boundary pieces are out of reach" % (
            sum(len(r.solids) for r in regions if "Unreachable" in r.access and id(r) not in reachable),
            sum(len(r.solids) for r in regions if "Unreachable" in r.access))])
    for region in regions:
        region.entry["jumps"] = reachable.get(id(region), -1)
    return regions


class CoarseMap:
    """The arena as 1 m cells with the height a player would stand at in each (None = cannot stand)."""

    def __init__(self, layout: dict, solids: list[Solid], floor_z: float):
        self.cell = COARSE_CELL
        self.x0, self.y0 = float(layout["BoundsMinX"]), float(layout["BoundsMinY"])
        self.nx = int(round((float(layout["BoundsMaxX"]) - self.x0) / self.cell))
        self.ny = int(round((float(layout["BoundsMaxY"]) - self.y0) / self.cell))
        self.height: list[list[float | None]] = [[None] * self.ny for _ in range(self.nx)]
        for i in range(self.nx):
            for j in range(self.ny):
                x, y = self.centre(i, j)
                best = None
                for s in solids:
                    if not s.solid or not (s.rect[0] < x < s.rect[2] and s.rect[1] < y < s.rect[3]):
                        continue
                    if best is None or s.top > best.top:
                        best = s
                if best is None or best.piece["Access"] == "Unreachable" or best.piece["Top"] == "None":
                    continue
                self.height[i][j] = best.surface_height_at(x, y)

    def centre(self, i: int, j: int) -> tuple[float, float]:
        return self.x0 + (i + 0.5) * self.cell, self.y0 + (j + 0.5) * self.cell


def check_dead_ends(coarse: CoarseMap, metrics: am.Metrics, rules: dict, report: Report) -> None:
    """A spot is a dead end if, in three of the four grid directions, a player cannot move
    DeadEndDepth cm in a straight line by walking, dropping or a single jump."""
    steps = max(1, int(round(float(rules["DeadEndDepth"]) / coarse.cell)))
    limit = 0.0
    # Highest rise one jump manages within the rules.
    low, high = 0.0, metrics.jump_apex()
    for _ in range(40):
        middle = (low + high) / 2.0
        if jumps_needed(metrics, rules, middle) is not None and jumps_needed(metrics, rules, middle) <= 1:
            low = middle
        else:
            high = middle
    limit = low
    found = []
    for i in range(coarse.nx):
        for j in range(coarse.ny):
            here = coarse.height[i][j]
            if here is None:
                continue
            open_ways = 0
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                level = here
                ok = True
                for step in range(1, steps + 1):
                    a, b = i + di * step, j + dj * step
                    if not (0 <= a < coarse.nx and 0 <= b < coarse.ny) or coarse.height[a][b] is None or coarse.height[a][b] - level > limit:
                        ok = False
                        break
                    level = coarse.height[a][b]
                open_ways += ok
            if open_ways <= 1:
                found.append(coarse.centre(i, j))
    report.facts["DeadEndCells"] = len(found)
    report.facts["SingleJumpRiseLimit"] = round(limit, 1)
    if found:
        sample = ", ".join("(%.0f, %.0f)" % p for p in found[:4])
        report.error("dead-end", "%d spots of 1 m are enclosed on three sides within %g cm, for example %s" % (len(found), rules["DeadEndDepth"], sample))


def check_exposure(layout: dict, solids: list[Solid], coarse: CoarseMap, regions: list[Region], grid: WalkGrid,
                   floor_z: float, metrics: am.Metrics, report: Report) -> None:
    """From every standing spot that has a clear shot at a spawn, the spawn must be able to shoot back."""
    blockers = [s for s in solids if s.solid and s.z1 > floor_z + EPS]
    reachable_heights = {r.height for r in regions if r.entry.get("jumps", -1) >= 0}
    can_hit = hidden = partly = far_side = 0
    nearest = None
    others = {s["Id"]: [o for o in layout["Spawns"] if o is not s] for s in layout["Spawns"]}
    lowest = 1.0
    worst = None
    for spawn in layout["Spawns"]:
        sx, sy, sz = float(spawn["X"]), float(spawn["Y"]), float(spawn["Z"])
        spawn_body = body_points(sx, sy, sz, metrics)
        spawn_muzzle = (sx, sy, sz + metrics.muzzle_height)
        for i in range(coarse.nx):
            for j in range(coarse.ny):
                height = coarse.height[i][j]
                if height is None:
                    continue
                x, y = coarse.centre(i, j)
                if abs(height - floor_z) < EPS:
                    if not grid.is_reached(x, y):
                        continue
                elif not any(abs(height - h) < EPS for h in reachable_heights) and height > floor_z + metrics.jump_apex() * 2:
                    continue
                distance = math.hypot(x - sx, y - sy)
                if distance < 2.0 * COARSE_CELL:
                    continue
                muzzle = (x, y, height + metrics.muzzle_height)
                if all(sight_blocked(muzzle, point, blockers) for point in spawn_body):
                    continue
                can_hit += 1
                # Spots nearer to another spawn than to this one are where an opponent starts from.
                if any(math.hypot(x - float(o["X"]), y - float(o["Y"])) < distance for o in others[spawn["Id"]]):
                    far_side += 1
                    if nearest is None or distance < nearest:
                        nearest = distance
                body = body_points(x, y, height, metrics) + [muzzle]
                seen = sum(0 if sight_blocked(spawn_muzzle, point, blockers) else 1 for point in body) / len(body)
                if seen == 0.0:
                    hidden += 1
                    worst = (x, y, height)
                elif seen < 1.0:
                    partly += 1
                if seen < lowest:
                    lowest = seen
    report.facts["SpotsThatSeeASpawn"] = can_hit
    report.facts["SpotsThatSeeASpawnFromTheOtherHalf"] = far_side
    report.facts["SpotsPartlyHidden"] = partly
    report.facts["SpotsFullyHidden"] = hidden
    report.facts["LowestExposure"] = round(lowest, 2)
    if nearest is not None:
        report.facts["NearestSpotInTheOtherHalfThatSeesASpawn"] = round(nearest, 1)
    if hidden:
        report.error("exposure-hidden", "%d spots can hit a spawn while the spawn cannot hit back, for example (%.0f, %.0f, %.0f)" % ((hidden,) + worst))


# ---------------------------------------------------------------------------- driver


def load_rules(metrics: am.Metrics) -> dict:
    rules = dict(DEFAULT_RULES)
    rules.update({k: v for k, v in metrics.data.get("ArenaRules", {}).items() if k != "Note"})
    return rules


def check_layout(layout, schema: dict, metrics: am.Metrics, kit_file: dict | None = None) -> Report:
    """Runs every check and returns the report. Stops early if the file's shape is wrong."""
    report = Report()
    rules = load_rules(metrics)
    if not check_schema(layout, schema, report):
        return report
    if not check_kit(layout, kit_file, report):
        return report
    solids = make_solids(layout)
    floor_z = find_floor_z(layout, solids)
    check_grid(layout, solids, report)
    if "grid-yaw" in report.codes():
        return report
    check_symmetry(layout, report)
    check_overlap(solids, report)
    grid = WalkGrid(layout, solids, metrics, floor_z)
    grid.radius_hint = metrics.capsule_radius
    leaks = grid.flood(float(layout["Spawns"][0]["X"]), float(layout["Spawns"][0]["Y"]))
    check_boundary(layout, solids, grid, leaks, floor_z, metrics, rules, report)
    check_spawns(layout, solids, grid, floor_z, metrics, rules, report)
    check_cover(layout, solids, metrics, report)
    check_route(layout, grid, metrics, rules, report)
    regions = check_reach(layout, solids, grid, floor_z, metrics, rules, kit_file, report)
    coarse = CoarseMap(layout, solids, floor_z)
    check_dead_ends(coarse, metrics, rules, report)
    check_exposure(layout, solids, coarse, regions, grid, floor_z, metrics, report)

    facts = report.facts
    facts["Name"] = layout["Name"]
    facts["Placements"] = len(layout["Placements"])
    facts["PieceTypes"] = len(layout["Kit"])
    facts["FootprintX"] = float(layout["BoundsMaxX"]) - float(layout["BoundsMinX"])
    facts["FootprintY"] = float(layout["BoundsMaxY"]) - float(layout["BoundsMinY"])
    summary = [
        "%s: %d placements, %d piece types, %d spawns" % (layout["Name"], len(layout["Placements"]), len(layout["Kit"]), len(layout["Spawns"])),
        "floor %.0f m x %.0f m; boundary top %s cm, %s cm above the best jump from the highest surface" % (
            facts["FootprintX"] / 100.0, facts["FootprintY"] / 100.0, facts.get("BoundaryTop", "?"), facts.get("BoundarySpare", "?")),
    ]
    if "SpawnDistance" in facts:
        summary.append("spawn to spawn: %.1f m in a straight line, %s of 6 sight lines open" % (
            facts["SpawnDistance"] / 100.0, facts.get("SpawnSightLinesOpen", "?")))
    if "WalkTime" in facts:
        summary.append("shortest walk between the spawns: %.1f m, %.2f s at %.0f cm/s" % (
            facts["WalkPathLength"] / 100.0, facts["WalkTime"], metrics.walk_speed))
    if "SpotsThatSeeASpawn" in facts:
        summary.append("standing spots (1 m grid, counted for each spawn) with a clear shot at that spawn: %d, of which %d in the other half (nearest %.1f m away)" % (
            facts["SpotsThatSeeASpawn"], facts["SpotsThatSeeASpawnFromTheOtherHalf"], facts.get("NearestSpotInTheOtherHalfThatSeesASpawn", 0.0) / 100.0))
        summary.append("of those spots, the spawn sees the shooter only in part at %d and not at all at %d (lowest share of the body seen: %.2f)" % (
            facts["SpotsPartlyHidden"], facts["SpotsFullyHidden"], facts["LowestExposure"]))
    summary.append("dead-end spots: %d (single jump clears up to %.0f cm within the rules)" % (facts.get("DeadEndCells", 0), facts.get("SingleJumpRiseLimit", 0.0)))
    report.sections.insert(0, ("Summary", summary))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check an arena layout file.")
    parser.add_argument("--layout", default=al.DEFAULT_LAYOUT_PATH, help="full layout file")
    parser.add_argument("--schema", default=al.DEFAULT_SCHEMA_PATH, help="JSON Schema of the layout file")
    parser.add_argument("--metrics", default=am.DEFAULT_METRICS_PATH, help="movement metrics file")
    parser.add_argument("--kit", default=al.DEFAULT_KIT_PATH, help="kit definition file; pass 'none' to skip the comparison")
    parser.add_argument("--json", action="store_true", help="print facts and findings as JSON")
    args = parser.parse_args(argv)
    try:
        layout = al.load_json(args.layout)
        schema = al.load_json(args.schema)
        metrics = am.load_metrics(args.metrics)
        kit_file = None if args.kit.lower() == "none" else al.load_json(args.kit)
    except (OSError, ValueError) as error:
        print("CANNOT READ: %s" % error)
        return 2
    report = check_layout(layout, schema, metrics, kit_file)
    print(report.as_json() if args.json else report.text())
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
