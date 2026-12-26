"""Rendering helpers: a small late-afternoon studio, cameras, contact sheets. Cycles on the CPU only."""

import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector


def reset(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    return scene


def cycles(scene, width, height, samples=64, denoise=True, threads=2, percentage=100):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = denoise
    if denoise:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = threads
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = percentage
    scene.render.use_persistent_data = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.0


def mesh_object(name, verts, faces, scene=None, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    mesh.validate(verbose=False)
    if smooth:
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    (scene or bpy.context.scene).collection.objects.link(obj)
    return obj


def plain_material(name, colour, roughness=0.6, metallic=0.0, subsurface=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if subsurface:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Scale"].default_value = 0.01
    return mat


def late_afternoon(scene, sun_from=(-0.75, -0.62, 0.42), strength=4.2, sky=0.55, ground=(0.055, 0.052, 0.05)):
    """Low warm sun, cool sky, a dark neutral floor."""
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    tree = world.node_tree
    background = tree.nodes.get("Background")
    gradient = tree.nodes.new("ShaderNodeTexGradient")
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0, math.radians(90), 0)
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coords.outputs["Generated"], separate.inputs[0])
    tree.links.new(separate.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.62, 0.50, 0.38, 1)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.20, 0.32, 0.52, 1)
    tree.links.new(ramp.outputs[0], background.inputs[0])
    background.inputs[1].default_value = sky
    tree.nodes.remove(gradient)
    tree.nodes.remove(mapping)
    scene.world = world

    sun = bpy.data.lights.new("Sun", 'SUN')
    sun.energy = strength
    sun.color = (1.0, 0.80, 0.58)
    sun.angle = math.radians(1.2)
    obj = bpy.data.objects.new("Sun", sun)
    obj.rotation_euler = Vector(sun_from).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(obj)

    rim = bpy.data.lights.new("Rim", 'AREA')
    rim.energy = 60
    rim.size = 2.5
    rim.color = (0.62, 0.78, 1.0)
    rim_obj = bpy.data.objects.new("Rim", rim)
    rim_obj.location = (2.8, 2.6, 2.8)
    rim_obj.rotation_euler = (Vector((2.8, 2.6, 2.8)) - Vector((0, 0, 1.1))).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(rim_obj)

    floor = mesh_object("Floor", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], scene, False)
    floor.data.materials.append(plain_material("Floor", ground, 0.85))
    return obj


def camera(scene, position, target, lens=60.0, ortho=None):
    data = bpy.data.cameras.new("Camera")
    data.lens = lens
    if ortho:
        data.type = 'ORTHO'
        data.ortho_scale = ortho
    obj = bpy.data.objects.new("Camera", data)
    obj.location = position
    obj.rotation_euler = (Vector(position) - Vector(target)).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(obj)
    scene.camera = obj
    return obj


def render(scene, path, quality=90):
    ext = path.lower().rsplit(".", 1)[-1]
    settings = scene.render.image_settings
    settings.file_format = 'JPEG' if ext in ("jpg", "jpeg") else 'PNG'
    settings.color_mode = 'RGB'
    settings.quality = quality
    path = os.path.abspath(path)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path
