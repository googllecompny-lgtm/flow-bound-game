"""The command line. See tools/numbers/README.md for the commands."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import checks, paths
from .model import ERROR, NOTE, WARNING

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_CANNOT_RUN = 2

_HEADINGS = (
    (ERROR, "Errors (fix these before a play test)"),
    (WARNING, "Warnings (the table loads; check that each one is meant)"),
    (NOTE, "Notes"),
)


def _add_input_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--csv", metavar="FILE", help="check this copy of the move table instead of the project's")
    parser.add_argument("--header", metavar="FILE",
                        help="read the row struct from this copy of SpikeMoveData.h instead of the project's")
    parser.add_argument("--root", metavar="DIR", help="the repository to read (default: the one this tool is in)")


def _load(args: argparse.Namespace) -> checks.Checked:
    overrides: Dict[str, Path] = {}
    if args.header:
        overrides["move_struct"] = Path(args.header)
    return checks.load_and_run(Path(args.root) if args.root else None,
                               Path(args.csv) if args.csv else None, overrides)


def _print_findings(checked: checks.Checked, out) -> None:
    for level, heading in _HEADINGS:
        found = checked.of_level(level)
        if not found:
            continue
        print(heading, file=out)
        for finding in found:
            print("  - %s" % finding.text(), file=out)
        print(file=out)


def cmd_validate(args: argparse.Namespace, out=None) -> int:
    out = out or sys.stdout
    checked = _load(args)
    inputs = checked.inputs
    fields = inputs.reflected_fields()
    print("Move table  %s" % inputs.files["csv"].relative, file=out)
    print("Row struct  %s in %s (%s)" % (paths.ROW_STRUCT_NAME, inputs.files["move_struct"].relative,
                                         "%d fields" % len(fields) if fields else "not read"), file=out)
    names = ", ".join(row.name for row in checked.table.rows)
    print("Rows read   %d%s" % (len(checked.table.rows), ": " + names if names else ""), file=out)
    print(file=out)
    _print_findings(checked, out)

    failed = checked.errors > 0 or (args.strict and checked.warnings > 0)
    if checked.errors:
        verdict = "The table is broken: do not play test with it."
    elif checked.warnings and args.strict:
        verdict = "No errors, but --strict treats warnings as failures."
    elif checked.warnings:
        verdict = "The table can be used. Read the warnings."
    else:
        verdict = "The table can be used."
    print("Result: %s. %s" % (checked.summary(), verdict), file=out)
    return EXIT_PROBLEMS if failed else EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="moves.py",
        description="Checks the spike's move table and works out what its numbers mean in play.")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    commands.required = True

    validate = commands.add_parser(
        "validate", help="check the move table; the exit code is 1 when it has errors",
        description="Checks the move table against the row struct in the code, the built-in copy of the "
                    "table and a set of sanity rules. Exit code 0: no errors. 1: errors. 2: could not run.")
    _add_input_options(validate)
    validate.add_argument("--strict", action="store_true", help="also fail (exit code 1) when there are warnings")
    validate.set_defaults(run=cmd_validate)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except BrokenPipeError:
        return EXIT_OK
    except OSError as error:
        print("moves.py: %s" % error, file=sys.stderr)
        return EXIT_CANNOT_RUN
