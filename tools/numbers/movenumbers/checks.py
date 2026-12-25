"""Runs every check on the loaded inputs and collects the findings in one place."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from . import fmt, loader, paths, rules, schema
from .loader import Inputs
from .model import ERROR, NOTE, WARNING, Finding, MoveTable, count


#: Findings after which the table could not be read at all.
UNREADABLE = frozenset({"no-table", "unreadable-table", "no-struct", "no-fields", "empty-table", "no-header",
                        "no-name-column"})


@dataclass
class Checked:
    """The table as far as it could be read, and everything the tool has to say about it."""

    inputs: Inputs
    table: MoveTable = field(default_factory=MoveTable)
    findings: List[Finding] = field(default_factory=list)

    def of_level(self, level: str) -> List[Finding]:
        return [finding for finding in self.findings if finding.level == level]

    @property
    def errors(self) -> int:
        return count(self.findings, ERROR)

    @property
    def warnings(self) -> int:
        return count(self.findings, WARNING)

    @property
    def notes(self) -> int:
        return count(self.findings, NOTE)

    def summary(self) -> str:
        return "%s, %s, %s" % (fmt.plural(self.errors, "error"), fmt.plural(self.warnings, "warning"),
                               fmt.plural(self.notes, "note"))


def _input_findings(inputs: Inputs) -> List[Finding]:
    """Numbers the tool could not read from the project today."""
    findings: List[Finding] = []
    for key, item in inputs.files.items():
        if item.exists or key in paths.REQUIRED_FILES:
            continue
        findings.append(Finding(
            WARNING, "input-missing",
            "%s was not found. Every number that comes from it is a value the tool remembers from "
            "25 December 2026, or the engine's own default." % item.relative))
    for fact in inputs.stale_facts():
        if not inputs.files_exist_for(fact):
            continue  # the missing file is reported once, above
        findings.append(Finding(
            WARNING, "stale-number",
            "%s: %s. The tool used %s%s, the value it knew on 25 December 2026. Check the code and update "
            "the pattern in tools/numbers/movenumbers/loader.py."
            % (fact.label, fact.detail, fmt.exact(fact.value), " " + fact.unit if fact.unit else "")))
    if inputs.regen_formula_matches is False:
        findings.append(Finding(
            WARNING, "regen-formula",
            "%s no longer adds EnergyRegenPerSecond x EnergyRegenPeriod at each step of the regeneration "
            "effect, which is what this tool assumes. Its energy numbers may be wrong until "
            "tools/numbers/movenumbers/loader.py is brought in line with the code."
            % inputs.files["effects"].relative.rsplit("/", 1)[-1]))
    if inputs.plan.not_found and inputs.files["plan"].exists:
        findings.append(Finding(
            NOTE, "plan-sentence-missing",
            "the plan no longer holds the sentences these ranges were read from (%s). The tool used the "
            "ranges it knew on 25 December 2026." % ", ".join(inputs.plan.not_found)))
    return findings


def run(inputs: Inputs) -> Checked:
    """Schema check, comparison with the built-in copy, sanity rules, and notes on unreadable inputs."""
    table, findings = schema.check(inputs)
    checked = Checked(inputs=inputs, table=table, findings=list(findings))
    if any(f.code in UNREADABLE for f in findings):
        return checked  # one clear error; nothing else can be said about the table
    checked.findings.extend(rules.check(inputs, table))
    if table.rows:
        checked.findings.extend(schema.compare_fallback(inputs, table))
    checked.findings.extend(_input_findings(inputs))
    return checked


def load_and_run(root=None, csv_path=None, overrides=None) -> Checked:
    return run(loader.load(root, csv_path, overrides))
