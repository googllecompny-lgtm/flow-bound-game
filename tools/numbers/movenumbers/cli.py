"""The command line. See tools/numbers/README.md for the commands."""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import checks, fmt, metrics, paths, report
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


def today_text() -> str:
    """Today's date in words, such as 25 December 2026."""
    today = datetime.date.today()
    return "%d %s %d" % (today.day, today.strftime("%B"), today.year)


def _numbers_can_be_worked_out(checked: checks.Checked, what: str, out) -> bool:
    """False, with the reason printed, when the table has errors or an input file is missing."""
    if checked.errors:
        print("%s: the move table has %s. Fix them first." % (what, fmt.plural(checked.errors, "error")), file=out)
        print(file=out)
        for finding in checked.of_level(ERROR):
            print("  - %s" % finding.text(), file=out)
        return False
    missing = checked.inputs.missing_files()
    if missing:
        print("%s: these files were not found, and the numbers cannot be worked out without them:" % what, file=out)
        for item in missing:
            print("  - %s" % item.relative, file=out)
        return False
    return True


def cmd_report(args: argparse.Namespace, out=None) -> int:
    out = out or sys.stdout
    checked = _load(args)
    if not _numbers_can_be_worked_out(checked, "The report was not written", out):
        return EXIT_PROBLEMS
    text = report.build(checked, args.date or today_text())
    if args.stdout:
        out.write(text)
        return EXIT_OK
    target = Path(args.output) if args.output else checked.inputs.root / paths.DEFAULT_REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.encode("utf-8"))
    print("Wrote %s (%d lines)." % (target, text.count("\n")), file=out)
    if checked.warnings:
        print("The table has %s. Section 1 of the report lists %s."
              % (fmt.plural(checked.warnings, "warning"), "it" if checked.warnings == 1 else "them"), file=out)
    return EXIT_OK


def cmd_metrics(args: argparse.Namespace, out=None) -> int:
    out = out or sys.stdout
    checked = _load(args)
    if not _numbers_can_be_worked_out(checked, "The movement numbers were not worked out", out):
        return EXIT_PROBLEMS
    if args.compare is None:
        out.write(metrics.to_json(metrics.build(checked)))
        return EXIT_OK
    shown = args.compare or metrics.ARENA_METRICS
    path = Path(args.compare) if args.compare else checked.inputs.root / metrics.ARENA_METRICS
    try:
        arena = metrics.read_arena_file(path)
    except metrics.ArenaFileError as error:
        print("Nothing was compared: %s." % error, file=out)
        return EXIT_CANNOT_RUN
    rows = metrics.compare(checked, arena)
    out.write(metrics.comparison_text(rows, shown))
    differs = metrics.count(rows, "different") + metrics.count(rows, "missing in the spike")
    return EXIT_PROBLEMS if differs else EXIT_OK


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

    write = commands.add_parser(
        "report", help="write docs/design/numbers-report.md",
        description="Works out what the numbers mean in play and writes the report for designers. "
                    "Writes nothing, and exits with 1, when the table has errors.")
    _add_input_options(write)
    write.add_argument("--output", metavar="FILE", help="write here instead of %s" % paths.DEFAULT_REPORT)
    write.add_argument("--stdout", action="store_true", help="print the report instead of writing a file")
    write.add_argument("--date", metavar="TEXT", help="the date to print in the report (default: today)")
    write.set_defaults(run=cmd_report)

    numbers = commands.add_parser(
        "metrics", help="print the movement numbers as JSON, or compare them with the arena's copy",
        description="Prints the character's movement numbers (body, walking, jumping, dash) and what follows "
                    "from them as JSON. With --compare, lists every number in the arena's copy next to the "
                    "spike's value instead; the exit code is then 1 when any number differs.")
    _add_input_options(numbers)
    numbers.add_argument("--compare", metavar="FILE", nargs="?", const="", default=None,
                         help="compare with this metrics file (default: %s) instead of printing JSON"
                              % metrics.ARENA_METRICS)
    numbers.set_defaults(run=cmd_metrics)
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
