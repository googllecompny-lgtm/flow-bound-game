"""Check the coverage table and draw it as one picture.

What it makes:
    coverage_totals.csv   counts of good / usable placeholder / none, for the
                          full (paid) libraries and for the free download only
    docs/art/previews/animlib/animlib_coverage_chart.png
                          the coverage table as a chart for a quick read

What it checks first: every library clip named in coverage_shared_set.csv is
really in published_clips.csv (the author's own list), every clip named in the
"free" column carries the author's free tag, and every rating is one of
good / usable placeholder / none. It stops with an error if not.

The ratings themselves are judgements made from clip NAMES and the author's
tags, because the files could not be downloaded in a cloud session. Nobody
has watched these clips for this project yet.

How to run, from any folder (plain Python 3.8+ with Pillow; no Blender):
    python3 make_coverage_chart.py
Re-running overwrites both outputs.
"""

import csv
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
COVERAGE = os.path.join(HERE, "coverage_shared_set.csv")
PUBLISHED = os.path.join(HERE, "published_clips.csv")
TOTALS = os.path.join(HERE, "coverage_totals.csv")
CHART = os.path.join(REPO_ROOT, "docs", "art", "previews", "animlib", "animlib_coverage_chart.png")
RATINGS = ("good", "usable placeholder", "none")
# Colour carries the rating; everything else is neutral grey.
COLOURS = {"good": (46, 125, 90), "usable placeholder": (214, 158, 46), "none": (176, 64, 60)}
TEXT_ON = {"good": (255, 255, 255), "usable placeholder": (30, 30, 30), "none": (255, 255, 255)}
SHORT = {"good": "good", "usable placeholder": "placeholder", "none": "none"}


def font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"] if bold
             else ["DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf", "arial.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def load():
    with open(COVERAGE, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    with open(PUBLISHED, newline="", encoding="utf-8") as handle:
        published = list(csv.DictReader(handle))
    known = {}
    for row in published:
        known.setdefault(row["clip"], []).append(row)
    errors = []
    for row in rows:
        where = "row %s (%s)" % (row["number"], row["needed_clip"])
        for column in ("fit_full", "fit_free_only"):
            if row[column] not in RATINGS:
                errors.append("%s: %s is %r" % (where, column, row[column]))
        for column, fit in (("library_clips_full", "fit_full"), ("library_clips_free", "fit_free_only")):
            names = [n for n in row[column].split(";") if n]
            if bool(names) != (row[fit] != "none"):
                errors.append("%s: %s and %s disagree" % (where, column, fit))
            for name in names:
                if name not in known:
                    errors.append("%s: %s is not in published_clips.csv" % (where, name))
                elif column == "library_clips_free" and not any(
                        k["in_free_standard_download"] == "yes" for k in known[name]):
                    errors.append("%s: %s is not tagged as free by the author" % (where, name))
        if row["tiers_needed_full"] == "free":
            for name in row["library_clips_full"].split(";"):
                if name in known and not any(k["in_free_standard_download"] == "yes" for k in known[name]):
                    # A free first choice may be followed by paid alternatives; only the first must be free.
                    if name == row["library_clips_full"].split(";")[0]:
                        errors.append("%s: first clip %s is marked free but is not tagged free" % (where, name))
    return rows, errors


def totals(rows):
    out = []
    for label, column in (("full libraries (free and paid parts)", "fit_full"),
                          ("free Standard downloads only", "fit_free_only")):
        counts = {rating: sum(1 for r in rows if r[column] == rating) for rating in RATINGS}
        out.append((label, counts))
    return out


def write_totals(rows, summary):
    with open(TOTALS, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["scope", "needed_clips", "good", "usable_placeholder", "none",
                         "good_percent", "good_or_placeholder_percent"])
        for label, counts in summary:
            n = len(rows)
            writer.writerow([label, n, counts["good"], counts["usable placeholder"], counts["none"],
                             round(100.0 * counts["good"] / n), round(100.0 * (n - counts["none"]) / n)])


def draw(rows, summary):
    width = 1600
    margin, row_h, head_h = 28, 38, 208
    col_name, col_full, col_free = 28, 520, 1060
    chip_w = 124
    groups = []
    for row in rows:
        if not groups or groups[-1] != row["group"]:
            groups.append(row["group"])
    height = head_h + len(rows) * row_h + len(groups) * 30 + 150
    image = Image.new("RGB", (width, height), (242, 242, 242))
    d = ImageDraw.Draw(image)
    f_title, f_sub, f_head = font(30, True), font(17), font(18, True)
    f_row, f_small, f_chip = font(17), font(14), font(14, True)
    ink, soft = (40, 40, 40), (105, 105, 105)

    d.rectangle([0, 0, width, 124], fill=(92, 92, 92))
    d.text((margin, 18), "How much of the shared animation set could start from the CC0 library?",
           font=f_title, fill=(255, 255, 255))
    d.text((margin, 62), "Quaternius Universal Animation Library 1 and 2, matched against the %d clips "
           "every character needs before any element exists." % len(rows), font=f_sub, fill=(235, 235, 235))
    d.text((margin, 88), "Judged from clip NAMES and the author's tags on 25 December 2026. "
           "The files could not be downloaded here, so nobody has watched the motion yet.",
           font=f_sub, fill=(255, 224, 160))

    y = 140
    d.text((col_name, y), "Clip the game needs", font=f_head, fill=ink)
    d.text((col_full, y), "Full libraries (free + paid parts)", font=f_head, fill=ink)
    d.text((col_free, y), "Free downloads only", font=f_head, fill=ink)
    y += 28
    for x, (label, counts) in zip((col_full, col_free), summary):
        text = "%d good, %d placeholder, %d none" % (counts["good"], counts["usable placeholder"], counts["none"])
        d.text((x, y), text, font=f_sub, fill=soft)
    y = head_h

    def chip(x, top, rating):
        d.rounded_rectangle([x, top + 5, x + chip_w, top + row_h - 7], radius=6, fill=COLOURS[rating])
        label = SHORT[rating]
        w = d.textlength(label, font=f_chip)
        d.text((x + (chip_w - w) / 2, top + 10), label, font=f_chip, fill=TEXT_ON[rating])

    def clip_text(x, top, names, limit):
        text = ", ".join(n for n in names.split(";") if n) or "nothing listed"
        while d.textlength(text, font=f_small) > limit and len(text) > 4:
            text = text[:-4] + "..."
        d.text((x + chip_w + 12, top + 11), text, font=f_small, fill=ink if names else soft)

    group = None
    stripe = False
    for row in rows:
        if row["group"] != group:
            group = row["group"]
            d.text((col_name, y + 6), group.upper(), font=f_chip, fill=soft)
            d.line([col_name, y + 28, width - margin, y + 28], fill=(190, 190, 190), width=1)
            y += 30
            stripe = False
        if stripe:
            d.rectangle([margin - 8, y, width - margin + 8, y + row_h - 2], fill=(232, 232, 232))
        stripe = not stripe
        d.text((col_name, y + 8), "%2d  %s" % (int(row["number"]), row["needed_clip"]), font=f_row, fill=ink)
        chip(col_full, y, row["fit_full"])
        clip_text(col_full, y, row["library_clips_full"], col_free - col_full - chip_w - 28)
        chip(col_free, y, row["fit_free_only"])
        clip_text(col_free, y, row["library_clips_free"], width - margin - col_free - chip_w - 16)
        y += row_h

    y += 16
    x = margin
    for rating, meaning in (("good", "a clip named for this purpose"),
                            ("usable placeholder", "right kind of motion, wrong details"),
                            ("none", "nothing fits; must be made")):
        chip(x, y - 4, rating)
        d.text((x + chip_w + 10, y + 5), meaning, font=f_small, fill=ink)
        x += chip_w + 24 + int(d.textlength(meaning, font=f_small)) + 30
    y += 44
    for line in (
        "Paid parts: library 1 'Pro' 9.99 or 'Source' 14.99 US dollars, library 2 'Source' 14.99 "
        "(prices shown on quaternius.com on 25 December 2026). Licence on both pack pages: CC0.",
        "Source table with the reasons for every rating: Art/AnimLibrary/coverage_shared_set.csv. "
        "Full write-up: docs/art/cc0-animation-survey.md.",
    ):
        d.text((margin, y), line, font=f_small, fill=soft)
        y += 22
    os.makedirs(os.path.dirname(CHART), exist_ok=True)
    image = image.crop((0, 0, width, y + 14))
    image.save(CHART, optimize=True)
    return image.size, os.path.getsize(CHART)


def main():
    rows, errors = load()
    if errors:
        for error in errors:
            print("ERROR:", error)
        return 1
    summary = totals(rows)
    write_totals(rows, summary)
    for label, counts in summary:
        print("%-40s %d needed: %d good, %d usable placeholder, %d none"
              % (label, len(rows), counts["good"], counts["usable placeholder"], counts["none"]))
    size, weight = draw(rows, summary)
    print("wrote %s (%dx%d px, %d bytes)" % (os.path.relpath(CHART, REPO_ROOT), size[0], size[1], weight))
    print("wrote %s" % os.path.relpath(TOTALS, REPO_ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
