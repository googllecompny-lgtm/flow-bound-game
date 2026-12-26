"""Fewer triangles where a garment is flat, with Blender's edge-collapse decimator. Texture seams are kept."""

import bpy
import numpy as np

from .mesh import Mesh
from .near import Surface


def reduce(mesh, ratio):
    data = bpy.data.meshes.new("reduce")
    data.from_pydata(mesh.v.tolist(), [], [tuple(int(i) for i in f if i >= 0) for f in mesh.f])
    data.uv_layers.new(name="UVMap").data.foreach_set("uv", mesh.uv[mesh.f >= 0].ravel())
    for number in range(int(mesh.mat.max()) + 1 if mesh.mat.max() < 32000 else 0):
        pass
    kinds, index = np.unique(mesh.mat, return_inverse=True)
    for k in kinds:
        data.materials.append(None)
    data.polygons.foreach_set("material_index", index.ravel().astype(np.int32))
    obj = bpy.data.objects.new("reduce", data)
    bpy.context.scene.collection.objects.link(obj)
    modifier = obj.modifiers.new("Decimate", 'DECIMATE')
    modifier.ratio = ratio
    modifier.use_collapse_triangulate = False
    graph = bpy.context.evaluated_depsgraph_get()
    result = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
    v = np.zeros(len(result.vertices) * 3)
    result.vertices.foreach_get("co", v)
    total = np.zeros(len(result.polygons), dtype=int)
    result.polygons.foreach_get("loop_total", total)
    loop_v = np.zeros(len(result.loops), dtype=int)
    result.loops.foreach_get("vertex_index", loop_v)
    uv = np.zeros(len(result.loops) * 2)
    result.uv_layers.active.data.foreach_get("uv", uv)
    slot = np.zeros(len(result.polygons), dtype=int)
    result.polygons.foreach_get("material_index", slot)
    f = np.full((len(total), 4), -1)
    t = np.zeros((len(total), 4, 2))
    start = np.concatenate([[0], np.cumsum(total)[:-1]])
    keep = total <= 4
    for k in range(4):
        rows = total > k
        f[rows & keep, k] = loop_v[start[rows & keep] + k]
        t[rows & keep, k] = uv.reshape(-1, 2)[start[rows & keep] + k]
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    bpy.data.meshes.remove(result)
    out = Mesh(v.reshape(-1, 3), f[keep], t[keep], kinds[slot[keep]])
    surface = Surface(mesh)
    where, tri, _ = surface.nearest(out.v)
    for name, values in mesh.data.items():
        out.data[name] = surface.sample(values, where=where, tri=tri)
    if mesh.w is not None:
        out.w = surface.sample(mesh.w, where=where, tri=tri)
    return out
