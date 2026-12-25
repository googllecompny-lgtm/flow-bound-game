"""The export rules of the character pipeline, as constants.

Source: docs/build-plan/03-animation-pipeline.md, section "Export".
Every script in this folder reads the rules from here, so a change of rule
is made in one place. docs/art/rig-export-pipeline.md explains each rule.
"""

from __future__ import annotations

# The exported armature object must have exactly this name. Unreal's FBX
# importer leaves out a top-level node called "Armature" when the file was
# written by Blender, so the first real bone becomes the skeleton's root.
ARMATURE_NAME = "Armature"

# One real bone with this name, at the origin, parent of every other bone.
ROOT_BONE = "root"

# Frame rate. The plan allows 30 or 60, set before the first key. The project
# default is 30; pass --fps 60 everywhere if the team pins 60 instead.
DEFAULT_FPS = 30
ALLOWED_FPS = (30, 60)

# Units. Blender scenes are built in metres (Unit Scale 1.0). The export tool
# rescales a temporary copy to centimetres (Unit Scale 0.01) so that the FBX
# file is in centimetres with scale 1 on every node. A scene that is already
# in centimetres is exported as it is.
UNIT_SCALE_METRES = 1.0
UNIT_SCALE_CENTIMETRES = 0.01
CM_PER_METRE = 100.0

# A character outside this height range almost always means wrong units.
MIN_PLAUSIBLE_HEIGHT_CM = 30.0
MAX_PLAUSIBLE_HEIGHT_CM = 1000.0

# Skin weights. More than MAX_INFLUENCES bones on one vertex is an error;
# more than WARN_INFLUENCES is reported as a warning. Both can be changed on
# the command line. The team has not fixed these numbers yet.
MAX_INFLUENCES = 8
WARN_INFLUENCES = 4

# Numeric tolerances.
TRANSFORM_TOLERANCE = 1e-5     # object location, rotation (radians) and scale
ROOT_ORIGIN_TOLERANCE = 1e-6   # root bone head distance from the origin, scene units
BONE_SCALE_TOLERANCE = 1e-4    # allowed deviation of a bone's scale from 1
WEIGHT_EPSILON = 1e-6          # weights below this count as zero

# Options passed to Blender's FBX exporter (bpy.ops.export_scene.fbx).
# The README explains each one. Options that differ between the mesh file and
# the animation files are set in export.py.
FBX_COMMON_OPTIONS = {
    "check_existing": False,
    "use_selection": False,
    "use_visible": False,
    "use_active_collection": False,
    "global_scale": 1.0,
    "apply_unit_scale": True,
    "apply_scale_options": "FBX_SCALE_NONE",
    "use_space_transform": True,
    "bake_space_transform": False,
    "axis_forward": "-Z",
    "axis_up": "Y",
    "use_mesh_modifiers": False,       # the tool applies modifiers itself, before rescaling
    "mesh_smooth_type": "FACE",
    "use_tspace": False,
    "use_triangles": True,
    "use_custom_props": False,
    "add_leaf_bones": False,           # rule: no leaf bones
    "primary_bone_axis": "Y",          # Y/X means "do not re-orient bones"
    "secondary_bone_axis": "X",
    "use_armature_deform_only": True,  # rule: only deform bones
    "armature_nodetype": "NULL",
    "bake_anim_use_all_bones": True,
    "bake_anim_use_nla_strips": False,   # rule: NLA strips off
    "bake_anim_use_all_actions": False,  # rule: all actions off, one action per file
    "bake_anim_force_startend_keying": True,
    "bake_anim_step": 1.0,
    "bake_anim_simplify_factor": 0.0,    # rule: simplify 0
    "path_mode": "AUTO",
    "embed_textures": False,
    "batch_mode": "OFF",
    "use_metadata": True,
}

# Asset name prefixes (the common Unreal convention used by all art tracks).
PREFIX_SKELETAL_MESH = "SK_"
PREFIX_ANIMATION = "A_"

# Name of the file the export tool writes next to the FBX files.
MANIFEST_NAME = "export_manifest.json"
