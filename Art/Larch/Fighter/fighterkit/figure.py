"""Everything the garments are cut from: the body, the smooth 'tights' surface over it, weights, limb axes."""

import numpy as np

from . import body as bodies, rig as rigging
from .mesh import Mesh, as_faces
from .near import Surface


class Figure:
    def __init__(self):
        self.body = bodies.build()
        self.rig = rigging.build(self.body)
        self.neighbours = rigging.neighbour_table(self.body.faces, len(self.body.verts))
        self.weights = rigging.base_weights(self.rig, len(self.body.verts), self.neighbours)
        self.all = Mesh(self.body.verts, as_faces(self.body.faces), weights=self.weights,
                        uv=self._base_uv(), data={"origin": np.arange(len(self.body.verts), dtype=float)})
        self.skin = self.group("body")
        self.tights = self.group("helper-tights")
        self.skin_surface = Surface(self.skin)
        self.tights_surface = Surface(self.tights)
        r = self.rig
        self.limb = {}
        for s in "lr":
            self.limb["arm_" + s] = (r.head("upperarm_" + s), r.head("lowerarm_" + s))
            self.limb["forearm_" + s] = (r.head("lowerarm_" + s), r.head("hand_" + s))
            self.limb["thigh_" + s] = (r.head("thigh_" + s), r.head("calf_" + s))
            self.limb["calf_" + s] = (r.head("calf_" + s), r.head("foot_" + s))

    def _base_uv(self):
        obj = self.body.obj
        out = np.zeros((len(obj.faces), 4, 2))
        for i, corners in enumerate(obj.face_uvs):
            out[i, :len(corners)] = obj.uvs[list(corners)]
        return out

    def group(self, *names):
        mask = np.zeros(len(self.all.f), dtype=bool)
        mask[self.body.obj.group_faces(*names)] = True
        return self.all.keep_faces(mask)

    def along(self, limb, points):
        """How far along a limb each point lies (0 at its start, 1 at its end) and how far from its axis."""
        a, b = self.limb[limb]
        axis = b - a
        length = np.linalg.norm(axis)
        axis = axis / length
        t = (points - a) @ axis
        radial = np.linalg.norm(points - a - t[:, None] * axis, axis=1)
        return t / length, radial

    def limb_frame(self, limb):
        """origin, direction, two side axes (first one: outwards from the body / to the front), length."""
        a, b = self.limb[limb]
        y = b - a
        length = np.linalg.norm(y)
        y = y / length
        front = np.array([0.0, -1.0, 0.0])
        z = front - y * np.dot(front, y)
        z /= np.linalg.norm(z)
        x = np.cross(y, z)
        return a, y, x, z, length

    def arm_share(self, weights):
        """0 on the trunk, 1 on the arms, from skin weights."""
        columns = [i for i, n in enumerate(self.rig.names) if n.startswith(("upperarm", "lowerarm", "hand"))]
        return weights[:, columns].sum(axis=1)

    def padded(self, layers, reach=0.09, extra=0.002):
        """The tights surface swollen until it holds the given garments: a closed, smooth body for the next layer."""
        m = self.tights.copy()
        n = m.normals()
        far = np.zeros(len(m.v))
        for layer in layers:
            surface = Surface(layer)
            hits, ok, _ = surface.ray(m.v + n * reach, -n, reach)
            far = np.maximum(far, np.where(ok, ((hits - m.v) * n).sum(1), 0))
        edges, degree = m.neighbours()
        for _ in range(2):                          # the highest neighbour counts, then even out
            top = far.copy()
            np.maximum.at(top, edges[:, 0], far[edges[:, 1]] * 0.92)
            np.maximum.at(top, edges[:, 1], far[edges[:, 0]] * 0.92)
            far = top
        m.v = m.v + n * (far + extra)[:, None]
        # cloth spans the seat, it does not follow it
        z, x, y = m.v[:, 2], np.abs(m.v[:, 0]), m.v[:, 1]
        for low, high in ((0.80, 1.06),):
            seat = (z > low) & (z < high) & (x < 0.11) & (y > 0.0)
            for i in np.nonzero(seat)[0]:
                near = (np.abs(z - z[i]) < 0.022) & (y > 0) & (x < 0.17)
                level = y[near].max() - 0.8 * x[i] ** 2
                fade = shaped(z[i], low, low + 0.05)
                m.v[i, 1] = max(y[i], y[i] * (1 - fade) + level * fade)
        m.smooth(2, 0.35)
        return m

    def body_weights(self, points, surface=None):
        """Weights for clothing vertices, read from the smooth body surface under them."""
        surface = surface or self.tights_surface
        return surface.sample(surface.mesh.w, points)


def shaped(value, x0, x1):
    """0 below x0, 1 above x1, smooth between."""
    t = np.clip((np.asarray(value, dtype=float) - x0) / (x1 - x0), 0, 1)
    return t * t * (3 - 2 * t)


def table(x, points):
    """Smooth interpolation through (x, value) pairs."""
    points = np.asarray(points, dtype=float)
    x = np.asarray(x, dtype=float)
    i = np.clip(np.searchsorted(points[:, 0], x) - 1, 0, len(points) - 2)
    x0, x1 = points[i, 0], points[i + 1, 0]
    t = np.clip((x - x0) / (x1 - x0), 0, 1)
    t = t * t * (3 - 2 * t)
    return points[i, 1] * (1 - t) + points[i + 1, 1] * t
