"""The report: its shape, the hand-checked numbers in it, and observations that follow the numbers."""

import re

import pytest

import sample
from movenumbers import checks, derive, report

DATE = "25 December 2026"


def build(make_project, **changed):
    return report.build(checks.load_and_run(make_project(**changed)), DATE)


def observations(make_project, **changed):
    checked = checks.load_and_run(make_project(**changed))
    return report.stands_out(derive.derive(checked.inputs, checked.table))


@pytest.fixture
def text(make_project):
    return build(make_project)


# ---- Shape -----------------------------------------------------------------------------------

def test_says_it_is_generated_with_the_date_and_the_command(text):
    lines = text.splitlines()
    assert lines[0] == "# Numbers report: what the move table means in play"
    assert lines[2].startswith("**Generated file. Do not edit it by hand.** It was written on 25 December 2026")
    assert "python3 tools/numbers/moves.py report" in text
    assert "Nothing was measured in a running game" in text


def test_lists_every_input_with_a_fingerprint(text):
    for relative in sample.FILES.values():
        assert re.search(r"\| `%s` \| [^|]+ \| `[0-9a-f]{12}` \|" % re.escape(relative), text), relative


def test_has_every_section_in_order(text):
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Inputs", "## 1. Is the table sound?", "## 2. The moves at a glance", "## 3. Damage", "## 4. Energy",
        "## 5. Bringing 100 health to zero", "## 6. Can the defender react?", "## 7. Shots that fall", "## 8. Dash",
        "## 9. Movement", "## 10. What stands out", "## 11. Where each number comes from",
        "## 12. What this report does not know"]


def test_tables_are_well_formed(text):
    width = None
    for line in text.splitlines():
        if line.startswith("|"):
            cells = line.count("|")
            assert width is None or cells == width, line
            width = cells
        else:
            width = None


def test_is_the_same_every_time(make_project):
    root = make_project()
    assert report.build(checks.load_and_run(root), DATE) == report.build(checks.load_and_run(root), DATE)


def test_ends_with_one_line_break_and_has_no_trailing_spaces(text):
    assert text.endswith(".\n") and not text.endswith("\n\n")
    assert not [line for line in text.splitlines() if line != line.rstrip()]


# ---- Numbers checked by hand (see test_derive.py for the arithmetic) ---------------------------

@pytest.mark.parametrize("row", [
    "| LightShot | 130 ms | 240 ms | 370 ms | 6 | 7 | 5200 cm/s | 10 cm | 60 m | 45 cm | 140 ms |",
    "| HeavyShot | 480 ms | 420 ms | 900 ms | 22 | 19 | 3400 cm/s | 22 cm | 50 m | 190 cm | 320 ms |",
    "| Dash | 520 cm | 200 ms | 2600 cm/s | 25 |",
    "| LightShot | 18.92 | 1.17 | 14.00 |",
    "| HeavyShot | 21.11 | 0.86 | 10.36 |",
    "| LightShot | 6 | 61 shots | 22.57 s | 427 | one shot every 0.5 s |",
    "| HeavyShot | 22 | 7 shots | 6.3 s | 133 | one shot every 1.83 s |",
    "| Dash | 25 | 4 dashes | 0.8 s |  | one dash every 2.08 s |",
    "| LightShot | 15 | 90 | 5.31 s | 5.5 s | 5.69 s |",
    "| HeavyShot | 6 | 132 | 4.98 s | 5.27 s | 5.57 s |",
    "| 10 m | 192 ms | -68 ms | -133 ms | +62 ms | -3 ms |",
    "| 20 m | 385 ms | +125 ms | +60 ms | +255 ms | +190 ms |",
    "| 5 m | 147 ms | -113 ms | -178 ms | +367 ms | +302 ms |",
    "| LightShot | 48 cm | 18 ms | 77 ms | 151 ms |",
    "| HeavyShot | 60 cm | 23 ms | 97 ms | 171 ms |",
    "| 20 m | 588 ms | 42 cm |",
    "| 40 m | 1176 ms | 170 cm |",
    "| 50 m, where the shot is removed | 1471 ms | 265 cm |",
    "| Jump height | 147 cm |",
    "| Air time of a jump on flat ground | 0.78 s |",
    "| Double-jump height | 295 cm |",
    "| Longest flat jump, one jump | 4.81 m |",
    "| Flat double jump, second jump at the top | 8.21 m |",
    "| Flat double jump, second jump just before landing | 9.62 m |",
    "| Stopping from walking speed | about 0.08 s, over about 19 cm |",
    "| Jump launch speed | 760 cm/s | SpikeCharacter.cpp, line 15 |",
    "| World gravity | -980 cm/s2 | engine default (not set in DefaultEngine.ini) |",
    "| Reaction time of a defender (plan's assumption) | 200 to 250 ms | 01-plan.md |",
])
def test_rows_of_the_report(text, row):
    assert row in text


@pytest.mark.parametrize("sentence", [
    "A full bar holds 100 energy. It refills at 12 a second, in steps of 1.2 every 0.1 s. An empty bar is full again after 8.33 s.",
    "Best case for the defender: 200 + 60 = 260 ms. Worst case: 250 + 75 = 325 ms.",
    "Too close to react: inside 6.8 m to 10.1 m when the defender reacts to the wind-up, inside 13.5 m to 16.9 m",
    "the shot touches flat ground after 31.9 m, short of its range of 50 m",
    "**Dash** covers 520 cm in 200 ms: 2600 cm/s, 4.2 times walking speed.",
    "It costs 25 energy, so a full bar holds 4 dashes.",
    "In one network round trip of 150 ms this dash covers 390 cm. That is above this tool's rule of thumb of 256 cm",
    "Dividing the speed by BrakingDecelerationWalking alone would give 0.18 s",
])
def test_sentences_of_the_report(text, sentence):
    assert sentence in text


def test_formulas_are_stated(text):
    for key in ("dps", "damage_per_energy", "sustain", "hits_to_zero", "time_to_zero", "travel", "left", "drop",
                "landing", "dash_speed", "dashes_per_bar"):
        formula = derive.FORMULAS[key]
        assert formula[0].upper() + formula[1:] in text, key
    for key in ("gravity", "jump_height", "air_time"):
        assert derive.FORMULAS[key].split(" = ", 1)[1] in text, key


def test_assumptions_are_called_assumptions(text):
    assert "Both are assumptions, not measurements" in text
    assert "This is a rule of thumb, not a limit in the engine." in text
    assert "Every shot is assumed to hit." in text


# ---- Section 1 -------------------------------------------------------------------------------

def test_warnings_are_listed_in_section_one(text):
    assert "**Yes, with 1 warning to read.**" in text
    assert "- line 4, Dash, column DashDuration: the dash moves at 2600 cm/s" in text


def test_a_table_without_warnings_says_so(make_project):
    quiet = build(make_project, csv=sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "DashDistance", "340")),
                  move_fallback=sample.MOVE_FALLBACK.replace("DashDistance = 520.f", "DashDistance = 340.f"))
    assert "**Yes.** The check found no errors and no warnings" in quiet
    assert "That is within this tool's rule of thumb" in quiet


# ---- What stands out -------------------------------------------------------------------------

def test_what_stands_out_today(make_project):
    titles = [title for title, _ in observations(make_project)]
    assert titles == [
        "The heavy shot wins a short burst and loses a long exchange.",
        "Energy limits HeavyShot and hardly matters for the rest.",
        "HeavyShot can always be reacted to; LightShot cannot at close range.",
        "HeavyShot has to be aimed high at long range.",
        "A HeavyShot hit at long range guarantees a LightShot hit.",
        "The dash is fast for a game played over a network.",
        "A double jump clears cover up to 295 cm high and gaps up to 9.6 m wide.",
    ]


def test_what_stands_out_gives_its_numbers(make_project):
    found = dict(observations(make_project))
    burst = found["The heavy shot wins a short burst and loses a long exchange."]
    assert "21.11 damage a second, 12% more than the 18.92 of LightShot" in burst
    assert "0.86 damage, 26% less than the 1.17 of LightShot" in burst
    assert "5.31 s with LightShot (15 hits) and 4.98 s with HeavyShot (6 hits)" in burst
    energy = found["Energy limits HeavyShot and hardly matters for the rest."]
    assert "pays for 61 in a row" in energy and "room for 46 misses" in energy and "room for 1 miss." in energy
    assert "One Dash costs as much as 4.2 LightShot or 1.1 HeavyShot." in energy
    combo = found["A HeavyShot hit at long range guarantees a LightShot hit."]
    assert "HeavyShot followed at once by LightShot, from 22.6 m out to 50 m" in combo
    assert "at least 230 ms to act" in combo


def test_observations_follow_the_numbers(make_project):
    # A heavy shot that is cheap and strong beats the light shot on both counts.
    strong = sample.set_cell(sample.set_cell(sample.HEAVY_LINE, "EnergyCost", "5"), "Damage", "30")
    titles = [title for title, _ in observations(make_project, csv=sample.csv_with(heavy=strong))]
    assert "The heavy shot beats the light shot on damage and on energy." in titles
    assert "Energy rarely runs out." in titles

    # A weak heavy shot loses on both.
    weak = sample.set_cell(sample.HEAVY_LINE, "Damage", "10")
    titles = [title for title, _ in observations(make_project, csv=sample.csv_with(heavy=weak))]
    assert "The heavy shot is weaker than the light shot on damage and on energy." in titles

    # A slow dash is within the rule of thumb.
    slow = sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "DashDistance", "300"))
    titles = [title for title, _ in observations(make_project, csv=slow)]
    assert "The dash is within the tool's rule of thumb for network play." in titles

    # The heavy-then-light combo starts at 22.6 m. A heavy shot that only reaches 20 m has none.
    short = sample.csv_with(heavy=sample.set_cell(sample.HEAVY_LINE, "MaxRange", "2000"))
    found = dict(observations(make_project, csv=short))
    assert "That holds at every distance" in found["No hit leads to a second hit the target cannot avoid."]

    # A long light wind-up makes every shot readable.
    readable = sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "StartupTime", "0.4"))
    titles = [title for title, _ in observations(make_project, csv=readable)]
    assert "Every shot can be reacted to at any distance." in titles


def test_report_copes_with_a_table_that_has_fewer_kinds_of_move(make_project):
    only_light = sample.HEADER_CELLS + "\n" + sample.LIGHT_LINE + "\n"
    text = build(make_project, csv=only_light)
    assert "No shot in the table falls" in text and "The table holds no dash." in text
    titles = [title for title, _ in observations(make_project, csv=only_light)]
    assert not any("heavy shot" in title.lower() for title in titles)
    only_dash = sample.HEADER_CELLS + "\n" + sample.DASH_LINE + "\n"
    text = build(make_project, csv=only_dash)
    assert "## 3. Damage" not in text and "## 8. Dash" in text


def test_one_jump_only(make_project):
    text = build(make_project, character=sample.CHARACTER.replace("JumpMaxCount = 2;", "JumpMaxCount = 1;"))
    assert "Double-jump height" not in text
    assert "The character has one jump only, so there is no double jump." in text
    assert "A jump clears cover up to 147 cm high and gaps up to 4.8 m wide." in text
