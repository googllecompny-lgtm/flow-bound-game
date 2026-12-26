"""Blender materials that show the exported textures the way the game's masters should: for the previews only."""

import os

import bpy

from . import paths

SIDES = {"one": (0.658, 0.063, 0.006), "two": (0.0086, 0.0497, 0.235)}        # D4470E and 173F85, linear


def _image(name, colour):
    path = os.path.join(paths.EXPORT, "Textures", name + ".png")
    image = bpy.data.images.load(path, check_existing=True)
    image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return image


def material(name, texture, kind, tint=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    tree.links.new(bsdf.outputs[0], out.inputs[0])

    def picture(suffix, colour):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = _image(texture + suffix, colour)
        node.interpolation = 'Linear'
        return node
    base, normal, orm = picture("_D", True), picture("_N", False), picture("_ORM", False)
    split = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(orm.outputs[0], split.inputs[0])
    shade = tree.nodes.new("ShaderNodeMix")
    shade.data_type = 'RGBA'
    shade.blend_type = 'MULTIPLY'
    shade.inputs["Factor"].default_value = 0.55
    tree.links.new(base.outputs[0], shade.inputs["A"])
    grey = tree.nodes.new("ShaderNodeCombineColor")
    for k in range(3):
        tree.links.new(split.outputs[0], grey.inputs[k])
    tree.links.new(grey.outputs[0], shade.inputs["B"])
    colour = shade.outputs["Result"]
    if tint is not None:
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (*tint, 1)
        tree.links.new(colour, mix.inputs["A"])
        gain = tree.nodes.new("ShaderNodeVectorMath")
        gain.operation = 'SCALE'
        gain.inputs["Scale"].default_value = 1.35
        tree.links.new(mix.outputs["Result"], gain.inputs[0])
        colour = gain.outputs[0]
    tree.links.new(colour, bsdf.inputs["Base Color"])
    tree.links.new(split.outputs[1], bsdf.inputs["Roughness"])
    tree.links.new(split.outputs[2], bsdf.inputs["Metallic"])
    parts = tree.nodes.new("ShaderNodeSeparateColor")
    turn = tree.nodes.new("ShaderNodeMath")
    turn.operation = 'SUBTRACT'
    turn.inputs[0].default_value = 1.0
    back = tree.nodes.new("ShaderNodeCombineColor")
    tree.links.new(normal.outputs[0], parts.inputs[0])
    tree.links.new(parts.outputs[0], back.inputs[0])
    tree.links.new(parts.outputs[1], turn.inputs[1])
    tree.links.new(turn.outputs[0], back.inputs[1])
    tree.links.new(parts.outputs[2], back.inputs[2])
    bump = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(back.outputs[0], bump.inputs["Color"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    if kind == "Cloth":
        bsdf.inputs["Sheen Weight"].default_value = 0.10
        bsdf.inputs["Specular IOR Level"].default_value = 0.30
    elif kind == "Skin":
        bsdf.inputs["Subsurface Weight"].default_value = 0.22
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.0045
        bsdf.inputs["Specular IOR Level"].default_value = 0.42
    elif kind == "Hair":
        tree.links.new(base.outputs[1], bsdf.inputs["Alpha"])
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    elif kind == "Eye":
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.03
    return mat


def dress(which, side="one"):
    """All six materials of one outfit."""
    from .character import SLOTS, slot_name
    for slot, kind in SLOTS.items():
        texture = {"Skin": "T_Fighter_Skin", "Eye": "T_Fighter_Eye", "Hair": "T_Fighter_Hair"}.get(slot, "T_Fighter%s_%s" % (which, slot))
        material(slot_name(which, slot), texture, kind, SIDES[side] if slot == "Side" else None)
