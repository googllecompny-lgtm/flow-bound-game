"""Draws mesh data into texture space: which triangle covers each pixel, and any vertex value interpolated there."""

import numpy as np


class Raster:
    """For a mesh with uvs in the unit square: `inside` (size,size) and, for the covered pixels, triangle and weights.
    Row 0 of every picture is the top edge (v = 1), as in an image file."""

    def __init__(self, mesh, size):
        self.size = size
        self.mesh = mesh
        self.tris, self.source, corners = mesh.triangles()
        uv = np.stack([mesh.uv[self.source, corners[:, k]] for k in range(3)], axis=1)
        self.corners = corners
        xy = np.stack([uv[..., 0] * size - 0.5, (1 - uv[..., 1]) * size - 0.5], axis=-1)
        tri_map = np.full(size * size, -1, dtype=np.int32)
        b1 = np.zeros(size * size, dtype=np.float32)
        b2 = np.zeros(size * size, dtype=np.float32)
        lo = np.floor(xy.min(axis=1)).astype(int)
        hi = np.ceil(xy.max(axis=1)).astype(int)
        span = (hi - lo + 1).max(axis=1)
        grow = 0.6                       # pixels just outside a triangle still count, so no gaps appear between pieces
        for low, high in ((0, 4), (4, 8), (8, 16), (16, 32), (32, 64), (64, 128), (128, 256), (256, 100000)):
            pick = np.nonzero((span > low) & (span <= high))[0]
            if len(pick) == 0:
                continue
            side = int(min(high, span[pick].max()))
            gy, gx = np.mgrid[0:side, 0:side]
            gx, gy = gx.ravel(), gy.ravel()
            chunk = max(1, int(6e6 // (side * side)))
            for start in range(0, len(pick), chunk):
                t = pick[start:start + chunk]
                px = lo[t, 0][:, None] + gx[None]
                py = lo[t, 1][:, None] + gy[None]
                a, b, c = xy[t, 0], xy[t, 1], xy[t, 2]
                det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
                det = np.where(np.abs(det) < 1e-9, 1e-9, det)[:, None]
                dx, dy = px - a[:, 0:1], py - a[:, 1:2]
                w1 = (dx * (c[:, 1:2] - a[:, 1:2]) - (c[:, 0:1] - a[:, 0:1]) * dy) / det
                w2 = ((b[:, 0:1] - a[:, 0:1]) * dy - dx * (b[:, 1:2] - a[:, 1:2])) / det
                # tolerance of `grow` pixels, measured along each barycentric direction
                ea = np.linalg.norm(c - b, axis=1)[:, None] / np.abs(det) * grow
                eb = np.linalg.norm(c - a, axis=1)[:, None] / np.abs(det) * grow
                ec = np.linalg.norm(b - a, axis=1)[:, None] / np.abs(det) * grow
                ok = (w1 >= -eb) & (w2 >= -ec) & (1 - w1 - w2 >= -ea) & (px >= 0) & (py >= 0) & (px < size) & (py < size)
                row, col = np.nonzero(ok)
                flat = py[row, col] * size + px[row, col]
                exact = (w1[row, col] >= 0) & (w2[row, col] >= 0) & (w1[row, col] + w2[row, col] <= 1)
                first = (tri_map[flat] < 0) | exact
                flat, row, col = flat[first], row[first], col[first]
                tri_map[flat] = t[row]
                b1[flat] = w1[row, col]
                b2[flat] = w2[row, col]
        self.covered = np.nonzero(tri_map >= 0)[0]
        self.tri = tri_map[self.covered]
        w1 = np.clip(b1[self.covered], 0, 1)
        w2 = np.clip(b2[self.covered], 0, 1)
        w0 = np.clip(1 - w1 - w2, 0, 1)
        total = w0 + w1 + w2
        self.weight = [w0 / total, w1 / total, w2 / total]
        self.inside = np.zeros(size * size, dtype=bool)
        self.inside[self.covered] = True
        self.inside = self.inside.reshape(size, size)
        self._nearest = None

    def values(self, per_vertex):
        """Interpolated vertex values at the covered pixels."""
        v = np.asarray(per_vertex, dtype=np.float32)
        t = self.tris[self.tri]
        out = 0
        for k in range(3):
            w = self.weight[k] if v.ndim == 1 else self.weight[k][:, None]
            out = out + v[t[:, k]] * w
        return out

    def per_face(self, values):
        return np.asarray(values)[self.source[self.tri]]

    def image(self, covered_values, empty=0.0):
        """Covered-pixel values as a (size,size[,k]) picture."""
        v = np.asarray(covered_values, dtype=np.float32)
        shape = (self.size * self.size,) + v.shape[1:]
        out = np.full(shape, empty, dtype=np.float32)
        out[self.covered] = v
        return out.reshape((self.size, self.size) + v.shape[1:])

    def nearest(self):
        """For every pixel the index of the closest covered pixel (within about 30 pixels), by jump flooding."""
        if self._nearest is None:
            n = self.size
            index = np.full((n, n), -1, dtype=np.int32)
            index.ravel()[self.covered] = self.covered
            for step in (16, 8, 4, 2, 1):
                for dy, dx in ((0, step), (0, -step), (step, 0), (-step, 0)):
                    source = np.full_like(index, -1)
                    ys, yd = (slice(max(0, -dy), n - max(0, dy)), slice(max(0, dy), n - max(0, -dy)))
                    xs, xd = (slice(max(0, -dx), n - max(0, dx)), slice(max(0, dx), n - max(0, -dx)))
                    source[yd, xd] = index[ys, xs]
                    index = np.where(index < 0, source, index)
            index[index < 0] = self.covered[0] if len(self.covered) else 0
            self._nearest = index
        return self._nearest

    def bleed(self, picture):
        """Fills the empty space round each piece with its edge colours, so that no background shows when it is filtered."""
        flat = picture.reshape((self.size * self.size,) + picture.shape[2:])
        return flat[self.nearest()]
