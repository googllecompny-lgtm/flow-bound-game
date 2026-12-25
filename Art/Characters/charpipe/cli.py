"""Command-line handling that works in both ways a Blender script is started.

1. With the bpy module:   python script.py -- --blend file.blend
2. With a normal Blender: blender --background --python script.py -- --blend file.blend

In both cases the script's own arguments are the ones after the "--" marker.
"""

from __future__ import annotations

import os
import sys


def script_args(argv=None):
    """Return the arguments that belong to the script (those after "--")."""
    argv = list(sys.argv if argv is None else argv)
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    try:
        import bpy
        running_inside_blender = not bpy.app.module
    except ImportError:
        running_inside_blender = False
    if running_inside_blender:
        # Every argument without the marker belongs to Blender itself.
        return []
    return argv[1:]


def characters_dir():
    """Art/Characters, the folder that holds the scripts."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def repo_root():
    """The repository root, two levels above Art/Characters."""
    return os.path.dirname(os.path.dirname(characters_dir()))


def default_paths():
    """Where the generated files of the characters track go."""
    root = repo_root()
    return {
        "source": os.path.join(root, "Art", "Source", "Characters"),
        "export": os.path.join(root, "Art", "Export", "Characters"),
        "previews": os.path.join(root, "docs", "art", "previews", "characters"),
    }


def display_path(path):
    """A path for messages: relative to the repository when it is inside it."""
    path = os.path.abspath(path)
    root = repo_root()
    try:
        rel = os.path.relpath(path, root)
    except ValueError:
        return path
    if rel.startswith(".."):
        return path
    return rel.replace(os.sep, "/")


def finish(exit_code):
    """End the script with an exit code that also works inside Blender."""
    sys.stdout.flush()
    sys.stderr.flush()
    if exit_code:
        sys.exit(exit_code)
