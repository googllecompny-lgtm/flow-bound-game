#!/usr/bin/env python3
"""Move-table validator and numbers report. Run from anywhere:

    python3 tools/numbers/moves.py validate

See tools/numbers/README.md for every command.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from movenumbers.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
