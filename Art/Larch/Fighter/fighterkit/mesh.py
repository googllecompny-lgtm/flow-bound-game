"""A small polygon mesh in numpy: quads and triangles with uvs, materials, weights and free vertex data.

faces is (m,4) of vertex numbers; a triangle has -1 in the last place. Corners run
counter-clockwise seen from outside.
"""

import numpy as np


PANEL = 1000          # Mesh.mat holds: panel * PANEL + part number. A panel is one flat piece of the sewing pattern.
RIM = 90              # panel number of the turned edges


class Mesh:
    def __init__(self, verts, faces, uv=None, mat=None, weights=None, data=None):
        self.v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
        self.f = as_faces(faces)
        self.uv = None if uv is None else np.asarray(uv, dtype=np.float64)          # (m,4,2), any scale (metres)
        self.mat = np.zeros(len(self.f), dtype=int) if mat is None else np.broadcast_to(np.asarray(mat, dtype=int),
                                                                                      (len(self.f),)).copy()
        self.w = weights
        self.data = dict(data or {})            # name -> (n,) or (n,k)
        self.names = None

    def copy(self):
        return Mesh(self.v.copy(), self.f.copy(), None if self.uv is None else self.uv.copy(), self.mat.copy(),
                    None if self.w is None else self.w.copy(), {k: d.copy() for k, d in self.data.items()})

    # -- queries ----------------------------------------------------------------------------

    @property
    def is_quad(self):
        return self.f[:, 3] >= 0

    def triangles(self):
        """(t,3) vertex numbers and, for each, (face, corner a, corner b, corner c)."""
        quad = self.is_quad
        a = self.f[:, [0, 1, 2]]
        b = self.f[quad][:, [0, 2, 3]]
        n = np.arange(len(self.f))
        tris = np.concatenate([a, b])
        source = np.concatenate([n, n[quad]])
        corners = np.concatenate([np.tile([0, 1, 2], (len(a), 1)), np.tile([0, 2, 3], (len(b), 1))])
        return tris, source, corners

    def face_normals(self, unit=True):
        v = self.v[np.where(self.f < 0, self.f[:, [0]], self.f)]
        normal = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
        tri = ~self.is_quad
        normal[tri] = np.cross(v[tri, 1] - v[tri, 0], v[tri, 2] - v[tri, 0])
        return normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12) if unit else normal * 0.5

    def normals(self):
        fn = self.face_normals(False)
        out = np.zeros_like(self.v)
        for k in range(4):
            ok = self.f[:, k] >= 0
            np.add.at(out, self.f[ok, k], fn[ok])
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def centres(self):
        v = self.v[np.where(self.f < 0, 0, self.f)]
        ok = (self.f >= 0)[..., None]
        return (v * ok).sum(axis=1) / ok.sum(axis=1)

    def edges(self):
        """Unique edges (e,2), and for each face corner the edge that starts there (m,4; -1 for none)."""
        f = self.f
        nxt = np.stack([f[:, 1], f[:, 2], np.where(f[:, 3] >= 0, f[:, 3], f[:, 0]), f[:, 0]], axis=1)
        ok = f >= 0
        pairs = np.stack([f, nxt], axis=-1)
        flat = np.sort(pairs[ok], axis=1)
        unique, inverse = np.unique(flat, axis=0, return_inverse=True)
        index = np.full(f.shape, -1)
        index[ok] = inverse.ravel()
        return unique, index

    def boundary_loops(self):
        """Closed chains of boundary vertices, in face order (the surface lies on the left)."""
        unique, index = self.edges()
        count = np.bincount(index[index >= 0], minlength=len(unique))
        f = self.f
        nxt = np.stack([f[:, 1], f[:, 2], np.where(f[:, 3] >= 0, f[:, 3], f[:, 0]), f[:, 0]], axis=1)
        border = (index >= 0) & (count[np.maximum(index, 0)] == 1)
        step = {}
        for a, b in zip(f[border], nxt[border]):
            step.setdefault(int(a), []).append(int(b))
        loops = []
        while step:
            start = next(iter(step))
            loop, at = [start], step[start].pop()
            if not step[start]:
                del step[start]
            while at != start and at in step:
                loop.append(at)
                following = step[at].pop()
                if not step[at]:
                    del step[at]
                at = following
            loops.append(loop)
        return loops

    def neighbours(self):
        unique, _ = self.edges()
        degree = np.bincount(unique.ravel(), minlength=len(self.v)).astype(float)
        return unique, np.maximum(degree, 1.0)

    # -- changes ----------------------------------------------------------------------------

    def keep_faces(self, mask):
        """A new mesh with only these faces, unused vertices removed. data['origin'] keeps the old numbers."""
        f = self.f[mask]
        used = np.unique(f[f >= 0])
        table = np.full(len(self.v) + 1, -1)
        table[used] = np.arange(len(used))
        out = Mesh(self.v[used], table[f], None if self.uv is None else self.uv[mask], self.mat[mask],
                   None if self.w is None else self.w[used], {k: d[used] for k, d in self.data.items()})
        return out

    def smooth(self, rounds=1, amount=0.5, mask=None, keep_border=True):
        unique, degree = self.neighbours()
        fixed = np.zeros(len(self.v), dtype=bool)
        if keep_border:
            for loop in self.boundary_loops():
                fixed[loop] = True
        strength = np.full(len(self.v), float(amount))
        if mask is not None:
            strength *= mask
        strength[fixed] = 0
        for _ in range(rounds):
            total = np.zeros_like(self.v)
            np.add.at(total, unique[:, 0], self.v[unique[:, 1]])
            np.add.at(total, unique[:, 1], self.v[unique[:, 0]])
            self.v += (total / degree[:, None] - self.v) * strength[:, None]
        return self

    def mark_edges(self, spacing=0.003, far=0.05):
        """data['edge']: distance to the nearest open edge, data['run']: how far along that edge. For stitches and wear."""
        from mathutils.kdtree import KDTree
        points, runs = [], []
        for loop in self.boundary_loops():
            p = np.concatenate([self.v[loop], self.v[loop[:1]]])
            step = np.linalg.norm(np.diff(p, axis=0), axis=1)
            total = np.concatenate([[0], np.cumsum(step)])
            at = np.arange(0, total[-1], spacing)
            points.append(np.stack([np.interp(at, total, p[:, k]) for k in range(3)], 1))
            runs.append(at)
        edge, run = np.full(len(self.v), far), np.zeros(len(self.v))
        if points:
            points, runs = np.concatenate(points), np.concatenate(runs)
            tree = KDTree(len(points))
            for i, p in enumerate(points.tolist()):
                tree.insert(p, i)
            tree.balance()
            for i, p in enumerate(self.v.tolist()):
                _co, index, distance = tree.find(p)
                edge[i], run[i] = min(distance, far), runs[index]
        self.data["edge"], self.data["run"] = edge, run
        return self

    def mark_seam(self, number, value, path, where=None, far=0.05):
        """data['seam<number>']: signed distance to the line where `value` changes sign (a sewn join), and data['path..']:
        how far along it. `where`: vertices near which the join exists."""
        from mathutils.kdtree import KDTree
        value = np.asarray(value, dtype=float)
        edges, _ = self.edges()
        a, b = edges[:, 0], edges[:, 1]
        cross = (value[a] < 0) != (value[b] < 0)
        if where is not None:
            cross &= where[a] & where[b]
        a, b = a[cross], b[cross]
        t = np.abs(value[a]) / np.maximum(np.abs(value[a]) + np.abs(value[b]), 1e-12)
        points = self.v[a] + (self.v[b] - self.v[a]) * t[:, None]
        distance = np.full(len(self.v), far)
        if len(points):
            tree = KDTree(len(points))
            for i, p in enumerate(points.tolist()):
                tree.insert(p, i)
            tree.balance()
            for i, p in enumerate(self.v.tolist()):
                distance[i] = min(tree.find(p)[2], far)
        self.data["seam%d" % number] = np.where(value < 0, -distance, distance)
        self.data["path%d" % number] = np.asarray(path, dtype=float)
        return self

    def relax_border(self, rounds=6, loops=None, pick=None, corner=0.35):
        """Evens out jagged open edges: border vertices slide towards the middle of their neighbours along the edge.
        Vertices at sharp corners of the edge (cosine below `corner`, over a longer stretch) can be kept with pick."""
        for loop in self.boundary_loops() if loops is None else loops:
            loop = np.array(loop)
            move = np.ones(len(loop)) if pick is None else pick(self.v[loop]).astype(float)
            for _ in range(rounds):
                p = self.v[loop]
                mean = (np.roll(p, 1, 0) + np.roll(p, -1, 0)) / 2
                self.v[loop] = p + (mean - p) * 0.6 * move[:, None]
        unique, degree = self.neighbours()
        border = np.zeros(len(self.v), dtype=bool)
        for loop in self.boundary_loops():
            border[loop] = True
        near = border.copy()
        for _ in range(2):
            near[unique[near[unique[:, 0]], 1]] = True
            near[unique[near[unique[:, 1]], 0]] = True
        inside = near & ~border
        for _ in range(4):
            total = np.zeros_like(self.v)
            np.add.at(total, unique[:, 0], self.v[unique[:, 1]])
            np.add.at(total, unique[:, 1], self.v[unique[:, 0]])
            self.v[inside] += (total / degree[:, None] - self.v)[inside] * 0.5
        return self

    def offset(self, distance):
        distance = np.asarray(distance, dtype=float)
        self.v = self.v + self.normals() * (distance[:, None] if distance.ndim else distance)
        return self

    def subdivide(self, levels=1, smooth=True):
        """Catmull-Clark (or plain) subdivision. Old vertices keep their numbers."""
        out = self
        for _ in range(levels):
            out = out._subdivide_once(smooth)
        return out

    def _subdivide_once(self, smooth):
        edges, corner_edge = self.edges()
        n, e, m = len(self.v), len(edges), len(self.f)
        ok = self.f >= 0
        size = ok.sum(axis=1)

        def face_mean(values):
            picked = values[np.where(ok, self.f, 0)] * ok.reshape(ok.shape + (1,) * (values.ndim - 1))
            return picked.sum(axis=1) / size.reshape((-1,) + (1,) * (values.ndim - 1))

        def linear(values):
            return np.concatenate([values, (values[edges[:, 0]] + values[edges[:, 1]]) / 2, face_mean(values)])

        v = linear(self.v)
        if smooth:
            face_point = v[n + e:]
            mid = v[n:n + e]
            count = np.zeros(e)
            total = np.zeros((e, 3))
            fi = np.repeat(np.arange(m), 4).reshape(m, 4)
            np.add.at(count, corner_edge[ok], 1)
            np.add.at(total, corner_edge[ok], face_point[fi[ok]])
            inner = count == 2
            edge_point = mid.copy()
            edge_point[inner] = (2 * mid[inner] + total[inner]) / 4
            # vertices
            valence = np.zeros(n)
            fsum = np.zeros((n, 3))
            np.add.at(valence, self.f[ok], 1)
            np.add.at(fsum, self.f[ok], face_point[fi[ok]])
            esum = np.zeros((n, 3))
            ecount = np.zeros(n)
            for k in (0, 1):
                np.add.at(esum, edges[:, k], mid)
                np.add.at(ecount, edges[:, k], 1)
            new = self.v.copy()
            border = np.zeros(n, dtype=bool)
            border[edges[~inner].ravel()] = True
            i = ~border & (valence > 0)
            k = valence[i][:, None]
            new[i] = (fsum[i] / k + 2 * esum[i] / ecount[i][:, None] + (k - 3) * self.v[i]) / k
            bsum = np.zeros((n, 3))
            bcount = np.zeros(n)
            be = edges[~inner]
            for a, b in ((0, 1), (1, 0)):
                np.add.at(bsum, be[:, a], self.v[be[:, b]])
                np.add.at(bcount, be[:, a], 1)
            j = border & (bcount == 2) & (valence > 1)
            new[j] = 0.75 * self.v[j] + 0.125 * bsum[j]
            v = np.concatenate([new, edge_point, face_point])

        faces, uv, mat = [], [], []
        centre = n + e + np.arange(m)
        uvc = None
        if self.uv is not None:
            uvc = (self.uv * ok[..., None]).sum(axis=1) / size[:, None]
        for k in range(4):
            rows = np.nonzero(ok[:, k])[0]
            last = size[rows]
            prev = (k - 1) % last
            nxt = (k + 1) % last
            faces.append(np.stack([self.f[rows, k], n + corner_edge[rows, k], centre[rows], n + corner_edge[rows, prev]], axis=1))
            mat.append(self.mat[rows])
            if self.uv is not None:
                a, b, c = self.uv[rows, k], self.uv[rows, nxt], self.uv[rows, prev]
                uv.append(np.stack([a, (a + b) / 2, uvc[rows], (a + c) / 2], axis=1))
        return Mesh(v, np.concatenate(faces), np.concatenate(uv) if uv else None, np.concatenate(mat),
                    None if self.w is None else linear(self.w), {name: linear(d.astype(float)) for name, d in self.data.items()})

    def rim(self, thickness, turn=0.0, loops=None, rows=1):
        """Gives open edges a real thickness: the edge goes inwards by `thickness` and then runs back `turn` metres
        along the inside. The new faces get strips of uvs of their own (panel RIM)."""
        if "edge" not in self.data:
            self.mark_edges()
        normal = self.normals()
        all_loops = self.boundary_loops() if loops is None else loops
        owner = {}
        size = (self.f >= 0).sum(axis=1)
        for face, n in zip(range(len(self.f)), size):
            for k in range(n):
                owner[(int(self.f[face, k]), int(self.f[face, (k + 1) % n]))] = face
        unique, degree = self.neighbours()
        inside = np.zeros_like(self.v)
        np.add.at(inside, unique[:, 0], self.v[unique[:, 1]])
        np.add.at(inside, unique[:, 1], self.v[unique[:, 0]])
        inward = inside / degree[:, None] - self.v
        verts, faces, mats = [self.v], [self.f], [self.mat]
        uvs = [self.uv] if self.uv is not None else None
        weights = [self.w] if self.w is not None else None
        data = {k: [d] for k, d in self.data.items()}
        base = len(self.v)
        for loop in all_loops:
            loop = np.array(loop)
            count = len(loop)
            along = np.roll(self.v[loop], -1, axis=0) - np.roll(self.v[loop], 1, axis=0)
            along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
            n = normal[loop]
            into = np.cross(n, along)                            # surface on the left of the walking direction
            into /= np.maximum(np.linalg.norm(into, axis=1, keepdims=True), 1e-9)
            if np.einsum("ij,ij->i", into, inward[loop]).sum() < 0:
                into = -into
            for _ in range(3):
                into = (np.roll(into, 1, 0) + 2 * into + np.roll(into, -1, 0)) / 4
            rings = [self.v[loop] - n * thickness * 0.5 - into * thickness * 0.35, self.v[loop] - n * thickness]
            across = [thickness * 0.6, thickness * 1.2]
            for r in range(rows if turn > 0 else 0):
                rings.append(self.v[loop] - n * thickness * (1.0 + 0.15 * (r + 1)) + into * turn * (r + 1) / rows)
                across.append(thickness * 1.2 + turn * (r + 1) / rows)
            step = np.linalg.norm(np.roll(self.v[loop], -1, 0) - self.v[loop], axis=1)
            u0 = np.concatenate([[0], np.cumsum(step)])
            face_of = np.array([owner.get((int(loop[i]), int(loop[(i + 1) % count])), 0) for i in range(count)])
            mat = self.mat[face_of] % PANEL + RIM * PANEL
            previous, start = loop, 0.0
            for ring, reach in zip(rings, across):
                current = base + np.arange(count)
                base += count
                verts.append(ring)
                if weights is not None:
                    weights.append(self.w[loop])
                for k in data:
                    data[k].append(self.data[k][loop] if k != "edge" else np.full(count, max(0.0, reach - thickness)))
                faces.append(np.stack([np.roll(previous, -1), previous, current, np.roll(current, -1)], axis=1))
                mats.append(mat)
                if uvs is not None:
                    a, b = u0[:-1], u0[1:]
                    uvs.append(np.stack([np.stack([b, 0 * b - start], 1), np.stack([a, 0 * a - start], 1),
                                         np.stack([a, 0 * a - reach], 1), np.stack([b, 0 * b - reach], 1)], axis=1))
                previous, start = current, reach
        return Mesh(np.concatenate(verts), np.concatenate(faces), None if uvs is None else np.concatenate(uvs),
                    np.concatenate(mats), None if weights is None else np.concatenate(weights),
                    {k: np.concatenate(d) for k, d in data.items()})


def as_faces(faces):
    if isinstance(faces, np.ndarray) and faces.ndim == 2 and faces.shape[1] == 4:
        return faces.astype(int)
    out = np.full((len(faces), 4), -1)
    for i, face in enumerate(faces):
        out[i, :len(face)] = face
    return out


FILL = {"edge": 9.0, "run": 0.0, "seam0": 9.0, "seam1": 9.0, "seam2": 9.0, "path0": 0.0, "path1": 0.0, "path2": 0.0}         # what a part without this data gets


def join(meshes):
    meshes = [m for m in meshes if m is not None and len(m.f)]
    verts, faces, uvs, mats, weights = [], [], [], [], []
    base = 0
    names = set.intersection(*[set(m.data) for m in meshes]) if meshes else set()
    names |= {k for m in meshes for k in m.data if k in FILL}
    data = {k: [] for k in names}
    for m in meshes:
        verts.append(m.v)
        faces.append(np.where(m.f >= 0, m.f + base, -1))
        uvs.append(m.uv if m.uv is not None else np.zeros((len(m.f), 4, 2)))
        mats.append(m.mat)
        if m.w is not None:
            weights.append(m.w)
        for k in names:
            data[k].append(m.data[k] if k in m.data else np.full(len(m.v), FILL[k]))
        base += len(m.v)
    return Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(uvs), np.concatenate(mats),
                np.concatenate(weights) if len(weights) == len(meshes) else None,
                {k: np.concatenate(d) for k, d in data.items()})


def grid(points, closed_u=False, closed_v=False, uv=None, mat=0):
    """points (rows, cols, 3): a sheet of quads. Rows go up v, columns along u; outside is where u x v points."""
    points = np.asarray(points, dtype=float)
    rows, cols = points.shape[:2]
    index = np.arange(rows * cols).reshape(rows, cols)
    cu = cols if closed_u else cols - 1
    cv = rows if closed_v else rows - 1
    i, j = np.meshgrid(np.arange(cv), np.arange(cu), indexing="ij")
    i2, j2 = (i + 1) % rows, (j + 1) % cols
    faces = np.stack([index[i, j], index[i, j2], index[i2, j2], index[i2, j]], axis=-1).reshape(-1, 4)
    if uv is None:
        # lengths along the sheet, in metres, straight edges
        pu = np.concatenate([points, points[:, :1]], axis=1) if closed_u else points
        pv = np.concatenate([points, points[:1]], axis=0) if closed_v else points
        du = np.linalg.norm(np.diff(pu, axis=1), axis=2).mean(axis=0)
        dv = np.linalg.norm(np.diff(pv, axis=0), axis=2).mean(axis=1)
        u = np.concatenate([[0], np.cumsum(du)])
        v = np.concatenate([[0], np.cumsum(dv)])
    else:
        u, v = uv
    block = np.stack([np.stack([u[j], v[i]], -1), np.stack([u[j + 1], v[i]], -1), np.stack([u[j + 1], v[i + 1]], -1),
                      np.stack([u[j], v[i + 1]], -1)], axis=2).reshape(-1, 4, 2)
    return Mesh(points.reshape(-1, 3), faces, block, mat)


def tube(centres, radius, sides=8, closed=False, up=(0, 0, 1), mat=0, squash=1.0, caps=False, profile=None):
    """A pipe along a line of points. profile: optional (sides,2) cross-section (x along side, y along normal)."""
    centres = np.asarray(centres, dtype=float)
    n = len(centres)
    radius = np.broadcast_to(np.asarray(radius, dtype=float), (n,))
    if closed:
        tangent = np.roll(centres, -1, 0) - np.roll(centres, 1, 0)
    else:
        tangent = np.gradient(centres, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-12)
    normal = np.zeros_like(centres)
    current = np.asarray(up, dtype=float)
    current = current - tangent[0] * np.dot(current, tangent[0])
    if np.linalg.norm(current) < 1e-3:
        current = np.cross(tangent[0], [1, 0, 0.3])
    for i in range(n):
        current = current - tangent[i] * np.dot(current, tangent[i])
        current /= max(np.linalg.norm(current), 1e-12)
        normal[i] = current
    side = np.cross(tangent, normal)
    if profile is None:
        a = np.arange(sides) / sides * 2 * np.pi
        profile = np.stack([np.cos(a), np.sin(a) * squash], axis=1)
    profile = np.asarray(profile, dtype=float)
    points = centres[:, None] + (side[:, None] * profile[None, :, :1] + normal[:, None] * profile[None, :, 1:]) * radius[:, None, None]
    out = grid(points, closed_u=True, closed_v=closed, mat=mat)
    if caps and not closed:
        k = len(profile)
        extra, uvs = [], []
        for ring, order in ((0, -1), ((n - 1) * k, 1)):
            ids = ring + np.arange(k)[::order]
            for t in range(1, k - 2, 2):
                extra.append((ids[0], ids[t], ids[t + 1], ids[t + 2]))
            if (k - 2) % 2 == 1:
                extra.append((ids[0], ids[k - 2], ids[k - 1], -1))
        for face in extra:
            p = out.v[[i for i in face if i >= 0]]
            flat = np.stack([p @ side[0], p @ normal[0]], -1)
            uvs.append(np.concatenate([flat, flat[-1:]])[:4])
        out = Mesh(out.v, np.concatenate([out.f, np.array(extra)]), np.concatenate([out.uv, np.array(uvs)]), mat)
    return out


def box(size, rounding=0.12, levels=1, mat=0):
    """A soft box, centred on the origin."""
    x, y, z = np.asarray(size) / 2
    k = 1 - rounding * 2
    xs, ys, zs = [np.array([-1, -k, k, 1]) * s for s in (x, y, z)]
    parts = []
    for axis, sign in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)):
        a, b = [(ys, zs), (zs, xs), (xs, ys)][axis]
        if sign < 0:
            a = a[::-1]
        pa, pb = np.meshgrid(a, b)
        pts = np.zeros(pa.shape + (3,))
        pts[..., axis] = sign * (x, y, z)[axis]
        pts[..., (axis + 1) % 3] = pa
        pts[..., (axis + 2) % 3] = pb
        parts.append(grid(pts, mat=mat))
    out = weld(join(parts), 1e-6)
    return out.subdivide(levels) if levels else out


def weld(mesh, distance=1e-5):
    key = np.round(mesh.v / distance).astype(np.int64)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    f = np.where(mesh.f >= 0, inverse[np.maximum(mesh.f, 0)], -1)
    return Mesh(mesh.v[first], f, mesh.uv, mesh.mat, None if mesh.w is None else mesh.w[first],
                {k: d[first] for k, d in mesh.data.items()})


def transform(mesh, matrix):
    out = mesh.copy()
    matrix = np.asarray(matrix, dtype=float)
    out.v = out.v @ matrix[:3, :3].T + matrix[:3, 3]
    return out


def place(origin, x, z):
    """A 4x4 matrix with its z axis along z and its x axis near x."""
    z = np.asarray(z, dtype=float) / np.linalg.norm(z)
    x = np.asarray(x, dtype=float)
    x = x - z * np.dot(x, z)
    x /= np.linalg.norm(x)
    out = np.eye(4)
    out[:3, 0], out[:3, 1], out[:3, 2], out[:3, 3] = x, np.cross(z, x), z, origin
    return out
