"""Read exported FBX files back and check them against the export manifest.

Prints a pass/fail table. Checks, without Unreal Engine: bone count equals
the deform-bone count, no leaf bones, root bone scale 1, every node scale 1,
the character's height in the file's units, root travel, frame ranges, key
counts, skin weights, and (with Blender's importer) that every bone is where
the source rig had it at the first, middle and last frame of every clip.

Needs a folder written by export_character.py (FBX files plus export_manifest.json).

Run with the bpy module:
    python Art/Characters/roundtrip_check.py -- --dir FOLDER
or with a normal Blender:
    blender --background --python Art/Characters/roundtrip_check.py -- --dir FOLDER

With no arguments it checks Art/Export/Characters/TestMannequin with the
extra test-mannequin checks (180 cm, 300 cm of root travel, limb-sweep angles).

Arguments (after the "--" marker):
    --dir FOLDER        the export folder to check
    --test-mannequin    add the checks that only hold for the test mannequin
    --markdown FILE     also write the table as Markdown to FILE
    --no-blender-import use only the stand-alone file reader

The exit code is 0 when every check passes and 1 otherwise.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from charpipe import cli, roundtrip, rules  # noqa: E402


def main():
    parser = argparse.ArgumentParser(prog="roundtrip_check.py", description=__doc__.split("\n")[0])
    parser.add_argument("--dir", default=None)
    parser.add_argument("--test-mannequin", action="store_true")
    parser.add_argument("--markdown", default=None)
    parser.add_argument("--no-blender-import", action="store_true")
    args = parser.parse_args(cli.script_args())

    folder = args.dir
    test_mannequin = args.test_mannequin
    if folder is None:
        folder = os.path.join(cli.default_paths()["export"], "TestMannequin")
        test_mannequin = True
    folder = os.path.abspath(folder)
    if not os.path.exists(os.path.join(folder, rules.MANIFEST_NAME)):
        print("ERROR: no %s in %s. Run export_character.py first." % (rules.MANIFEST_NAME, cli.display_path(folder)))
        return cli.finish(1)

    rows = roundtrip.run(folder, test_mannequin=test_mannequin, use_blender=not args.no_blender_import)
    print("")
    print("Round-trip check of %s" % cli.display_path(folder))
    print(roundtrip.format_table(rows))
    if args.markdown:
        path = os.path.abspath(args.markdown)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(roundtrip.format_markdown(rows) + "\n")
        print("Wrote %s" % cli.display_path(path))
    return cli.finish(0 if roundtrip.all_passed(rows) else 1)


if __name__ == "__main__":
    main()
