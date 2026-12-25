#!/usr/bin/env python3
"""Palette boards for the three identity options (A, B, C).

Run:  python3 docs/design/identity/make_palette_boards.py
Needs: Python 3 and Pillow. Nothing else.
Writes: docs/design/img/identity-A.png, identity-B.png, identity-C.png
        and prints the measured numbers as a table.

What each board shows
  1. The option's palette, each swatch with its hex value and its job.
  2. The two side colours with the shape cue that backs each of them up.
  3. The same two side colours as seen with the three common kinds of
     colour-vision deficiency, with the measured difference between them.

Methods (both published, both written out below so nothing is hidden)
  * Simulation: Machado, Oliveira and Fernandes, "A Physiologically-based
    Model for Simulation of Color Vision Deficiency", IEEE Transactions on
    Visualization and Computer Graphics, 2009. The three matrices below are
    the paper's severity 1.0 (complete) matrices for protanopia,
    deuteranopia and tritanopia. They are applied to linear RGB.
  * Colour difference: CIEDE2000 (CIE 2001; Sharma, Wu and Dalal 2005 give
    the reference implementation notes). About 1 to 2 is the smallest
    difference an eye can see.
  * Contrast: the WCAG 2 relative-luminance contrast ratio. 1 to 1 means
    the same brightness; 3 to 1 is the usual minimum for graphics.

Pass marks (this project's own choice, not a standard)
  * The two side colours must differ by 20 or more (CIEDE2000) in normal
    vision and in all three simulations.
  * Each side colour must differ from the surface it is drawn on by 20 or
    more in the same four cases.
  If a colour fails it is adjusted here, both values are shown on the
  board, and the change is printed.
  * Separately, a side colour whose brightness contrast with its surface
    is under 3 to 1 is flagged with a star. That is not a failure: every
    option already draws side-coloured marks with a dark outline. It shows
    where that outline is doing real work.

A simulation is not a test with colour-blind players. Colour is always
backed by a shape cue, whatever these numbers say.
"""

import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, "..", "img"))

PASS_MARK = 20.0   # CIEDE2000, see the docstring
OUTLINE_BELOW = 3  # WCAG contrast under this is flagged "needs its outline"
MAX_WIDTH = 1400   # pixels
MAX_BYTES = 300 * 1024

# --------------------------------------------------------------------------
# Colour maths
# --------------------------------------------------------------------------

MACHADO_2009 = {
    "Protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "Deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "Tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}
PLAIN = {
    "Protanopia": "red-blind",
    "Deuteranopia": "green-blind",
    "Tritanopia": "blue-blind, rare",
}
VIEWS = ["Normal vision", "Protanopia", "Deuteranopia", "Tritanopia"]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def to_linear(c8):
    c = c8 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def to_srgb8(lin):
    lin = min(1.0, max(0.0, lin))
    c = lin * 12.92 if lin <= 0.0031308 else 1.055 * lin ** (1 / 2.4) - 0.055
    return int(round(c * 255))


def simulate(rgb, view):
    """Return the sRGB colour as seen with the named deficiency."""
    if view == "Normal vision":
        return tuple(rgb)
    m = MACHADO_2009[view]
    lin = [to_linear(c) for c in rgb]
    out = [sum(m[r][k] * lin[k] for k in range(3)) for r in range(3)]
    return tuple(to_srgb8(v) for v in out)


def luminance(rgb):
    r, g, b = (to_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(rgb1, rgb2):
    l1, l2 = luminance(rgb1), luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def to_lab(rgb):
    r, g, b = (to_linear(c) for c in rgb)
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    xn, yn, zn = 0.95047, 1.0, 1.08883  # D65

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x / xn), f(y / yn), f(z / zn)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def ciede2000(rgb1, rgb2):
    l1, a1, b1 = to_lab(rgb1)
    l2, a2, b2 = to_lab(rgb2)
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    cm = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(cm ** 7 / (cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)

    def hue(a, b):
        if a == 0 and b == 0:
            return 0.0
        return math.degrees(math.atan2(b, a)) % 360

    h1p, h2p = hue(a1p, b1), hue(a2p, b2)
    dl = l2 - l1
    dc = c2p - c1p
    if c1p * c2p == 0:
        dh = 0.0
    else:
        dh = h2p - h1p
        if dh > 180:
            dh -= 360
        elif dh < -180:
            dh += 360
    dhh = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))
    lm = (l1 + l2) / 2
    cpm = (c1p + c2p) / 2
    if c1p * c2p == 0:
        hm = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hm = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hm = (h1p + h2p + 360) / 2
    else:
        hm = (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(hm - 30))
         + 0.24 * math.cos(math.radians(2 * hm))
         + 0.32 * math.cos(math.radians(3 * hm + 6))
         - 0.20 * math.cos(math.radians(4 * hm - 63)))
    dtheta = 30 * math.exp(-(((hm - 275) / 25) ** 2))
    rc = 2 * math.sqrt(cpm ** 7 / (cpm ** 7 + 25 ** 7))
    sl = 1 + 0.015 * (lm - 50) ** 2 / math.sqrt(20 + (lm - 50) ** 2)
    sc = 1 + 0.045 * cpm
    sh = 1 + 0.015 * cpm * t
    rt = -math.sin(math.radians(2 * dtheta)) * rc
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dhh / sh) ** 2
                     + rt * (dc / sc) * (dhh / sh))


def self_test():
    """Known answers, so a typing slip in the maths is caught."""
    # Three of the published test pairs of Sharma, Wu and Dalal (2005),
    # given in Lab and fed straight into the formula through a small shim.
    global to_lab
    real = to_lab
    pairs = {(1,): (50.0, 2.6772, -79.7751), (2,): (50.0, 0.0, -82.7485),
             (3,): (50.0, 2.5, 0.0), (4,): (73.0, 25.0, -18.0),
             (5,): (60.2574, -34.0099, 36.2677),
             (6,): (60.4626, -34.1751, 39.4387)}
    to_lab = lambda key: pairs[key]  # noqa: E731
    try:
        assert abs(ciede2000((1,), (2,)) - 2.0425) < 1e-3
        assert abs(ciede2000((3,), (4,)) - 27.1492) < 1e-3
        assert abs(ciede2000((5,), (6,)) - 1.2644) < 1e-3
    finally:
        to_lab = real
    # WCAG: black on white is 21 to 1.
    assert abs(contrast((0, 0, 0), (255, 255, 255)) - 21.0) < 1e-6
    # Each Machado matrix keeps white white (rows sum to 1).
    for m in MACHADO_2009.values():
        for row in m:
            assert abs(sum(row) - 1.0) < 2e-5, row


# --------------------------------------------------------------------------
# The three options
# --------------------------------------------------------------------------
# "pairs": the two side colours, the surface they are drawn on, and the
#          outline colour the option prescribes for marks ("edge").
# "cues": how each side is drawn, apart from its colour.
# "adjusted": filled in by check_and_adjust() if a colour had to change.

OPTIONS = {
    "A": {
        "title": "Option A: three pieces",
        "swatches": [
            ("#E8E2D4", "Floor (pale lake bed)"),
            ("#C9BFAE", "Floor cracks, shadow"),
            ("#D5DADB", "Sky and far hills"),
            ("#2B2A2E", "Fighters' base"),
            ("#1B1B1F", "Warning marks, dark"),
            ("#FFF7E0", "Warning marks, light"),
            ("#30343A", "Piece body (Basalt)"),
            ("#5A463C", "Piece crust (Ember)"),
            ("#8F8B84", "Re-forming piece"),
            ("#D4470E", "SIDE ONE on the floor"),
            ("#FFB05C", "Side one glow on dark"),
            ("#173F85", "SIDE TWO on the floor"),
            ("#62B0FF", "Side two glow on dark"),
        ],
        "pairs": [
            {"label": "Marks on the pale floor", "one": "#D4470E",
             "two": "#173F85", "ground": "#E8E2D4", "edge": "#1B1B1F"},
            {"label": "Glow on a dark piece", "one": "#FFB05C",
             "two": "#62B0FF", "ground": "#30343A", "edge": None},
        ],
        "cues": {
            "one": {"line": "solid", "ring": "solid", "mark": None,
                    "text": "one solid line, a whole ring"},
            "two": {"line": "double", "ring": "broken", "mark": None,
                    "text": "a double line, a broken ring"},
        },
    },
    "B": {
        "title": "Option B: the drawing floor",
        "swatches": [
            ("#EDE6D6", "Floor and lit walls"),
            ("#FAF7EE", "Lightest tone"),
            ("#C9BDA6", "Timber"),
            ("#E0D29A", "Instrument brass"),
            ("#3B352E", "Clothing, dark timber"),
            ("#26282B", "Line work, text"),
            ("#D55E00", "SIDE ONE"),
            ("#0072B2", "SIDE TWO"),
        ],
        "pairs": [
            {"label": "Marks on the plaster floor", "one": "#D55E00",
             "two": "#0072B2", "ground": "#EDE6D6", "edge": "#26282B"},
        ],
        "cues": {
            "one": {"line": "dashed", "ring": None, "mark": "stripes",
                    "text": "long dashes, stripes, square ends"},
            "two": {"line": "dots", "ring": None, "mark": "dotgrid",
                    "text": "round dots, dot grid, round ends"},
        },
    },
    "C": {
        "title": "Option C: pieces in play",
        "swatches": [
            ("#8C8578", "Floor (quarry stone)"),
            ("#35353B", "Shadow, outlines"),
            ("#EDE6D6", "Survey paint, health"),
            ("#AEB9BD", "Far haze"),
            ("#F1F5F6", "Hail body"),
            ("#2B2624", "Cinder body"),
            ("#5E6670", "Slate body (later)"),
            ("#9C8355", "Burr body (later)"),
            ("#1F6FEB", "SIDE ONE"),
            ("#FF9A1F", "SIDE TWO"),
        ],
        "pairs": [
            {"label": "Marks on the quarry floor", "one": "#1F6FEB",
             "two": "#FF9A1F", "ground": "#8C8578", "edge": "#35353B"},
        ],
        "cues": {
            "one": {"line": "solid", "ring": "solid", "mark": "round",
                    "text": "solid line, whole ring, round mark"},
            "two": {"line": "dashed", "ring": "broken", "mark": "square",
                    "text": "dashed line, cut ring, square mark"},
        },
    },
}


def measure(pair):
    """Numbers for one pair of side colours in the four views."""
    rows = []
    for view in VIEWS:
        one = simulate(hex_to_rgb(pair["one"]), view)
        two = simulate(hex_to_rgb(pair["two"]), view)
        ground = simulate(hex_to_rgb(pair["ground"]), view)
        rows.append({
            "view": view, "one": one, "two": two, "ground": ground,
            "sides": ciede2000(one, two),
            "sides_contrast": contrast(one, two),
            "one_ground": ciede2000(one, ground),
            "two_ground": ciede2000(two, ground),
            "one_ground_contrast": contrast(one, ground),
            "two_ground_contrast": contrast(two, ground),
        })
    return rows


def worst(rows):
    return min(min(r["sides"], r["one_ground"], r["two_ground"]) for r in rows)


def darker_or_lighter(hex_colour, ground_hex):
    """Yield the colour moved away from the ground's brightness in steps,
    keeping its hue: scale linear RGB down (or up towards white)."""
    rgb = hex_to_rgb(hex_colour)
    lin = [to_linear(c) for c in rgb]
    go_darker = luminance(rgb) <= luminance(hex_to_rgb(ground_hex))
    for step in range(1, 40):
        k = step * 0.025
        if go_darker:
            new = [v * (1 - k) for v in lin]
        else:
            new = [v + (1 - v) * k for v in lin]
        yield rgb_to_hex([to_srgb8(v) for v in new])


def check_and_adjust(option):
    """Apply the pass marks. Change a failing side colour as little as
    possible and record what was done."""
    notes = []
    for pair in option["pairs"]:
        rows = measure(pair)
        if worst(rows) >= PASS_MARK:
            continue
        # Which side is too close to the ground, or are the sides too close?
        for side in ("one", "two"):
            key = side + "_ground"
            if min(r[key] for r in measure(pair)) >= PASS_MARK:
                continue
            old = pair[side]
            for cand in darker_or_lighter(old, pair["ground"]):
                trial = dict(pair)
                trial[side] = cand
                t = measure(trial)
                if (min(r[key] for r in t) >= PASS_MARK
                        and min(r["sides"] for r in t) >= PASS_MARK):
                    pair[side] = cand
                    pair.setdefault("was", {})[side] = old
                    notes.append("%s: side %s changed from %s to %s (was "
                                 "too close to the surface %s)"
                                 % (pair["label"], side, old, cand,
                                    pair["ground"]))
                    break
        if worst(measure(pair)) < PASS_MARK:
            notes.append("%s: STILL FAILS after adjustment; needs a person"
                         % pair["label"])
    option["notes"] = notes
    # Keep the swatch list in step with any change.
    for pair in option["pairs"]:
        for side, old in pair.get("was", {}).items():
            option["swatches"] = [
                (pair[side], label + " (was %s)" % old) if hx == old
                else (hx, label) for hx, label in option["swatches"]]


# --------------------------------------------------------------------------
# Drawing (everything is drawn at 2x and scaled down for clean edges)
# --------------------------------------------------------------------------

S = 2            # supersampling factor
W = 1200         # final width in pixels
PAD = 30
INK = (38, 40, 43)
PAPER = (250, 248, 242)
RULE = (200, 196, 186)

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu",
             "/Library/Fonts", "C:/Windows/Fonts"]


def font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf", "Arialbd.ttf", "arialbd.ttf"] if bold
             else ["DejaVuSans.ttf", "Arial.ttf", "arial.ttf"])
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size * S)
    return ImageFont.load_default()


def text_on(rgb):
    return (20, 20, 22) if luminance(rgb) > 0.30 else (250, 248, 242)


class Board:
    def __init__(self, height):
        self.im = Image.new("RGB", (W * S, height * S), PAPER)
        self.d = ImageDraw.Draw(self.im)
        self.flat = {PAPER}   # every flat colour used, kept exact on saving

    def _use(self, *colours):
        for c in colours:
            if c is not None:
                self.flat.add(tuple(c))

    def rect(self, x, y, w, h, fill, outline=None, width=2):
        self._use(fill, outline)
        self.d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=fill,
                         outline=outline, width=width * S if outline else 0)

    def text(self, x, y, s, size=24, bold=False, fill=INK, anchor="la"):
        self._use(fill)
        self.d.text((x * S, y * S), s, font=font(size, bold), fill=fill,
                    anchor=anchor)

    def line(self, x1, y1, x2, y2, fill, width):
        self._use(fill)
        self.d.line([x1 * S, y1 * S, x2 * S, y2 * S], fill=fill,
                    width=int(width * S))

    def ellipse(self, cx, cy, r, fill=None, outline=None, width=2):
        self._use(fill, outline)
        self.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S,
                        (cy + r) * S], fill=fill, outline=outline,
                       width=int(width * S))

    def arc(self, cx, cy, r, a0, a1, fill, width):
        self._use(fill)
        self.d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
                   a0, a1, fill=fill, width=int(width * S))

    # ---- shape cues ------------------------------------------------------
    def cue_line(self, style, x, y, length, colour, edge):
        t = 12  # thickness
        if style == "solid":
            self.rect(x, y - t / 2, length, t, colour, edge)
        elif style == "double":
            self.rect(x, y - t - 2, length, t * 0.7, colour, edge)
            self.rect(x, y + 4, length, t * 0.7, colour, edge)
        elif style == "dashed":
            n = max(2, int(round(length / 60)))
            dash = length / (n * 1.5 - 0.5)
            for i in range(n):
                self.rect(x + i * dash * 1.5, y - t / 2, dash, t, colour, edge)
        elif style == "dots":
            n = max(3, int(length / 30))
            for i in range(n):
                cx = x + t / 2 + i * (length - t) / (n - 1)
                self.ellipse(cx, y, t * 0.75, colour, edge)

    def cue_ring(self, style, cx, cy, r, colour, edge):
        if style == "solid":
            if edge:
                self.ellipse(cx, cy, r + 2, None, edge, 14)
            self.ellipse(cx, cy, r, None, colour, 10)
        elif style == "broken":
            for a in range(0, 360, 60):
                if edge:
                    self.arc(cx, cy, r + 2, a + 4, a + 44, edge, 14)
                self.arc(cx, cy, r, a + 7, a + 41, colour, 10)

    def cue_mark(self, style, x, y, size, colour, edge):
        if style == "round":
            self.ellipse(x + size / 2, y + size / 2, size / 2, colour, edge)
        elif style == "square":
            self.rect(x, y, size, size, colour, edge)
        elif style == "stripes":
            self.rect(x, y, size, size, colour, edge)
            for k in range(-size + 12, size - 6, 14):
                x1, y1 = x + max(k, 0), y + max(-k, 0)
                x2, y2 = x + min(size, k + size), y + min(size, size - k)
                self.line(x1, y1, x2, y2, edge or INK, 4)
        elif style == "dotgrid":
            self.rect(x, y, size, size, colour, edge)
            n = 4
            for i in range(n):
                for j in range(n):
                    self.ellipse(x + (i + 0.5) * size / n,
                                 y + (j + 0.5) * size / n, size / 13,
                                 edge or INK)

    def cues(self, cue, x, y, colour, edge, line_len, ring_r, mark, gap):
        """Draw one side's cues in a row, centred on height y."""
        self.cue_line(cue["line"], x, y, line_len, colour, edge)
        x += line_len + gap
        if cue["ring"]:
            self.cue_ring(cue["ring"], x + ring_r + 4, y, ring_r, colour,
                          edge)
            x += 2 * ring_r + 8 + gap
        if cue["mark"]:
            self.cue_mark(cue["mark"], x, y - mark / 2, mark, colour, edge)

    def save(self, path):
        """Scale down, then store with a 256-colour table to keep the file
        small. Every flat colour that was drawn gets its own exact entry in
        the table, so a swatch on the board is exactly its hex value; only
        the soft edges of letters and curves are rounded to near colours."""
        out = self.im.resize((W, self.im.height // S), Image.LANCZOS)
        flat = sorted(self.flat)
        n_soft = 256 - len(flat)
        assert n_soft >= 64, "too many flat colours for one colour table"
        small = out.quantize(colors=n_soft, method=Image.Quantize.MEDIANCUT,
                             dither=Image.Dither.NONE)
        table = (small.getpalette() + [0] * 768)[:n_soft * 3]
        table += [v for c in flat for v in c]
        small.putpalette(table)
        # Put each flat colour back on exactly the pixels that had it.
        r, g, b = out.split()
        for i, c in enumerate(flat):
            mask = ImageChops.multiply(
                ImageChops.multiply(
                    r.point(lambda v, k=c[0]: 255 if v == k else 0),
                    g.point(lambda v, k=c[1]: 255 if v == k else 0)),
                b.point(lambda v, k=c[2]: 255 if v == k else 0))
            small.paste(n_soft + i, mask=mask)
        small.save(path, optimize=True)
        return small, os.path.getsize(path)


def draw_board(key, option, path):
    sw = option["swatches"]
    cols = 4
    cell_w = (W - 2 * PAD - (cols - 1) * 12) // cols
    cell_h = 150
    rows_sw = (len(sw) + cols - 1) // cols
    n_pairs = len(option["pairs"])

    y_sw = 130
    y_side = y_sw + rows_sw * (cell_h + 12) + 30
    side_h = 60 + n_pairs * 190
    y_sim = y_side + side_h + 30
    panel_w = (W - 2 * PAD - 16) // 2
    panel_h = 58 + n_pairs * 226
    y_foot = y_sim + 56 + 2 * (panel_h + 16)
    foot_lines = 5 + len(option["notes"])
    height = y_foot + foot_lines * 32 + PAD

    b = Board(height)
    b.text(PAD, 22, option["title"], 40, True)
    b.text(PAD, 76, "Palette board. Draft of 25 December 2026; nothing here "
           "is decided.", 23)

    # 1. swatches
    for i, (hx, label) in enumerate(sw):
        cx = PAD + (i % cols) * (cell_w + 12)
        cy = y_sw + (i // cols) * (cell_h + 12)
        rgb = hex_to_rgb(hx)
        b.rect(cx, cy, cell_w, 92, rgb, RULE)
        b.text(cx + 12, cy + 28, hx.upper(), 30, True, text_on(rgb))
        size = 20
        while font(size).getlength(label) > cell_w * S and size > 14:
            size -= 1
        b.text(cx + 2, cy + 102, label, size, label.isupper()
               or label.startswith("SIDE"))

    # 2. side colours with shape cues
    b.text(PAD, y_side, "The two side colours and their shape cues", 30, True)
    for p, pair in enumerate(option["pairs"]):
        py = y_side + 52 + p * 190
        ground = hex_to_rgb(pair["ground"])
        ink = text_on(ground)
        edge = hex_to_rgb(pair["edge"]) if pair["edge"] else None
        b.rect(PAD, py, W - 2 * PAD, 176, ground, RULE)
        b.text(PAD + 14, py + 10, pair["label"], 22, True, ink)
        half = (W - 2 * PAD) // 2
        for s, side in enumerate(("one", "two")):
            sx = PAD + 14 + s * half
            col = hex_to_rgb(pair[side])
            b.text(sx, py + 44, "Side %s  %s" % (side, pair[side]), 22,
                   False, ink)
            b.cues(option["cues"][side], sx, py + 108, col, edge, 230, 26,
                   52, 26)
            b.text(sx, py + 144, option["cues"][side]["text"], 20, False,
                   ink)

    # 3. simulations
    b.text(PAD, y_sim, "The same colours with colour-vision deficiency", 30,
           True)
    for v, view in enumerate(VIEWS):
        px = PAD + (v % 2) * (panel_w + 16)
        py = y_sim + 52 + (v // 2) * (panel_h + 16)
        b.rect(px, py, panel_w, panel_h, (255, 255, 255), RULE)
        name = view if view == "Normal vision" else "%s (%s)" % (
            view, PLAIN[view])
        b.text(px + 14, py + 12, name, 24, True)
        for p, pair in enumerate(option["pairs"]):
            r = measure(pair)[v]
            qy = py + 52 + p * 226
            ground = r["ground"]
            edge = (simulate(hex_to_rgb(pair["edge"]), view)
                    if pair["edge"] else None)
            b.rect(px + 14, qy, panel_w - 28, 112, ground, RULE)
            half = (panel_w - 28) // 2
            for s, side in enumerate(("one", "two")):
                sx = px + 24 + s * half
                b.rect(sx, qy + 12, 88, 88, r[side], edge)
                b.cues(option["cues"][side], sx + 98, qy + 56, r[side],
                       edge, 42, 19, 36, 9)
            ok = min(r["sides"], r["one_ground"], r["two_ground"]) >= PASS_MARK
            b.text(px + 14, qy + 120, "Side against side: %.0f   (%s)"
                   % (r["sides"], "passes" if ok else "FAILS"), 22, True)
            b.text(px + 14, qy + 150, "Against the surface: %.0f and %.0f"
                   % (r["one_ground"], r["two_ground"]), 20)
            lo = min(r["one_ground_contrast"], r["two_ground_contrast"])
            b.text(px + 14, qy + 178, "Brightness contrast with it: %.1f and "
                   "%.1f to 1%s" % (r["one_ground_contrast"],
                                    r["two_ground_contrast"],
                                    "" if lo >= OUTLINE_BELOW else " *"), 20)

    # footer
    fy = y_foot
    lines = [
        "Numbers are CIEDE2000 colour differences: about 2 is the smallest an "
        "eye can see;",
        "this project's pass mark is %d. Simulation: Machado, Oliveira and "
        "Fernandes, 2009," % PASS_MARK,
        "full strength. A simulation is not a test with colour-blind players, "
        "so every side",
        "colour is also backed by the shape cue shown above.",
        "* Brightness contrast under %d to 1: this colour needs its dark "
        "outline to be seen." % OUTLINE_BELOW,
    ] + ["Changed by the check: " + n for n in option["notes"]]
    for i, ln in enumerate(lines):
        b.text(PAD, fy + i * 32, ln, 21)

    return b.save(path)


def main():
    self_test()
    os.makedirs(OUT_DIR, exist_ok=True)
    problems = []
    for key, option in OPTIONS.items():
        check_and_adjust(option)
        path = os.path.join(OUT_DIR, "identity-%s.png" % key)
        image, size = draw_board(key, option, path)
        w, h = image.size
        # The swatches must still be their exact hex values after saving.
        rgb = image.convert("RGB")
        seen = {c for _, c in rgb.getcolors(maxcolors=4096)}
        missing = [hx for hx, _ in option["swatches"]
                   if hex_to_rgb(hx) not in seen]
        assert not missing, "swatch colours lost on saving: %s" % missing
        print("\n%s  ->  %s  (%d x %d px, %d KB)"
              % (option["title"], os.path.relpath(path), w, h, size // 1024))
        if w > MAX_WIDTH or size > MAX_BYTES:
            problems.append("%s is too large" % path)
        for note in option["notes"]:
            print("  ADJUSTED: " + note)
        for pair in option["pairs"]:
            print("  %s: side one %s, side two %s, on %s"
                  % (pair["label"], pair["one"], pair["two"], pair["ground"]))
            print("    %-14s %10s %10s %10s %10s %10s %10s"
                  % ("view", "sides dE", "sides CR", "one/surf", "two/surf",
                     "one CR", "two CR"))
            for r in measure(pair):
                print("    %-14s %10.1f %9.1f:1 %10.1f %10.1f %8.1f:1 %8.1f:1"
                      % (r["view"], r["sides"], r["sides_contrast"],
                         r["one_ground"], r["two_ground"],
                         r["one_ground_contrast"], r["two_ground_contrast"]))
            if worst(measure(pair)) < PASS_MARK:
                problems.append("%s / %s fails the pass mark"
                                % (option["title"], pair["label"]))
    if problems:
        print("\nPROBLEMS:\n  " + "\n  ".join(problems))
        return 1
    print("\nAll pairs pass the mark of %d in all four views." % PASS_MARK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
