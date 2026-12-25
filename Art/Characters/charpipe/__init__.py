"""Shared code of the character pipeline scripts in Art/Characters.

Modules:
    cli          reading command-line arguments in both launch styles
    rules        the export rules as constants (names, frame rate, units, FBX options)
    scene_utils  small helpers for armatures, skinned meshes and actions
    validation   the pre-export validator
    export       the export tool (bake to a clean skeleton, write FBX files)
    fbx_reader   a minimal binary FBX reader, independent of Blender
    roundtrip    the re-import checks
    fbx_inspect  checks on one FBX file that need no manifest (for files from other exporters)
    mannequin    the placeholder mannequin, the test skeleton and the test clips

Each script next to this folder adds its own folder to sys.path, so the
package works with the bpy module interpreter and with a normal Blender
started as: blender --background --python script.py -- args
"""
