"""Export a rigged character from a .blend file to FBX files for Unreal Engine.

Makes (in the output folder):
    SK_<Mesh>.fbx           the mesh, its skin weights and the skeleton, no animation
    A_<Action>.fbx          one file per action: the skeleton and that action only
    export_manifest.json    what was exported and what was measured in the source rig

The rig is checked first (see validate_rig.py). If a rule is broken the
export stops and says what to fix; --force exports anyway.

Run with the bpy module:
    python Art/Characters/export_character.py -- --blend FILE.blend --armature NAME --out FOLDER
or with a normal Blender:
    blender --background --python Art/Characters/export_character.py -- --blend FILE.blend --armature NAME --out FOLDER
or on the file that is open in Blender (no --blend):
    blender FILE.blend --background --python Art/Characters/export_character.py -- --armature NAME --out FOLDER

With no arguments at all it exports the test mannequin
(Art/Source/Characters/SK_TestMannequin.blend) to Art/Export/Characters/TestMannequin/.

Arguments (after the "--" marker):
    --blend FILE          the .blend file to open (default: the file that is open, else the test mannequin)
    --armature NAME       name of the armature object whose deform bones are the game skeleton (default: Armature)
    --out FOLDER          where to write (default: Art/Export/Characters/<blend file name without SK_>)
    --actions A [A ...]   export only these actions (default: every action that animates the rig)
    --meshes M [M ...]    export only these mesh objects (default: every mesh the armature deforms)
    --anim-object NAME    the object the actions belong to, when it is not the armature itself
                          (for example a Rigify control rig that a game rig follows through constraints)
    --mesh-name NAME      name for the mesh file (default: the first mesh object's name)
    --no-mesh             write the animation files only
    --no-animations       write the mesh file only
    --fps N               the project's frame rate, 30 or 60 (default 30); the check fails if the scene differs
    --max-influences N    most bones allowed on one vertex (default 8)
    --force               export even if the check finds errors
    --skip-check          do not run the check at all
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from charpipe import cli, export, mannequin, rules, validation  # noqa: E402


def main():
    parser = argparse.ArgumentParser(prog="export_character.py", description=__doc__.split("\n")[0])
    parser.add_argument("--blend", default=None)
    parser.add_argument("--armature", default=rules.ARMATURE_NAME)
    parser.add_argument("--out", default=None)
    parser.add_argument("--actions", nargs="+", default=None)
    parser.add_argument("--meshes", nargs="+", default=None)
    parser.add_argument("--anim-object", default=None)
    parser.add_argument("--mesh-name", default=None)
    parser.add_argument("--no-mesh", action="store_true")
    parser.add_argument("--no-animations", action="store_true")
    parser.add_argument("--fps", type=int, default=rules.DEFAULT_FPS)
    parser.add_argument("--max-influences", type=int, default=rules.MAX_INFLUENCES)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-check", action="store_true")
    args = parser.parse_args(cli.script_args())

    paths = cli.default_paths()
    blend = args.blend
    if blend is None and not bpy.data.filepath:
        blend = os.path.join(paths["source"], mannequin.BLEND_NAME)
    if blend is not None:
        blend = os.path.abspath(blend)
        if not os.path.exists(blend):
            print("ERROR: %s not found." % cli.display_path(blend))
            return cli.finish(1)
        bpy.ops.wm.open_mainfile(filepath=blend)
    blend = bpy.data.filepath
    scene = bpy.context.scene

    out_dir = args.out
    if out_dir is None:
        stem = os.path.splitext(os.path.basename(blend))[0]
        if stem.startswith(rules.PREFIX_SKELETAL_MESH):
            stem = stem[len(rules.PREFIX_SKELETAL_MESH):]
        out_dir = os.path.join(paths["export"], stem)
    out_dir = os.path.abspath(out_dir)

    arm_obj = bpy.data.objects.get(args.armature)
    if arm_obj is None or arm_obj.type != 'ARMATURE':
        armatures = sorted(o.name for o in scene.objects if o.type == 'ARMATURE')
        print("ERROR: there is no armature object named '%s' in %s. Armatures in the file: %s"
              % (args.armature, cli.display_path(blend), ", ".join(armatures) or "none"))
        return cli.finish(1)

    def pick(names, kind):
        found = []
        for name in names:
            obj = bpy.data.objects.get(name)
            if obj is None:
                print("ERROR: there is no %s object named '%s'." % (kind, name))
                return None
            found.append(obj)
        return found

    meshes = None
    if args.meshes:
        meshes = pick(args.meshes, "mesh")
        if meshes is None:
            return cli.finish(1)
    anim_object = None
    if args.anim_object:
        picked = pick([args.anim_object], "animated")
        if picked is None:
            return cli.finish(1)
        anim_object = picked[0]

    print("Source: %s, armature '%s'" % (cli.display_path(blend), arm_obj.name))
    if not args.skip_check:
        options = validation.Options(fps=args.fps, max_influences=args.max_influences,
                                     action_names=args.actions, anim_object=anim_object,
                                     check_meshes=not args.no_mesh, check_actions=not args.no_animations,
                                     mesh_objects=meshes)
        report = validation.validate(scene, arm_obj, options)
        print(report.format())
        if report.errors and not args.force:
            print("NOT EXPORTED: fix the errors above and run again (or pass --force to export anyway).")
            return cli.finish(2)

    try:
        manifest = export.export_character(
            scene, arm_obj, out_dir, mesh_objects=meshes, action_names=args.actions, anim_object=anim_object,
            mesh_name=args.mesh_name, write_mesh=not args.no_mesh, write_animations=not args.no_animations,
            source_label=os.path.basename(blend))
    except export.ExportError as error:
        print("ERROR: %s" % error)
        return cli.finish(1)
    count = len(manifest["animations"]) + (1 if manifest["mesh"] else 0)
    print("Exported %d FBX file(s) to %s" % (count, cli.display_path(out_dir)))
    return cli.finish(0)


if __name__ == "__main__":
    main()
