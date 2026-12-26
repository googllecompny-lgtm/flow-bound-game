"""Nearest points and rays against a triangle mesh, and the transfer of weights that builds on them."""

import numpy as np
from mathutils.bvhtree import BVHTree


class Surface:
    def __init__(self, mesh):
        self.mesh = mesh
        self.tris, self.source, self.corners = mesh.triangles()
        self.tree = BVHTree.FromPolygons(mesh.v.tolist(), self.tris.tolist(), all_triangles=True)
        normal = np.cross(mesh.v[self.tris[:, 1]] - mesh.v[self.tris[:, 0]], mesh.v[self.tris[:, 2]] - mesh.v[self.tris[:, 0]])
        self.tri_normal = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-15)
        self.vertex_normal = mesh.normals()

    def nearest(self, points):
        """(positions, triangle numbers, distances)."""
        points = np.asarray(points, dtype=float)
        where = np.zeros_like(points)
        tri = np.zeros(len(points), dtype=int)
        distance = np.zeros(len(points))
        find = self.tree.find_nearest
        for i, p in enumerate(points.tolist()):
            loc, _n, index, d = find(p)
            where[i] = loc
            tri[i] = index
            distance[i] = d
        return where, tri, distance

    def bary(self, where, tri):
        a, b, c = (self.mesh.v[self.tris[tri, k]] for k in range(3))
        v0, v1, v2 = b - a, c - a, where - a
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        det = np.maximum(d00 * d11 - d01 * d01, 1e-18)
        v = np.clip((d11 * d20 - d01 * d21) / det, 0, 1)
        w = np.clip((d00 * d21 - d01 * d20) / det, 0, 1)
        u = np.clip(1 - v - w, 0, 1)
        total = u + v + w
        return np.stack([u, v, w], axis=1) / total[:, None]

    def sample(self, values, points=None, where=None, tri=None):
        """Values given per vertex of this surface, read at the nearest points."""
        if where is None:
            where, tri, _ = self.nearest(points)
        weights = self.bary(where, tri)
        picked = values[self.tris[tri]]
        return np.einsum("nk,nk...->n...", weights, picked)

    def signed(self, points):
        """Distance to the surface, negative inside, and the outward direction there."""
        where, tri, distance = self.nearest(points)
        normal = self.sample(self.vertex_normal, where=where, tri=tri)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
        away = np.asarray(points) - where
        side = np.where((away * self.tri_normal[tri]).sum(1) < 0, -1.0, 1.0)
        return distance * side, normal, where, tri

    def ray(self, origins, directions, far=2.0):
        """First hits: (positions, hit mask, triangle numbers)."""
        out = np.zeros_like(np.asarray(origins, dtype=float))
        hit = np.zeros(len(out), dtype=bool)
        tri = np.zeros(len(out), dtype=int)
        cast = self.tree.ray_cast
        for i, (o, d) in enumerate(zip(np.asarray(origins).tolist(), np.asarray(directions).tolist())):
            loc, _n, index, _d = cast(o, d, far)
            if index is not None:
                out[i], hit[i], tri[i] = loc, True, index
        return out, hit, tri

    def push_out(self, points, distance):
        """Points closer than `distance` to the surface, or inside it, are moved out to that distance."""
        gap, normal, where, _tri = self.signed(points)
        need = np.broadcast_to(np.asarray(distance, dtype=float), gap.shape)
        bad = gap < need
        out = np.array(points, dtype=float)
        out[bad] = where[bad] + normal[bad] * need[bad][:, None]
        return out, bad
