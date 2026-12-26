"""Per-vertex shading data for the textures: ambient occlusion baked with Cycles, and how convex the surface is."""

import bpy
import numpy as np

from . import studio
from .mesh import Mesh


def occlusion(meshes, distance=0.16, samples=48, others=()):
    """Bakes ambient occlusion into the vertices of each mesh, all of them (and `others`) standing together."""
    scene = bpy.data.scenes.new("Occlusion")
    old = bpy.context.window.scene
    bpy.context.window.scene = scene
    world = bpy.data.worlds.new("AO")
    world.light_settings.distance = distance
    scene.world = world
    studio.cycles(scene, 64, 64, samples, denoise=False)
    scene.cycles.use_adaptive_sampling = False
    material = bpy.data.materials.new("AO")
    objects = []
    for i, m in enumerate(list(meshes) + list(others)):
        obj = studio.mesh_object("ao%d" % i, m.v, [tuple(int(k) for k in f if k >= 0) for f in m.f], scene)
        obj.data.materials.append(material)
        objects.append(obj)
    out = []
    for obj, m in zip(objects, meshes):
        layer = obj.data.color_attributes.new("AO", 'FLOAT_COLOR', 'POINT')
        obj.data.color_attributes.active_color = layer
        for other in bpy.context.view_layer.objects:
            other.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
        values = np.zeros(len(obj.data.vertices) * 4, dtype=np.float32)
        obj.data.color_attributes["AO"].data.foreach_get("color", values)
        out.append(values.reshape(-1, 4)[:, 0].copy())
    for obj in objects:
        data = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(data)
    bpy.context.window.scene = old
    bpy.data.scenes.remove(scene)
    return out


def convexity(mesh, rounds):
    """Positive on ridges, negative in grooves, in metres: how far a vertex sticks out of its smoothed neighbourhood."""
    smooth = Mesh(mesh.v.copy(), mesh.f)
    smooth.smooth(rounds, 0.6, keep_border=False)
    n = mesh.normals()
    return ((mesh.v - smooth.v) * n).sum(axis=1)
