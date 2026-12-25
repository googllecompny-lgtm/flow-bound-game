"""Shared set-up: makes the package importable and builds the sample project in a temporary folder."""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
TOOL_DIR = TESTS_DIR.parent
REPOSITORY = TOOL_DIR.parents[1]
for folder in (TOOL_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import sample  # noqa: E402
from movenumbers import checks  # noqa: E402


@pytest.fixture
def make_project(tmp_path):
    """make_project(csv=..., character=...) writes a sample project and returns its root folder."""
    counter = itertools.count()

    def _make(**changed) -> Path:
        return sample.write_project(tmp_path / ("repo%d" % next(counter)), **changed)

    return _make


@pytest.fixture
def check_project(make_project):
    """check_project(csv=...) writes a sample project, runs every check and returns the result."""

    def _check(**changed) -> checks.Checked:
        return checks.load_and_run(make_project(**changed))

    return _check


def codes(checked, level=None):
    """The codes of the findings, for short assertions."""
    return [f.code for f in checked.findings if level is None or f.level == level]


def find(checked, code):
    """Every finding with one code."""
    return [f for f in checked.findings if f.code == code]
