"""Run the tests of the character pipeline.

Run with the bpy module:
    python Art/Characters/tests/run_tests.py
or with a normal Blender:
    blender --background --python Art/Characters/tests/run_tests.py

Optional arguments (after a "--" marker):
    -k PATTERN   run only the tests whose name contains PATTERN
    -v           print every test name

The tests build their scenes in code and write only to a temporary folder.
The exit code is 0 when every test passes.
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from charpipe import cli  # noqa: E402


def main():
    args = cli.script_args()
    loader = unittest.TestLoader()
    if "-k" in args:
        loader.testNamePatterns = ["*%s*" % args[args.index("-k") + 1]]
    suite = loader.discover(HERE, pattern="test_*.py", top_level_dir=HERE)
    result = unittest.TextTestRunner(verbosity=2 if "-v" in args else 1).run(suite)
    cli.finish(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
