"""Lets the package run as ``python3 -m movenumbers`` from the folder tools/numbers."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
