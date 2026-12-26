"""Paints the textures: weave, grain, stitching, wear, dust and dirt, computed from the mesh and written as image files.

All colours are linear while they are mixed and become sRGB only in the file. Heights are in
metres, so the normal maps have true slopes. Normal maps are DirectX style (green down).
"""

import os

import numpy as np

from .mesh import PANEL, RIM
from .parts import PARTS, noise
from .raster import Raster

DUST = np.array([0.36, 0.285, 0.205], dtype=np.float32)           # the pale clay of the lake bed
THREAD = np.array([0.24, 0.20, 0.155], dtype=np.float32)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def enlarge(small, size):
    """Smooth (bicubic) enlargement of a small picture to size x size."""
    out = small.astype(np.float32)
    for axis in (0, 1):
        n = out.shape[axis]
        at = (np.arange(size, dtype=np.float64) + 0.5) * n / size - 0.5
        i = np.floor(at).astype(int)
        t = (at - i).astype(np.float32)
        weights = (-0.5 * t + t ** 2 - 0.5 * t ** 3, 1 - 2.5 * t ** 2 + 1.5 * t ** 3, 0.5 * t + 2 * t ** 2 - 1.5 * t ** 3,
                   -0.5 * t ** 2 + 0.5 * t ** 3)
        total = 0
        for k, w in enumerate(weights):
            part = np.take(out, np.clip(i + k - 1, 0, n - 1), axis=axis)
            part *= w[:, None] if axis == 0 else w[None, :]
            total = total + part
        out = total
    return out


def field(size, cell, seed, octaves=1, stretch=(1.0, 1.0)):
    """Smooth random picture, about -1..1, with features `cell` pixels wide."""
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    total = 0.0
    for o in range(octaves):
        c = cell / 2 ** o
        w, h = max(2, int(np.ceil(size / (c * stretch[0]))) + 1), max(2, int(np.ceil(size / (c * stretch[1]))) + 1)
        w, h = min(w, size), min(h, size)
        amount = 0.55 ** o
        out += enlarge(rng.uniform(-1, 1, (h, w)).astype(np.float32), size) * amount
        total += amount
    return out / total * 1.5


def cells(size, cell, seed):
    """Tiling cell pattern: distance to the nearest point, distance to the border between cells, random value per cell."""
    n = max(4, int(round(size / cell)))
    rng = np.random.default_rng(seed)
    jitter = rng.uniform(0.05, 0.95, (n, n, 2)).astype(np.float32)
    tone = rng.uniform(0, 1, (n, n)).astype(np.float32)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) * (n / size)
    iy, ix = y.astype(int), x.astype(int)
    first = np.full((size, size), 9.0, dtype=np.float32)
    second = np.full((size, size), 9.0, dtype=np.float32)
    value = np.zeros((size, size), dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cy, cx = iy + dy, ix + dx
            j = jitter[cy % n, cx % n]
            d = np.hypot(cy + j[..., 0] - y, cx + j[..., 1] - x)
            closer = d < first
            second = np.where(closer, first, np.minimum(second, d))
            value = np.where(closer, tone[cy % n, cx % n], value)
            first = np.where(closer, d, first)
    return first, second - first, value


class Half:
    """A noise picture kept in half precision; reading a part of it gives ordinary numbers. Saves a gigabyte at 4096 pixels."""

    def __init__(self, values):
        self.values = values

    def __getitem__(self, pick):
        return self.values[pick].astype(np.float32)

    def __array__(self, dtype=None, copy=None):
        return self.values.astype(np.float32 if dtype is None else dtype)


CHUNK = 1500000          # pixels worked on at a time


class Painter:
    def __init__(self, mesh, size, scale, factors):
        """mesh: packed; scale: uv units per metre for factor 1; factors: {part number: factor}."""
        self.raster = r = Raster(mesh, size)
        self.size = size
        self.mesh = mesh
        part = mesh.mat % PANEL
        rim = mesh.mat // PANEL == RIM
        self.part = r.per_face(part)
        self.rim = r.per_face(rim)
        factor = np.array([factors.get(int(p), 1.0) for p in part]) * np.where(rim, 0.75, 1.0)
        factor = factor * getattr(mesh, "face_factor", 1.0)
        self.mpp = r.per_face((1.0 / (scale * factor * size)).astype(np.float32))          # metres per pixel
        self.row = (r.covered // size).astype(np.float32)
        self.col = (r.covered % size).astype(np.float32)
        self.u, self.v = self.col * self.mpp, self.row * self.mpp
        self.normal = r.values(mesh.normals())
        self.z = r.values(mesh.v[:, 2])
        data = mesh.data
        self.ao = np.clip(r.values(data["ao"]), 0, 1)
        self.ridge = r.values(data["ridge"])
        self.fold = r.values(data["fold"])
        self.edge = r.values(data["edge"]) if "edge" in data else np.full(len(self.z), 9.0, np.float32)
        self.run = r.values(data["run"]) if "run" in data else np.zeros(len(self.z), np.float32)
        self.seams = [k for k in ("seam0", "seam1", "seam2") if k in data]
        self.big = r.values(noise(mesh.v, 0.16, 1) * 0.65 + noise(mesh.v, 0.07, 2) * 0.35)
        self.mid = r.values(noise(mesh.v, 0.045, 3))
        n = len(self.z)
        self.height = np.zeros(n, np.float32)
        self.colour = np.zeros((n, 3), np.float32)
        self.rough = np.full(n, 0.8, np.float32)
        self.metal = np.zeros(n, np.float32)
        self.cavity = np.ones(n, np.float32)
        self.dusty = np.ones(n, np.float32)                                # how readily dust sticks
        self._fields = {}

    # -- noise pictures, shared between materials ------------------------------------------------

    def field(self, cell, seed, octaves=1, stretch=(1.0, 1.0)):
        key = (cell, seed, octaves, stretch)
        if key not in self._fields:
            self._fields[key] = field(self.size, cell * self.size / 4096, seed, octaves, stretch).ravel()[self.raster.covered].astype(np.float16)
        return Half(self._fields[key])

    def grain(self, cell, seed):
        key = ("cells", cell, seed)
        if key not in self._fields:
            tile = 1024
            first, border, value = cells(tile, max(3.2, cell * self.size / 4096), seed)
            r, c = self.row.astype(int) % tile, self.col.astype(int) % tile
            self._fields[key] = tuple(x[r, c].astype(np.float16) for x in (first, border, value))
        return tuple(Half(x) for x in self._fields[key])

    # -- materials ---------------------------------------------------------------------------

    def weave(self, pick, pitch, depth, twill=False, slub=0.25, seed=0):
        """Threads over and under each other. Returns height 0..1 and a tone per thread."""
        u, v = self.u[pick], self.v[pick]
        wobble = self.field(90, 40 + seed)[pick] * 0.35
        a, b = u / pitch + wobble, v / pitch + self.field(90, 41 + seed)[pick] * 0.35
        i, j = np.floor(a).astype(np.int64), np.floor(b).astype(np.int64)
        fu, fv = 2 * (a - i) - 1, 2 * (b - j) - 1
        rng = np.random.default_rng(77 + seed)
        table = rng.uniform(-1, 1, 4096).astype(np.float32)
        warp, weft = table[i % 4096], table[(j * 7 + 1300) % 4096]
        over = ((i + j) % 3 < 2) if twill else ((i + j) % 2 == 0)
        hu = np.sqrt(np.clip(1 - fu * fu, 0, 1)) * (1 - 0.45 * fv * fv)
        hv = np.sqrt(np.clip(1 - fv * fv, 0, 1)) * (1 - 0.45 * fu * fu)
        h = np.where(over, hu * (1 + 0.15 * warp), hv * (1 + 0.15 * weft))
        tone = np.where(over, warp, weft) * slub
        self.height[pick] += (h * depth).astype(np.float32)
        return h.astype(np.float32), tone.astype(np.float32)

    def cloth(self, pick, look, pitch=0.0021, depth=0.00034, twill=False, slub=0.12, base_rough=0.88, waxed=False, seed=0):
        colour = np.array(look["colour"], np.float32)
        h, tone = self.weave(pick, pitch, depth, twill, slub, seed)
        big, mid = self.big[pick], self.mid[pick]
        fuzz = self.field(6, 11, 2)[pick]
        shade = 1 + 0.16 * big + 0.12 * mid + tone * 0.8 + 0.10 * fuzz
        shade *= 0.55 + 0.45 * h
        c = colour[None] * shade[:, None]
        rough = base_rough + 0.05 * fuzz - 0.04 * h
        ridge = smooth(self.fold[pick], 0.0004, 0.0042)
        if waxed:
            # waxed cloth: glossier where the wax sits, pale crease lines where it has cracked, pale where it is rubbed off
            crack = np.abs(self.field(150, 21, 3)[pick])
            crack2 = np.abs(self.field(70, 22, 2)[pick])
            line = np.maximum((1 - smooth(crack, 0.0, 0.045)) * 0.8, (1 - smooth(crack2, 0.0, 0.05)) * 0.5)
            line *= smooth(np.abs(self.fold[pick]), 0.0002, 0.0022) * 0.75 + 0.18
            rub = np.clip(ridge * (0.70 + 0.45 * mid + 0.25 * fuzz) + 0.16 * smooth(big, 0.2, 0.8), 0, 1)
            pale = colour[None] * np.array([2.25, 2.15, 2.0], np.float32) + np.array([0.020, 0.016, 0.012], np.float32)
            c = c + (pale - c) * np.clip(line * 0.55 + rub * 0.55, 0, 0.9)[:, None]
            rough = 0.60 + 0.22 * rub + 0.12 * line - 0.09 * smooth(-big, 0.1, 0.7) + 0.05 * fuzz
            self.height[pick] -= (line * 0.00022).astype(np.float32)
            self.dusty[pick] = 0.8
        else:
            pale = colour[None] * 1.55
            c = c + (pale - c) * (ridge * 0.50)[:, None]
        self.colour[pick] = c
        self.rough[pick] = rough
        self.cavity[pick] = 0.72 + 0.28 * h

    def leather(self, pick, look, cell=17, depth=0.00022, base_rough=0.55, seed=0, scuffs=1.0):
        colour = np.array(look["colour"], np.float32)
        first, border, value = (g[pick] for g in self.grain(cell, 5 + seed))
        wrinkle = np.abs(self.field(46, 31 + seed, 3)[pick])
        fine = self.field(5, 33, 2)[pick]
        pebble = smooth(border, 0.0, 0.34)
        big, mid = self.big[pick], self.mid[pick]
        crease = 1 - smooth(wrinkle, 0.0, 0.07)
        self.height[pick] += (pebble * depth - crease * 0.00028 + self.field(120, 36, 2)[pick] * 0.0005).astype(np.float32)
        shade = (0.72 + 0.28 * pebble) * (1 + 0.22 * big + 0.14 * mid + 0.10 * (value - 0.5)) * (1 - 0.30 * crease)
        c = colour[None] * shade[:, None]
        # worn: edges and ridges lose their dye
        worn = np.clip(1 - smooth(self.edge[pick], 0.0008, 0.0030), 0, 1) * 0.8
        worn = np.maximum(worn, smooth(self.ridge[pick], 0.00015, 0.0011) * 0.75)
        worn = np.maximum(worn, smooth(self.fold[pick], 0.0008, 0.0050) * 0.40)
        worn *= np.clip(0.65 + 0.55 * mid + 0.35 * fine, 0, 1.2)
        scratch = np.maximum(1 - smooth(np.abs(self.field(300, 51, 1, (0.08, 1.0))[pick]), 0, 0.02),
                             1 - smooth(np.abs(self.field(300, 52, 1, (1.0, 0.07))[pick]), 0, 0.02))
        scratch *= smooth(self.field(260, 53)[pick], 0.05, 0.6) * scuffs
        worn = np.clip(worn + scratch * 0.35, 0, 1)
        pale = colour[None] * 2.0 + np.array([0.050, 0.032, 0.020], np.float32)
        c = c + (pale - c) * (worn * 0.62)[:, None]
        self.colour[pick] = c
        self.rough[pick] = base_rough + 0.20 * worn + 0.10 * crease - 0.06 * pebble + 0.06 * big + 0.04 * fine
        self.cavity[pick] = 0.80 + 0.20 * pebble
        self.dusty[pick] = 0.75

    def stitched(self, pick, distance, run, offset, colour=THREAD, pitch=0.0052, width=0.00062, strength=1.0, height=0.0005, local=False):
        """One line of stitches at `offset` metres from a seam. pick: pixel numbers. local: distance and run are given for
        just those pixels."""
        d = np.abs(distance if local else distance[pick]) - offset
        near = np.nonzero(np.abs(d) < width * 3)[0]
        if len(near) == 0:
            return
        index = pick[near]
        d = d[near]
        run = run[near] if local else run[index]
        s = (run / pitch) % 1.0
        along = np.clip(1 - np.abs(s - 0.42) / 0.36, 0, 1) ** 0.35 * (s < 0.80)
        body = np.sqrt(np.clip(1 - (d / width) ** 2, 0, 1)) * along
        hole = np.exp(-(((s - 0.90) / 0.09) ** 2)) * np.exp(-(d / width) ** 2)
        body = (body * strength).astype(np.float32)
        self.height[index] += (body * height - hole * strength * 0.0005).astype(np.float32)
        twist = 0.82 + 0.18 * np.sin((s * 9 + d / width) * np.pi)
        self.colour[index] += (colour[None] * twist[:, None] - self.colour[index]) * (body * 0.92)[:, None]
        self.colour[index] *= (1 - 0.5 * hole * strength)[:, None].astype(np.float32)
        self.rough[index] += (0.78 - self.rough[index]) * body
        self.metal[index] *= 1 - body

    def seam_lines(self, pick, offsets=(0.0048,), pucker=0.00045):
        """Joins between the pattern pieces: a groove, stitches beside it, and the cloth drawn in along it."""
        for name in self.seams:
            value = self.raster.values(self.mesh.data[name])
            run = self.raster.values(self.mesh.data[name.replace("seam", "path")]) if name.replace("seam", "path") in self.mesh.data else self.run
            d = np.abs(value)
            idx = np.nonzero(pick & (d < 0.03))[0]
            if len(idx) == 0:
                continue
            e = d[idx]
            groove = np.exp(-((e / 0.0011) ** 2))
            swell = np.exp(-(((e - 0.004) / 0.004) ** 2))
            draw = np.sin(run[idx] * 2 * np.pi / 0.019 + 2.0 * self.mid[idx]) * np.exp(-((e / 0.011) ** 2))
            self.height[idx] += (-groove * 0.0009 + swell * 0.0004 + draw * pucker).astype(np.float32)
            self.colour[idx] *= (1 - 0.45 * groove)[:, None].astype(np.float32)
            wear = smooth(draw, 0.2, 0.9) * 0.35 + swell * 0.18
            self.colour[idx] += (self.colour[idx] * 1.7 - self.colour[idx]) * wear[:, None].astype(np.float32)
            for offset in offsets:
                self.stitched(idx, value, run, offset)

    def iron(self, pick, look):
        colour = np.array(look["colour"], np.float32)
        dent = self.field(70, 61, 2)[pick]
        fine = self.field(7, 62, 2)[pick]
        big = self.mid[pick]
        rust = smooth(0.55 * big + 0.6 * self.field(40, 63, 3)[pick] + (0.75 - self.ao[pick]) * 1.1, 0.25, 0.75)
        bright = smooth(self.ridge[pick], 0.00004, 0.0005)
        c = colour[None] * (1 + 0.22 * fine + 0.15 * dent)[:, None]
        c = c + (np.array([0.46, 0.43, 0.39], np.float32)[None] - c) * (bright * 0.55 * (1 - rust))[:, None]
        brown = np.array([0.115, 0.052, 0.026], np.float32)[None] * (1 + 0.5 * fine)[:, None]
        self.colour[pick] = c + (brown - c) * (rust * 0.85)[:, None]
        self.rough[pick] = np.clip(0.44 + 0.10 * fine + 0.38 * rust - 0.14 * bright, 0.2, 0.95)
        self.metal[pick] = 1 - 0.92 * rust
        self.height[pick] += (dent * 0.00016 + fine * 0.00003 + rust * fine * 0.00008).astype(np.float32)
        self.dusty[pick] = 0.45

    def paint(self, outfit_parts=PARTS):
        for number in np.unique(self.part):
            look = outfit_parts[int(number)]
            whole = self.part == number
            index = np.nonzero(whole)[0]
            for start in range(0, len(index), CHUNK):
                self.surface(index[start:start + CHUNK], look)
            kind = look["kind"]
            if look["slot"] != "Gear" or kind in ("leather", "suede"):
                self.seam_lines(whole, look.get("seam_offsets", (0.0048,)))
            lines = {"canvas": (0.0065, 0.0105), "linen": (0.0060,), "sash": (0.0060,), "quilt": (0.0075,), "leather": (0.0032,),
                     "padded": (0.0032,), "suede": (0.0030,)}.get(kind)
            if lines:
                usable = np.nonzero(whole & ~self.rim & (self.edge < 0.016))[0]
                for offset in lines:
                    self.stitched(usable, self.edge, self.run, offset, strength=0.95)
                if kind not in ("leather", "padded", "suede"):
                    hem = np.nonzero(whole & (self.edge < 0.02))[0]
                    e = self.edge[hem]
                    self.height[hem] += (0.0007 * (1 - smooth(e, 0.0110, 0.0135))).astype(np.float32)
                    rubbed = (1 - smooth(e, 0.0, 0.0028)) * (0.7 + 0.4 * self.mid[hem])
                    self.colour[hem] += self.colour[hem] * (np.clip(rubbed, 0, 1) * 0.9)[:, None]
        for start in range(0, len(self.z), CHUNK):
            self.weather(slice(start, start + CHUNK))

    def surface(self, pick, look):
        """The bare material of one part, for a list of pixels."""
        kind = look["kind"]
        if kind == "canvas":
            self.cloth(pick, look, 0.0023, 0.00036, waxed=look.get("waxed", False))
        elif kind == "linen":
            self.cloth(pick, look, 0.0019, 0.00030, slub=0.20, base_rough=0.92, seed=3)
        elif kind == "gauze":
            self.cloth(pick, look, 0.0025, 0.00055, slub=0.20, base_rough=0.95, seed=5)
        elif kind == "tape":
            self.cloth(pick, look, 0.0021, 0.00045, slub=0.20, base_rough=0.93, seed=7)
            grime = smooth(self.big[pick] + 0.7 * self.mid[pick], -0.1, 0.9)
            self.colour[pick] *= (1 - 0.45 * grime)[:, None] * np.array([1, 0.96, 0.90], np.float32)
        elif kind == "sash":
            self.cloth(pick, look, 0.0021, 0.00036, twill=True, slub=0.12, base_rough=0.86, seed=9)
        elif kind == "woven":
            self.cloth(pick, look, 0.0046, 0.00110, slub=0.28, base_rough=0.90, seed=13)
        elif kind == "quilt":
            self.cloth(pick, look, 0.0020, 0.00030, slub=0.18, base_rough=0.90, seed=15)
            self.quilting(pick)
        elif kind in ("leather", "padded"):
            self.leather(pick, look, base_rough=0.56 if kind == "leather" else 0.62)
        elif kind == "suede":
            self.leather(pick, look, cell=9, depth=0.00010, base_rough=0.85, seed=2, scuffs=0.3)
        elif kind == "felt":
            self.cloth(pick, look, 0.0012, 0.00016, slub=0.4, base_rough=0.96, seed=17)
            lump = self.field(24, 71, 2)[pick]
            self.height[pick] += (lump * 0.0005).astype(np.float32)
            self.colour[pick] *= (1 + 0.25 * lump)[:, None]
        elif kind == "rubber":
            self.leather(pick, look, cell=8, depth=0.00012, base_rough=0.80, seed=3, scuffs=1.4)
            self.dusty[pick] = 1.4
        elif kind == "iron":
            self.iron(pick, look)
        elif kind == "glass":
            self.colour[pick] = np.array(look["colour"], np.float32)
            smear = smooth(self.field(200, 81, 3)[pick], 0.0, 0.8)
            self.rough[pick] = 0.07 + 0.22 * smear
            self.dusty[pick] = 0.55

    def quilting(self, pick):
        """Diamond quilting: padded fields between crossing lines of stitches."""
        size = 0.046
        a = (self.u[pick] + self.v[pick]) / size
        b = (self.u[pick] - self.v[pick]) / size
        da, db = np.abs(a - np.round(a)) * size / np.sqrt(2), np.abs(b - np.round(b)) * size / np.sqrt(2)
        d = np.minimum(da, db)
        puff = np.sqrt(np.clip(np.minimum(d / 0.016, 1), 0, 1))
        self.height[pick] += (puff * 0.0030).astype(np.float32)
        self.colour[pick] *= (0.70 + 0.34 * puff)[:, None].astype(np.float32)
        self.cavity[pick] *= (0.72 + 0.28 * puff).astype(np.float32)
        run = np.where(da < db, (self.u[pick] - self.v[pick]), (self.u[pick] + self.v[pick])) / np.sqrt(2)
        self.stitched(pick, d, run, 0.0, pitch=0.0050, width=0.00065, height=0.0003, local=True)

    def weather(self, part):
        """Dust in the folds, on what faces up and near the ground; dirt where things meet. part: a slice of the pixels."""
        big, mid, ao, z = self.big[part], self.mid[part], self.ao[part], self.z[part]
        up = np.clip(self.normal[part, 2], 0, 1)
        fine = self.field(26, 91, 3)[part]
        ground = 1 - smooth(z + 0.05 * big, 0.02, 0.52)
        low = 1 - smooth(z + 0.02 * mid, 0.0, 0.10)
        sheltered = smooth(1 - ao, 0.25, 0.75)
        amount = (0.045 + 0.40 * ground ** 1.5 + 0.34 * low + 0.14 * sheltered * (0.5 + 0.5 * up) + 0.10 * up ** 2
                  + 0.13 * smooth(-self.fold[part], 0.0006, 0.0045))
        amount *= np.clip(0.62 + 0.55 * big + 0.35 * mid + 0.42 * fine, 0.05, 1.6)
        low_places = np.clip(1.25 - self.cavity[part], 0.25, 1)
        amount = np.clip(amount * self.dusty[part] * (0.65 + 0.7 * low_places), 0, 0.82)
        dirt = np.clip(sheltered * 0.55 * (0.7 + 0.5 * mid), 0, 0.7)
        c = self.colour[part] * (1 - dirt * 0.45)[:, None]
        self.colour[part] = c + (DUST[None] * (1 + 0.12 * fine)[:, None] - c) * (amount * 0.62)[:, None]
        self.rough[part] += (0.95 - self.rough[part]) * amount * 0.8
        self.metal[part] *= 1 - amount * 0.85

    # -- files -------------------------------------------------------------------------------

    def pictures(self, normal_strength=1.0, tint_free=False):
        """BaseColor (sRGB bytes), Normal, ORM as uint8 arrays, bled past the edges of the pieces."""
        r = self.raster
        height = r.image(self.height)
        height = r.bleed(height)
        mpp = r.bleed(r.image(self.mpp, 1.0))
        gx = np.zeros_like(height)
        gy = np.zeros_like(height)
        gx[:, 1:-1] = (height[:, 2:] - height[:, :-2]) * 0.5
        gy[1:-1] = (height[2:] - height[:-2]) * 0.5
        # no slope across the border between two pieces
        piece = r.bleed(r.image(r.per_face(self.mesh.data_piece).astype(np.float32), -1))
        same_x = np.zeros_like(r.inside)
        same_y = np.zeros_like(r.inside)
        same_x[:, 1:-1] = piece[:, 2:] == piece[:, :-2]
        same_y[1:-1] = piece[2:] == piece[:-2]
        nx = np.clip(-gx / mpp * same_x * normal_strength, -2.2, 2.2)
        ny = np.clip(-gy / mpp * same_y * normal_strength, -2.2, 2.2)          # rows go down: this is already DirectX green
        nz = 1 / np.sqrt(nx * nx + ny * ny + 1)
        normal = np.stack([nx * nz, ny * nz, nz], -1)
        dither = np.random.default_rng(4).uniform(-0.5, 0.5, normal.shape[:2])[..., None].astype(np.float32)
        normal = to_bytes(normal * 0.5 + 0.5, dither)
        del nx, ny, nz, gx, gy, height, mpp
        colour = r.bleed(to_bytes(srgb(r.image(np.clip(self.colour, 0.002, 1))), dither))
        occlusion = np.clip(self.ao ** 1.15 * self.cavity, 0, 1)
        orm = r.bleed(to_bytes(r.image(np.stack([occlusion, np.clip(self.rough, 0.04, 1), np.clip(self.metal, 0, 1)], -1)), dither))
        return colour, normal, orm


def srgb(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-6), np.float32(1 / 2.4)) - 0.055)


def to_bytes(picture, dither=0.0):
    return np.clip(picture * 255.0 + 0.5 + dither, 0, 255).astype(np.uint8)


def save(array, path):
    """Writes a PNG with nothing but the standard library (a normal Blender has no Pillow)."""
    import struct
    import zlib
    os.makedirs(os.path.dirname(path), exist_ok=True)
    height, width, channels = array.shape
    rows = np.zeros((height, width * channels + 1), dtype=np.uint8)
    flat = array.reshape(height, -1)
    rows[:, 0] = 2                                            # each row is stored as the difference to the row above
    rows[0, 1:] = flat[0]
    rows[1:, 1:] = flat[1:] - flat[:-1]

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data) & 0xFFFFFFFF)
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n")
        handle.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, {3: 2, 4: 6}[channels], 0, 0, 0)))
        handle.write(chunk(b"IDAT", zlib.compress(rows.tobytes(), 4)))
        handle.write(chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Skin, eyes, hair
# ---------------------------------------------------------------------------

def paint_skin(fig, skin, size, base):
    """The skin of both fighters in one picture: tone, blood under thin skin, pores, stubble, nails, dust."""
    from . import face
    painter = Painter(skin, size, skin.scale, {})
    r = painter.raster
    v, n = skin.v, skin.normals()
    rig = fig.rig
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    blob = lambda c, s: np.exp(-(((x - c[0]) / s[0]) ** 2 + ((y - c[1]) / s[1]) ** 2 + ((z - c[2]) / s[2]) ** 2))
    red = 0.55 * blob((0.043, -0.140, 1.682), (0.017, 0.03, 0.014)) + 0.60 * blob((0.0, -0.182, 1.668), (0.013, 0.02, 0.011))
    ear = ((x > 0.0735) & (y > -0.09) & (y < -0.015) & (z > 1.655) & (z < 1.75)).astype(float)
    red += 0.45 * ear
    head = z > 1.58
    socket = blob((0.0313, -0.148, 1.7045), (0.0165, 0.020, 0.0115)) + 0.6 * blob((0.0175, -0.150, 1.703), (0.007, 0.02, 0.008))
    lids = blob((0.0313, -0.150, 1.703), (0.0175, 0.012, 0.0085))
    grow = face.scalp_amount(v) * head
    beard = shaped_band(z, 1.560, 1.600, 1.655, 1.672) * (y < -0.075) * head * 0.75
    hands, nails, knuckles, palms = (np.zeros(len(v)) for _ in range(4))
    for s in "lr":
        side = np.sign(v[:, 0]) == (1 if s == "l" else -1)
        hi = rig.index["hand_" + s]
        palm = rig.rest[hi, :3, 2]
        wrist, fingers = rig.rest[hi, :3, 3], rig.rest[hi, :3, 1]
        reach = (v - wrist) @ fingers
        on = side & (reach > -0.03) & (x > 0.4) & (z < 1.3)
        palms += on * smooth(n @ palm, -0.1, 0.5) * smooth(reach, -0.02, 0.03)
        for finger in ("thumb", "index", "middle", "ring", "pinky"):
            for k in (1, 2, 3):
                i = rig.index["%s_%02d_%s" % (finger, k, s)]
                origin, axis, inner = rig.rest[i, :3, 3], rig.rest[i, :3, 1], rig.rest[i, :3, 2]
                d = v - origin
                along, across = d @ axis, d @ np.cross(axis, inner)
                if k == 3:
                    length = rig.length[i]
                    nail = (smooth(along, length * 0.42, length * 0.52) * (1 - smooth(along, length * 1.02, length * 1.12))
                            * (1 - smooth(np.abs(across), 0.0052, 0.0070)) * smooth(-(n @ inner), 0.45, 0.70))
                    near = np.linalg.norm(d - axis * along[:, None], axis=1) < 0.016
                    nails = np.maximum(nails, nail * near * on)
                knuckles += on * np.exp(-(np.linalg.norm(d, axis=1) / 0.011) ** 2) * (n @ inner < 0.1)
        hands += on
    get = r.values
    red, socket, lids, grow, beard = get(red), get(socket), get(lids), get(grow), get(beard)
    nails, knuckles, palms = get(nails), np.clip(get(knuckles), 0, 1), get(palms)
    base = np.array(base, np.float32)
    f1, f2, f3 = np.asarray(painter.field(420, 1, 3)), np.asarray(painter.field(90, 2, 3)), np.asarray(painter.field(12, 3, 2))
    count = len(red)
    c = np.repeat(base[None], count, 0)
    c *= (1 + 0.10 * painter.big + 0.07 * f1 + 0.05 * f2 + 0.05 * f3)[:, None]
    blood = np.array([1.13, 0.80, 0.74], np.float32)
    sun = np.array([0.80, 0.70, 0.62], np.float32)
    c *= 1 + (blood - 1)[None] * np.clip(red * 1.1 + 0.5 * knuckles + 0.35 * palms, 0, 1.3)[:, None]
    up = np.clip(painter.normal[:, 2], 0, 1)
    c *= 1 + (sun - 1)[None] * (0.30 * up + 0.25 * np.clip(painter.mid, 0, 1))[:, None]
    c *= 1 + (np.array([0.70, 0.60, 0.60], np.float32) - 1)[None] * np.clip(0.75 * socket, 0, 1)[:, None]
    c *= (1 + 0.22 * palms)[:, None]
    # small spots from a life outdoors
    first, _border, value = (np.asarray(g) for g in painter.grain(46, 9))
    spot = (1 - smooth(first, 0.02, 0.10)) * (value > 0.90) * smooth(f1 + 0.4 * f2, -0.1, 0.8)
    c *= (1 - 0.16 * spot)[:, None]
    # pores and lines
    pore_first, pore_border, pore_value = (np.asarray(g) for g in painter.grain(11, 14))
    pores = 1 - smooth(pore_first, 0.10, 0.42)
    face_part = smooth(painter.z, 1.55, 1.60)
    lines = 1 - smooth(np.abs(np.asarray(painter.field(34, 17, 2, (1.0, 0.45)))), 0.0, 0.10)
    painter.height += (-pores * 0.000060 * (0.4 + 0.6 * face_part) - lines * 0.000055 + f3 * 0.00003
                       + np.asarray(painter.field(46, 18, 2)) * 0.00012).astype(np.float32)
    c *= (1 - 0.10 * pores - 0.05 * lines)[:, None]
    # hair roots
    dots_first, _b, dots_value = (np.asarray(g) for g in painter.grain(9, 23))
    dots = 1 - smooth(dots_first, 0.12, 0.40)
    cover = np.clip(grow * 0.80 + beard * 0.34, 0, 0.92)
    root = np.array([0.045, 0.034, 0.028], np.float32)
    c += (root[None] - c) * np.clip(cover * (0.55 + 0.6 * dots), 0, 0.95)[:, None]
    # nails
    nail_colour = base * np.array([1.35, 1.28, 1.25], np.float32)
    c += (nail_colour[None] - c) * (nails * 0.75)[:, None]
    border = np.clip(nails * (1 - nails) * 4, 0, 1)
    c *= (1 - 0.35 * border)[:, None]
    painter.height += (nails * 0.00035).astype(np.float32)
    rough = 0.52 - 0.07 * face_part + 0.05 * f2 + 0.06 * pores - 0.05 * lids - 0.20 * nails + 0.14 * cover
    # dust and grime
    grime = smooth(painter.big + 0.6 * painter.mid + 0.5 * f1, 0.05, 1.0)
    crease = smooth(1 - painter.ao, 0.30, 0.8)
    hand = smooth(1.35 - painter.z, 0.0, 0.1)
    amount = np.clip(0.30 * grime + 0.28 * crease * (0.4 + 0.6 * hand) + 0.22 * hand * grime, 0, 0.6) * (1 - 0.7 * socket)
    c *= (1 - 0.35 * crease * hand)[:, None]
    c += (np.array([0.235, 0.165, 0.110], np.float32)[None] - c) * (amount * 0.75)[:, None]
    rough = rough + (0.80 - rough) * amount
    painter.colour = c.astype(np.float32)
    painter.rough = np.clip(rough, 0.2, 1).astype(np.float32)
    painter.cavity = (1 - 0.25 * pores).astype(np.float32)
    return painter.pictures()


def shaped_band(x, a, b, c, d):
    return smooth(x, a, b) * (1 - smooth(x, c, d))


def paint_eye(size=1024):
    """A disc: white with fine veins, a dark ring, a grey-brown iris, the pupil. Shadow of the upper lid is painted in."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (x + 0.5) / size - 0.5, 0.5 - (y + 0.5) / size
    q = np.hypot(x, y) / 0.5 * 125.0                     # degrees from the centre of the eye
    a = np.arctan2(y, x)
    rng = np.random.default_rng(5)
    noise_ = lambda cell, seed, o=2, s=(1.0, 1.0): field(size, cell, seed, o, s)
    iris, pupil = 21.5, 7.6
    white = np.array([0.66, 0.60, 0.54], np.float32)
    c = white[None, None] * (1 + 0.05 * noise_(120, 1))[..., None]
    edge = smooth(q, 28, 75)
    c = c * (1 - edge[..., None] * np.array([0.10, 0.34, 0.38], np.float32))
    veins = np.zeros((size, size), np.float32)
    for k in range(46):
        ang = rng.uniform(0, 2 * np.pi)
        wander = np.cumsum(rng.normal(0, 0.035, 60))
        start = rng.uniform(34, 52)
        for i in range(60):
            rad = 85 - (85 - start) * i / 59
            px = 0.5 * rad / 125 * np.cos(ang + wander[i])
            py = 0.5 * rad / 125 * np.sin(ang + wander[i])
            cx, cy = int((px + 0.5) * size), int((0.5 - py) * size)
            if 2 < cx < size - 3 and 2 < cy < size - 3:
                veins[cy - 1:cy + 2, cx - 1:cx + 2] = np.maximum(veins[cy - 1:cy + 2, cx - 1:cx + 2], 0.75 * (1 - i / 75))
    veins = (veins + np.roll(veins, 1, 0) + np.roll(veins, -1, 0) + np.roll(veins, 1, 1) + np.roll(veins, -1, 1)) / 5
    c = c + (np.array([0.42, 0.13, 0.10], np.float32) - c) * (veins * 0.55)[..., None]
    # iris: fibres along the radius, darker outside, a warmer ring round the pupil
    turn = ((a / (2 * np.pi)) % 1.0)
    fibres = np.zeros_like(q)
    for n, amount in ((90, 0.5), (190, 0.35), (47, 0.4)):
        table = np.random.default_rng(n).uniform(-1, 1, n + 1).astype(np.float32)
        table[-1] = table[0]
        p = turn * n + 0.25 * np.sin(q * 0.8 + n)
        i = np.floor(p).astype(int) % n
        f = p - np.floor(p)
        fibres += amount * (table[i] * (1 - f) + table[(i + 1) % n] * f)
    t = np.clip((q - pupil) / (iris - pupil), 0, 1)
    inner = np.array([0.120, 0.070, 0.034], np.float32)
    outer = np.array([0.060, 0.052, 0.040], np.float32)
    colour = inner[None, None] * (1 - t[..., None]) + outer[None, None] * t[..., None]
    colour = colour * (1 + 0.75 * fibres * (0.4 + 0.6 * np.sin(np.pi * np.clip(t, 0, 1))))[..., None]
    colour *= (1 - 0.75 * smooth(t, 0.78, 1.0))[..., None]
    mask = 1 - smooth(q, iris - 1.0, iris + 1.6)
    c = c + (colour - c) * mask[..., None]
    c = c * (smooth(q, pupil - 0.7, pupil + 0.7) * 0.985 + 0.015)[..., None]
    shadow = 1 - 0.55 * smooth(y / 0.5 * 125, 5, 26) - 0.12 * smooth(-y / 0.5 * 125, 12, 30)
    c = np.clip(c * shadow[..., None], 0.002, 1)
    height = fibres * mask * (1 - smooth(q, iris - 2, iris)) * 0.0
    rough = 0.10 + 0.10 * edge
    orm = np.stack([np.clip(shadow, 0.3, 1), rough, 0 * rough], -1)
    flat = np.zeros((size, size, 3), np.float32)
    flat[...] = (0.5, 0.5, 1.0)
    return to_bytes(srgb(c)), to_bytes(flat + height[..., None] * 0), to_bytes(orm)


def paint_hair(size=1024):
    """Eight tufts of strands side by side with their opacity in alpha, and a solid patch at the lower right for lashes and brows."""
    rng = np.random.default_rng(12)
    alpha = np.zeros((size, size), np.float32)
    tone = np.full((size, size), 0.8, np.float32)
    depth = np.zeros((size, size), np.float32)
    rows = np.arange(size)
    k = 1 - (rows + 0.5) / size                               # v: 0 at the root, 1 at the tip
    for tuft in range(8):
        left, right = tuft / 8 * 0.86 + 0.006, (tuft + 1) / 8 * 0.86 - 0.006
        for strand_ in range(34):
            s = rng.uniform(0.08, 0.92)
            lean, curve = rng.normal(0, 0.10), rng.normal(0, 0.16)
            tip = rng.uniform(0.62, 0.995)
            width = rng.uniform(0.0030, 0.0056) * size
            shade_ = rng.uniform(0.55, 1.25)
            level = rng.uniform(0.2, 1)
            path = np.clip(s + lean * k + curve * k * k, 0.02, 0.98)
            x = (left + (right - left) * path) * size
            w = width * np.clip((tip - k) / 0.35, 0, 1) ** 0.6
            for row in np.nonzero(k < tip)[0]:
                a, b = x[row] - w[row] / 2, x[row] + w[row] / 2
                lo, hi = int(max(0, np.floor(a))), int(min(size - 1, np.ceil(b)))
                for c in range(lo, hi + 1):
                    part_ = min(b, c + 1) - max(a, c)
                    if part_ > 0 and level >= depth[row, c]:
                        alpha[row, c] = max(alpha[row, c], min(1.0, part_ * 1.3))
                        tone[row, c] = shade_
                        depth[row, c] = level
    root = 0.62 + 0.38 * smooth(k, 0.0, 0.5)
    tone = tone * root[:, None]
    solid = np.zeros_like(alpha, dtype=bool)
    solid[int(size * 0.86):, int(size * 0.875):] = True
    tone[solid], alpha[solid] = 0.85, 1.0
    colour = np.array([0.036, 0.026, 0.020], np.float32)[None, None] * tone[..., None]
    d = to_bytes(np.concatenate([srgb(np.clip(colour, 0.001, 1)), alpha[..., None]], -1))
    gx = np.zeros_like(depth)
    gx[:, 1:-1] = (depth[:, 2:] - depth[:, :-2]) * 0.6
    nz = 1 / np.sqrt(gx * gx + 1)
    normal = np.stack([-gx * nz, 0 * gx, nz], -1)
    normal[solid] = (0, 0, 1)
    orm = np.stack([0.75 + 0.25 * np.clip(depth, 0, 1), 0.52 + 0 * depth, 0 * depth], -1)
    return d, to_bytes(normal * 0.5 + 0.5), to_bytes(orm)
