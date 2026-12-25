"""The placeholder mannequin: its mesh, its test skeleton and its test clips.

Everything here is a PIPELINE TEST ASSET. It is not the game's character,
not the game's skeleton and not production animation. It is identity-neutral
on purpose: no face, no costume, no theme, greys plus two marker colours
that tell left from right.

Conventions (see docs/art/rig-export-pipeline.md):
    * Blender scene in metres, Z up. The character faces -Y, so its left
      side is +X. In Unreal that becomes a mesh that faces +Y.
    * Rest pose is a T-pose with the palms down.
    * Bone names: lower case, sides as _l and _r.
    * Bone roll: every bone's local Z axis points to the character's front,
      except foot and ball bones (Z up) and root (same axes as the armature).
      So a positive turn about a bone's local X axis swings its tip forward
      (upward for the feet).

Other scripts import the tables below (bones, clips, sweep beats), so the
documentation, the checks and the previews all read the same numbers.
"""

from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import rules
from .scene_utils import assign_action, iter_channelbags

# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------

CHARACTER = "TestMannequin"
MESH_NAME = rules.PREFIX_SKELETAL_MESH + CHARACTER          # SK_TestMannequin
ARMATURE_DATA_NAME = "SKEL_" + CHARACTER                    # name of the armature data block
BLEND_NAME = MESH_NAME + ".blend"

CLIP_ROOT_MOTION = rules.PREFIX_ANIMATION + CHARACTER + "_RootMotion300"
CLIP_LIMB_SWEEP = rules.PREFIX_ANIMATION + CHARACTER + "_LimbSweep"
CLIP_READY_IDLE = rules.PREFIX_ANIMATION + CHARACTER + "_ReadyIdle"

MAT_BODY = "M_" + CHARACTER + "_Body"
MAT_FRONT = "M_" + CHARACTER + "_Front"
MAT_JOINT = "M_" + CHARACTER + "_Joint"
MAT_LEFT = "M_" + CHARACTER + "_Left"
MAT_RIGHT = "M_" + CHARACTER + "_Right"

# name -> (base colour as linear RGB, roughness). Greys carry no meaning; blue
# marks the character's LEFT hand and toes, orange the RIGHT. A mirrored
# import shows at once because the colours swap sides.
MATERIALS = {
    MAT_BODY: ((0.33, 0.33, 0.33), 0.60),
    MAT_FRONT: ((0.72, 0.72, 0.72), 0.55),
    MAT_JOINT: ((0.07, 0.07, 0.07), 0.50),
    MAT_LEFT: ((0.03, 0.22, 0.78), 0.50),
    MAT_RIGHT: ((0.88, 0.33, 0.02), 0.50),
}
MATERIAL_ORDER = [MAT_BODY, MAT_FRONT, MAT_JOINT, MAT_LEFT, MAT_RIGHT]

# ---------------------------------------------------------------------------
# Size
# ---------------------------------------------------------------------------

HEIGHT_M = 1.80                    # sole to top of head, exactly
FRONT = Vector((0.0, -1.0, 0.0))   # the way the character faces, in Blender
UP = Vector((0.0, 0.0, 1.0))
FPS = rules.DEFAULT_FPS

# ---------------------------------------------------------------------------
# Test skeleton
# ---------------------------------------------------------------------------
# (name, parent, head, tail, roll rule). Left side only; the right side is
# mirrored in X. Positions in metres. Roll rules: "identity", "front", "up".

_CENTRE_BONES = [
    ("root", None, (0.0, 0.0, 0.0), (0.0, 0.25, 0.0), "identity"),
    ("pelvis", "root", (0.0, 0.0, 0.96), (0.0, 0.0, 1.06), "front"),
    ("spine_01", "pelvis", (0.0, 0.0, 1.06), (0.0, 0.0, 1.18), "front"),
    ("spine_02", "spine_01", (0.0, 0.0, 1.18), (0.0, 0.0, 1.30), "front"),
    ("spine_03", "spine_02", (0.0, 0.0, 1.30), (0.0, 0.0, 1.50), "front"),
    ("neck_01", "spine_03", (0.0, 0.0, 1.50), (0.0, 0.0, 1.56), "front"),
    ("head", "neck_01", (0.0, 0.0, 1.56), (0.0, 0.0, 1.80), "front"),
]

_ARM_BONES = [
    ("clavicle", "spine_03", (0.03, 0.0, 1.44), (0.20, 0.0, 1.44), "front"),
    ("upperarm", "clavicle", (0.20, 0.0, 1.44), (0.48, 0.0, 1.44), "front"),
    ("lowerarm", "upperarm", (0.48, 0.0, 1.44), (0.74, 0.0, 1.44), "front"),
    ("hand", "lowerarm", (0.74, 0.0, 1.44), (0.93, 0.0, 1.44), "front"),
]

_LEG_BONES = [
    ("thigh", "pelvis", (0.10, 0.0, 0.93), (0.10, 0.0, 0.50), "front"),
    ("calf", "thigh", (0.10, 0.0, 0.50), (0.10, 0.0, 0.09), "front"),
    ("foot", "calf", (0.10, 0.0, 0.09), (0.10, -0.125, 0.02), "up"),
    ("ball", "foot", (0.10, -0.125, 0.02), (0.10, -0.21, 0.02), "up"),
]


def _sided(chain, suffix, sign):
    centre_names = {bone[0] for bone in _CENTRE_BONES}
    result = []
    for name, parent, head, tail, roll in chain:
        parent_name = parent if parent in centre_names else parent + suffix
        result.append((name + suffix, parent_name,
                       (head[0] * sign, head[1], head[2]),
                       (tail[0] * sign, tail[1], tail[2]), roll))
    return result


def bone_table():
    """All bones of the test skeleton as (name, parent, head, tail, roll rule)."""
    table = list(_CENTRE_BONES)
    table += _sided(_ARM_BONES, "_l", 1.0)
    table += _sided(_ARM_BONES, "_r", -1.0)
    table += _sided(_LEG_BONES, "_l", 1.0)
    table += _sided(_LEG_BONES, "_r", -1.0)
    return table


BONE_NAMES = [row[0] for row in bone_table()]

# ---------------------------------------------------------------------------
# Test clips
# ---------------------------------------------------------------------------

ROOT_MOTION_FRAMES = (0, 30)       # one second at 30 frames per second
ROOT_MOTION_DISTANCE_M = 3.0       # exactly 300 cm, straight ahead

SWEEP_BEAT_FRAMES = 20             # each beat: 10 frames out, 10 frames back
READY_IDLE_FRAMES = (0, 60)        # two seconds, loops

# One beat of the limb sweep: a short label, a description of what must be
# seen at the peak frame, and the turns that are keyed, as
# (bone, local axis, degrees). All turns start from the rest pose.
SWEEP_BEATS = [
    ("ArmsForward", "Both arms point straight ahead",
     [("upperarm_l", "X", 90), ("upperarm_r", "X", 90)]),
    ("ElbowsBend", "Upper arms stay out, both forearms point straight ahead",
     [("lowerarm_l", "X", 90), ("lowerarm_r", "X", 90)]),
    ("ArmsUp", "Both arms point straight up",
     [("upperarm_l", "Z", 90), ("upperarm_r", "Z", -90)]),
    ("ForearmTwist", "Arms stay out, palms turn to face forward, thumbs up",
     [("lowerarm_l", "Y", -90), ("lowerarm_r", "Y", 90)]),
    ("WristsUp", "Both hands bend 45 degrees upward",
     [("hand_l", "Z", 45), ("hand_r", "Z", -45)]),
    ("Shrug", "Both shoulders rise, arms tilt 20 degrees upward",
     [("clavicle_l", "Z", 20), ("clavicle_r", "Z", -20)]),
    ("LeftKneeLift", "Left thigh points straight ahead, left shin hangs straight down",
     [("thigh_l", "X", 90), ("calf_l", "X", -90)]),
    ("RightKneeLift", "Right thigh points straight ahead, right shin hangs straight down",
     [("thigh_r", "X", 90), ("calf_r", "X", -90)]),
    ("ToesUp", "Both feet tip up 30 degrees at the ankle, toes a further 30",
     [("foot_l", "X", 30), ("foot_r", "X", 30), ("ball_l", "X", 30), ("ball_r", "X", 30)]),
    ("SpineTwist", "Chest turned 90 degrees to the character's left: left arm points back",
     [("spine_01", "Y", 30), ("spine_02", "Y", 30), ("spine_03", "Y", 30)]),
    ("SpineBow", "Upper body bows 60 degrees forward",
     [("spine_01", "X", 20), ("spine_02", "X", 20), ("spine_03", "X", 20)]),
    ("HeadTurn", "Head turned 80 degrees to the character's left",
     [("neck_01", "Y", 40), ("head", "Y", 40)]),
]


def sweep_frames():
    """Return [(label, start, peak, end)] for every beat of the limb sweep."""
    frames = []
    for index, beat in enumerate(SWEEP_BEATS):
        start = index * SWEEP_BEAT_FRAMES
        frames.append((beat[0], start, start + SWEEP_BEAT_FRAMES // 2, start + SWEEP_BEAT_FRAMES))
    return frames


LIMB_SWEEP_FRAMES = (0, len(SWEEP_BEATS) * SWEEP_BEAT_FRAMES)


def sweep_expectations():
    """What the limb sweep must look like at each peak, as numbers.

    Returns [(label, peak frame, [(bone, which axis of the bone, expected
    direction in Blender armature space)])]. The round-trip check compares
    these with the re-imported animation. "Y" is the direction the bone
    points; "Z" is its front side in the rest pose.
    """
    def vec(x, y, z):
        return Vector((x, y, z)).normalized()

    c45, s45 = math.cos(math.radians(45)), math.sin(math.radians(45))
    c20, s20 = math.cos(math.radians(20)), math.sin(math.radians(20))
    c60, s60 = math.cos(math.radians(60)), math.sin(math.radians(60))
    c80, s80 = math.cos(math.radians(80)), math.sin(math.radians(80))
    foot_rest = vec(0.0, -0.125, -0.07)
    pitch30 = Matrix.Rotation(math.radians(-30), 3, 'X')   # nose-up turn about world X
    pitch60 = Matrix.Rotation(math.radians(-60), 3, 'X')
    expected = {
        "ArmsForward": [("upperarm_l", "Y", vec(0, -1, 0)), ("upperarm_r", "Y", vec(0, -1, 0)),
                        ("hand_l", "Y", vec(0, -1, 0)), ("hand_r", "Y", vec(0, -1, 0))],
        "ElbowsBend": [("upperarm_l", "Y", vec(1, 0, 0)), ("upperarm_r", "Y", vec(-1, 0, 0)),
                       ("lowerarm_l", "Y", vec(0, -1, 0)), ("lowerarm_r", "Y", vec(0, -1, 0))],
        "ArmsUp": [("upperarm_l", "Y", vec(0, 0, 1)), ("upperarm_r", "Y", vec(0, 0, 1)),
                   ("hand_l", "Y", vec(0, 0, 1)), ("hand_r", "Y", vec(0, 0, 1))],
        "ForearmTwist": [("lowerarm_l", "Y", vec(1, 0, 0)), ("lowerarm_r", "Y", vec(-1, 0, 0)),
                         ("hand_l", "Z", vec(0, 0, 1)), ("hand_r", "Z", vec(0, 0, 1))],
        "WristsUp": [("hand_l", "Y", vec(c45, 0, s45)), ("hand_r", "Y", vec(-c45, 0, s45))],
        "Shrug": [("clavicle_l", "Y", vec(c20, 0, s20)), ("clavicle_r", "Y", vec(-c20, 0, s20)),
                  ("upperarm_l", "Y", vec(c20, 0, s20)), ("upperarm_r", "Y", vec(-c20, 0, s20))],
        "LeftKneeLift": [("thigh_l", "Y", vec(0, -1, 0)), ("calf_l", "Y", vec(0, 0, -1)),
                         ("thigh_r", "Y", vec(0, 0, -1))],
        "RightKneeLift": [("thigh_r", "Y", vec(0, -1, 0)), ("calf_r", "Y", vec(0, 0, -1)),
                          ("thigh_l", "Y", vec(0, 0, -1))],
        "ToesUp": [("foot_l", "Y", pitch30 @ foot_rest), ("foot_r", "Y", pitch30 @ foot_rest),
                   ("ball_l", "Y", pitch60 @ vec(0, -1, 0)), ("ball_r", "Y", pitch60 @ vec(0, -1, 0))],
        "SpineTwist": [("spine_03", "Z", vec(1, 0, 0)), ("upperarm_l", "Y", vec(0, 1, 0)),
                       ("upperarm_r", "Y", vec(0, -1, 0)), ("pelvis", "Z", vec(0, -1, 0))],
        "SpineBow": [("spine_03", "Y", vec(0, -s60, c60)), ("head", "Y", vec(0, -s60, c60))],
        "HeadTurn": [("head", "Z", vec(s80, -c80, 0)), ("spine_03", "Z", vec(0, -1, 0))],
    }
    return [(label, peak, expected[label]) for label, _start, peak, _end in sweep_frames()]


# ---------------------------------------------------------------------------
# Mesh building
# ---------------------------------------------------------------------------

def _superellipse(angle, exponent):
    """Point on a superellipse. Exponent 2 is an ellipse, higher is boxier."""
    c, s = math.cos(angle), math.sin(angle)
    power = 2.0 / exponent
    return math.copysign(abs(c) ** power, c), math.copysign(abs(s) ** power, s)


class _MeshData:
    """Collects vertices, faces, UVs, materials and the one bone of each vertex."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.uvs = []        # per face: tuple of (u, v) inside the piece's own 0..1 square
        self.mats = []       # per face: material name
        self.piece = []      # per face: piece index
        self.vert_bone = []  # per vertex: bone name
        self.pieces = []     # names, in creation order

    def add_loft(self, name, bone, material, rings, pole_start, pole_end, sides, exponent,
                 u_dir, v_dir, front=None):
        """Add a closed, tube-like piece.

        rings: [(centre, half size along u_dir, half size along v_dir)], in
        order from pole_start to pole_end. front: (first row, last row, half
        angle in degrees) to give the forward-facing quads the Front material.
        """
        piece_index = len(self.pieces)
        self.pieces.append(name)
        first_face = len(self.faces)
        first_vert = len(self.verts)

        def add_vert(position):
            self.verts.append(tuple(position))
            self.vert_bone.append(bone)
            return len(self.verts) - 1

        i_start = add_vert(pole_start)
        ring_indices = []
        for centre, half_u, half_v in rings:
            indices = []
            for j in range(sides):
                a, b = _superellipse(2.0 * math.pi * j / sides, exponent)
                indices.append(add_vert(centre + u_dir * (half_u * a) + v_dir * (half_v * b)))
            ring_indices.append(indices)
        i_end = add_vert(pole_end)

        rows = len(rings) + 1

        def add_face(indices, uvs, mat):
            self.faces.append(tuple(indices))
            self.uvs.append(tuple(uvs))
            self.mats.append(mat)
            self.piece.append(piece_index)

        for j in range(sides):
            j2 = (j + 1) % sides
            u0, u1 = j / sides, (j + 1) / sides
            um = 0.5 * (u0 + u1)
            mid_angle = 2.0 * math.pi * (j + 0.5) / sides
            direction = (u_dir * math.cos(mid_angle) + v_dir * math.sin(mid_angle)).normalized()

            def mat_for(row):
                if front is not None:
                    row_from, row_to, half_angle = front
                    if row_from <= row < row_to and direction.dot(FRONT) > math.cos(math.radians(half_angle)):
                        return MAT_FRONT
                return material

            v1 = 1.0 / rows
            add_face((i_start, ring_indices[0][j2], ring_indices[0][j]),
                     ((um, 0.0), (u1, v1), (u0, v1)), mat_for(0))
            for r in range(len(rings) - 1):
                va, vb = (r + 1) / rows, (r + 2) / rows
                add_face((ring_indices[r][j], ring_indices[r][j2], ring_indices[r + 1][j2], ring_indices[r + 1][j]),
                         ((u0, va), (u1, va), (u1, vb), (u0, vb)), mat_for(r + 1))
            va = (rows - 1) / rows
            add_face((ring_indices[-1][j], ring_indices[-1][j2], i_end),
                     ((u0, va), (u1, va), (um, 1.0)), mat_for(rows - 1))

        # Make the faces point outward whatever the handedness of the inputs
        # (mirrored pieces come in with the opposite winding).
        volume = 0.0
        for face in self.faces[first_face:]:
            p0 = Vector(self.verts[face[0]])
            for k in range(1, len(face) - 1):
                p1 = Vector(self.verts[face[k]])
                p2 = Vector(self.verts[face[k + 1]])
                volume += p0.dot(p1.cross(p2))
        if volume < 0.0:
            for index in range(first_face, len(self.faces)):
                self.faces[index] = tuple(reversed(self.faces[index]))
                self.uvs[index] = tuple(reversed(self.uvs[index]))
        return first_vert


def _with_domes(stations, cap_start, cap_end, cap_rings=2):
    """Add rounded ends to a list of stations. Returns (rings, pole_start, pole_end)."""
    rings = []
    c0, hu0, hv0 = stations[0]
    w0 = (stations[1][0] - c0).normalized()
    if cap_start > 0.0:
        for k in range(cap_rings, 0, -1):
            a = 0.5 * math.pi * k / (cap_rings + 1)
            rings.append((c0 - w0 * (cap_start * math.sin(a)), hu0 * math.cos(a), hv0 * math.cos(a)))
    pole_start = c0 - w0 * cap_start
    rings.extend(stations)
    cn, hun, hvn = stations[-1]
    wn = (cn - stations[-2][0]).normalized()
    if cap_end > 0.0:
        for k in range(1, cap_rings + 1):
            a = 0.5 * math.pi * k / (cap_rings + 1)
            rings.append((cn + wn * (cap_end * math.sin(a)), hun * math.cos(a), hvn * math.cos(a)))
    pole_end = cn + wn * cap_end
    return rings, pole_start, pole_end


def _add_tube(data, name, bone, material, stations, sides, exponent, u_dir, v_dir,
              cap_start, cap_end, front=None, cap_rings=2):
    stations = [(Vector(c), hu, hv) for c, hu, hv in stations]
    rings, pole_start, pole_end = _with_domes(stations, cap_start, cap_end, cap_rings)
    if front is not None:
        # Row numbers are given for the stations; shift them past the start dome.
        shift = (cap_rings if cap_start > 0.0 else 0) + 1
        front = (front[0] + shift, front[1] + shift, front[2])
    data.add_loft(name, bone, material, rings, pole_start, pole_end, sides, exponent,
                  Vector(u_dir), Vector(v_dir), front)


def _add_ball(data, name, bone, centre, radius, sides, rings_count):
    centre = Vector(centre)
    rings = []
    for k in range(1, rings_count + 1):
        lat = -0.5 * math.pi + math.pi * k / (rings_count + 1)
        rings.append((centre + UP * (radius * math.sin(lat)), radius * math.cos(lat), radius * math.cos(lat)))
    data.add_loft(name, bone, MAT_JOINT, rings, centre - UP * radius, centre + UP * radius,
                  sides, 2.0, Vector((1, 0, 0)), Vector((0, 1, 0)))


def _centre_pieces(data):
    x_axis, y_axis = (1, 0, 0), (0, 1, 0)
    _add_tube(data, "pelvis", "pelvis", MAT_BODY,
              [((0, 0, 0.885), 0.105, 0.078), ((0, 0, 0.925), 0.146, 0.096), ((0, 0, 0.975), 0.164, 0.102),
               ((0, 0, 1.030), 0.152, 0.097), ((0, 0, 1.062), 0.138, 0.090)],
              16, 2.6, x_axis, y_axis, 0.030, 0.020)
    _add_tube(data, "abdomen", "spine_01", MAT_BODY,
              [((0, 0, 1.068), 0.124, 0.082), ((0, 0, 1.120), 0.116, 0.080), ((0, 0, 1.172), 0.128, 0.086)],
              16, 2.4, x_axis, y_axis, 0.022, 0.022)
    _add_tube(data, "ribs", "spine_02", MAT_BODY,
              [((0, 0, 1.188), 0.136, 0.090), ((0, 0, 1.240), 0.150, 0.098), ((0, 0, 1.292), 0.160, 0.104)],
              16, 2.6, x_axis, y_axis, 0.022, 0.022)
    _add_tube(data, "chest", "spine_03", MAT_BODY,
              [((0, 0, 1.308), 0.166, 0.108), ((0, 0, 1.370), 0.176, 0.116), ((0, 0, 1.430), 0.164, 0.108),
               ((0, 0, 1.478), 0.118, 0.084)],
              16, 2.8, x_axis, y_axis, 0.022, 0.028, front=(0, 2, 50))
    _add_tube(data, "neck", "neck_01", MAT_JOINT,
              [((0, 0, 1.490), 0.052, 0.052), ((0, 0, 1.585), 0.048, 0.048)],
              12, 2.0, x_axis, y_axis, 0.0, 0.0)

    # Head: an egg that is deeper than wide, with the lower half pulled in and
    # pushed forward a little. The shape alone shows which way it faces.
    z_mid, half_height = 1.68, 0.12            # spans 1.56 to 1.80 exactly
    rings = []
    latitudes = [-72, -50, -28, -6, 16, 38, 58, 75]
    for lat_deg in latitudes:
        lat = math.radians(lat_deg)
        s, c = math.sin(lat), math.cos(lat)
        low = max(0.0, -s)                     # 0 at the middle, 1 at the chin
        half_x = 0.086 * c * (1.0 - 0.22 * low)
        half_y = 0.104 * c * (1.0 - 0.10 * low)
        centre = Vector((0.0, -0.012 - 0.020 * low, z_mid + half_height * s))
        rings.append((centre, half_x, half_y))
    data.add_loft("head", "head", MAT_BODY, rings,
                  Vector((0.0, -0.030, z_mid - half_height)), Vector((0.0, -0.012, z_mid + half_height)),
                  16, 2.2, Vector(x_axis), Vector(y_axis), front=(2, 6, 50))


def _side_pieces(data, suffix, sign):
    """Arm and leg pieces of one side. sign is +1 for left (+X), -1 for right."""
    marker = MAT_LEFT if sign > 0 else MAT_RIGHT
    y_axis, z_axis = (0, 1, 0), (0, 0, 1)

    def p(x, y, z):
        return (x * sign, y, z)

    # Shoulder and arm, along the X axis.
    _add_tube(data, "clavicle" + suffix, "clavicle" + suffix, MAT_BODY,
              [(p(0.050, 0, 1.462), 0.040, 0.038), (p(0.150, 0, 1.458), 0.050, 0.046)],
              10, 2.2, y_axis, z_axis, 0.020, 0.030)
    _add_ball(data, "shoulder" + suffix, "upperarm" + suffix, p(0.200, 0, 1.440), 0.066, 12, 6)
    _add_tube(data, "upperarm" + suffix, "upperarm" + suffix, MAT_BODY,
              [(p(0.240, 0, 1.44), 0.056, 0.056), (p(0.340, 0, 1.44), 0.054, 0.054), (p(0.450, 0, 1.44), 0.046, 0.046)],
              12, 2.3, y_axis, z_axis, 0.026, 0.024)
    _add_ball(data, "elbow" + suffix, "lowerarm" + suffix, p(0.480, 0, 1.440), 0.047, 10, 5)
    _add_tube(data, "forearm" + suffix, "lowerarm" + suffix, MAT_BODY,
              [(p(0.508, 0, 1.44), 0.050, 0.048), (p(0.585, 0, 1.44), 0.056, 0.052), (p(0.712, 0, 1.44), 0.040, 0.036)],
              12, 2.4, y_axis, z_axis, 0.022, 0.018)
    _add_ball(data, "wrist" + suffix, "hand" + suffix, p(0.740, 0, 1.440), 0.034, 8, 4)
    _add_tube(data, "hand" + suffix, "hand" + suffix, marker,
              [(p(0.768, 0, 1.44), 0.048, 0.019), (p(0.840, 0, 1.44), 0.058, 0.021), (p(0.910, 0, 1.44), 0.044, 0.015)],
              12, 3.0, y_axis, z_axis, 0.012, 0.020)
    # Thumb: a rigid bump on the front edge of the hand, so a twisted forearm shows.
    thumb_a = Vector(p(0.782, -0.044, 1.438))
    thumb_b = Vector(p(0.846, -0.098, 1.436))
    thumb_w = (thumb_b - thumb_a).normalized()
    thumb_u = thumb_w.cross(UP).normalized()
    _add_tube(data, "thumb" + suffix, "hand" + suffix, marker,
              [(thumb_a, 0.019, 0.016), (thumb_b, 0.014, 0.013)],
              8, 2.0, thumb_u, z_axis, 0.012, 0.014)

    # Leg, along the Z axis.
    x_axis = (1, 0, 0)
    _add_ball(data, "hip" + suffix, "thigh" + suffix, p(0.100, 0, 0.930), 0.078, 12, 6)
    _add_tube(data, "thigh" + suffix, "thigh" + suffix, MAT_BODY,
              [(p(0.100, 0, 0.880), 0.082, 0.088), (p(0.100, 0, 0.740), 0.074, 0.080), (p(0.100, 0, 0.545), 0.058, 0.061)],
              14, 2.3, x_axis, y_axis, 0.030, 0.025)
    _add_ball(data, "knee" + suffix, "calf" + suffix, p(0.100, 0, 0.500), 0.059, 10, 5)
    _add_tube(data, "calf" + suffix, "calf" + suffix, MAT_BODY,
              [(p(0.100, 0, 0.462), 0.054, 0.057), (p(0.100, 0.006, 0.370), 0.060, 0.067), (p(0.100, 0, 0.130), 0.040, 0.043)],
              12, 2.3, x_axis, y_axis, 0.022, 0.018)
    _add_ball(data, "ankle" + suffix, "foot" + suffix, p(0.100, 0, 0.090), 0.043, 8, 4)
    # Foot and toe, along the Y axis, flat on the ground (lowest point at z = 0).
    _add_tube(data, "foot" + suffix, "foot" + suffix, MAT_BODY,
              [(p(0.100, 0.045, 0.038), 0.044, 0.038), (p(0.100, -0.020, 0.042), 0.050, 0.042),
               (p(0.100, -0.105, 0.026), 0.053, 0.026)],
              12, 3.2, x_axis, z_axis, 0.022, 0.010)
    _add_tube(data, "toe" + suffix, "ball" + suffix, marker,
              [(p(0.100, -0.130, 0.023), 0.053, 0.023), (p(0.100, -0.188, 0.019), 0.047, 0.019)],
              12, 3.2, x_axis, z_axis, 0.008, 0.022)


def build_mesh_data():
    """Build the mannequin geometry in memory. Returns a _MeshData."""
    data = _MeshData()
    _centre_pieces(data)
    _side_pieces(data, "_l", 1.0)
    _side_pieces(data, "_r", -1.0)
    return data


def _ensure_materials():
    materials = []
    for name in MATERIAL_ORDER:
        colour, roughness = MATERIALS[name]
        material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        material.use_nodes = True
        bsdf = None
        for node in material.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                bsdf = node
                break
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = 0.0
        material.diffuse_color = (colour[0], colour[1], colour[2], 1.0)
        material.roughness = roughness
        materials.append(material)
    return materials


def create_mesh_object(scene, armature_obj=None):
    """Create the mannequin mesh object, skinned rigidly to the armature if given."""
    data = build_mesh_data()
    mesh = bpy.data.meshes.new(MESH_NAME)
    mesh.from_pydata(data.verts, [], data.faces)

    materials = _ensure_materials()
    slot_of = {}
    for material in materials:
        mesh.materials.append(material)
        slot_of[material.name] = len(mesh.materials) - 1
    mesh.polygons.foreach_set("material_index", [slot_of[name] for name in data.mats])
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    # UV map: every piece gets its own square of a simple grid atlas.
    columns = math.ceil(math.sqrt(len(data.pieces)))
    cell = 1.0 / columns
    pad = 0.06 * cell
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        piece_index = data.piece[polygon.index]
        col, row = piece_index % columns, piece_index // columns
        face_uvs = data.uvs[polygon.index]
        for corner, loop_index in enumerate(polygon.loop_indices):
            u, v = face_uvs[corner]
            uv_layer.data[loop_index].uv = (col * cell + pad + u * (cell - 2 * pad),
                                            row * cell + pad + v * (cell - 2 * pad))
    mesh.update()
    mesh.validate()

    obj = bpy.data.objects.new(MESH_NAME, mesh)
    scene.collection.objects.link(obj)

    # Rigid skinning: every vertex belongs to exactly one bone with weight 1.
    by_bone = {}
    for index, bone in enumerate(data.vert_bone):
        by_bone.setdefault(bone, []).append(index)
    for bone in BONE_NAMES:
        if bone in by_bone:
            obj.vertex_groups.new(name=bone).add(by_bone[bone], 1.0, 'REPLACE')
    if armature_obj is not None:
        modifier = obj.modifiers.new("Armature", 'ARMATURE')
        modifier.object = armature_obj
        modifier.use_vertex_groups = True
        modifier.use_bone_envelopes = False
        obj.parent = armature_obj
    obj["pipeline_note"] = "Placeholder mannequin for pipeline tests. Not a game character."
    return obj


# ---------------------------------------------------------------------------
# Skeleton building
# ---------------------------------------------------------------------------

def create_armature_object(scene):
    """Create the test skeleton as an armature object named exactly 'Armature'."""
    armature = bpy.data.armatures.new(ARMATURE_DATA_NAME)
    obj = bpy.data.objects.new(rules.ARMATURE_NAME, armature)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    edit_bones = armature.edit_bones
    for name, parent, head, tail, roll_rule in bone_table():
        bone = edit_bones.new(name)
        bone.head = head
        bone.tail = tail
        if roll_rule == "identity":
            bone.roll = 0.0
        elif roll_rule == "front":
            bone.align_roll(FRONT)
        elif roll_rule == "up":
            bone.align_roll(UP)
        else:
            raise ValueError("Unknown roll rule %r" % roll_rule)
        bone.use_deform = True
        if parent is not None:
            bone.parent = edit_bones[parent]
            bone.use_connect = (Vector(head) - bone.parent.tail).length < 1e-6 and parent != "root"
    bpy.ops.object.mode_set(mode='OBJECT')
    armature.display_type = 'OCTAHEDRAL'
    obj.show_in_front = True
    obj["pipeline_note"] = ("TEST SKELETON for the export pipeline. Not the game's skeleton: "
                            "the team has not chosen between Epic's skeleton and an own one.")
    return obj


# ---------------------------------------------------------------------------
# Posing and keying
# ---------------------------------------------------------------------------

_AXES = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


def turns_to_quaternion(turns):
    """Combine [(axis letter, degrees)] into one rotation.

    The turns are applied one after the other, each about the bone's own axis
    after the turns before it, the way an animator would rotate in Local space.
    """
    result = Quaternion()
    for axis, degrees in turns:
        result = result @ Quaternion(_AXES[axis], math.radians(degrees))
    return result


def _key_rotation(pose_bone, quaternion, frame):
    pose_bone.rotation_mode = 'QUATERNION'
    pose_bone.rotation_quaternion = quaternion
    pose_bone.keyframe_insert("rotation_quaternion", frame=frame, group=pose_bone.name)


def _key_location(pose_bone, location, frame):
    pose_bone.location = location
    pose_bone.keyframe_insert("location", frame=frame, group=pose_bone.name)


def _set_interpolation(action, mode):
    for channelbag in iter_channelbags(action):
        for fcurve in channelbag.fcurves:
            for point in fcurve.keyframe_points:
                point.interpolation = mode
            fcurve.update()


def _reset_pose(arm_obj):
    for pose_bone in arm_obj.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'
        pose_bone.location = (0.0, 0.0, 0.0)
        pose_bone.rotation_quaternion = Quaternion()
        pose_bone.scale = (1.0, 1.0, 1.0)


def _new_clip(arm_obj, name):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    assign_action(arm_obj, action)
    _reset_pose(arm_obj)
    return action


def create_root_motion_clip(arm_obj):
    """One second: the root bone travels exactly 300 cm straight ahead, at constant speed."""
    action = _new_clip(arm_obj, CLIP_ROOT_MOTION)
    start, end = ROOT_MOTION_FRAMES
    for pose_bone in arm_obj.pose.bones:
        for frame in (start, end):
            _key_rotation(pose_bone, Quaternion(), frame)
            # Location too, so no channel is left to whatever pose the file was last showing.
            _key_location(pose_bone, (0.0, 0.0, 0.0), frame)
    root = arm_obj.pose.bones[rules.ROOT_BONE]
    # The root bone has the armature's own axes, so its location is in world axes.
    _key_location(root, (0.0, 0.0, 0.0), start)
    _key_location(root, tuple(FRONT * ROOT_MOTION_DISTANCE_M), end)
    _set_interpolation(action, 'LINEAR')
    _finish_clip(arm_obj, action, start, end)
    return action


def create_limb_sweep_clip(arm_obj):
    """Each major joint turns through a known angle and returns to rest, one beat at a time."""
    action = _new_clip(arm_obj, CLIP_LIMB_SWEEP)
    first, last = LIMB_SWEEP_FRAMES
    for pose_bone in arm_obj.pose.bones:
        for frame in (first, last):
            _key_rotation(pose_bone, Quaternion(), frame)
            _key_location(pose_bone, (0.0, 0.0, 0.0), frame)
    for (label, start, peak, end), beat in zip(sweep_frames(), SWEEP_BEATS):
        for bone_name, axis, degrees in beat[2]:
            pose_bone = arm_obj.pose.bones[bone_name]
            _key_rotation(pose_bone, Quaternion(), start)
            _key_rotation(pose_bone, turns_to_quaternion([(axis, degrees)]), peak)
            _key_rotation(pose_bone, Quaternion(), end)
    _set_interpolation(action, 'LINEAR')
    _finish_clip(arm_obj, action, first, last)
    return action


# The neutral ready pose, as turns from the rest pose (degrees, local axes,
# applied in the order written). Symmetric on purpose: it implies no handedness
# and no fighting style. Right-side values are derived by mirroring.
_READY_LEFT = {
    "thigh_l": [("Z", 9), ("X", 22)],
    "calf_l": [("X", -34)],
    "clavicle_l": [("Z", -4)],
    "upperarm_l": [("Z", -72), ("X", 12), ("Y", 22)],
    "lowerarm_l": [("X", 112)],
    "hand_l": [("X", 6)],
}
_READY_CENTRE = {
    "spine_01": [("X", 6)],
    "spine_02": [("X", 5)],
    "spine_03": [("X", 5)],
    "neck_01": [("X", -7)],
    "head": [("X", -7)],
}
# What changes at the middle of the idle loop: a slow breath in the upper body.
_BREATH_LEFT = {
    "clavicle_l": [("Z", 2.5)],
    "upperarm_l": [("Z", -1.5)],
    "lowerarm_l": [("X", 3)],
}
_BREATH_CENTRE = {
    "spine_02": [("X", -1.8)],
    "spine_03": [("X", -2.2)],
    "head": [("X", 2.0)],
}
_FOOT_TOE_OUT_DEG = 9.0


def _mirror_turns(turns):
    """Mirror local turns to the other side: turns about Y and Z change sign."""
    return [(axis, degrees if axis == "X" else -degrees) for axis, degrees in turns]


def _full_pose(left, centre):
    pose = {}
    for name, turns in centre.items():
        pose[name] = list(turns)
    for name, turns in left.items():
        pose[name] = list(turns)
        pose[name[:-2] + "_r"] = _mirror_turns(turns)
    return pose


def _apply_ready_pose(arm_obj, extra=None):
    """Pose the armature in the ready pose (plus optional extra turns). Feet stay planted."""
    _reset_pose(arm_obj)
    pose = _full_pose(_READY_LEFT, _READY_CENTRE)
    extra_pose = _full_pose(*extra) if extra else {}
    bones = arm_obj.pose.bones
    for name in BONE_NAMES:
        turns = pose.get(name, []) + extra_pose.get(name, [])
        bones[name].rotation_quaternion = turns_to_quaternion(turns)
    bpy.context.view_layer.update()

    # Lower the pelvis until the ankles are back at their rest height, and
    # centre it over the feet, so bent knees do not lift the feet off the ground.
    rest_ankle = arm_obj.data.bones["foot_l"].head_local
    ankle_l = bones["foot_l"].head.copy()
    ankle_r = bones["foot_r"].head.copy()
    mid = 0.5 * (ankle_l + ankle_r)
    offset = Vector((0.0 - mid.x, rest_ankle.y - mid.y, rest_ankle.z - mid.z))
    pelvis = bones["pelvis"]
    pelvis.location = arm_obj.data.bones["pelvis"].matrix_local.to_3x3().inverted() @ offset
    bpy.context.view_layer.update()

    # Turn each foot back to flat on the ground, toes slightly out.
    for suffix, sign in (("_l", 1.0), ("_r", -1.0)):
        foot = bones["foot" + suffix]
        rest = arm_obj.data.bones["foot" + suffix].matrix_local.to_3x3()
        wanted = Matrix.Rotation(math.radians(_FOOT_TOE_OUT_DEG * sign), 3, 'Z') @ rest
        parent_pose = foot.parent.matrix.to_3x3()
        parent_rest = arm_obj.data.bones[foot.parent.name].matrix_local.to_3x3()
        local_rest = parent_rest.inverted() @ rest
        basis = (parent_pose @ local_rest).inverted() @ wanted
        foot.rotation_quaternion = basis.to_quaternion()
    bpy.context.view_layer.update()


def create_ready_idle_clip(arm_obj):
    """Two-second loop in a neutral ready pose with a slow breath."""
    action = _new_clip(arm_obj, CLIP_READY_IDLE)
    start, end = READY_IDLE_FRAMES
    middle = (start + end) // 2
    for frame, extra in ((start, None), (middle, (_BREATH_LEFT, _BREATH_CENTRE)), (end, None)):
        _apply_ready_pose(arm_obj, extra)
        for pose_bone in arm_obj.pose.bones:
            pose_bone.keyframe_insert("rotation_quaternion", frame=frame, group=pose_bone.name)
            pose_bone.keyframe_insert("location", frame=frame, group=pose_bone.name)
    _set_interpolation(action, 'BEZIER')
    _finish_clip(arm_obj, action, start, end)
    return action


def _finish_clip(arm_obj, action, start, end):
    action.use_frame_range = True
    action.frame_start = start
    action.frame_end = end
    _reset_pose(arm_obj)


def create_test_clips(arm_obj):
    """Create the three test clips. Returns them in export order."""
    clips = [create_root_motion_clip(arm_obj), create_limb_sweep_clip(arm_obj), create_ready_idle_clip(arm_obj)]
    return clips


def build_scene():
    """Build the whole mannequin scene from an empty file.

    Returns (scene, armature object, mesh object, [actions]). The frame rate
    is set first, before any key exists.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = CHARACTER
    scene.render.fps = FPS            # rule: frame rate before the first key
    scene.render.fps_base = 1.0
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = rules.UNIT_SCALE_METRES
    scene.unit_settings.length_unit = 'METERS'

    arm_obj = create_armature_object(scene)
    mesh_obj = create_mesh_object(scene, arm_obj)
    clips = create_test_clips(arm_obj)

    # Leave the file showing the idle.
    idle = clips[-1]
    assign_action(arm_obj, idle)
    scene.frame_start, scene.frame_end = READY_IDLE_FRAMES
    scene.frame_set(READY_IDLE_FRAMES[0])
    return scene, arm_obj, mesh_obj, clips
