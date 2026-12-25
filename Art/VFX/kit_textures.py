"""Procedural texture library for the effects (VFX) starter kit.

What it makes
    Greyscale building-block textures for real-time effects: noises that tile
    (repeat without a visible seam), simple shapes, erosion gradients, two
    channel-packed textures and one looping flipbook. Everything is returned as
    numpy arrays; ``make_textures.py`` writes them to PNG files.

How to use it
    This file is a library and writes nothing by itself. Run the generator:

        python3 Art/VFX/make_textures.py

    or import it:  ``import kit_textures as kt; tex = kt.build_all()``.

Conventions
    * Arrays are indexed ``[row, column]``. Column runs along U (left to right).
      Row 0 is the TOP of the picture, which is V = 0 in Unreal Engine.
    * Values are linear data in the range 0 to 1, stored as 8-bit integers
      (0 to 255). They are masks, not colours: import them into Unreal with
      sRGB switched off.
    * Everything is deterministic: fixed seeds, no clock, no global state.

Needs only numpy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

# --------------------------------------------------------------------------
# Sizes. Powers of two so that Unreal can build mipmaps and stream them.
# --------------------------------------------------------------------------
NOISE_SIZE = 512        # tiling noises
SHAPE_SIZE = 256        # smooth shapes and gradients (little detail to keep)
FLIPBOOK_GRID = 8       # frames per row and per column
FLIPBOOK_FRAME = 128    # pixels per frame side
FLIPBOOK_FRAMES = FLIPBOOK_GRID * FLIPBOOK_GRID
FLIPBOOK_TIME_PERIOD = 3  # noise lattice cells covered by one loop of the flipbook
PUFF_RADIUS = 0.92       # body radius, where 1.0 is the half width of a frame
PUFF_GUARD_START = 0.86  # the guard band fades the picture out between these two radii
PUFF_GUARD_END = 0.98

# Smallest alpha stored in the packed RGBA textures. Unreal's PNG importer can
# overwrite the colour of pixels whose alpha is exactly 0 (the "PNG infill"
# option). Keeping alpha at 1/255 or more makes that impossible.
PACK_MIN_ALPHA = 1

# One seed per texture so that changing one texture never changes another.
SEEDS = {
    "soft": 1101,
    "sharp": 1202,
    "cells": 1303,
    "ridged": 1404,
    "streak": 1505,
    "puff": 1606,
}


@dataclass
class Texture:
    """One generated texture plus the facts the documents and tests need."""

    name: str                 # asset name, also the PNG file name without extension
    data: np.ndarray          # uint8, shape (H, W) for greyscale or (H, W, 4) for RGBA
    purpose: str              # one plain sentence
    tiles_u: bool             # repeats seamlessly left-right
    tiles_v: bool             # repeats seamlessly top-bottom
    histogram: str = "natural"  # "equalised", "natural" or "n/a"
    channels: dict = field(default_factory=dict)  # for RGBA: {"R": "...", ...}
    notes: str = ""

    @property
    def mode(self) -> str:
        return "RGBA" if self.data.ndim == 3 else "L"


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _fade(t):
    """Perlin's quintic ease curve: zero slope and zero curvature at 0 and 1."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smoothstep(edge0, edge1, x):
    """0 below edge0, 1 above edge1, smooth S-curve between."""
    t = np.clip((np.asarray(x, dtype=np.float64) - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def pixel_centres(n):
    """Sample positions of n pixels across one period: 0.5/n, 1.5/n, ..."""
    return (np.arange(n, dtype=np.float64) + 0.5) / n


def to_u8(values):
    """Linear 0..1 floats to 8-bit integers by rounding."""
    return np.clip(np.rint(np.asarray(values, dtype=np.float64) * 255.0), 0, 255).astype(np.uint8)


def stretch(values, low_pct=0.5, high_pct=99.5):
    """Rescale so the given percentiles land on 0 and 1 (then clip)."""
    lo, hi = np.percentile(values, [low_pct, high_pct])
    return np.clip((values - lo) / (hi - lo), 0.0, 1.0)


def equalise_u8(values):
    """Remap values so every one of the 256 grey levels is used equally often.

    Why: an erosion material hides every pixel whose mask is below a threshold.
    With an equalised mask, a threshold of 0.3 removes 30 % of the surface, 0.5
    removes half, and so on, which makes the effect easy to time. The remap is
    monotonic, so the shapes in the noise do not change, only their contrast.
    """
    flat = np.asarray(values, dtype=np.float64).ravel()
    order = np.argsort(flat, kind="stable")
    ranks = np.empty(flat.size, dtype=np.int64)
    ranks[order] = np.arange(flat.size)
    levels = (ranks * 256) // flat.size
    return levels.astype(np.uint8).reshape(np.shape(values))


# --------------------------------------------------------------------------
# Periodic gradient (Perlin) noise in 2D and 3D
# --------------------------------------------------------------------------
def _gradients2(periods, seed):
    py, px = periods
    rng = np.random.default_rng(seed)
    angle = rng.uniform(0.0, 2.0 * math.pi, size=(py, px))
    return np.cos(angle), np.sin(angle)


def perlin2_at(x, y, periods, seed):
    """Periodic 2D gradient noise sampled at arbitrary points.

    x, y    arrays of the same shape, in lattice units
    periods (py, px): the noise repeats every px units along x and py along y
    Returns values in about -1..1.
    """
    py, px = periods
    gx, gy = _gradients2(periods, seed)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x0f = np.floor(x)
    y0f = np.floor(y)
    fx = x - x0f
    fy = y - y0f
    x0 = np.mod(x0f.astype(np.int64), px)
    y0 = np.mod(y0f.astype(np.int64), py)
    x1 = np.mod(x0 + 1, px)
    y1 = np.mod(y0 + 1, py)
    n00 = gx[y0, x0] * fx + gy[y0, x0] * fy
    n10 = gx[y0, x1] * (fx - 1.0) + gy[y0, x1] * fy
    n01 = gx[y1, x0] * fx + gy[y1, x0] * (fy - 1.0)
    n11 = gx[y1, x1] * (fx - 1.0) + gy[y1, x1] * (fy - 1.0)
    u = _fade(fx)
    v = _fade(fy)
    top = n00 + u * (n10 - n00)
    bottom = n01 + u * (n11 - n01)
    return (top + v * (bottom - top)) * math.sqrt(2.0)


def fbm2(u, v, base_periods, octaves, gain, seed, lacunarity=2):
    """Sum of noise octaves ("fractal Brownian motion"), periodic in u and v.

    u, v          arrays in 0..1 texture units (may go outside; the noise wraps)
    base_periods  (pv, pu) lattice cells per texture for the first octave
    Each further octave has ``lacunarity`` times the frequency and ``gain`` times
    the strength. Returns values in about -1..1.
    """
    total = np.zeros(np.broadcast(u, v).shape, dtype=np.float64)
    amp = 1.0
    norm = 0.0
    pv, pu = base_periods
    for octave in range(octaves):
        total += amp * perlin2_at(u * pu, v * pv, (pv, pu), seed + 31 * octave)
        norm += amp
        amp *= gain
        pu *= lacunarity
        pv *= lacunarity
    return total / norm


def _gradients3(periods, seed):
    pt, py, px = periods
    rng = np.random.default_rng(seed)
    z = rng.uniform(-1.0, 1.0, size=(pt, py, px))
    phi = rng.uniform(0.0, 2.0 * math.pi, size=(pt, py, px))
    r = np.sqrt(1.0 - z * z)
    return r * np.cos(phi), r * np.sin(phi), z


def perlin3_at(x, y, t, periods, seed):
    """Periodic 3D gradient noise. periods = (pt, py, px). Returns about -1..1."""
    pt, py, px = periods
    gx, gy, gt = _gradients3(periods, seed)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    t = np.asarray(t, dtype=np.float64)
    x, y, t = np.broadcast_arrays(x, y, t)
    x0f, y0f, t0f = np.floor(x), np.floor(y), np.floor(t)
    fx, fy, ft = x - x0f, y - y0f, t - t0f
    x0 = np.mod(x0f.astype(np.int64), px)
    y0 = np.mod(y0f.astype(np.int64), py)
    t0 = np.mod(t0f.astype(np.int64), pt)
    x1, y1, t1 = np.mod(x0 + 1, px), np.mod(y0 + 1, py), np.mod(t0 + 1, pt)

    def corner(ti, yi, xi, dx, dy, dt):
        return gx[ti, yi, xi] * dx + gy[ti, yi, xi] * dy + gt[ti, yi, xi] * dt

    u, v, w = _fade(fx), _fade(fy), _fade(ft)
    c000 = corner(t0, y0, x0, fx, fy, ft)
    c100 = corner(t0, y0, x1, fx - 1, fy, ft)
    c010 = corner(t0, y1, x0, fx, fy - 1, ft)
    c110 = corner(t0, y1, x1, fx - 1, fy - 1, ft)
    c001 = corner(t1, y0, x0, fx, fy, ft - 1)
    c101 = corner(t1, y0, x1, fx - 1, fy, ft - 1)
    c011 = corner(t1, y1, x0, fx, fy - 1, ft - 1)
    c111 = corner(t1, y1, x1, fx - 1, fy - 1, ft - 1)
    a = c000 + u * (c100 - c000)
    b = c010 + u * (c110 - c010)
    c = c001 + u * (c101 - c001)
    d = c011 + u * (c111 - c011)
    e = a + v * (b - a)
    f = c + v * (d - c)
    return (e + w * (f - e)) * (2.0 / math.sqrt(3.0))


def fbm3(x, y, t, base_periods, octaves, gain, seed):
    """Octave sum of 3D noise; every octave doubles the frequency on all axes."""
    total = 0.0
    amp = 1.0
    norm = 0.0
    pt, py, px = base_periods
    scale = 1.0
    for octave in range(octaves):
        total = total + amp * perlin3_at(x * scale, y * scale, t * scale, (pt, py, px), seed + 31 * octave)
        norm += amp
        amp *= gain
        scale *= 2.0
        pt, py, px = pt * 2, py * 2, px * 2
    return total / norm


# --------------------------------------------------------------------------
# Periodic cellular (Worley) noise
# --------------------------------------------------------------------------
def worley_f1_f2(size, cells, seed, jitter=0.9):
    """Distances to the nearest (F1) and second nearest (F2) feature point.

    One point is scattered in each cell of a cells x cells grid, and the grid
    wraps around, so the result tiles. Distances are in cell units.
    """
    rng = np.random.default_rng(seed)
    offs = 0.5 + (rng.uniform(0.0, 1.0, size=(cells, cells, 2)) - 0.5) * jitter
    coords = pixel_centres(size) * cells
    px, py = np.meshgrid(coords, coords)
    cx = np.floor(px).astype(np.int64)
    cy = np.floor(py).astype(np.int64)
    f1 = np.full(px.shape, np.inf)
    f2 = np.full(px.shape, np.inf)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx = cx + dx
            ny = cy + dy
            point = offs[np.mod(ny, cells), np.mod(nx, cells)]
            ddx = nx + point[..., 0] - px
            ddy = ny + point[..., 1] - py
            dist = np.sqrt(ddx * ddx + ddy * ddy)
            new_f1 = np.minimum(f1, dist)
            f2 = np.minimum(f2, np.maximum(f1, dist))
            f1 = new_f1
    return f1, f2


# --------------------------------------------------------------------------
# The individual textures (float arrays, 0..1 unless stated)
# --------------------------------------------------------------------------
def _uv_grid(size):
    c = pixel_centres(size)
    return np.meshgrid(c, c)  # u (columns), v (rows)


def noise_soft(size=NOISE_SIZE):
    """Large soft blobs: three octaves of gradient noise starting at 3 cells."""
    u, v = _uv_grid(size)
    return fbm2(u, v, (3, 3), octaves=3, gain=0.5, seed=SEEDS["soft"])


def noise_sharp(size=NOISE_SIZE):
    """Fine, gritty detail: five octaves starting at 6 cells, strong high octaves."""
    u, v = _uv_grid(size)
    return fbm2(u, v, (6, 6), octaves=5, gain=0.62, seed=SEEDS["sharp"])


def noise_cells(size=NOISE_SIZE):
    """Cellular noise: distance to the nearest of 64 scattered points."""
    f1, _ = worley_f1_f2(size, cells=8, seed=SEEDS["cells"])
    return f1


def noise_ridged(size=NOISE_SIZE):
    """Thin bright veins on a darker ground (ridged multifractal noise).

    A ridge is where the underlying noise crosses zero. Plain gradient noise is
    zero at every lattice point, which would put a bright dot on a regular grid.
    Adding a second noise whose lattice is shifted by half a cell removes that
    grid while keeping the same repeat distance.
    """
    u, v = _uv_grid(size)
    seed = SEEDS["ridged"]
    total = np.zeros_like(u)
    amp = 1.0
    weight = np.ones_like(u)
    pu = pv = 4
    for octave in range(4):
        n = (perlin2_at(u * pu, v * pv, (pv, pu), seed + 31 * octave)
             + perlin2_at(u * pu + 0.5, v * pv + 0.5, (pv, pu), seed + 31 * octave + 7)) / math.sqrt(2.0)
        ridge = (1.0 - np.clip(np.abs(n), 0.0, 1.0)) ** 2
        total += ridge * amp * weight
        weight = np.clip(ridge * 1.6, 0.0, 1.0)  # detail gathers on the ridges
        amp *= 0.5
        pu *= 2
        pv *= 2
    return stretch(total) ** 1.6


def noise_streak(size=NOISE_SIZE):
    """Long streaks running along U: stretched noise for trails and speed lines."""
    u, v = _uv_grid(size)
    seed = SEEDS["streak"]
    # A gentle sideways wobble so the streaks are not ruler-straight.
    wobble = 0.018 * perlin2_at(u * 3, v * 2, (2, 3), seed + 500)
    vv = v + wobble
    total = np.zeros_like(u)
    norm = 0.0
    for amp, (pv, pu), k in ((1.0, (14, 2), 0), (0.55, (28, 3), 1), (0.3, (56, 6), 2)):
        total += amp * perlin2_at(u * pu, vv * pv, (pv, pu), seed + 31 * k)
        norm += amp
    return total / norm


def shape_radial(size=SHAPE_SIZE):
    """Smooth round falloff: 1 in the centre, exactly 0 before the border."""
    c = pixel_centres(size) * 2.0 - 1.0
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y) / 0.96
    return np.clip(1.0 - r * r, 0.0, 1.0) ** 2


def shape_ring(size=SHAPE_SIZE):
    """Ring with a crisp outer edge and a long soft tail towards the centre."""
    c = pixel_centres(size) * 2.0 - 1.0
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y)
    peak, inner, outer = 0.78, 0.30, 0.93
    rise = np.clip((r - inner) / (peak - inner), 0.0, 1.0) ** 2.2
    fall = 1.0 - smoothstep(peak, outer, r)
    return np.where(r <= peak, rise, fall)


def shape_band(size=SHAPE_SIZE):
    """Soft-edged band: 0 at the top and bottom edge, 1 across the middle."""
    v = pixel_centres(size)
    edge = 0.3
    profile = smoothstep(0.0, edge, v) * smoothstep(0.0, edge, 1.0 - v)
    return np.repeat(profile[:, None], size, axis=1)


def grad_linear(size=SHAPE_SIZE):
    """Straight ramp: 0 at the left edge (U = 0) to 1 at the right edge (U = 1)."""
    u = pixel_centres(size)
    return np.repeat(u[None, :], size, axis=0)


GRAD_CURVED_BOW = 0.4  # how far the centre line leads the edges, in U units


def grad_curved(size=SHAPE_SIZE):
    """Ramp along U with a bowed front: the centre line leads, the edges lag.

    value = (u + bow * (1 - (2v - 1)^2)) / (1 + bow)

    Used as an erosion mask it makes the dissolving end rounded or pointed
    instead of a straight cut, and it thins a strip from its edges inward.
    """
    u, v = _uv_grid(size)
    bow = GRAD_CURVED_BOW
    return (u + bow * (1.0 - (2.0 * v - 1.0) ** 2)) / (1.0 + bow)


def debug_flow(size=SHAPE_SIZE):
    """Checker for looking at UV layouts: arrows that point towards U = 1.

    * Chevrons (">" shapes) point in the direction of increasing U and get
      brighter from U = 0 to U = 1.
    * A solid white bar marks U = 0 (left edge).
    * A solid line marks V = 0 (top edge in Unreal); a dashed line marks V = 1.
    """
    u, v = _uv_grid(size)
    n = 4.0
    phase = np.mod(n * (u + 0.22 * np.abs(2.0 * v - 1.0)) - 0.15, 1.0)
    chevron = phase < 0.42
    step_u = (np.floor(u * n) + 0.5) / n
    img = np.where(chevron, 0.30 + 0.60 * step_u, 0.07)
    img = np.where(v < 0.045, 0.80, img)                       # V = 0 edge: solid
    dashed = (v > 0.955) & (np.mod(u * 16.0, 1.0) < 0.5)
    img = np.where(dashed, 0.80, img)                          # V = 1 edge: dashed
    img = np.where(u < 0.035, 1.0, img)                        # U = 0 edge: white bar
    return img


# --------------------------------------------------------------------------
# Looping flipbook
# --------------------------------------------------------------------------
def puff_frame(index, frames=FLIPBOOK_FRAMES, size=FLIPBOOK_FRAME):
    """One frame of the soft puff, as floats 0..1.

    The picture is a function of (x, y, time) built from noise that repeats in
    time after exactly ``frames`` frames, so frame ``frames`` equals frame 0 and
    the animation loops without a jump. ``index`` may be any integer.
    """
    seed = SEEDS["puff"]
    pt = FLIPBOOK_TIME_PERIOD
    t = (index / frames) * pt
    c = pixel_centres(size) * 2.0 - 1.0
    x, y = np.meshgrid(c, c)

    # Domain warp: push the sample position around with two slow noise fields.
    # The warp itself changes over time, which is what makes the puff churn.
    wx = fbm3(x * 1.3 + 3.7, y * 1.3 + 1.9, t, (pt, 16, 16), 2, 0.5, seed + 11)
    wy = fbm3(x * 1.3 + 8.3, y * 1.3 + 5.1, t, (pt, 16, 16), 2, 0.5, seed + 23)
    xs = x + 0.30 * wx
    ys = y + 0.30 * wy

    detail = 0.5 + 0.5 * fbm3(xs * 2.6 + 2.0, ys * 2.6 + 6.0, t, (pt, 16, 16), 4, 0.55, seed + 37)
    detail = np.clip((detail - 0.5) * 1.7 + 0.5, 0.0, 1.0)

    # A rounded body that is densest in the middle, with noise carved out of it.
    r = np.sqrt(xs * xs + ys * ys)
    body = np.clip(1.0 - (r / PUFF_RADIUS) ** 2, 0.0, 1.0)
    density = np.clip(body * 1.15 - (1.0 - detail) * 0.70, 0.0, 1.0)
    density = np.clip(density / 0.80, 0.0, 1.0) ** 0.85

    # Guard band: force the picture to exactly zero before the frame border so
    # neighbouring frames can never bleed into each other.
    r_true = np.sqrt(x * x + y * y)
    guard = 1.0 - smoothstep(PUFF_GUARD_START, PUFF_GUARD_END, r_true)
    return density * guard


def flipbook_frames(frames=FLIPBOOK_FRAMES, size=FLIPBOOK_FRAME):
    """All frames as a float array of shape (frames, size, size)."""
    return np.stack([puff_frame(i, frames, size) for i in range(frames)])


def flipbook_sheet(frames_u8, grid=FLIPBOOK_GRID):
    """Lay frames out left to right, then top to bottom (frame 0 top-left).

    This is the order Unreal's SubUV / flipbook nodes expect.
    """
    count, h, w = frames_u8.shape
    assert count == grid * grid
    sheet = np.zeros((grid * h, grid * w), dtype=frames_u8.dtype)
    for i in range(count):
        row, col = divmod(i, grid)
        sheet[row * h:(row + 1) * h, col * w:(col + 1) * w] = frames_u8[i]
    return sheet


def flipbook_frame_from_sheet(sheet, index, grid=FLIPBOOK_GRID):
    """Cut frame ``index`` back out of a sheet."""
    h = sheet.shape[0] // grid
    w = sheet.shape[1] // grid
    row, col = divmod(index, grid)
    return sheet[row * h:(row + 1) * h, col * w:(col + 1) * w]


# --------------------------------------------------------------------------
# The whole kit
# --------------------------------------------------------------------------
def build_all():
    """Generate every texture of the kit. Returns {name: Texture}, in a fixed order."""
    out = {}

    def add(tex):
        out[tex.name] = tex

    soft = equalise_u8(noise_soft())
    sharp = equalise_u8(noise_sharp())
    cells = equalise_u8(noise_cells())
    streak = equalise_u8(noise_streak())
    ridged = to_u8(noise_ridged())

    add(Texture("T_VFX_NoiseSoft_M", soft,
                "Large soft blobs. The main erosion mask for big, slow dissolves, and a good second layer to break up any other mask.",
                True, True, "equalised"))
    add(Texture("T_VFX_NoiseSharp_M", sharp,
                "Fine gritty detail. Gives crisp, busy edges when a surface erodes; multiply with the soft noise for natural break-up.",
                True, True, "equalised"))
    add(Texture("T_VFX_NoiseCells_M", cells,
                "Cellular pattern, dark at the cell centres and bright along the cell walls. Erosion opens round holes that grow into a web.",
                True, True, "equalised"))
    add(Texture("T_VFX_NoiseRidged_M", ridged,
                "Thin bright veins on a darker ground. Use as a brightness detail layer (cracks, energy lines) rather than as the main erosion mask.",
                True, True, "natural"))
    add(Texture("T_VFX_NoiseStreak_M", streak,
                "Long streaks stretched along U. Made for trails, speed lines and anything that should look as if it is moving along the flow.",
                True, True, "equalised"))

    radial = to_u8(shape_radial())
    ring = to_u8(shape_ring())
    band = to_u8(shape_band())
    linear = to_u8(grad_linear())
    curved = to_u8(grad_curved())

    add(Texture("T_VFX_ShapeRadial_M", radial,
                "Smooth round falloff, bright centre fading to black before the border. For flashes, glows and soft round masks on flat cards.",
                True, True, "n/a",
                notes="Tiles only in the trivial sense: the border is black on every side."))
    add(Texture("T_VFX_ShapeRing_M", ring,
                "Ring with a crisp outer edge and a soft tail towards the centre. A ready-made shockwave profile for flat cards.",
                True, True, "n/a",
                notes="Tiles only in the trivial sense: the border is black on every side."))
    add(Texture("T_VFX_ShapeBand_M", band,
                "Soft-edged band across V: black along the top and bottom edge, white across the middle. Softens the two long edges of a strip.",
                True, True, "n/a",
                notes="Constant along U, so it can be panned or tiled along U freely."))
    add(Texture("T_VFX_GradLinear_M", linear,
                "Straight ramp from 0 at U = 0 to 1 at U = 1. An erosion gradient: makes a mesh dissolve from one end to the other.",
                False, True, "n/a",
                notes="Deliberately does not tile along U (it is a ramp). Set the sampler to Clamp along U, or keep U inside 0 to 1."))
    add(Texture("T_VFX_GradCurved_M", curved,
                "Ramp along U with a bowed front: the centre line leads and the edges lag. Erodes a strip to a rounded or pointed end and thins it from the edges.",
                False, False, "n/a",
                notes="Deliberately does not tile along U (it is a ramp). Set the sampler to Clamp along U, or keep U inside 0 to 1. "
                      "The top and bottom edge have the same values, but the slope turns there, so it is not meant to be repeated across V either."))

    alpha_floor = np.uint8(PACK_MIN_ALPHA)
    noise_pack = np.dstack([soft, sharp, cells, np.maximum(streak, alpha_floor)])
    add(Texture("T_VFX_NoisePack_M", noise_pack,
                "Four tiling noises in one texture, so a material needs one texture sample instead of four.",
                True, True, "equalised",
                channels={"R": "T_VFX_NoiseSoft_M", "G": "T_VFX_NoiseSharp_M",
                          "B": "T_VFX_NoiseCells_M", "A": "T_VFX_NoiseStreak_M"},
                notes="Alpha never goes below 1/255, so Unreal's PNG infill option cannot alter the colour channels."))

    shape_pack = np.dstack([radial, ring, curved, np.maximum(band, alpha_floor)])
    add(Texture("T_VFX_ShapePack_M", shape_pack,
                "Four shape masks in one texture: round falloff, ring, bowed erosion ramp and soft-edged band.",
                False, False, "n/a",
                channels={"R": "T_VFX_ShapeRadial_M", "G": "T_VFX_ShapeRing_M",
                          "B": "T_VFX_GradCurved_M", "A": "T_VFX_ShapeBand_M"},
                notes="Sample it with UVs that stay inside 0 to 1 (do not pan it). Alpha never goes below 1/255."))

    frames = to_u8(flipbook_frames())
    add(Texture("T_VFX_PuffLoop_8x8_M", flipbook_sheet(frames),
                "Looping flipbook of a soft churning puff: 64 frames in an 8 x 8 grid, read left to right, top to bottom.",
                False, False, "n/a",
                notes="Each frame is 128 px and is black along its border. The last frame leads back into the first."))

    add(Texture("T_VFX_DebugFlow_M", to_u8(debug_flow()),
                "Checker for inspecting UV layouts: arrows point towards U = 1 and get brighter along U; a white bar marks U = 0; a solid line marks V = 0 and a dashed line V = 1.",
                False, False, "n/a",
                notes="A working aid, not for shipped effects."))
    return out


# --------------------------------------------------------------------------
# Measurements used by the tests, the report and the documents
# --------------------------------------------------------------------------
def seam_report(gray_u8, axis):
    """Compare the wrap-around seam with ordinary neighbouring lines.

    axis = "u": compares the last column with the first column (left-right wrap).
    axis = "v": compares the last row with the first row (top-bottom wrap).

    For every pair of neighbouring lines the mean absolute difference is taken.
    The seam pair is one more such pair; in a texture that tiles it must look
    like any other pair. The same is done for the second difference (a kink
    test: it catches seams where the values match but the slope jumps).

    Returns a dict:
      step_seam        mean |difference| across the seam
      step_mean        average of that figure over all interior pairs
      step_max         largest interior figure
      step_ratio       step_seam / step_mean   (about 1 for a tiling texture)
      kink_seam        larger of the two second differences that span the seam
      kink_mean, kink_max, kink_ratio   the same for second differences
    """
    a = np.asarray(gray_u8, dtype=np.float64)
    if axis == "v":
        a = a.T
    # now the seam is between the last and the first column
    interior = np.abs(a[:, 1:] - a[:, :-1]).mean(axis=0)
    seam = float(np.abs(a[:, 0] - a[:, -1]).mean())
    left = np.roll(a, 1, axis=1)
    right = np.roll(a, -1, axis=1)
    second = np.abs(left - 2.0 * a + right).mean(axis=0)
    kink_interior = second[1:-1]
    kink_seam = float(max(second[0], second[-1]))
    eps = 1e-12
    return {
        "step_seam": seam,
        "step_mean": float(interior.mean()),
        "step_max": float(interior.max()),
        "step_ratio": seam / max(float(interior.mean()), eps),
        "kink_seam": kink_seam,
        "kink_mean": float(kink_interior.mean()),
        "kink_max": float(kink_interior.max()),
        "kink_ratio": kink_seam / max(float(kink_interior.mean()), eps),
    }


def seam_is_clean(report, slack=1.10):
    """True when the seam is no rougher than the roughest ordinary neighbour pair."""
    eps = 1e-9
    return (report["step_seam"] <= report["step_max"] * slack + eps
            and report["kink_seam"] <= report["kink_max"] * slack + eps)


def coverage(gray_u8, threshold):
    """Fraction of pixels an erosion material would still show at this threshold."""
    return float((np.asarray(gray_u8, dtype=np.float64) / 255.0 > threshold).mean())


def loop_report(frames_u8):
    """Frame-to-frame change of a flipbook, including the jump from last to first.

    Returns a dict with the mean absolute difference between consecutive frames
    (``steps``, one per frame), the wrap step (last frame to frame 0) and how
    it compares with the others.
    """
    f = np.asarray(frames_u8, dtype=np.float64)
    nxt = np.roll(f, -1, axis=0)
    steps = np.abs(nxt - f).mean(axis=(1, 2))
    inner = steps[:-1]
    wrap = float(steps[-1])
    return {
        "steps": [float(s) for s in steps],
        "wrap_step": wrap,
        "inner_mean": float(inner.mean()),
        "inner_min": float(inner.min()),
        "inner_max": float(inner.max()),
        "wrap_ratio": wrap / max(float(inner.mean()), 1e-12),
    }
