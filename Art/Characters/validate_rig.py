"""Check a rig in a .blend file against the export rules, without exporting.

Prints every broken rule in plain words with a suggested fix. Nothing in the
file is changed or saved.

Run with the bpy module:
    python Art/Characters/validate_rig.py -- --blend FILE.blend --armature NAME
or with a normal Blender:
    blender --background --python Art/Characters/validate_rig.py -- --blend FILE.blend --armature NAME
or on the file that is open in Blender (no --blend):
    blender FILE.blend --background --python Art/Characters/validate_rig.py -- --armature NAME

With no arguments it checks the test mannequin (Art/Source/Characters/SK_TestMannequin.blend).

Arguments (after the "--" marker):
    --blend FILE          the .blend file to open (default: the open file, else the test mannequin)
    --armature NAME       the armature object to check (default: Armature)
    --actions A [A ...]   check only these actions (default: every action that animates the rig)
    --anim-object NAME    the object the actions belong to, when it is not the armature itself
    --fps N               the project's frame rate, 30 or 60 (default 30)
    --max-influences N    most bones allowed on one vertex (default 8)
    --strict              treat a wrong armature name as an error (use this when you export
                          with Blender's own exporter instead of export_character.py)
    --list-rules          print the list of rules and stop

The exit code is 0 when there are no errors (warnings are allowed) and 2 otherwise.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from charpipe import cli, mannequin, rules, validation  # noqa: E402


def main():
    parser = argparse.ArgumentParser(prog="validate_rig.py", description=__doc__.split("\n")[0])
    parser.add_argument("--blend", default=None)
    parser.add_argument("--armature", default=rules.ARMATURE_NAME)
    parser.add_argument("--actions", nargs="+", default=None)
    parser.add_argument("--anim-object", default=None)
    parser.add_argument("--fps", type=int, default=rules.DEFAULT_FPS)
    parser.add_argument("--max-influences", type=int, default=rules.MAX_INFLUENCES)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--list-rules", action="store_true")
    args = parser.parse_args(cli.script_args())

    if args.list_rules:
        for code, text in validation.CODES.items():
            print("%-26s %s" % (code, text))
        return cli.finish(0)

    blend = args.blend
    if blend is None and not bpy.data.filepath:
        blend = os.path.join(cli.default_paths()["source"], mannequin.BLEND_NAME)
    if blend is not None:
        blend = os.path.abspath(blend)
        if not os.path.exists(blend):
            print("ERROR: %s not found." % cli.display_path(blend))
            return cli.finish(1)
        bpy.ops.wm.open_mainfile(filepath=blend)
    scene = bpy.context.scene

    arm_obj = bpy.data.objects.get(args.armature)
    if arm_obj is None or arm_obj.type != 'ARMATURE':
        armatures = sorted(o.name for o in scene.objects if o.type == 'ARMATURE')
        print("ERROR: there is no armature object named '%s' in %s. Armatures in the file: %s"
              % (args.armature, cli.display_path(bpy.data.filepath), ", ".join(armatures) or "none"))
        return cli.finish(1)
    anim_object = None
    if args.anim_object:
        anim_object = bpy.data.objects.get(args.anim_object)
        if anim_object is None:
            print("ERROR: there is no object named '%s'." % args.anim_object)
            return cli.finish(1)

    options = validation.Options(fps=args.fps, max_influences=args.max_influences, action_names=args.actions,
                                 anim_object=anim_object, strict_names=args.strict)
    report = validation.validate(scene, arm_obj, options)
    print(report.format())
    return cli.finish(2 if report.errors else 0)


if __name__ == "__main__":
    main()
