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
        long = (span[:, axis] > longest) & (span[:, 1 - axis] < 0.12)
        for piece in np.nonzero(long)[0]:
            pick = label == piece
            n = int(np.ceil(span[piece, axis] / longest))
            part_ = np.floor((centre[pick, axis] - lo[piece, axis]) / span[piece, axis] * n * 0.99999).astype(int)
            cut[pick] = part_ + 1
    label = pieces(mesh, uv, cut)
    count = label.max() + 1
    uv = uv * factor[:, None, None]
    # lay the pieces out in a row, then let Blender pack them tightly
    lo = np.full((count, 2), np.inf)
    for k in range(4):
        r = ok[:, k]
        np.minimum.at(lo, label[r], uv[r, k])
    uv = uv - lo[label][:, None]
    uv[..., 0] += label[:, None] * 0.0
    # Blender packs the outlines only (a hundred times fewer faces); each piece then follows its outline.
    face, corner = _loop_table(mesh)
    size = ok.sum(axis=1)
    nxt = (corner + 1) % size[face]
    va, vb = mesh.f[face, corner], mesh.f[face, nxt]
    qa = np.round(uv[face, corner] * 1e6).astype(np.int64)
    qb = np.round(uv[face, nxt] * 1e6).astype(np.int64)
    nodes, ids = np.unique(np.concatenate([np.column_stack([label[face], va, qa]), np.column_stack([label[face], vb, qb])]),
                           axis=0, return_inverse=True)
    ids = ids.ravel()
    ia, ib = ids[:len(face)], ids[len(face):]
    where = np.zeros((len(nodes), 2))
    where[ia] = uv[face, corner]
    edge = np.stack([np.minimum(ia, ib), np.maximum(ia, ib)], 1)
    _, back, times = np.unique(edge, axis=0, return_inverse=True, return_counts=True)
    border = times[back.ravel()] == 1
    follow = {}
    for i in np.nonzero(border)[0]:
        follow.setdefault(int(ia[i]), []).append(int(ib[i]))
    outlines = {}
    while follow:
        start = next(iter(follow))
        loop, at = [], start
        while at in follow:
            loop.append(at)
            onward = follow[at].pop()
            if not follow[at]:
                del follow[at]
            at = onward
            if at == start:
                break
        piece = int(nodes[start, 0])
        box = np.ptp(where[loop], axis=0)
        if len(loop) >= 3 and (piece not in outlines or box.prod() > outlines[piece][1]):
            outlines[piece] = (loop, box.prod())
    order = sorted(outlines)
    points, faces, spans = [], [], []
    for piece in order:
        loop = outlines[piece][0]
        spans.append((len(points), len(loop)))
        faces.append(tuple(range(len(points), len(points) + len(loop))))
        points.extend(where[loop].tolist())
    points = np.array(points)
    data = bpy.data.meshes.new("pack")
    shift = np.repeat(np.arange(len(order)), [n for _s, n in spans])
    data.from_pydata(np.column_stack([points + np.stack([(shift % 64) * 3.0, (shift // 64) * 3.0], 1), 0 * shift]).tolist(), [], faces)
    obj = bpy.data.objects.new("pack", data)
    bpy.context.scene.collection.objects.link(obj)
    for other in bpy.context.view_layer.objects:
        other.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    layer = data.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", points.ravel())
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL', scale=True, margin_method='FRACTION', margin=margin,
                            shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    packed = np.zeros(len(points) * 2)
    data.uv_layers.active.data.foreach_get("uv", packed)
    packed = packed.reshape(-1, 2)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    before = np.abs(uv_area(mesh, uv)).sum()
    for piece, (start, n) in zip(order, spans):
        p = points[start:start + n] @ [1, 1j]
        q = packed[start:start + n] @ [1, 1j]
        pc, qc = p.mean(), q.mean()
        turn = ((q - qc) * np.conj(p - pc)).sum() / max((np.abs(p - pc) ** 2).sum(), 1e-20)
        pick = label == piece
        z = (uv[pick] @ [1, 1j] - pc) * turn + qc
        uv[pick] = np.stack([z.real, z.imag], -1)
    after = np.abs(uv_area(mesh, uv)).sum()
    mesh.uv = uv
    mesh.data_piece = label
    return np.sqrt(after / before), after
