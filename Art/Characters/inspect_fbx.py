"""Check FBX files against the export rules, whatever program wrote them.

Use it on files from another exporter (Auto-Rig Pro, the Blender for Unreal
Engine add-on, Blender's File > Export) before importing them into Unreal.
For files from export_character.py, roundtrip_check.py checks more, because
it can compare them with the source rig.

Needs only Python 3; Blender is not used.

Run:
    python3 Art/Characters/inspect_fbx.py FILE.fbx [FILE.fbx ...]
    python3 Art/Characters/inspect_fbx.py FOLDER

The exit code is 0 when no rule fails in any file and 1 otherwise.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from charpipe import cli, fbx_inspect  # noqa: E402


def main():
    args = cli.script_args()
    paths = []
    for arg in args:
        if os.path.isdir(arg):
            paths += sorted(os.path.join(arg, name) for name in os.listdir(arg) if name.lower().endswith(".fbx"))
        else:
            paths.append(arg)
    if not paths:
        print(__doc__)
        return cli.finish(1)
    ok = True
    for path in paths:
        try:
            lines = fbx_inspect.inspect(path)
        except (OSError, ValueError) as error:
            print("%s\n  FAIL  could not be read: %s" % (os.path.basename(path), error))
            ok = False
            continue
        print(fbx_inspect.format_lines(path, lines))
        ok = ok and fbx_inspect.passed(lines)
    return cli.finish(0 if ok else 1)


if __name__ == "__main__":
    main()
