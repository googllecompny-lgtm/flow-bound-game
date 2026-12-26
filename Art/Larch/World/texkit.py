"""Small toolkit for procedural, tiling, repeatable textures. Needs only numpy.

Conventions
    * Every map is a float32 array [row, column], row 0 is the top of the picture.
    * Everything tiles, unless a function says otherwise.
    * Random numbers never depend on the picture size, so a 1024 px test shows the same
      cracks and stains as the 4096 px original.
    * Heights are in metres, colours are linear light until they are saved.
    * Normal maps are written the DirectX way (green points down the picture).
"""

from __future__ import annotations

import os
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np

F = np.float32
THREADS = 2
_pool = ThreadPoolExecutor(THREADS)


# ------------------------------------------------------------------ helpers

def clamp(x, lo=0.0, hi=1.0):
    return np.clip(x, F(lo), F(hi))


def smooth(lo, hi, x):
    """0 below lo, 1 above hi, soft between. lo may be larger than hi (then it falls)."""
    t = clamp((x - F(lo)) * F(1.0 / (hi - lo)))
    return t * t * (F(3.0) - F(2.0) * t)


def mix(a, b, t):
    return a + (b - a) * t


def rng(*seed):
    return np.random.default_rng([int(s) for s in seed])


def unit(x):
    """Stretches a map to exactly 0..1."""
    lo, hi = float(x.min()), float(x.max())
    return (x - F(lo)) * F(1.0 / max(hi - lo, 1e-9))


def gauss01(x):
    """Turns a map with mean 0 and spread 1 into an even 0..1 spread (a cheap error function)."""
    return F(0.5) + F(0.5) * np.tanh(x * F(0.85))


def coords(n):
    """u to the right, v down, both 0..1, taken at pixel centres."""
    a = (np.arange(n, dtype=F) + F(0.5)) / F(n)
    return np.broadcast_to(a[None, :], (n, n)), np.broadcast_to(a[:, None], (n, n))


def rows(n, fn, chunk=128):
    """Runs fn(slice) over blocks of rows on two threads. Small blocks stay in the processor cache."""
    list(_pool.map(fn, [slice(i, min(i + chunk, n)) for i in range(0, n, chunk)]))


# ------------------------------------------------------------------ noise

def spectral(n, seed, slope=2.0, lo=1.0, hi=None, ax=1.0, ay=1.0):
    """Random clouds made in the frequency domain; they tile by nature. Mean 0, spread 1.

    slope 2 is ordinary fractal noise (each octave half as strong), 1.4 is rough, 3 is smooth.
    lo, hi: lowest and highest frequency kept, in waves per tile.
    ax, ay: larger than 1 stretches the clouds along that axis (ay = 12 gives streaks down the picture).
    """
    half = n // 2
    spec = np.zeros((n, half + 1), np.complex64)
    k = 0
    while True:
        inner, outer = (0, 2) if k == 0 else (2 ** k, 2 ** (k + 1))
        if inner >= half:
            break
        r = rng(seed, k, 77)
        block = (r.standard_normal((2 * outer, outer), dtype=F) + 1j * r.standard_normal((2 * outer, outer), dtype=F)).astype(np.complex64)
        fy = np.fft.fftfreq(2 * outer, 1.0 / (2 * outer)).astype(F)[:, None]
        fx = np.arange(outer, dtype=F)[None, :]
        block[np.maximum(np.abs(fy), fx) < inner] = 0
        f = np.hypot(fx * F(ax), fy * F(ay))
        f[f == 0] = np.inf
        gain = f ** F(-slope)
        if lo > 1:
            gain *= f >= lo
        if hi is not None:
            gain *= np.exp(-(f / F(hi)) ** 4)
        block *= gain
        w = min(outer, half + 1)
        h = min(outer, half)
        spec[:h, :w] += block[:h, :w]
        spec[-h:, :w] += block[-h:, :w]
        k += 1
    out = np.fft.irfft2(spec, s=(n, n)).astype(F)
    out -= out.mean()
    out /= max(float(out.std()), 1e-9)
    return out


def line(seed, slope=1.6, lo=1.0, hi=4096.0, size=16384):
    """The same kind of noise along a line, as a table. Read it with along()."""
    k = np.arange(size // 2 + 1, dtype=np.float64)
    r = rng(seed, 88)
    m = min(4096, size // 2)
    spec = np.zeros(size // 2 + 1, np.complex128)
    spec[1:m + 1] = r.standard_normal(m) + 1j * r.standard_normal(m)
    k[0] = np.inf
    spec *= k ** -slope * (k >= lo) * np.exp(-(k / hi) ** 4)
    x = np.fft.irfft(spec, size)
    return ((x - x.mean()) / max(x.std(), 1e-12)).astype(F)


def along(table, t):
    """Reads a repeating table at t (one repeat = 1)."""
    n = len(table)
    a = t * F(n)
    i = np.floor(a)
    f = a - i
    i = i.astype(np.int32) % n
    return mix(table[i], table[(i + 1) % n], f)


def ridged(n, seed, octaves=5, start=4, gain=0.55, sharp=1.0):
    """Sharp creases (paper folds, cracked edges), 0..1."""
    total = np.zeros((n, n), F)
    amp, norm = 1.0, 0.0
    weight = None
    for o in range(octaves):
        f = start * 2 ** o
        if f > n / 3:
            break
        band = spectral(n, seed * 31 + o, 1.0, f * 0.7, f * 1.4)
        r = clamp(F(1) - np.abs(band) * F(0.8 * sharp))
        r = r * r
        if weight is not None:
            r = r * weight
        weight = clamp(r * F(1.6))
        total += r * F(amp)
        norm += amp
        amp *= gain
    return total / F(norm)


def blur(x, sigma_px, sigma_y=None):
    """Gaussian blur that wraps round the edges."""
    n = x.shape[0]
    sy = sigma_px if sigma_y is None else sigma_y
    fx = np.arange(n // 2 + 1, dtype=F) / F(n)
    fy = np.fft.fftfreq(n).astype(F)
    gx = np.exp(-2 * np.pi ** 2 * (fx * F(sigma_px)) ** 2).astype(F)
    gy = np.exp(-2 * np.pi ** 2 * (fy * F(sy)) ** 2).astype(F)
    spec = np.fft.rfft2(x)
    spec *= gx[None, :]
    spec *= gy[:, None]
    return np.fft.irfft2(spec, s=(n, n)).astype(F)


def sample(x, u, v):
    """Reads a tiling map at any place (u right, v down, in tiles), between pixels."""
    n = x.shape[0]
    out = np.empty(np.broadcast(u, v).shape, F)
    u = np.broadcast_to(u, out.shape)
    v = np.broadcast_to(v, out.shape)

    def job(s):
        a = u[s] * F(n) - F(0.5)
        b = v[s] * F(n) - F(0.5)
        i = np.floor(a)
        j = np.floor(b)
        fa = a - i
        fb = b - j
        i0 = i.astype(np.int32) % n
        j0 = j.astype(np.int32) % n
        i1 = (i0 + 1) % n
        j1 = (j0 + 1) % n
        out[s] = mix(mix(x[j0, i0], x[j0, i1], fa), mix(x[j1, i0], x[j1, i1], fa), fb)
    rows(out.shape[0], job)
    return out


def warp(x, du, dv):
    u, v = coords(x.shape[0])
    return sample(x, u + du, v + dv)


# ------------------------------------------------------------------ cells

def make_sites(grid, seed, jitter=0.9, merge=0.0):
    """Random points, one per square of a grid. With merge > 0 some neighbours belong together,
    which gives cells of very different sizes and shapes."""
    r = rng(seed, 5)
    px = (0.5 + (r.random((grid, grid)) - 0.5) * jitter).astype(F)
    py = (0.5 + (r.random((grid, grid)) - 0.5) * jitter).astype(F)
    group = np.arange(grid * grid, dtype=np.int32).reshape(grid, grid)
    if merge > 0:
        for j, i in np.ndindex(grid, grid):
            if r.random() < merge:
                dj, di = [(0, 1), (1, 0), (0, -1), (-1, 0)][r.integers(4)]
                group[j, i] = group[(j + dj) % grid, (i + di) % grid]
    value = r.random((grid * grid, 6)).astype(F)
    return {"grid": grid, "x": px, "y": py, "group": group, "value": value}


def cells(n, sites, u=None, v=None, want=("edge", "id")):
    """Voronoi cells. Returns edge (distance to the nearest border, in tiles), id (cell or group
    number), f1 (distance to the own point), dx and dy (from that point), all as asked for in want."""
    g = sites["grid"]
    if u is None:
        u, v = coords(n)
    out = {k: np.empty((n, n), np.int32 if k == "id" else F) for k in want}
    sx, sy, group = sites["x"], sites["y"], sites["group"]
    merged = not np.array_equal(group.ravel(), np.arange(g * g))
    around = [(j, i) for j in range(-2, 3) for i in range(-2, 3) if abs(i) + abs(j) < 4 and (i or j)]

    def job(s):
        x = u[s] * F(g)
        y = v[s] * F(g)
        cx = np.floor(x)
        cy = np.floor(y)
        fx = x - cx
        fy = y - cy
        ix = cx.astype(np.int32) % g
        iy = cy.astype(np.int32) % g
        best = np.full(x.shape, 1e9, F)
        bx = np.zeros(x.shape, F)
        by = np.zeros(x.shape, F)
        bi = np.zeros(x.shape, np.int8)
        bj = np.zeros(x.shape, np.int8)
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                jj = (iy + j) % g
                ii = (ix + i) % g
                dx = sx[jj, ii] + F(i) - fx
                dy = sy[jj, ii] + F(j) - fy
                d = dx * dx + dy * dy
                m = d < best
                np.copyto(best, d, where=m)
                np.copyto(bx, dx, where=m)
                np.copyto(by, dy, where=m)
                bi[m] = i
                bj[m] = j
        hx = (ix + bi) % g
        hy = (iy + bj) % g
        if "id" in out:
            out["id"][s] = group[hy, hx]
        if "f1" in out:
            out["f1"][s] = np.sqrt(best) / F(g)
        if "dx" in out:
            out["dx"][s] = -bx / F(g)
        if "dy" in out:
            out["dy"][s] = -by / F(g)
        if "edge" in out:
            own = group[hy, hx] if merged else None
            e = np.full(x.shape, 1e9, F)
            for j, i in around:
                jj = (hy + j) % g
                ii = (hx + i) % g
                dx = sx[jj, ii] + F(i) + bi - fx
                dy = sy[jj, ii] + F(j) + bj - fy
                ex = dx - bx
                ey = dy - by
                d = F(0.5) * (dx * dx + dy * dy - best) / np.sqrt(ex * ex + ey * ey + F(1e-12))
                if merged:
                    d[group[jj, ii] == own] = 1e9
                np.minimum(e, d, out=e)
            out["edge"][s] = np.minimum(e, 2.0) / F(g)
    rows(n, job)
    return out


# ------------------------------------------------------------------ height filters

def grad(h):
    """Slope per pixel to the right and down, wrapping."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * F(0.5)
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * F(0.5)
    return gx, gy


def cavity(h, sigma_px):
    """Positive in hollows, negative on bumps, in metres."""
    return blur(h, sigma_px) - h


def normal_map(h, metres_per_px, strength=1.0, stretch=1.0):
    """DirectX normal map as uint8 [rows, columns, 3]. stretch: how many times longer a pixel is downwards."""
    n = h.shape[0]
    out = np.empty((n, n, 3), np.uint8)
    k = F(strength / metres_per_px)
    gx, gy = grad(h)
    if stretch != 1.0:
        gy *= F(1.0 / stretch)

    def job(s):
        x = -gx[s] * k
        y = -gy[s] * k
        w = F(127.5) / np.sqrt(x * x + y * y + F(1))
        out[s, :, 0] = np.rint(x * w + F(127.5))
        out[s, :, 1] = np.rint(y * w + F(127.5))
        out[s, :, 2] = np.rint(w + F(127.5))
    rows(n, job)
    return out


def ambient(h, metres_per_px, radius=0.05, strength=1.0, directions=8, steps=6):
    """Occlusion from the height: how much of the sky each point sees. Worked out at half size."""
    n = h.shape[0]
    half = (h[::2, ::2] + h[1::2, ::2] + h[::2, 1::2] + h[1::2, 1::2]) * F(0.25)
    px = metres_per_px * 2
    m = n // 2
    total = np.zeros((m, m), F)
    dists = np.unique(np.maximum(1, np.round(np.geomspace(1, max(radius / px, 2), steps)).astype(int)))
    for d in range(directions):
        ang = 2 * np.pi * d / directions + 0.2
        top = np.zeros((m, m), F)
        for r in dists:
            i, j = int(round(np.cos(ang) * r)), int(round(np.sin(ang) * r))
            if i == 0 and j == 0:
                continue
            away = np.hypot(i, j) * px
            np.maximum(top, (np.roll(half, (-j, -i), (0, 1)) - half) * F(1.0 / away), out=top)
        total += top / np.sqrt(top * top + F(1))
    ao = clamp(F(1) - total * F(strength / directions))
    return np.repeat(np.repeat(blur(ao, 0.7), 2, 0), 2, 1)


def speckles(n, grid, seed, radius, skew=2.0, least=0.25, squash=0.35, bend=None):
    """Grains strewn evenly, one per square of a grid. radius is the largest one, in tiles; skew > 1 makes
    large ones rare. Returns the bump (0..1), a random number per grain, and the grain numbers.
    Grains are cut by two random planes each, so that they look broken and not like beads."""
    st = make_sites(grid, seed, 0.8)
    if bend is None:
        c = cells(n, st, want=("dx", "dy", "id"))
    else:
        u, v = coords(n)
        c = cells(n, st, u + bend[0], v + bend[1], want=("dx", "dy", "id"))
    val = st["value"]
    r = rng(seed, 9)
    ang = r.random((grid * grid, 3)).astype(F) * F(2 * np.pi)
    size = F(radius) * (F(least) + F(1 - least) * val[:, 0] ** F(skew))
    out = np.empty((n, n), F)

    def job(s):
        i = c["id"][s]
        k = F(1) / size[i]
        x = c["dx"][s] * k
        y = c["dy"][s] * k
        a0, a1 = ang[:, 0][i], ang[:, 1][i]
        p = x * np.cos(a0) + y * np.sin(a0)
        q = y * np.cos(a0) - x * np.sin(a0)
        q = q * (F(1) + F(squash) * val[:, 1][i] * F(2))
        d = p * p + q * q
        d = np.maximum(d, (x * np.cos(a1) + y * np.sin(a1)) * F(1.55))
        d = np.maximum(d, (y * np.cos(a1 * F(1.7)) - x * np.sin(a1 * F(1.7))) * F(1.35))
        out[s] = np.sqrt(clamp(F(1) - d))
    rows(n, job)
    return out, val[:, 2][c["id"]], c["id"]


# ------------------------------------------------------------------ colour

def to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexlin(text):
    text = text.lstrip("#")
    return [float(to_linear(int(text[i:i + 2], 16) / 255.0)) for i in (0, 2, 4)]


_LUT = np.rint(255 * np.where((t := np.linspace(0, 1, 16384)) <= 0.0031308, 12.92 * t, 1.055 * t ** (1 / 2.4) - 0.055)).astype(np.uint8)


def ramp(x, stops):
    """Colour along x. stops: [(position, '#rrggbb'), ...]. Returns three linear maps."""
    pos = [s[0] for s in stops]
    cols = np.array([hexlin(s[1]) for s in stops])
    table = np.linspace(pos[0], pos[-1], 2048)
    idx = clamp((x - F(pos[0])) * F(2047.0 / (pos[-1] - pos[0])), 0, 2047).astype(np.int16)
    return [np.interp(table, pos, cols[:, k]).astype(F)[idx] for k in range(3)]


def flat(n, colour):
    return [np.full((n, n), v, F) for v in hexlin(colour)]


def match_mean(col, colour):
    """Scales a colour so that its average is exactly the given one. Keeps neighbouring materials in tune."""
    return [c * F(t / max(float(c.mean()), 1e-6)) for c, t in zip(col, hexlin(colour))]


def lay(base, over, mask):
    """Puts one colour over another where the mask is 1. over may be a hex colour."""
    if isinstance(over, str):
        over = [F(v) for v in hexlin(over)]
    return [b + (o - b) * mask for b, o in zip(base, over)]


def tint(base, gain):
    """gain: a map, or a list of three maps or numbers."""
    if not isinstance(gain, (list, tuple)):
        gain = [gain] * 3
    return [b * g for b, g in zip(base, gain)]


def luminance(c):
    return c[0] * F(0.2126) + c[1] * F(0.7152) + c[2] * F(0.0722)


# ------------------------------------------------------------------ writing files

def write_png(path, a):
    """8-bit PNG, grey or RGB. Uses Pillow when it is there, otherwise a small writer of its own."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    a = np.ascontiguousarray(a)
    try:
        from PIL import Image
        Image.fromarray(a).save(path, format="PNG", compress_level=4)
        return
    except ImportError:
        pass
    h, w = a.shape[:2]
    ch = 1 if a.ndim == 2 else a.shape[2]
    flat_rows = a.reshape(h, w * ch)
    up = flat_rows.copy()
    up[1:] -= flat_rows[:-1]
    raw = np.empty((h, w * ch + 1), np.uint8)
    raw[:, 0] = 2
    raw[:, 1:] = up
    colour_type = {1: 0, 3: 2, 4: 6}[ch]

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, colour_type, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw.tobytes(), 4)) + chunk(b"IEND", b""))


def pack_colour(c, lo=0.035, hi=0.78):
    """Linear colour to an sRGB picture, kept inside what real dull surfaces reflect."""
    n = c[0].shape[0]
    out = np.empty(c[0].shape + (3,), np.uint8)

    def job(s):
        for k in range(3):
            out[s, :, k] = _LUT[(np.clip(c[k][s], lo if k < 2 else lo * 0.6, hi) * F(16383)).astype(np.int32)]
    rows(n, job)
    return out


def pack_mask(*maps):
    n = maps[0].shape[0]
    out = np.empty(maps[0].shape + (len(maps),), np.uint8)

    def job(s):
        for k, m in enumerate(maps):
            out[s, :, k] = np.rint(np.clip(m[s], 0, 1) * F(255))
    rows(n, job)
    return out if len(maps) > 1 else out[..., 0]


class Writer:
    """Collects the texture files of one run, for the manifest."""

    def __init__(self, folder):
        self.folder = folder
        self.entries = []

    def put(self, name, kind, array):
        path = os.path.join(self.folder, name + ".png")
        write_png(path, array)
        self.entries.append({"name": name, "file": "Textures/%s.png" % name, "kind": kind, "size": int(array.shape[0])})
        print("  %-20s %5d px %6.1f MB" % (name, array.shape[0], os.path.getsize(path) / 1e6), flush=True)

    def surface(self, base, colour, height, metres, rough, metal=None, ao=None, strength=1.0, ao_radius=0.03, ao_strength=1.0,
                stretch=1.0, colour_range=(0.035, 0.78)):
        """The three maps of one material: colour, normal, and occlusion with roughness and metal."""
        n = height.shape[0]
        px = metres / n
        self.put(base + "_D", "color", pack_colour(colour, *colour_range))
        self.put(base + "_N", "normal", normal_map(height, px, strength, stretch))
        if ao is None:
            ao = ambient(height, px, ao_radius, ao_strength)
        if metal is None:
            metal = np.zeros((n, n), F)
        self.put(base + "_ORM", "orm", pack_mask(ao, rough, metal))
