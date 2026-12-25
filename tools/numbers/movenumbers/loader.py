"""Loads every input the tool uses and records where each number came from.

Numbers that live in C++ files are found with text patterns. When a pattern no
longer matches (the code changed shape), the tool does not stop: it uses the
value named in the table below and says so in its output, so a stale number is
never passed off as a fresh one.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import cpptext, csvtext, paths

# Engine values below are the Unreal Engine 5.9.0 defaults, read from the engine source on
# 25 December 2026 (CharacterMovementComponent.cpp, Character.cpp, PhysicsSettingsCore.cpp).
ENGINE_VERSION_READ = "5.9.0"
ENGINE_GRAVITY_Z = Fraction(-980)
ENGINE_SERVER_TICK_RATE = Fraction(30)

FROM_CODE = "code"
FROM_CONFIG = "config"
ENGINE_DEFAULT = "engine default"
LAST_KNOWN = "last known"


@dataclass(frozen=True)
class FactSpec:
    key: str
    file_key: str
    pattern: str
    fallback: str
    fallback_kind: str          # ENGINE_DEFAULT: the engine's own value applies when the code sets none.
                                # LAST_KNOWN: the value the code held on 25 December 2026.
    label: str
    unit: str = ""
    scope: Optional[str] = None  # name of a class whose constructor body is searched; None = whole file


def _assign(name: str) -> str:
    return r"\b" + name + r"\s*=\s*([^;]+);"


def _init(name: str) -> str:
    return r"\bInit" + name + r"\s*\(\s*([^()]+)\)"


FACT_SPECS: Tuple[FactSpec, ...] = (
    # --- Energy regeneration -------------------------------------------------------------------
    FactSpec("energy_regen_per_second", "effects", _assign("EnergyRegenPerSecond"), "12", LAST_KNOWN,
             "Energy returned per second", "energy/s"),
    FactSpec("energy_regen_period", "effects", _assign("EnergyRegenPeriod"), "0.1", LAST_KNOWN,
             "Time between two energy refills", "s"),
    # --- Starting attributes -------------------------------------------------------------------
    FactSpec("health_start", "attributes", _init("Health"), "100", LAST_KNOWN,
             "Starting health", "", paths.ATTRIBUTE_CLASS),
    FactSpec("health_max", "attributes", _init("MaxHealth"), "100", LAST_KNOWN,
             "Largest health", "", paths.ATTRIBUTE_CLASS),
    FactSpec("energy_start", "attributes", _init("Energy"), "100", LAST_KNOWN,
             "Starting energy", "", paths.ATTRIBUTE_CLASS),
    FactSpec("energy_max", "attributes", _init("MaxEnergy"), "100", LAST_KNOWN,
             "Largest energy (a full bar)", "", paths.ATTRIBUTE_CLASS),
    FactSpec("move_speed", "attributes", _init("MoveSpeed"), "620", LAST_KNOWN,
             "Walking speed (the MoveSpeed attribute)", "cm/s", paths.ATTRIBUTE_CLASS),
    # --- Character constructor -----------------------------------------------------------------
    FactSpec("capsule_radius", "character", r"\bInitCapsuleSize\s*\(\s*([^,()]+),", "34", ENGINE_DEFAULT,
             "Body capsule radius", "cm", paths.CHARACTER_CLASS),
    FactSpec("capsule_half_height", "character", r"\bInitCapsuleSize\s*\(\s*[^,()]+,\s*([^()]+)\)", "88",
             ENGINE_DEFAULT, "Body capsule half height", "cm", paths.CHARACTER_CLASS),
    FactSpec("max_walk_speed", "character", _assign("MaxWalkSpeed"), "600", ENGINE_DEFAULT,
             "Walking speed before the attribute is linked", "cm/s", paths.CHARACTER_CLASS),
    FactSpec("max_acceleration", "character", _assign("MaxAcceleration"), "2048", ENGINE_DEFAULT,
             "Walk acceleration", "cm/s2", paths.CHARACTER_CLASS),
    FactSpec("braking_deceleration_walking", "character", _assign("BrakingDecelerationWalking"), "2048",
             ENGINE_DEFAULT, "Braking on the ground", "cm/s2", paths.CHARACTER_CLASS),
    FactSpec("ground_friction", "character", _assign("GroundFriction"), "8", ENGINE_DEFAULT,
             "Ground friction", "", paths.CHARACTER_CLASS),
    FactSpec("braking_friction_factor", "character", _assign("BrakingFrictionFactor"), "2", ENGINE_DEFAULT,
             "Braking friction factor", "", paths.CHARACTER_CLASS),
    FactSpec("gravity_scale", "character", _assign("GravityScale"), "1", ENGINE_DEFAULT,
             "Gravity scale of the character", "", paths.CHARACTER_CLASS),
    FactSpec("jump_z_velocity", "character", _assign("JumpZVelocity"), "420", ENGINE_DEFAULT,
             "Jump launch speed", "cm/s", paths.CHARACTER_CLASS),
    FactSpec("air_control", "character", _assign("AirControl"), "0.05", ENGINE_DEFAULT,
             "Air control", "", paths.CHARACTER_CLASS),
    FactSpec("braking_deceleration_falling", "character", _assign("BrakingDecelerationFalling"), "0",
             ENGINE_DEFAULT, "Braking in the air", "cm/s2", paths.CHARACTER_CLASS),
    FactSpec("jump_max_count", "character", _assign("JumpMaxCount"), "1", ENGINE_DEFAULT,
             "Jumps before landing", "", paths.CHARACTER_CLASS),
    FactSpec("jump_max_hold_time", "character", _assign("JumpMaxHoldTime"), "0", ENGINE_DEFAULT,
             "Time the jump button can be held for extra height", "s", paths.CHARACTER_CLASS),
    FactSpec("max_step_height", "character", _assign("MaxStepHeight"), "45", ENGINE_DEFAULT,
             "Tallest step walked up without jumping", "cm", paths.CHARACTER_CLASS),
    FactSpec("smooth_update_distance", "character", _assign("NetworkMaxSmoothUpdateDistance"), "256",
             ENGINE_DEFAULT, "Farthest jump in position another player's machine still smooths", "cm",
             paths.CHARACTER_CLASS),
    FactSpec("no_smooth_update_distance", "character", _assign("NetworkNoSmoothUpdateDistance"), "384",
             ENGINE_DEFAULT, "Jump in position beyond which another player's machine teleports the character",
             "cm", paths.CHARACTER_CLASS),
    # --- Limits the code applies to table values -------------------------------------------------
    FactSpec("min_startup", "attack", r"FMath::Max\s*\(\s*Row->StartupTime\s*,\s*([^()]+)\)", "0.01",
             LAST_KNOWN, "Shortest wind-up the code allows", "s"),
    FactSpec("min_recovery", "attack", r"FMath::Max\s*\(\s*Recovery\s*,\s*([^()]+)\)", "0.01",
             LAST_KNOWN, "Shortest recovery the code allows", "s"),
    FactSpec("min_projectile_speed", "projectile", r"FMath::Max\s*\(\s*Row\.ProjectileSpeed\s*,\s*([^()]+)\)",
             "100", LAST_KNOWN, "Slowest shot the code allows", "cm/s"),
    FactSpec("min_projectile_radius", "projectile", r"FMath::Max\s*\(\s*Row\.ProjectileRadius\s*,\s*([^()]+)\)",
             "2", LAST_KNOWN, "Smallest shot the code allows", "cm"),
    FactSpec("min_lifetime", "projectile",
             r"FMath::Clamp\s*\(\s*Row\.MaxRange\s*/\s*LaunchSpeed\s*,\s*([^,()]+),", "0.1",
             LAST_KNOWN, "Shortest flight time the code allows", "s"),
    FactSpec("max_lifetime", "projectile",
             r"FMath::Clamp\s*\(\s*Row\.MaxRange\s*/\s*LaunchSpeed\s*,\s*[^,()]+,\s*([^()]+)\)", "10",
             LAST_KNOWN, "Longest flight time the code allows", "s"),
    FactSpec("min_dash_duration", "dash", r"FMath::Max\s*\(\s*Row->DashDuration\s*,\s*([^()]+)\)", "0.05",
             LAST_KNOWN, "Shortest dash the code allows", "s"),
    FactSpec("min_hit_reaction", "hit_react",
             r"FMath::Max3\s*\(\s*PushDuration\s*,\s*Pushback->StunTime\s*,\s*([^()]+)\)", "0.05",
             LAST_KNOWN, "Shortest hit reaction the code allows", "s"),
    FactSpec("min_pushback_distance", "hit_react", r"Pushback->Distance\s*>\s*([0-9.]+[fF]?)", "1",
             LAST_KNOWN, "A slide must be longer than this to happen", "cm"),
    FactSpec("min_pushback_duration", "hit_react", r"PushDuration\s*>\s*([0-9.]+[fF]?)", "0.01",
             LAST_KNOWN, "A slide must last longer than this to happen", "s"),
    FactSpec("max_latency_advance", "attack_header", _assign("MaxLatencyAdvanceSeconds"), "0.075",
             LAST_KNOWN, "Largest head start the server gives a remote player's shot", "s"),
)


@dataclass(frozen=True)
class Fact:
    """One number read from the code or the config, with where it came from."""

    key: str
    value: Fraction
    label: str
    unit: str
    origin: str               # FROM_CODE, FROM_CONFIG, ENGINE_DEFAULT or LAST_KNOWN
    file: str                 # repository-relative path of the file that was searched
    line: Optional[int] = None
    detail: str = ""

    @property
    def number(self) -> float:
        return float(self.value)

    def source(self) -> str:
        name = self.file.rsplit("/", 1)[-1]
        if self.origin in (FROM_CODE, FROM_CONFIG):
            return "%s, line %d" % (name, self.line) if self.line else name
        if self.origin == ENGINE_DEFAULT:
            return "engine default (not set in %s)" % name
        return "value known on 25 December 2026 (%s)" % (self.detail or "not found in %s" % name)


@dataclass
class InputFile:
    key: str
    relative: str
    path: Path
    exists: bool = False
    data: bytes = b""
    text: str = ""

    def digest(self) -> str:
        """A short fingerprint of the content that ignores Windows line endings."""
        if not self.exists:
            return "missing"
        return hashlib.sha256(self.data.replace(b"\r\n", b"\n")).hexdigest()[:12]


@dataclass(frozen=True)
class PlanRanges:
    """The timing ranges the plan gives, in milliseconds."""

    light_startup: Tuple[int, int] = (100, 170)
    light_recovery: Tuple[int, int] = (200, 300)
    heavy_startup: Tuple[int, int] = (330, 670)
    reaction: Tuple[int, int] = (200, 250)
    readable_windup: int = 400
    one_way_delay: Tuple[int, int] = (60, 75)
    #: names of the values above that were NOT found in the documents (the built-in copy was used)
    not_found: Tuple[str, ...] = ()


@dataclass
class CodeRowName:
    name: str
    file: str
    line: int


@dataclass
class Inputs:
    root: Path
    files: Dict[str, InputFile] = field(default_factory=dict)
    facts: Dict[str, Fact] = field(default_factory=dict)
    struct_fields: List[cpptext.Field] = field(default_factory=list)
    struct_error: str = ""
    csv_rows: List[csvtext.CsvRow] = field(default_factory=list)
    csv_text: str = ""
    csv_encoding: str = ""
    csv_error: str = ""
    fallback: cpptext.FallbackRows = field(default_factory=cpptext.FallbackRows)
    code_row_names: List[CodeRowName] = field(default_factory=list)
    plan: PlanRanges = field(default_factory=PlanRanges)
    #: True/False when the code could be read, None when it could not.
    regen_formula_matches: Optional[bool] = None
    regen_ticks_on_application: Optional[bool] = None
    attack_overlap_guard: Optional[bool] = None
    dash_ignores_gravity: Optional[bool] = None

    def fact(self, key: str) -> Fact:
        return self.facts[key]

    def value(self, key: str) -> Fraction:
        return self.facts[key].value

    def number(self, key: str) -> float:
        return float(self.facts[key].value)

    def reflected_fields(self) -> List[cpptext.Field]:
        return [f for f in self.struct_fields if f.reflected]

    def missing_required(self) -> List[InputFile]:
        return [self.files[key] for key in paths.REQUIRED_FILES if not self.files[key].exists]

    def stale_facts(self) -> List[Fact]:
        """Numbers the tool could not read from the code today."""
        return [fact for fact in self.facts.values() if fact.origin == LAST_KNOWN]

    def files_exist_for(self, fact: Fact) -> bool:
        """False when the file a number should come from could not be read at all."""
        return any(item.exists for item in self.files.values() if item.relative == fact.file)

    def missing_files(self) -> List[InputFile]:
        """Every input file that could not be read."""
        return [item for item in self.files.values() if not item.exists]


def _read_file(root: Path, key: str, relative: str) -> InputFile:
    path = root / relative
    item = InputFile(key=key, relative=relative, path=path)
    try:
        item.data = path.read_bytes()
        item.exists = True
    except OSError:
        return item
    item.text = item.data.decode("utf-8", errors="replace")
    return item


def _constructor_body(stripped: str, class_name: str) -> Optional[cpptext.Block]:
    return cpptext.find_block(stripped, r"\b%s\s*::\s*%s\b(?=\s*\()" % (class_name, class_name))


def _load_fact(spec: FactSpec, files: Dict[str, InputFile], stripped: Dict[str, str]) -> Fact:
    source = files[spec.file_key]
    fallback = cpptext.parse_number(spec.fallback)
    assert fallback is not None, spec.key
    if not source.exists:
        origin = spec.fallback_kind
        return Fact(spec.key, fallback, spec.label, spec.unit, origin, source.relative,
                    detail="%s could not be read" % source.relative.rsplit("/", 1)[-1])
    text = stripped[spec.file_key]
    line_offset = 0
    if spec.scope:
        block = _constructor_body(text, spec.scope)
        if block is not None:
            # Search the constructor only, and keep line numbers those of the file.
            line_offset = cpptext.line_number(text, block.start) - 1
            text = block.body
    found = cpptext.find_number(text, spec.pattern)
    if found.status == "found" and found.value is not None:
        line = (found.line or 1) + line_offset
        return Fact(spec.key, found.value, spec.label, spec.unit, FROM_CODE, source.relative, line)
    name = source.relative.rsplit("/", 1)[-1]
    if found.status == "not-a-number":
        return Fact(spec.key, fallback, spec.label, spec.unit, LAST_KNOWN, source.relative,
                    detail="%s now sets it to '%s', which the tool cannot work out" % (name, found.text))
    return Fact(spec.key, fallback, spec.label, spec.unit, spec.fallback_kind, source.relative,
                detail="not found in %s" % name)


def _config_fact(files: Dict[str, InputFile], key: str, section: str, name: str, fallback: Fraction,
                 label: str, unit: str) -> Fact:
    source = files["engine_config"]
    if source.exists:
        raw = cpptext.read_ini_value(source.text, section, name)
        if raw is not None:
            value = cpptext.parse_number(raw)
            if value is not None:
                line = None
                for number, text in enumerate(source.text.splitlines(), 1):
                    if re.match(r"^\s*[+.!-]?\s*%s\s*=" % re.escape(name), text, re.I):
                        line = number
                return Fact(key, value, label, unit, FROM_CONFIG, source.relative, line)
    return Fact(key, fallback, label, unit, ENGINE_DEFAULT, source.relative)


def _read_plan(files: Dict[str, InputFile]) -> PlanRanges:
    defaults = PlanRanges()
    plan = files["plan"].text if files["plan"].exists else ""
    notes = files["engineering_notes"].text if files["engineering_notes"].exists else ""
    flags = re.I | re.S
    not_found: List[str] = []

    def pair(text: str, pattern: str, name: str, default: Tuple[int, int], first: int = 1) -> Tuple[int, int]:
        match = re.search(pattern, text, flags)
        if not match:
            not_found.append(name)
            return default
        return int(match.group(first)), int(match.group(first + 1))

    light = re.search(
        r"light\s+attack\s+starts\s+in\s+about\s+(\d+)\s+to\s+(\d+)\s*ms\s+and\s+recovers\s+in\s+"
        r"(\d+)\s+to\s+(\d+)\s*ms", plan, flags)
    if light:
        light_startup = (int(light.group(1)), int(light.group(2)))
        light_recovery = (int(light.group(3)), int(light.group(4)))
    else:
        not_found.extend(["light_startup", "light_recovery"])
        light_startup, light_recovery = defaults.light_startup, defaults.light_recovery
    heavy_startup = pair(plan, r"heavy\s+attack\s+starts\s+in\s+about\s+(\d+)\s+to\s+(\d+)\s*ms",
                         "heavy_startup", defaults.heavy_startup)
    reaction = pair(plan, r"defender\s+needs\s+(\d+)\s+to\s+(\d+)\s*ms\s+to\s+react", "reaction", defaults.reaction)
    windup = re.search(r"needs\s+roughly\s+(\d+)\s*ms\s+or\s+more\s+of\s+readable\s+wind-up", plan, flags)
    if windup:
        readable_windup = int(windup.group(1))
    else:
        not_found.append("readable_windup")
        readable_windup = defaults.readable_windup
    one_way = pair(notes, r"one-way\s+latency,\s+capped\s+at\s+about\s+(\d+)\s+to\s+(\d+)\s*ms",
                   "one_way_delay", defaults.one_way_delay)
    return PlanRanges(light_startup, light_recovery, heavy_startup, reaction, readable_windup, one_way,
                      tuple(not_found))


def _last_call_argument(stripped: str, callee_pattern: str) -> Optional[str]:
    """Text of the last argument of the first call that matches callee_pattern."""
    match = re.search(callee_pattern + r"\s*\(", stripped)
    if not match:
        return None
    open_index = match.end() - 1
    try:
        close_index = cpptext.find_matching(stripped, open_index, "(", ")")
    except cpptext.CppReadError:
        return None
    arguments: List[str] = []
    depth = 0
    start = open_index + 1
    for i in range(open_index + 1, close_index):
        ch = stripped[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            arguments.append(stripped[start:i].strip())
            start = i + 1
    arguments.append(stripped[start:close_index].strip())
    return arguments[-1] if arguments else None


def load(root: Optional[Path] = None, csv_path: Optional[Path] = None,
         overrides: Optional[Dict[str, Path]] = None) -> Inputs:
    """Reads every input. Missing optional files are recorded, not raised.

    ``csv_path`` reads another copy of the table. ``overrides`` does the same for
    any other input: it maps a key of ``paths.INPUT_FILES`` to the file to read instead.
    """
    root = Path(root) if root is not None else paths.default_root()
    inputs = Inputs(root=root)

    for key, relative in paths.INPUT_FILES.items():
        inputs.files[key] = _read_file(root, key, relative)
    replaced: Dict[str, Path] = dict(overrides or {})
    if csv_path is not None:
        replaced["csv"] = Path(csv_path)
    for key, other in replaced.items():
        if key not in paths.INPUT_FILES:
            raise KeyError("unknown input '%s'" % key)
        other = Path(other)
        shown = str(other)
        try:
            shown = other.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
        inputs.files[key] = _read_file(other.parent, key, other.name)
        inputs.files[key].relative = shown

    stripped = {key: cpptext.strip_comments(item.text) for key, item in inputs.files.items()
                if item.exists and item.relative.endswith((".h", ".cpp"))}

    # The row struct.
    struct_file = inputs.files["move_struct"]
    if struct_file.exists:
        try:
            inputs.struct_fields = cpptext.read_struct_fields(struct_file.text, paths.ROW_STRUCT_NAME)
        except cpptext.CppReadError as error:
            inputs.struct_error = str(error)

    # The table.
    table_file = inputs.files["csv"]
    if table_file.exists:
        try:
            inputs.csv_text, inputs.csv_encoding = csvtext.decode(table_file.data)
            inputs.csv_rows = csvtext.parse_rows(inputs.csv_text)
        except csvtext.CsvReadError as error:
            inputs.csv_error = str(error)

    # The built-in copy of the table.
    fallback_file = inputs.files["move_fallback"]
    if fallback_file.exists:
        try:
            inputs.fallback = cpptext.read_fallback_rows(
                fallback_file.text, paths.FALLBACK_FUNCTION, paths.ROW_STRUCT_NAME)
        except cpptext.CppReadError as error:
            inputs.fallback = cpptext.FallbackRows(found=False, unreadable=[str(error)])

    # Single numbers.
    for spec in FACT_SPECS:
        inputs.facts[spec.key] = _load_fact(spec, inputs.files, stripped)
    inputs.facts["gravity_z"] = _config_fact(
        inputs.files, "gravity_z", "/Script/Engine.PhysicsSettings", "DefaultGravityZ", ENGINE_GRAVITY_Z,
        "World gravity", "cm/s2")
    inputs.facts["server_tick_rate"] = _config_fact(
        inputs.files, "server_tick_rate", "/Script/OnlineSubsystemUtils.IpNetDriver", "NetServerMaxTickRate",
        ENGINE_SERVER_TICK_RATE, "Dedicated-server updates per second", "per second")

    # Yes/no facts.
    effects = stripped.get("effects")
    if effects is not None:
        inputs.regen_formula_matches = bool(re.search(
            r"FScalableFloat\s*\(\s*EnergyRegenPerSecond\s*\*\s*EnergyRegenPeriod\s*\)", effects))
        tick = re.search(r"\bbExecutePeriodicEffectOnApplication\s*=\s*(true|false)\b", effects)
        # The engine's own default is true: the first refill would come at once.
        inputs.regen_ticks_on_application = (tick.group(1) == "true") if tick else True
    guard = re.compile(
        r"\b(?:ActivationBlockedTags|BlockAbilitiesWithTag|CancelAbilitiesWithTag)\s*\.\s*AddTag\s*\(\s*"
        r"SpikeTags\s*::\s*(?:State_Attacking|Ability_Attack)\b")
    guard_files = [stripped[key] for key in ("attack", "ability_base") if key in stripped]
    if len(guard_files) == 2:
        inputs.attack_overlap_guard = any(guard.search(text) for text in guard_files)
    dash = stripped.get("dash")
    if dash is not None:
        last = _last_call_argument(dash, r"ApplyRootMotionConstantForce\s*::\s*ApplyRootMotionConstantForce")
        if last in ("true", "false"):
            inputs.dash_ignores_gravity = last == "false"

    # Row names the code asks for.
    source_tree = root / paths.SOURCE_TREE
    if source_tree.is_dir():
        for path in sorted(source_tree.rglob("*")):
            if path.suffix not in (".cpp", ".h") or not path.is_file():
                continue
            try:
                text = cpptext.strip_comments(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            for name, line in cpptext.find_row_names(text):
                inputs.code_row_names.append(CodeRowName(name, path.relative_to(root).as_posix(), line))

    inputs.plan = _read_plan(inputs.files)
    return inputs
