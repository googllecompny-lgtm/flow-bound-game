"""Texture coordinates: flat patterns for the garments, and the packing of all pieces into square atlases."""

import bpy
import numpy as np

from .mesh import PANEL, Mesh


def _bmesh_object(name, mesh):
    data = bpy.data.meshes.new(name)
    data.from_pydata(mesh.v.tolist(), [], [tuple(int(i) for i in f if i >= 0) for f in mesh.f])
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    for other in bpy.context.view_layer.objects:
        other.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj, data


def _loop_table(mesh):
    """Face and corner of every loop, in Blender's order."""
    size = (mesh.f >= 0).sum(axis=1)
    face = np.repeat(np.arange(len(mesh.f)), size)
    corner = np.concatenate([np.arange(n) for n in size]) if len(size) else np.zeros(0, int)
    return face, corner


def flatten(mesh, panels, grain, name="flat"):
    """Cuts the mesh between panels (one number per face) and lays each piece flat, in metres.

    grain: a value per vertex that should run up the texture (height for a coat, length along a sleeve)."""
    edges, corner = mesh.edges()
    first = np.full(len(edges), -1)
    seam = np.zeros(len(edges), dtype=bool)
    for k in range(4):
        ok = corner[:, k] >= 0
        e, p = corner[ok, k], panels[ok]
        fresh = first[e] < 0
        clash = ~fresh & (first[e] != p)
        seam[e[clash]] = True
        first[e[fresh]] = p[fresh]
    obj, data = _bmesh_object(name, mesh)
    table = {tuple(e): bool(s) for e, s in zip(np.sort(edges, axis=1).tolist(), seam)}
    pairs = np.zeros(len(data.edges) * 2, dtype=int)
    data.edges.foreach_get("vertices", pairs)
    flags = [table.get(tuple(sorted(p)), False) for p in pairs.reshape(-1, 2).tolist()]
    data.edges.foreach_set("use_seam", np.array(flags, dtype=bool))
    data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, margin=0.001)
    bpy.ops.object.mode_set(mode='OBJECT')
    flat = np.zeros(len(data.loops) * 2)
    data.uv_layers.active.data.foreach_get("uv", flat)
    flat = flat.reshape(-1, 2)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    uv = np.zeros((len(mesh.f), 4, 2))
    face, slot = _loop_table(mesh)
    uv[face, slot] = flat
    label = pieces(mesh, uv)
    area3 = np.linalg.norm(mesh.face_normals(False), axis=1)
    for piece in range(label.max() + 1):
        pick = label == piece
        area = np.abs(uv_area(mesh, uv)[pick]).sum()
        scale = np.sqrt(area3[pick].sum() / max(area, 1e-12))
        p = uv[pick] * scale
        ok = mesh.f[pick] >= 0
        points, values = p[ok], np.asarray(grain)[mesh.f[pick][ok]]
        a = np.concatenate([points - points.mean(0), np.ones((len(points), 1))], 1)
        slope = np.linalg.lstsq(a, values, rcond=None)[0][:2]
        angle = np.pi / 2 - np.arctan2(slope[1], slope[0])
        c, s = np.cos(angle), np.sin(angle)
        uv[pick] = p @ np.array([[c, s], [-s, c]])
    return uv


def uv_area(mesh, uv):
    a = (uv[:, 1, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1]) - (uv[:, 2, 0] - uv[:, 0, 0]) * (uv[:, 1, 1] - uv[:, 0, 1])
    quad = mesh.f[:, 3] >= 0
    b = (uv[:, 2, 0] - uv[:, 0, 0]) * (uv[:, 3, 1] - uv[:, 0, 1]) - (uv[:, 3, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1])
    return (a + np.where(quad, b, 0)) / 2


def pieces(mesh, uv, extra=None):
    """Connected pieces of the texture layout: faces that share an edge with the same uvs on both sides."""
    f = mesh.f
    m = len(f)
    size = (f >= 0).sum(axis=1)
    face, corner = _loop_table(mesh)
    nxt = (corner + 1) % size[face]
    a, b = f[face, corner], f[face, nxt]
    ua, ub = np.round(uv[face, corner] * 1e5).astype(np.int64), np.round(uv[face, nxt] * 1e5).astype(np.int64)
    swap = a > b
    key = np.stack([np.where(swap, b, a), np.where(swap, a, b)], 1)
    first = np.where(swap[:, None], ub, ua)
    second = np.where(swap[:, None], ua, ub)
    group = mesh.mat[face] if extra is None else mesh.mat[face] * 4096 + extra[face]
    rows = np.concatenate([key, first, second, group[:, None]], 1)
    _, inverse = np.unique(rows, axis=0, return_inverse=True)
    inverse = inverse.ravel()
    order = np.argsort(inverse, kind="stable")
    parent = np.arange(m)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    s = inverse[order]
    same = np.nonzero(s[1:] == s[:-1])[0]
    for i in same:
        x, y = find(face[order[i]]), find(face[order[i + 1]])
        if x != y:
            parent[x] = y
    roots = np.array([find(i) for i in range(m)])
    _, label = np.unique(roots, return_inverse=True)
    return label.ravel()


def _profiles(shape, scale, cell, turned):
    """Lowest and highest covered cell in every column of a piece."""
    t = shape * scale
    if turned:
        t = np.stack([t[..., 1], -t[..., 0]], -1)
    t = (t - t.reshape(-1, 2).min(axis=0)) / cell
    columns = int(np.ceil(t[..., 0].max() + 1e-6)) or 1
    low, high = np.full(columns, np.inf), np.full(columns, -np.inf)
    for k in range(3):                                       # follow the triangle edges in steps finer than a column
        a, b = t[:, k], t[:, (k + 1) % 3]
        steps = int(min(400, np.ceil(np.abs(b - a)[:, 0].max() * 1.5) + 2))
        for w in np.linspace(0, 1, steps):
            p = a + (b - a) * w
            c = np.clip(p[:, 0].astype(int), 0, columns - 1)
            np.minimum.at(low, c, p[:, 1])
            np.maximum.at(high, c, p[:, 1])
    bad = ~np.isfinite(low)
    if bad.any():
        good = np.nonzero(~bad)[0]
        low = np.interp(np.arange(columns), good, low[good])
        high = np.interp(np.arange(columns), good, high[good])
    return low, high


def _fit(shapes, margin, grid=700):
    """Places pieces like paper on a table edge: each one drops as low as it can, the big ones first."""
    cell = 1.0 / grid
    gap = margin / cell
    size = np.array([np.ptp(s.reshape(-1, 2), axis=0) for s in shapes])
    order = np.argsort(-size.max(axis=1) - 0.5 * size.min(axis=1))
    area = sum(np.abs(np.cross(s[:, 1] - s[:, 0], s[:, 2] - s[:, 0])).sum() / 2 if False else
               np.abs((s[:, 1, 0] - s[:, 0, 0]) * (s[:, 2, 1] - s[:, 0, 1]) - (s[:, 2, 0] - s[:, 0, 0]) * (s[:, 1, 1] - s[:, 0, 1])).sum() / 2
               for s in shapes)
    scale = min(np.sqrt(0.72 / area), 0.98 / size.min(axis=1).max(), 0.98 / size.max())
    best = None
    low_ok, high_bad = 0.0, None
    for attempt in range(9):
        height = np.full(grid, gap)
        places = [None] * len(shapes)
        fits = True
        for i in order:
            choice = None
            for turned in (False, True):
                low, high = _profiles(shapes[i], scale, cell, turned)
                n = len(low)
                pad = int(np.ceil(gap))
                if n + 2 * pad > grid:
                    continue
                wide = np.concatenate([np.full(pad, low[0]), low, np.full(pad, low[-1])])
                windows = np.lib.stride_tricks.sliding_window_view(height, len(wide))
                y = (windows - wide).max(axis=1) + gap
                y = np.maximum(y, gap)
                cost = y + high.max() + 0.02 * np.arange(len(y)) / grid
                k = int(np.argmin(cost))
                if choice is None or cost[k] < choice[0]:
                    choice = (cost[k], k + pad, y[k], turned, low, high)
            if choice is None or choice[2] + choice[5].max() > grid - gap:
                fits = False
                break
            _cost, x, y, turned, low, high = choice
            places[i] = (x * cell, y * cell, turned)
            height[x:x + len(high)] = np.maximum(height[x:x + len(high)], y + high)
        if fits:
            low_ok = scale
            best = (scale, places)
        else:
            high_bad = scale
        if high_bad is None:
            scale = low_ok * 1.12
        elif low_ok == 0:
            scale = high_bad * 0.88
        else:
            if high_bad / low_ok < 1.008:
                break
            scale = (low_ok + high_bad) / 2
    if best is None:
        raise RuntimeError("the pieces do not fit the texture")
    return best


def pack(mesh, scale_of, longest=0.42, margin=0.0016):
    """Packs all pieces of a mesh (uvs in metres) into the unit square.

    scale_of: {part number: factor}. Long strips are cut into lengths first. Returns the scale in uv units per metre."""
    uv = mesh.uv.copy()
    label = pieces(mesh, uv)
    factor = np.array([scale_of.get(int(p % PANEL), 1.0) for p in mesh.mat]) * np.where(mesh.mat // PANEL == 90, 0.75, 1.0)
    # cut long strips
    count = label.max() + 1
    cut = np.zeros(len(mesh.f), dtype=np.int64)
    ok = mesh.f >= 0
    lo = np.full((count, 2), np.inf)
    hi = np.full((count, 2), -np.inf)
    for k in range(4):
        r = ok[:, k]
        np.minimum.at(lo, label[r], uv[r, k])
        np.maximum.at(hi, label[r], uv[r, k])
    span = hi - lo
    centre = (uv * ok[..., None]).sum(1) / ok.sum(1)[:, None]
    for axis in (0, 1):
        long = (span[:, axis] > longest) & (span[:, 1 - axis] < 0.24)
        for piece in np.nonzero(long)[0]:
            pick = label == piece
            n = int(np.ceil(span[piece, axis] / longest))
            part_ = np.floor((centre[pick, axis] - lo[piece, axis]) / span[piece, axis] * n * 0.99999).astype(int)
            cut[pick] = part_ + 1
    label = pieces(mesh, uv, cut)
    count = label.max() + 1
    uv = uv * factor[:, None, None]
    lo = np.full((count, 2), np.inf)
    for k in range(4):
        r = ok[:, k]
        np.minimum.at(lo, label[r], uv[r, k])
    uv = uv - lo[label][:, None]
    before = np.abs(uv_area(mesh, uv)).sum()
    face, corner = _loop_table(mesh)
    owner = label[face]
    order = np.argsort(owner, kind="stable")
    bounds = np.searchsorted(owner[order], np.arange(count + 1))
    loops = [order[bounds[i]:bounds[i + 1]] for i in range(count)]
    points = uv[face, corner]
    triangles, source, corners = mesh.triangles()
    tri_uv = np.stack([uv[source, corners[:, k]] for k in range(3)], 1)
    tri_owner = label[source]
    tri_order = np.argsort(tri_owner, kind="stable")
    tri_bounds = np.searchsorted(tri_owner[tri_order], np.arange(count + 1))
    shapes = [tri_uv[tri_order[tri_bounds[i]:tri_bounds[i + 1]]] for i in range(count)]
    scale, places = _fit(shapes, margin)
    for i in range(count):
        x, y, turned = places[i]
        q = points[loops[i]] * scale
        if turned:
            q = np.stack([q[:, 1], -q[:, 0]], 1)
        q = q - q.min(axis=0) + [x, y]
        points[loops[i]] = q
    uv[face, corner] = points
    after = np.abs(uv_area(mesh, uv)).sum()
    mesh.uv = uv
    mesh.data_piece = label
    return np.sqrt(after / before), after
