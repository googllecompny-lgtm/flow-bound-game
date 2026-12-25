"""The pre-export validator: checks a rig against the export rules.

It changes nothing. It reads the scene, the armature, the meshes skinned to
it and the actions, and returns a report that names every broken rule in
plain words, with a suggested fix.

Use from Python:

    from charpipe import validation
    report = validation.validate(scene, armature_object, validation.Options())
    print(report.format())
    if report.errors: ...

or from the command line with Art/Characters/validate_rig.py.

Severity:
    ERROR    the rule is broken; the export tool refuses to export
    WARNING  works, but is likely to cause trouble later, or is a thing the
             export tool silently repairs and another exporter would not

Each problem has a short code (for example "armature-scale") so the tests
and the documentation can refer to it. CODES lists them all.
"""

from __future__ import annotations

import math

import bpy

from . import rules
from .scene_utils import (OBJECT_TRANSFORM_PATHS, PoseState, action_frame_range, armature_modifiers, assign_action,
                          deform_bones, describe_transform_problems, find_action_channelbag, make_scene_active,
                          parse_bone_path, reset_pose_to_rest, scene_fps, set_mode_object, skinned_meshes,
                          world_matrix_is_identity)

ERROR = "ERROR"
WARNING = "WARNING"

# Characters Unreal replaces in bone names on import (Interchange's SanitizeName
# and INVALID_OBJECTNAME_CHARACTERS in the 5.9.0 source), plus the space and "+".
_UNSAFE_BONE_CHARS = set("\"' ,/.:|&!~\n\r\t@#(){}[]=;^%$`+")

# code -> one line that says what the rule is. The documentation prints this table.
CODES = {
    "armature-name": "The armature object is named exactly 'Armature'.",
    "armature-transform": "The armature object has location 0, rotation 0 and scale 1 (transforms applied).",
    "armature-parent": "The armature object is not moved by a parent object.",
    "armature-rest-position": "The armature is in Pose Position, not Rest Position.",
    "mesh-missing": "At least one mesh is skinned to the armature.",
    "mesh-transform": "Every skinned mesh has location 0, rotation 0 and scale 1 (transforms applied).",
    "mesh-modifier": "Every skinned mesh has exactly one Armature modifier, aimed at this armature, using vertex groups.",
    "mesh-shape-keys": "Shape keys are not exported by this tool.",
    "root-missing": "There is a bone named 'root'.",
    "root-not-deform": "The root bone has the Deform flag, so it is exported.",
    "root-has-parent": "The root bone has no parent.",
    "root-not-at-origin": "The root bone's head is at the origin.",
    "root-rotated": "The root bone's rest axes are the armature's own axes.",
    "bone-outside-root": "Every deform bone descends from the root bone.",
    "bone-broken-chain": "Every deform bone's parent is a deform bone (no mechanism bones inside the chain).",
    "bone-name-clash": "No two bones have names that differ only in upper and lower case.",
    "bone-name-characters": "Bone names use only letters, digits, '_' and '-'.",
    "bone-stretch": "Limb stretch is off (no Stretch To constraints, no IK stretch) on deform bones.",
    "bone-scale-keys": "No action has scale keys on bones.",
    "bone-scale-animated": "No deform bone is scaled at any frame of any action.",
    "frame-rate": "The scene's frame rate is the project's frame rate (30 or 60), with base 1.",
    "units": "The scene's Unit Scale is 1.0 (metres) or 0.01 (centimetres).",
    "height": "The character's height is plausible (a wrong size almost always means wrong units).",
    "weights-non-deform": "No vertex is weighted to a bone without the Deform flag.",
    "weights-unknown-group": "Every weighted vertex group belongs to a bone.",
    "weights-missing": "Every vertex is weighted to at least one deform bone.",
    "weights-too-many": "No vertex has more bone influences than the limit.",
    "weights-not-normalised": "The weights of every vertex add up to 1.",
    "action-none": "At least one action animates the rig.",
    "action-not-found": "Every action asked for exists and animates the rig.",
    "action-no-frames": "Every action has keys and is at least two frames long.",
    "action-fractional-range": "Every action starts and ends on a whole frame.",
    "action-object-motion": "Character travel is keyed on the root bone, never on the armature object.",
    "action-unknown-bones": "Actions do not animate bones that the armature does not have.",
    "action-file-clash": "No two actions would be written to the same file name.",
}


class Issue:
    """One broken rule."""

    __slots__ = ("severity", "code", "message", "fix")

    def __init__(self, severity, code, message, fix=""):
        if code not in CODES:
            raise KeyError("Unknown validator code %r" % code)
        self.severity = severity
        self.code = code
        self.message = message
        self.fix = fix

    def __repr__(self):
        return "Issue(%s, %s, %r)" % (self.severity, self.code, self.message)


class Report:
    """All problems found in one rig."""

    def __init__(self, armature_name):
        self.armature_name = armature_name
        self.issues = []
        self.facts = []      # plain lines about what was looked at

    def add(self, severity, code, message, fix=""):
        self.issues.append(Issue(severity, code, message, fix))

    @property
    def errors(self):
        return [issue for issue in self.issues if issue.severity == ERROR]

    @property
    def warnings(self):
        return [issue for issue in self.issues if issue.severity == WARNING]

    def codes(self, severity=None):
        """The set of codes that were reported (optionally of one severity)."""
        return {issue.code for issue in self.issues if severity is None or issue.severity == severity}

    def format(self):
        lines = ["Rig check of '%s': %d error(s), %d warning(s)"
                 % (self.armature_name, len(self.errors), len(self.warnings))]
        for fact in self.facts:
            lines.append("  " + fact)
        for issue in self.errors + self.warnings:
            lines.append("  %-7s [%s] %s" % (issue.severity, issue.code, issue.message))
            if issue.fix:
                lines.append("          Fix: %s" % issue.fix)
        if not self.issues:
            lines.append("  OK: no rule is broken.")
        return "\n".join(lines)


class Options:
    """What to check and against which numbers."""

    def __init__(self, fps=rules.DEFAULT_FPS, max_influences=rules.MAX_INFLUENCES,
                 warn_influences=rules.WARN_INFLUENCES, action_names=None, anim_object=None,
                 mesh_objects=None, check_meshes=True, check_actions=True, strict_names=False):
        self.fps = fps
        self.max_influences = max_influences
        self.warn_influences = warn_influences
        self.action_names = action_names
        self.anim_object = anim_object          # object the actions belong to, if not the armature
        self.mesh_objects = mesh_objects
        self.check_meshes = check_meshes
        self.check_actions = check_actions
        # True: a wrong armature name is an error (for people who export with
        # Blender's own exporter). False: a warning, because the export tool
        # writes the right name on its copy.
        self.strict_names = strict_names


def _few(names, limit=6):
    names = list(names)
    text = ", ".join("'%s'" % name for name in names[:limit])
    if len(names) > limit:
        text += " and %d more" % (len(names) - limit)
    return text


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------

def _check_scene(report, scene, options):
    render = scene.render
    fps = scene_fps(scene)
    if abs(render.fps_base - 1.0) > 1e-6:
        report.add(ERROR, "frame-rate",
                   "The frame rate is %d with base %.4g, which is %.4g frames per second, not a whole number."
                   % (render.fps, render.fps_base, fps),
                   "In Output properties > Format, pick a whole frame rate of %d (base 1)." % options.fps)
    elif abs(fps - options.fps) > 1e-6:
        extra = " Blender's default is 24." if abs(fps - 24.0) < 1e-6 else ""
        report.add(ERROR, "frame-rate",
                   "The scene's frame rate is %.4g, but the project's is %d.%s" % (fps, options.fps, extra),
                   "Set %d in Output properties > Format > Frame Rate before the first key is made. If keys "
                   "already exist they have to be retimed, because changing the number does not move keys."
                   % options.fps)
    if options.fps not in rules.ALLOWED_FPS:
        report.add(WARNING, "frame-rate", "The project frame rate given to the check is %d; the plan allows %s."
                   % (options.fps, " or ".join(str(v) for v in rules.ALLOWED_FPS)))

    unit = scene.unit_settings.scale_length
    if not (abs(unit - rules.UNIT_SCALE_METRES) < 1e-6 or abs(unit - rules.UNIT_SCALE_CENTIMETRES) < 1e-8):
        report.add(ERROR, "units",
                   "The scene's Unit Scale is %.6g. The pipeline knows 1.0 (metres) and 0.01 (centimetres)." % unit,
                   "Set Scene properties > Units > Unit Scale to 1.0 and model in metres.")


def _check_armature_object(report, scene, arm_obj, options):
    if arm_obj.name != rules.ARMATURE_NAME:
        report.add(ERROR if options.strict_names else WARNING, "armature-name",
                   "The armature object is named '%s', not '%s'. Unreal only leaves out the extra top node of a "
                   "Blender file when it has exactly that name; with any other name it becomes an extra root bone."
                   % (arm_obj.name, rules.ARMATURE_NAME),
                   "Rename the object to '%s'. The export tool does this on its temporary copy, so this only "
                   "bites when the file is exported another way." % rules.ARMATURE_NAME)
    problems = describe_transform_problems(arm_obj, rules.TRANSFORM_TOLERANCE)
    if problems:
        report.add(ERROR, "armature-transform",
                   "The armature object '%s' has transforms that are not applied: %s."
                   % (arm_obj.name, "; ".join(problems)),
                   "In Object Mode select the armature and its meshes, then Object > Apply > All Transforms. "
                   "Do it before animating: applying a scale later changes what existing location keys mean.")
    elif not world_matrix_is_identity(arm_obj, rules.TRANSFORM_TOLERANCE):
        parent = arm_obj.parent.name if arm_obj.parent else "a constraint or driver"
        report.add(ERROR, "armature-parent",
                   "The armature object '%s' is moved, turned or scaled by %s." % (arm_obj.name, parent),
                   "Clear the parent (Object > Parent > Clear and Keep Transformation), then apply transforms.")
    if arm_obj.data.pose_position == 'REST':
        report.add(ERROR, "armature-rest-position",
                   "The armature is switched to Rest Position, so every action would be exported as the rest pose.",
                   "Armature properties > Skeleton > Pose Position.")


def _check_bones(report, arm_obj):
    bones = arm_obj.data.bones
    deform = deform_bones(arm_obj)
    deform_names = {bone.name for bone in deform}
    report.facts.append("%d bones, %d of them deform bones (these become the game skeleton)"
                        % (len(bones), len(deform)))

    root = bones.get(rules.ROOT_BONE)
    if root is None:
        tops = [bone.name for bone in bones if bone.parent is None]
        report.add(ERROR, "root-missing",
                   "There is no bone named '%s'. Top-level bones: %s." % (rules.ROOT_BONE, _few(tops) or "none"),
                   "Add one bone named '%s' with its head at the origin, give it the Deform flag, and make it "
                   "the parent of every other bone." % rules.ROOT_BONE)
    else:
        if not root.use_deform:
            report.add(ERROR, "root-not-deform",
                       "The bone '%s' does not have the Deform flag, so it would be left out of the export."
                       % rules.ROOT_BONE,
                       "Bone properties > Deform: switch it on for '%s'. It needs no weights." % rules.ROOT_BONE)
        if root.parent is not None:
            report.add(ERROR, "root-has-parent",
                       "The bone '%s' has the parent '%s'. It must be the top of the skeleton."
                       % (rules.ROOT_BONE, root.parent.name),
                       "In Edit Mode clear the parent of '%s'." % rules.ROOT_BONE)
        distance = root.head_local.length
        if distance > rules.ROOT_ORIGIN_TOLERANCE:
            report.add(ERROR, "root-not-at-origin",
                       "The head of '%s' is at (%.4g, %.4g, %.4g), %.4g units from the origin."
                       % (rules.ROOT_BONE, root.head_local.x, root.head_local.y, root.head_local.z, distance),
                       "In Edit Mode move the head of '%s' to 0, 0, 0." % rules.ROOT_BONE)
        rest = root.matrix_local.to_3x3()
        if any(abs(rest[r][c] - (1.0 if r == c else 0.0)) > 1e-4 for r in range(3) for c in range(3)):
            report.add(WARNING, "root-rotated",
                       "The rest axes of '%s' are not the armature's own axes (for example it points up instead "
                       "of along +Y with roll 0). Root motion still works, but the root's axes in Unreal will be "
                       "turned the same way, which makes root-motion values harder to read." % rules.ROOT_BONE,
                       "In Edit Mode give '%s' a tail straight along +Y and roll 0." % rules.ROOT_BONE)

    outside, broken = [], []
    for bone in deform:
        if bone.name == rules.ROOT_BONE:
            continue
        ancestor = bone.parent
        while ancestor is not None and ancestor.name not in deform_names:
            ancestor = ancestor.parent
        top = bone
        while top.parent is not None:
            top = top.parent
        if top.name != rules.ROOT_BONE:
            outside.append(bone.name)
        elif ancestor is None:
            broken.append((bone.name, bone.parent.name if bone.parent else "nothing"))
        elif bone.parent is not None and bone.parent.name not in deform_names:
            broken.append((bone.name, bone.parent.name))
    if outside and root is not None:
        report.add(ERROR, "bone-outside-root",
                   "%d deform bone(s) do not descend from '%s': %s. Each would become a second root in Unreal."
                   % (len(outside), rules.ROOT_BONE, _few(outside)),
                   "Parent them (or the top of their chain) to '%s'." % rules.ROOT_BONE)
    if broken:
        looks_rigify = any(name.startswith(("DEF-", "ORG-", "MCH-")) for name in bones.keys())
        hint = (" This looks like a Rigify rig: its deform bones hang off mechanism bones. Export a separate "
                "deform-only game rig that follows it, not the Rigify rig itself.") if looks_rigify else ""
        report.add(ERROR, "bone-broken-chain",
                   "%d deform bone(s) have a parent without the Deform flag, for example %s. The game skeleton "
                   "keeps deform bones only, so their chain would be cut or re-linked.%s"
                   % (len(broken), ", ".join("'%s' (parent '%s')" % pair for pair in broken[:4]), hint),
                   "Make the deform bones one unbroken hierarchy under '%s', and let control and mechanism "
                   "bones drive them through constraints." % rules.ROOT_BONE)

    lowered = {}
    for bone in deform:
        lowered.setdefault(bone.name.lower(), []).append(bone.name)
    clashes = [names for names in lowered.values() if len(names) > 1]
    if clashes:
        report.add(ERROR, "bone-name-clash",
                   "Bone names that differ only in upper and lower case: %s. Unreal treats them as one name."
                   % "; ".join(" / ".join(names) for names in clashes[:4]),
                   "Rename one of each pair.")
    unsafe = [bone.name for bone in deform if any(ch in _UNSAFE_BONE_CHARS for ch in bone.name)]
    if unsafe:
        report.add(WARNING, "bone-name-characters",
                   "%d deform bone name(s) contain a space, a dot or another character that Unreal replaces on "
                   "import: %s. The names in Unreal will differ from the names in Blender."
                   % (len(unsafe), _few(unsafe)),
                   "Use only letters, digits, '_' and '-' (for example 'hand_l', not 'hand.L'), and freeze the "
                   "names before production animation starts.")

    stretchy = []
    for pose_bone in arm_obj.pose.bones:
        if pose_bone.name not in deform_names:
            continue
        if pose_bone.ik_stretch > 0.0 or any(c.type == 'STRETCH_TO' and not c.mute for c in pose_bone.constraints):
            stretchy.append(pose_bone.name)
    if stretchy:
        report.add(WARNING, "bone-stretch",
                   "%d deform bone(s) can stretch (Stretch To constraint or IK stretch): %s. Stretch scales "
                   "bones, and bone scale must stay 1." % (len(stretchy), _few(stretchy)),
                   "Turn limb stretch off in the rig's settings.")
    return deform_names


def _check_meshes(report, scene, arm_obj, deform_names, options):
    meshes = list(options.mesh_objects) if options.mesh_objects is not None else skinned_meshes(arm_obj, scene)
    if not meshes:
        report.add(WARNING, "mesh-missing",
                   "No mesh is skinned to the armature '%s', so there is no mesh file to write." % arm_obj.name,
                   "Give the mesh an Armature modifier aimed at this armature, or export with --no-mesh.")
        return
    bone_names = set(arm_obj.data.bones.keys())
    unit_to_cm = scene.unit_settings.scale_length * rules.CM_PER_METRE
    lowest, highest = math.inf, -math.inf

    for obj in meshes:
        problems = describe_transform_problems(obj, rules.TRANSFORM_TOLERANCE)
        if problems:
            report.add(ERROR, "mesh-transform",
                       "The mesh object '%s' has transforms that are not applied: %s."
                       % (obj.name, "; ".join(problems)),
                       "Select it in Object Mode and use Object > Apply > All Transforms.")
        elif not world_matrix_is_identity(obj, rules.TRANSFORM_TOLERANCE):
            report.add(ERROR, "mesh-transform",
                       "The mesh object '%s' is moved, turned or scaled by its parent or by a constraint."
                       % obj.name,
                       "Parent it directly to the armature (which sits at the origin) and apply transforms.")

        mods = armature_modifiers(obj)
        aimed = armature_modifiers(obj, arm_obj)
        if len(mods) != 1 or len(aimed) != 1:
            report.add(ERROR, "mesh-modifier",
                       "The mesh '%s' has %d Armature modifier(s), %d of them aimed at '%s'. It needs exactly one."
                       % (obj.name, len(mods), len(aimed), arm_obj.name),
                       "Keep one Armature modifier with this armature as its object.")
        for mod in aimed:
            if mod.use_bone_envelopes or not mod.use_vertex_groups:
                report.add(WARNING, "mesh-modifier",
                           "The Armature modifier of '%s' uses bone envelopes or ignores vertex groups. Only "
                           "vertex-group weights are exported." % obj.name,
                           "In the modifier, switch Vertex Groups on and Bone Envelopes off.")
            if mod.use_deform_preserve_volume:
                report.add(WARNING, "mesh-modifier",
                           "The Armature modifier of '%s' has Preserve Volume on. Unreal's default skinning "
                           "does not do that, so bends will look different in the engine." % obj.name,
                           "Switch Preserve Volume off so Blender shows what the engine will show.")
        if obj.data.shape_keys is not None and len(obj.data.shape_keys.key_blocks) > 1:
            report.add(WARNING, "mesh-shape-keys",
                       "The mesh '%s' has shape keys. This tool exports the mesh as it looks now and does not "
                       "write shape keys (morph targets)." % obj.name)

        group_names = [group.name for group in obj.vertex_groups]
        non_deform_hits, unknown_hits = {}, {}
        unweighted = too_many = over_warn = not_normalised = 0
        worst_count = 0
        world = obj.matrix_world
        for vertex in obj.data.vertices:
            count = 0
            total = 0.0
            for element in vertex.groups:
                if element.weight <= rules.WEIGHT_EPSILON or element.group >= len(group_names):
                    continue
                name = group_names[element.group]
                if name in deform_names:
                    count += 1
                    total += element.weight
                elif name in bone_names:
                    non_deform_hits[name] = non_deform_hits.get(name, 0) + 1
                else:
                    unknown_hits[name] = unknown_hits.get(name, 0) + 1
            if count == 0:
                unweighted += 1
            else:
                if abs(total - 1.0) > 0.01:
                    not_normalised += 1
                if count > options.max_influences:
                    too_many += 1
                elif count > options.warn_influences:
                    over_warn += 1
                worst_count = max(worst_count, count)
            z = (world @ vertex.co).z
            lowest, highest = min(lowest, z), max(highest, z)

        if non_deform_hits:
            report.add(ERROR, "weights-non-deform",
                       "The mesh '%s' has weights on %d bone(s) without the Deform flag: %s. Those bones are "
                       "not exported, so the weights would be lost and the vertices would move wrongly."
                       % (obj.name, len(non_deform_hits),
                          ", ".join("'%s' (%d vertices)" % item for item in sorted(non_deform_hits.items())[:6])),
                       "Switch Deform on for those bones if they belong in the game skeleton, or move the "
                       "weights to deform bones.")
        if unknown_hits:
            report.add(WARNING, "weights-unknown-group",
                       "The mesh '%s' has weighted vertex groups that match no bone: %s. They are ignored."
                       % (obj.name, _few(sorted(unknown_hits))),
                       "Delete the groups, or rename them to the bones they were meant for.")
        if unweighted:
            report.add(ERROR, "weights-missing",
                       "%d of %d vertices of '%s' are not weighted to any deform bone. They would not follow "
                       "the skeleton." % (unweighted, len(obj.data.vertices), obj.name),
                       "Weight them to a bone (in Edit Mode: Select > Select All by Trait > Ungrouped Vertices "
                       "finds them).")
        if too_many:
            report.add(ERROR, "weights-too-many",
                       "%d vertices of '%s' are weighted to more than %d bones (the most is %d)."
                       % (too_many, obj.name, options.max_influences, worst_count),
                       "In Weight Paint mode use Weights > Limit Total with limit %d, then Normalize All."
                       % options.max_influences)
        if over_warn:
            report.add(WARNING, "weights-too-many",
                       "%d vertices of '%s' are weighted to more than %d bones (allowed up to %d). More "
                       "influences cost more on low-end graphics cards."
                       % (over_warn, obj.name, options.warn_influences, options.max_influences))
        if not_normalised:
            report.add(WARNING, "weights-not-normalised",
                       "The weights of %d vertices of '%s' do not add up to 1. Unreal rescales them on import, "
                       "so the result can differ from what Blender shows." % (not_normalised, obj.name),
                       "In Weight Paint mode use Weights > Normalize All.")

    if highest > lowest:
        height_cm = (highest - lowest) * unit_to_cm
        report.facts.append("%d skinned mesh(es); height %.1f cm at Unit Scale %.4g"
                            % (len(meshes), height_cm, scene.unit_settings.scale_length))
        if not rules.MIN_PLAUSIBLE_HEIGHT_CM <= height_cm <= rules.MAX_PLAUSIBLE_HEIGHT_CM:
            report.add(ERROR, "height",
                       "The character would be %.1f cm tall in Unreal (plausible: %.0f to %.0f cm). The scene's "
                       "Unit Scale is %.4g; the size and the unit do not fit together."
                       % (height_cm, rules.MIN_PLAUSIBLE_HEIGHT_CM, rules.MAX_PLAUSIBLE_HEIGHT_CM,
                          scene.unit_settings.scale_length),
                       "Model in metres with Unit Scale 1.0 (a person is about 1.8 units tall), or in "
                       "centimetres with Unit Scale 0.01 (about 180 units tall).")


def _check_actions(report, scene, arm_obj, deform_names, options):
    from .export import animation_file_name     # late import: export imports nothing from here

    anim_obj = options.anim_object or arm_obj
    found = []
    if options.action_names:
        for name in options.action_names:
            action = bpy.data.actions.get(name)
            if action is None:
                report.add(ERROR, "action-not-found", "There is no action named '%s' in this file." % name,
                           "Check the spelling; action names are case-sensitive.")
                continue
            found.append((action, find_action_channelbag(action, anim_obj)))
    else:
        for action in sorted(bpy.data.actions, key=lambda a: a.name):
            channelbag = find_action_channelbag(action, anim_obj)
            if channelbag is not None:
                found.append((action, channelbag))
    if not found:
        if not options.action_names:
            report.add(WARNING, "action-none",
                       "No action animates '%s', so there is no animation file to write." % anim_obj.name,
                       "If the actions belong to a control rig that this armature follows, pass that object "
                       "with --anim-object.")
        return

    bone_names = set(anim_obj.data.bones.keys()) if anim_obj.type == 'ARMATURE' else set()
    files = {}
    usable = []
    for action, channelbag in found:
        if channelbag is None:
            report.add(ERROR, "action-not-found",
                       "The action '%s' has no keys for '%s'." % (action.name, anim_obj.name),
                       "It may belong to another object, or be empty.")
            continue
        file_name = animation_file_name(action.name)
        files.setdefault(file_name.lower(), []).append(action.name)

        frame_range = action_frame_range(action, channelbag)
        if frame_range is None:
            report.add(ERROR, "action-no-frames", "The action '%s' has no keys." % action.name,
                       "Delete it, or key it.")
            continue
        start, end = frame_range
        if abs(start - round(start)) > 1e-6 or abs(end - round(end)) > 1e-6:
            report.add(ERROR, "action-fractional-range",
                       "The action '%s' runs from frame %.3f to %.3f. It must start and end on whole frames."
                       % (action.name, start, end),
                       "Move the first and last keys onto whole frames, or type a whole Manual Frame Range "
                       "into the action.")
            continue
        if round(end) <= round(start):
            report.add(ERROR, "action-no-frames",
                       "The action '%s' has no length: all its keys are on frame %d." % (action.name, round(start)),
                       "An exported clip needs at least two frames. Add a key on its last frame.")
            continue
        usable.append((action, channelbag, int(round(start)), int(round(end))))

        scale_bones, scale_changed, unknown, object_paths = set(), set(), set(), set()
        for fcurve in channelbag.fcurves:
            parsed = parse_bone_path(fcurve.data_path)
            if parsed is None:
                if fcurve.data_path in OBJECT_TRANSFORM_PATHS:
                    values = [point.co[1] for point in fcurve.keyframe_points]
                    rest_value = 1.0 if "scale" in fcurve.data_path else 0.0
                    if fcurve.data_path.endswith("rotation_quaternion") and fcurve.array_index == 0:
                        rest_value = 1.0
                    if any(abs(value - rest_value) > 1e-6 for value in values) and anim_obj == arm_obj:
                        object_paths.add(fcurve.data_path)
                continue
            bone, prop = parsed
            if bone not in bone_names:
                unknown.add(bone)
                continue
            if prop == "scale":
                scale_bones.add(bone)
                if any(abs(point.co[1] - 1.0) > rules.BONE_SCALE_TOLERANCE for point in fcurve.keyframe_points):
                    scale_changed.add(bone)
        if object_paths:
            report.add(ERROR, "action-object-motion",
                       "The action '%s' moves the armature object itself (%s). Unreal reads character travel "
                       "from the root bone only." % (action.name, ", ".join(sorted(object_paths))),
                       "Delete the object-level keys and key the travel on the '%s' bone in Pose Mode."
                       % rules.ROOT_BONE)
        if scale_changed:
            report.add(ERROR, "bone-scale-keys",
                       "The action '%s' has scale keys that change the size of %d bone(s): %s. Bone scale must "
                       "stay 1." % (action.name, len(scale_changed), _few(sorted(scale_changed))),
                       "Delete the scale channels of those bones in the action (Graph Editor, select the "
                       "Scale channels, delete).")
        elif scale_bones:
            report.add(WARNING, "bone-scale-keys",
                       "The action '%s' has scale keys on %d bone(s) (%s). They are all 1 and are not exported, "
                       "but they invite mistakes." % (action.name, len(scale_bones), _few(sorted(scale_bones))),
                       "Key location and rotation only (keying set 'Location & Rotation').")
        if unknown:
            report.add(WARNING, "action-unknown-bones",
                       "The action '%s' has keys for %d bone(s) that '%s' does not have: %s. They are ignored; "
                       "a bone may have been renamed after the action was made."
                       % (action.name, len(unknown), anim_obj.name, _few(sorted(unknown))))

    for names in files.values():
        if len(names) > 1:
            report.add(ERROR, "action-file-clash",
                       "The actions %s would all be written to the same file name." % _few(names),
                       "Rename them so they differ in more than upper and lower case or punctuation.")

    report.facts.append("%d action(s) checked: %s"
                        % (len(usable), ", ".join("%s (frames %d to %d)" % (a.name, s, e) for a, _c, s, e in usable)))
    _check_animated_scale(report, scene, arm_obj, anim_obj, deform_names, usable)


def _check_animated_scale(report, scene, arm_obj, anim_obj, deform_names, usable):
    """Play every action and look for deform bones that end up scaled (stretch, scale constraints)."""
    if not usable or arm_obj.data.pose_position == 'REST':
        return
    make_scene_active(scene)
    set_mode_object()
    saved_poses = [PoseState(obj) for obj in ([arm_obj] if anim_obj == arm_obj else [arm_obj, anim_obj])]
    old_frame = scene.frame_current
    try:
        for action, channelbag, start, end in usable:
            reset_pose_to_rest(arm_obj)          # as the export tool does: unkeyed channels read as rest
            reset_pose_to_rest(anim_obj)
            assign_action(anim_obj, action, channelbag.slot)
            worst = {}
            for frame in range(start, end + 1):
                scene.frame_set(frame)
                depsgraph = bpy.context.evaluated_depsgraph_get()
                evaluated = arm_obj.evaluated_get(depsgraph)
                for pose_bone in evaluated.pose.bones:
                    if pose_bone.name not in deform_names:
                        continue
                    scale = pose_bone.matrix.to_scale()
                    deviation = max(abs(scale[i] - 1.0) for i in range(3))
                    if deviation > 1e-3 and deviation > worst.get(pose_bone.name, (0.0, 0))[0]:
                        worst[pose_bone.name] = (deviation, frame)
            if worst:
                name, (deviation, frame) = max(worst.items(), key=lambda item: item[1][0])
                report.add(ERROR, "bone-scale-animated",
                           "In the action '%s', %d deform bone(s) are scaled while it plays: %s. The largest is "
                           "'%s', off by %.3g at frame %d. Scale keys, limb stretch or a constraint cause this; "
                           "the export keeps location and rotation only, so the motion would change."
                           % (action.name, len(worst), _few(sorted(worst)), name, deviation, frame),
                           "Remove the scale keys and turn stretch off, so every bone keeps scale 1.")
    finally:
        for state in saved_poses:
            if state.had_animation_data or state.obj.animation_data is not None:
                assign_action(state.obj, state.action, state.slot)
        scene.frame_set(old_frame)
        for state in saved_poses:
            state.restore()
        bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def validate(scene, arm_obj, options=None):
    """Check one rig. Returns a Report; nothing in the file is changed."""
    options = options or Options()
    if arm_obj is None or arm_obj.type != 'ARMATURE':
        raise TypeError("validate() needs an armature object")
    make_scene_active(scene)
    set_mode_object()
    report = Report(arm_obj.name)
    _check_scene(report, scene, options)
    _check_armature_object(report, scene, arm_obj, options)
    deform_names = _check_bones(report, arm_obj)
    if options.check_meshes:
        _check_meshes(report, scene, arm_obj, deform_names, options)
    if options.check_actions:
        _check_actions(report, scene, arm_obj, deform_names, options)
    return report


def code_table_markdown():
    """The rule list as a Markdown table, for the documentation."""
    lines = ["| Code | Rule |", "| --- | --- |"]
    for code, text in CODES.items():
        lines.append("| `%s` | %s |" % (code, text))
    return "\n".join(lines)
