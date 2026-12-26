"""Cloth simulation for the garments' rest shape, with Blender's own cloth solver.

A garment is modelled a little too large, then falls onto the body for a second or two. That
gives real folds instead of a painted body. Results are kept in Art/Source/Larch/Fighter/cache,
keyed by everything that goes into them, so a second build does not simulate again.
"""

import hashlib
import os

import bpy
import numpy as np

from . import paths


def _key(*items):
    digest = hashlib.sha1()
    for item in items:
        if isinstance(item, np.ndarray):
            digest.update(np.ascontiguousarray(np.round(item, 6)).tobytes())
        else:
            digest.update(repr(item).encode())
    return digest.hexdigest()[:16]


def _object(scene, name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.tolist(), [], [tuple(int(i) for i in f if i >= 0) for f in faces])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def drape(name, pattern, colliders, pin, target, fine=14, **options):
    """Two steps: the whole fall on the coarse pattern, then a short one on a mesh four times as fine for the small creases.
    Returns the fine mesh; its vertex data and pins come from the pattern."""
    coarse = simulate(name + "1", pattern, colliders, pin=pin, target=target, **options)
    rest = pattern.subdivide(1)
    fallen = pattern.copy()
    fallen.v = coarse
    fallen.data["pin"] = pin
    finer = fallen.subdivide(1)
    if fine:
        more = dict(options, frames=fine, settle=1, self_collision=False, quality=max(3, options.get("quality", 5) - 1))
        finer.v = simulate(name + "2", finer, colliders, pin=np.clip(finer.data["pin"], 0, 1), rest=rest.v, **more)
    return finer


def simulate(name, mesh, colliders, pin=None, target=None, frames=50, settle=12, thickness=0.004, distance=0.003, quality=7,
             mass=0.35, tension=25.0, compression=25.0, shear=10.0, bending=2.0, grow=0.0, self_collision=True, gravity=1.0,
             friction=8.0, damping=8.0, rest=None, self_distance=0.004, cache=True, log=print):
    """Returns the simulated vertex positions.

    colliders   list of (verts, faces); the cloth stays outside them
    pin         0..1 per vertex: 1 = held, 0 = free
    target      where held vertices are moved to during the first frames (default: where they are)
    grow        0.05 makes the cloth 5 % larger than modelled, which makes it crease
    rest        other positions that define the cloth's natural lengths
    """
    options = (frames, settle, thickness, distance, quality, mass, tension, compression, shear, bending, grow, self_collision,
               gravity, friction, damping, self_distance, bpy.app.version_string)
    key = _key(name, mesh.v, mesh.f, options, *(c[0] for c in colliders), *([pin] if pin is not None else []),
               *([target] if target is not None else []), *([rest] if rest is not None else []))
    folder = paths.ensure(os.path.join(paths.SOURCE, "cache"))
    path = os.path.join(folder, "drape_%s_%s.npy" % (name, key))
    if cache and os.path.exists(path):
        return np.load(path)

    old_scene = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    scene = bpy.data.scenes.new("Drape")
    if bpy.context.window:
        bpy.context.window.scene = scene
    scene.frame_start, scene.frame_end = 1, frames
    scene.gravity = (0, 0, -9.81 * gravity)
    made = []
    for i, (verts, faces) in enumerate(colliders):
        obj = _object(scene, "Collider%d" % i, np.asarray(verts), faces)
        obj.modifiers.new("Collision", 'COLLISION')
        obj.collision.thickness_outer = thickness
        obj.collision.thickness_inner = 0.02
        obj.collision.cloth_friction = friction
        obj.collision.use_normal = False
        made.append(obj)
    cloth = _object(scene, "Cloth", mesh.v, mesh.f)
    made.append(cloth)
    if pin is not None:
        group = cloth.vertex_groups.new(name="pin")
        rounded = np.round(np.clip(pin, 0, 1), 2)
        for value in np.unique(rounded):
            if value > 0:
                group.add(np.nonzero(rounded == value)[0].tolist(), float(value), 'REPLACE')
    if target is not None:
        cloth.shape_key_add(name="Basis", from_mix=False)
        block = cloth.shape_key_add(name="Target", from_mix=False)
        block.data.foreach_set("co", np.asarray(target, dtype=np.float32).ravel())
        block.value = 0.0
        block.keyframe_insert("value", frame=1)
        block.value = 1.0
        block.keyframe_insert("value", frame=1 + settle)
    if rest is not None:
        if cloth.data.shape_keys is None:
            cloth.shape_key_add(name="Basis", from_mix=False)
        block = cloth.shape_key_add(name="Rest", from_mix=False)
        block.data.foreach_set("co", np.asarray(rest, dtype=np.float32).ravel())
        block.value = 0.0
    modifier = cloth.modifiers.new("Cloth", 'CLOTH')
    s = modifier.settings
    s.quality = quality
    s.mass = mass
    s.air_damping = 1.0
    s.tension_stiffness = tension
    s.compression_stiffness = compression
    s.shear_stiffness = shear
    s.bending_stiffness = bending
    s.tension_damping = s.compression_damping = damping
    s.shear_damping = damping
    s.bending_damping = 0.5
    if pin is not None:
        s.vertex_group_mass = "pin"
        s.pin_stiffness = 1.0
    s.shrink_min = -grow
    if rest is not None:
        s.rest_shape_key = cloth.data.shape_keys.key_blocks["Rest"]
    c = modifier.collision_settings
    c.use_collision = True
    c.collision_quality = 3
    c.distance_min = distance
    c.use_self_collision = self_collision
    c.self_distance_min = self_distance
    c.self_friction = 4.0
    modifier.point_cache.frame_start = 1
    modifier.point_cache.frame_end = frames
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = cloth.evaluated_get(depsgraph)
    out = np.zeros(len(mesh.v) * 3, dtype=np.float32)
    evaluated.data.vertices.foreach_get("co", out)
    out = out.reshape(-1, 3).astype(float)
    for obj in made:
        data = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(data)
    if bpy.context.window:
        bpy.context.window.scene = old_scene
    bpy.data.scenes.remove(scene)
    if not np.isfinite(out).all():
        raise RuntimeError("cloth simulation of %s blew up" % name)
    if cache:
        for old in os.listdir(folder):
            if old.startswith("drape_%s_" % name):
                os.remove(os.path.join(folder, old))
        np.save(path, out)
    return out
