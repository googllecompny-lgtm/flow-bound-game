"""The fighter's body: MakeHuman's base mesh plus a fixed mix of its CC0 targets, 182 cm tall.

The recipe below is the only place where the body's proportions are decided. The three
ethnicity targets have equal weights, so none is used alone.
"""

import numpy as np

from . import mh

HEIGHT = 1.82          # standing in boots
SOLE = 0.022           # thickness of the boot soles under the bare foot, the same for both outfits

# --- macro targets -----------------------------------------------------------------------
GENDERS = {"male": 0.80, "female": 0.20}
ETHNIC = {"african": 1 / 3, "asian": 1 / 3, "caucasian": 1 / 3}
MUSCLE = {"averagemuscle": 0.35, "maxmuscle": 0.65}          # strong
WEIGHT = {"averageweight": 0.62, "minweight": 0.38}          # and lean
IDEAL = 0.55                                                 # share of the "ideal proportions" targets
TALL = 0.20                                                  # a little leg length; the size is scaled afterwards

# --- small corrections, (target, amount) ---------------------------------------------------
DETAILS = [
    ("torso/torso-vshape-incr", 0.15),
    ("torso/torso-muscle-dorsi-incr", 0.15),
    ("breast/female-young-averagemuscle-minweight-mincup-averagefirmness", 0.30),
    ("armslegs/{s}-lowerarm-muscle-incr", 0.35),
    ("armslegs/{s}-upperarm-shoulder-muscle-incr", 0.20),
    ("armslegs/{s}-hand-scale-incr", 0.10),
    ("neck/neck-scale-horiz-incr", 0.10),
    ("head/head-scale-depth-incr", 0.26),
    ("head/head-scale-horiz-incr", 0.24),
    ("head/head-scale-vert-incr", 0.16),
    ("head/head-fat-decr", 0.35),
    ("cheek/{s}-cheek-bones-incr", 0.35),
    ("cheek/{s}-cheek-volume-decr", 0.25),
    ("nose/nose-scale-horiz-decr", 0.15),
    ("nose/nose-hump-incr", 0.12),
    ("chin/chin-bones-incr", 0.20),
    ("eyebrows/eyebrows-trans-down", 0.10),
    ("eyes/{s}-eye-height2-incr", 0.35),
    ("eyes/{s}-eye-scale-incr", 0.06),
]


class Body:
    """verts in metres (Blender axes), faces and groups of the whole base mesh, helpers included."""

    def __init__(self, obj, verts_mh):
        self.obj = obj
        self.verts_mh = verts_mh
        points = mh.to_blender(verts_mh)
        skin = obj.group_verts("body")
        low, high = points[skin, 2].min(), points[skin, 2].max()
        self.scale = (HEIGHT - SOLE) / (high - low)
        self.floor = low
        points = points * self.scale
        points[:, 2] += SOLE - low * self.scale
        self.shift_y = 0.0
        self.verts = points
        self.faces = obj.faces

    def place(self, verts_mh):
        """Any other points given in MakeHuman's space, put into this body's space."""
        points = mh.to_blender(verts_mh) * self.scale
        points[..., 2] += SOLE - self.floor * self.scale
        points[..., 1] += self.shift_y
        return points


def _add(verts, relative, amount, count):
    for side in ("l", "r") if "{s}" in relative else ("",):
        verts += mh.load_target(relative.format(s=side), count) * amount


def build():
    obj = mh.load_base()
    verts = obj.verts_mh.copy()
    count = len(verts)
    for gender, g in GENDERS.items():
        for ethnic, e in ETHNIC.items():
            _add(verts, "macrodetails/%s-%s-young" % (ethnic, gender), g * e, count)
        for muscle, m in MUSCLE.items():
            for weight, w in WEIGHT.items():
                share = g * m * w
                _add(verts, "macrodetails/universal-%s-young-%s-%s" % (gender, muscle, weight), share, count)
                _add(verts, "macrodetails/height/%s-young-%s-%s-maxheight" % (gender, muscle, weight),
                     share * TALL, count)
                _add(verts, "macrodetails/proportions/%s-young-%s-%s-idealproportions" % (gender, muscle, weight),
                     share * IDEAL, count)
    for relative, amount in DETAILS:
        _add(verts, relative, amount, count)
    body = Body(obj, verts)
    # Stand over the origin: the middle of the ankles is at y = 0.
    ankle = np.concatenate([obj.group_verts("joint-l-ankle"), obj.group_verts("joint-r-ankle")])
    body.shift_y = -body.verts[ankle, 1].mean() - 0.02
    body.verts[:, 1] += body.shift_y
    # The base mesh is symmetric; force exact symmetry about x = 0.
    body.verts[:, 0] -= (body.verts[obj.group_verts("body"), 0].min() + body.verts[obj.group_verts("body"), 0].max()) / 2
    return body


def joint_position(body, skeleton, name):
    return body.verts[np.array(skeleton["joints"][name])].mean(axis=0)
