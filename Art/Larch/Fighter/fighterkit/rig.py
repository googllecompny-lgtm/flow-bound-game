"""The game skeleton: names as on Epic's older mannequin, joints from the MakeHuman joints, plus cloth bones.

One skeleton serves both outfits. Every bone is described by its head, its tail and the
direction its local Z axis should face; its rest matrix follows from those three.

Roll rule (the same as docs/art/rig-export-pipeline.md): local Z faces the character's front
(up for feet and toes). Fingers and hands: local Z faces the palm, so a positive turn about
local X closes the hand on both sides. Coat and sash: local Z faces away
from the body; the cloths on the back (cape, scarf): local Z faces the front.
"""

import bpy
import numpy as np

from . import mh
from .body import joint_position

FRONT = np.array([0.0, -1.0, 0.0])
UP = np.array([0.0, 0.0, 1.0])

FINGERS = {"thumb": 1, "index": 2, "middle": 3, "ring": 4, "pinky": 5}

# Cloth chains: name -> (parent bone, points from top to bottom, outward direction). Left side or middle only;
# names with {s} are mirrored. Metres, in the rest pose.
COAT = {
    "coat_front_{s}": [(0.115, -0.150, 0.985), (0.140, -0.172, 0.800), (0.162, -0.186, 0.615), (0.180, -0.196, 0.440)],
    "coat_side_{s}": [(0.212, -0.010, 0.985), (0.250, -0.012, 0.800), (0.283, -0.012, 0.615), (0.312, -0.012, 0.440)],
    "coat_back_{s}": [(0.098, 0.128, 0.985), (0.115, 0.158, 0.800), (0.128, 0.180, 0.615), (0.140, 0.198, 0.440)],
}
CHAINS = {
    # Outfit A: the two ends of the side-colour sash (left hip and left back), and the end of the scarf.
    "sash_front": ("pelvis", [(0.186, -0.108, 1.030), (0.228, -0.136, 0.880), (0.250, -0.150, 0.730), (0.268, -0.160, 0.580)],
                   (0.85, -0.5, 0.0)),
    "sash_back": ("pelvis", [(0.150, 0.110, 1.030), (0.170, 0.158, 0.870), (0.182, 0.186, 0.710), (0.190, 0.204, 0.540)],
                  (0.45, 0.9, 0.0)),
    "scarf": ("spine_03", [(-0.050, 0.110, 1.500), (-0.066, 0.152, 1.390), (-0.078, 0.160, 1.270), (-0.088, 0.158, 1.150)],
              (0.0, -1.0, 0.0)),
    # Outfit B: the strip of cloth that hangs from the left shoulder, outer and inner edge.
    "cape_outer": ("spine_03", [(0.196, 0.082, 1.440), (0.232, 0.118, 1.240), (0.240, 0.150, 1.030), (0.244, 0.165, 0.820),
                                (0.246, 0.176, 0.620)], (0.0, -1.0, 0.0)),
    "cape_inner": ("spine_03", [(0.018, 0.108, 1.440), (0.040, 0.143, 1.240), (0.050, 0.165, 1.030), (0.058, 0.180, 0.820),
                                (0.064, 0.190, 0.620)], (0.0, -1.0, 0.0)),
}


class Rig:
    """names in order (parents first), parent index, rest matrices (n,4,4) in armature space, lengths."""

    def __init__(self):
        self.names, self.parents, self.heads, self.tails, self.zdirs = [], [], [], [], []

    def add(self, name, parent, head, tail, zdir):
        self.names.append(name)
        self.parents.append(parent)
        self.heads.append(np.array(head, dtype=float))
        self.tails.append(np.array(tail, dtype=float))
        self.zdirs.append(np.array(zdir, dtype=float))

    def finish(self):
        self.index = {name: i for i, name in enumerate(self.names)}
        self.parent_index = np.array([-1 if p is None else self.index[p] for p in self.parents])
        count = len(self.names)
        self.rest = np.zeros((count, 4, 4))
        self.length = np.zeros(count)
        for i in range(count):
            y = self.tails[i] - self.heads[i]
            self.length[i] = np.linalg.norm(y)
            y = y / self.length[i]
            z = self.zdirs[i] - y * np.dot(self.zdirs[i], y)
            z /= np.linalg.norm(z)
            x = np.cross(y, z)
            self.rest[i, :3, 0], self.rest[i, :3, 1], self.rest[i, :3, 2] = x, y, z
            self.rest[i, :3, 3] = self.heads[i]
            self.rest[i, 3, 3] = 1.0
        self.rest_inv = np.linalg.inv(self.rest)
        self.local_rest = self.rest.copy()
        for i, p in enumerate(self.parent_index):
            if p >= 0:
                self.local_rest[i] = self.rest_inv[p] @ self.rest[i]
        return self

    def head(self, name):
        return self.heads[self.index[name]]


def cloth_chains():
    """[(name, parent, points, outward)] with both sides written out."""
    out = []
    for name, points in COAT.items():
        for side, sign in (("l", 1), ("r", -1)):
            mirrored = [(x * sign, y, z) for x, y, z in points]
            outward = np.array(mirrored[0]) * (1, 1, 0) if "side" not in name else np.array((sign, 0.0, 0.0))
            out.append((name.format(s=side), "pelvis", mirrored, outward))
    for name, (parent, points, outward) in CHAINS.items():
        out.append((name, parent, points, outward))
    return out


def build(body):
    skeleton = mh.load_skeleton()

    def joint(name):
        return joint_position(body, skeleton, name)

    rig = Rig()
    rig.add("root", None, (0, 0, 0), (0, 0.25, 0), UP)
    hip_y = joint("upperleg01.L____head")[1]
    chain = [np.array(p) for p in (
        (0, hip_y, 1.000),
        (0, joint("spine04____head")[1] * 0.6, 1.075),
        (0, joint("spine03____tail")[1] * 0.9, 1.190),
        (0, joint("spine02____tail")[1] * 0.8, 1.325),
        (0, joint("neck01____head")[1] + 0.012, joint("neck01____head")[2] - 0.020),
        (0, joint("head____head")[1] + 0.010, joint("head____head")[2] - 0.010),
        (0, joint("head____head")[1] + 0.010, 1.820))]
    for i, (name, parent) in enumerate((("pelvis", "root"), ("spine_01", "pelvis"), ("spine_02", "spine_01"),
                                        ("spine_03", "spine_02"), ("neck_01", "spine_03"), ("head", "neck_01"))):
        rig.add(name, parent, chain[i], chain[i + 1], FRONT)

    for side, sign in (("l", 1.0), ("r", -1.0)):
        flip = np.array([sign, 1.0, 1.0])

        def left(name):
            return joint(name) * flip

        shoulder, elbow, wrist = left("upperarm01.L____head"), left("lowerarm01.L____head"), left("wrist.L____head")
        rig.add("clavicle_" + side, "spine_03", left("clavicle.L____head"), shoulder, FRONT)
        rig.add("upperarm_" + side, "clavicle_" + side, shoulder, elbow, FRONT)
        rig.add("upperarm_twist_01_" + side, "upperarm_" + side, shoulder, shoulder + (elbow - shoulder) * 0.45, FRONT)
        rig.add("lowerarm_" + side, "upperarm_" + side, elbow, wrist, FRONT)
        rig.add("lowerarm_twist_01_" + side, "lowerarm_" + side, elbow + (wrist - elbow) * 0.55, wrist, FRONT)
        # The palm: from the finger roots, the side the thumb and the curled fingers are on.
        index, pinky, middle = left("finger2-1.L____head"), left("finger5-1.L____head"), left("finger3-1.L____head")
        palm = np.cross(index - wrist, pinky - wrist) * sign
        palm /= np.linalg.norm(palm)
        curl = left("finger3-3.L____tail") - middle
        if np.dot(palm, curl - (middle - wrist) * np.dot(curl, middle - wrist) / np.dot(middle - wrist, middle - wrist)) < 0:
            palm = -palm
        rig.add("hand_" + side, "lowerarm_" + side, wrist, middle, palm)
        for finger, number in FINGERS.items():
            points = [left("finger%d-%d.L____head" % (number, k)) for k in (1, 2, 3)]
            points.append(left("finger%d-3.L____tail" % number))
            if finger == "thumb":
                # The thumb closes across the palm, towards the middle finger's root.
                z = (middle + pinky) / 2 - points[1] + palm * 0.02
            else:
                z = palm
            for k in range(3):
                parent = "hand_" + side if k == 0 else "%s_%02d_%s" % (finger, k, side)
                rig.add("%s_%02d_%s" % (finger, k + 1, side), parent, points[k], points[k + 1], z)
        hip, knee, ankle = left("upperleg01.L____head"), left("lowerleg01.L____head"), left("foot.L____head")
        ball = (left("toe1-1.L____head") + left("toe2-1.L____head") + left("toe3-1.L____head")) / 3
        toe = (left("toe1-2.L____tail") + left("toe2-3.L____tail") + left("toe3-3.L____tail")) / 3
        rig.add("thigh_" + side, "pelvis", hip, knee, FRONT)
        rig.add("thigh_twist_01_" + side, "thigh_" + side, hip, hip + (knee - hip) * 0.4, FRONT)
        rig.add("calf_" + side, "thigh_" + side, knee, ankle, FRONT)
        rig.add("foot_" + side, "calf_" + side, ankle, ball, UP)
        rig.add("ball_" + side, "foot_" + side, ball, np.array([toe[0], toe[1], ball[2] - 0.006]), UP)

    for name, parent, points, outward in cloth_chains():
        for k in range(len(points) - 1):
            rig.add("%s_%02d" % (name, k + 1) if name[-2:] not in ("_l", "_r") else "%s_%02d%s" % (name[:-2], k + 1, name[-2:]),
                    parent if k == 0 else rig.names[-1], points[k], points[k + 1], outward)
    return rig.finish()


# ---------------------------------------------------------------------------
# Weights
# ---------------------------------------------------------------------------

def _weight_map():
    """MakeHuman bone -> [(our bone, share)]."""
    table = {
        "root": [("pelvis", 1)], "spine05": [("pelvis", 0.6), ("spine_01", 0.4)], "spine04": [("spine_01", 1)],
        "spine03": [("spine_01", 0.35), ("spine_02", 0.65)], "spine02": [("spine_02", 0.6), ("spine_03", 0.4)],
        "spine01": [("spine_03", 1)], "neck01": [("spine_03", 0.25), ("neck_01", 0.75)], "neck02": [("neck_01", 1)],
        "neck03": [("neck_01", 0.55), ("head", 0.45)],
    }
    for m, s in (("L", "l"), ("R", "r")):
        table.update({
            "pelvis." + m: [("pelvis", 1)], "breast." + m: [("spine_03", 0.8), ("spine_02", 0.2)],
            "clavicle." + m: [("clavicle_" + s, 0.7), ("spine_03", 0.3)],
            "shoulder01." + m: [("clavicle_" + s, 0.75), ("upperarm_twist_01_" + s, 0.25)],
            "upperarm01." + m: [("upperarm_twist_01_" + s, 1)], "upperarm02." + m: [("upperarm_" + s, 1)],
            "lowerarm01." + m: [("lowerarm_" + s, 1)], "lowerarm02." + m: [("lowerarm_twist_01_" + s, 1)],
            "wrist." + m: [("hand_" + s, 1)],
            "upperleg01." + m: [("thigh_twist_01_" + s, 1)], "upperleg02." + m: [("thigh_" + s, 1)],
            "lowerleg01." + m: [("calf_" + s, 1)], "lowerleg02." + m: [("calf_" + s, 1)], "foot." + m: [("foot_" + s, 1)],
        })
        for k in range(1, 5):
            table["metacarpal%d.%s" % (k, m)] = [("hand_" + s, 1)]
        for finger, number in FINGERS.items():
            for k in (1, 2, 3):
                table["finger%d-%d.%s" % (number, k, m)] = [("%s_%02d_%s" % (finger, k, s), 1)]
        for toe in range(1, 6):
            for k in (1, 2, 3):
                table["toe%d-%d.%s" % (toe, k, m)] = [("ball_" + s, 1)]
    return table


def base_weights(rig, count, neighbours):
    """Weights of every vertex of the base mesh for this rig, dense (count, bones), smoothed and normalised."""
    table = _weight_map()
    out = np.zeros((count, len(rig.names)))
    for bone, pairs in mh.load_weights().items():
        if not pairs:
            continue
        pairs = np.array(pairs)
        index = pairs[:, 0].astype(int)
        for name, share in table.get(bone, [("head", 1)]):       # every other bone is in the face
            np.add.at(out[:, rig.index[name]], index, pairs[:, 1] * share)
    out /= np.maximum(out.sum(axis=1, keepdims=True), 1e-9)
    return smooth_weights(out, neighbours, 3, 0.5)


def neighbour_table(faces, count):
    """(edges, degree) for fast averaging over the edges of a mesh."""
    edges = set()
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            edges.add((min(a, b), max(a, b)))
    edges = np.array(sorted(edges), dtype=int)
    degree = np.bincount(edges.ravel(), minlength=count).astype(float)
    return edges, np.maximum(degree, 1.0)


def edge_average(values, neighbours):
    edges, degree = neighbours
    total = np.zeros_like(values)
    np.add.at(total, edges[:, 0], values[edges[:, 1]])
    np.add.at(total, edges[:, 1], values[edges[:, 0]])
    return total / (degree[:, None] if values.ndim > 1 else degree)


def smooth_weights(weights, neighbours, rounds, amount):
    isolated = np.bincount(neighbours[0].ravel(), minlength=len(weights)) == 0
    for _ in range(rounds):
        mean = edge_average(weights, neighbours)
        mean[isolated] = weights[isolated]
        weights = weights * (1 - amount) + mean * amount
    return weights / np.maximum(weights.sum(axis=1, keepdims=True), 1e-9)


def limit_weights(weights, most=4, floor=0.01):
    """Keep the strongest influences, drop crumbs, normalise."""
    weights = weights.copy()
    order = np.argsort(-weights, axis=1)
    np.put_along_axis(weights, order[:, most:], 0.0, axis=1)
    weights[weights < floor] = 0.0
    return weights / np.maximum(weights.sum(axis=1, keepdims=True), 1e-9)


# ---------------------------------------------------------------------------
# Blender
# ---------------------------------------------------------------------------

def make_armature(rig, name="Fighter_Rig", scene=None):
    scene = scene or bpy.context.scene
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    from mathutils import Matrix
    for i, bone_name in enumerate(rig.names):
        bone = data.edit_bones.new(bone_name)
        bone.head = (0, 0, 0)
        bone.tail = (0, rig.length[i], 0)
        bone.matrix = Matrix(rig.rest[i].tolist())
        bone.use_deform = True
        if rig.parents[i]:
            bone.parent = data.edit_bones[rig.parents[i]]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pose_bone in obj.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'
    return obj


def add_weights(obj, rig, weights):
    """Vertex groups in the rig's bone order, only where needed."""
    for i, name in enumerate(rig.names):
        rows = np.nonzero(weights[:, i] > 0)[0]
        if len(rows) == 0:
            continue
        group = obj.vertex_groups.new(name=name)
        values = weights[rows, i]
        rounded = np.round(values, 4)
        for value in np.unique(rounded):
            group.add([int(r) for r in rows[rounded == value]], float(value), 'REPLACE')


def bind(obj, armature):
    modifier = obj.modifiers.new("Armature", 'ARMATURE')
    modifier.object = armature
    obj.parent = armature


# ---------------------------------------------------------------------------
# Skinning in numpy, for tests and simulations
# ---------------------------------------------------------------------------

def skin(verts, weights, rig, pose):
    """Linear blend skinning. pose: (bones,4,4) armature-space matrices. The same result Unreal gives."""
    deform = pose @ rig.rest_inv
    flat = weights @ deform.reshape(len(deform), 16)
    matrices = flat.reshape(-1, 4, 4)
    return np.einsum("nij,nj->ni", matrices[:, :3, :3], verts) + matrices[:, :3, 3]
