"""Motion of the cloth bones: small weights on strings, pulled by gravity and air, pushed aside by legs and trunk.

Each chain of bones is a row of points. They fall, drag behind, keep their distances, stay near
the shape they were modelled in and never enter the capsules round thighs, shins, hips and back.
Loops are simulated for several rounds until they repeat. The result is baked into the clip.
"""

import numpy as np

from .animate import FPS
from .rig import cloth_chains

# how strongly a chain returns to its modelled shape, how much the air holds it, how heavy it feels
FEEL = {
    "coat": dict(shape=30.0, air=2.0, damping=4.2, gravity=9.8),
    "sash": dict(shape=12.0, air=2.4, damping=4.0, gravity=9.8),
    "scarf": dict(shape=7.0, air=3.0, damping=1.8, gravity=8.5),
    "cape": dict(shape=9.0, air=2.6, damping=3.0, gravity=9.8),
}

# name, bone, from (cm along the bone), to, radius at both ends (metres): what the cloth may not enter
CAPSULES = [("thigh_%s", "thigh_%s", 0.00, 1.00, 0.108, 0.088), ("calf_%s", "calf_%s", 0.00, 0.72, 0.086, 0.080)]
TRUNK = [("pelvis", (0.075, 0.0, 0.0), (-0.075, 0.0, 0.0), 0.135), ("spine_02", (0.07, 0.0, 0.05), (-0.07, 0.0, 0.05), 0.128),
         ("spine_03", (0.085, 0.0, 0.08), (-0.085, 0.0, 0.08), 0.135)]


class Springs:
    def __init__(self, rig):
        self.rig = rig
        self.chains = []
        rest, bone, parent, first = [], [], [], []
        for name, parent_bone, points, _outward in cloth_chains():
            start = len(rest)
            ids = self._bones(name, len(points) - 1)
            self.chains.append((name, rig.index[parent_bone], start, ids))
            for k in range(len(points)):
                rest.append(rig.heads[ids[k]] if k < len(ids) else rig.tails[ids[-1]])
                first.append(k == 0)
                parent.append(rig.index[parent_bone])
        self.rest = np.array(rest)
        self.first = np.array(first)
        self.parent = np.array(parent)
        kind = [c[0].split("_")[0] for c in self.chains for _ in range(len(c[3]) + 1)]
        self.shape = np.array([FEEL[k]["shape"] for k in kind])
        self.air = np.array([FEEL[k]["air"] for k in kind])
        self.damping = np.array([FEEL[k]["damping"] for k in kind])
        self.gravity = np.array([FEEL[k]["gravity"] for k in kind])
        depth = np.array([i for c in self.chains for i in range(len(c[3]) + 1)], dtype=float)
        self.shape = self.shape * np.array([1.0, 1.0, 0.55, 0.35, 0.28])[depth.astype(int)]
        links = []
        for _name, _p, start, ids in self.chains:
            for k in range(len(ids)):
                links.append((start + k, start + k + 1))
        self.links = np.array(links)
        self.length = np.linalg.norm(self.rest[self.links[:, 0]] - self.rest[self.links[:, 1]], axis=1)
        # neighbours in the same sheet of cloth keep about their distance
        starts = {c[0]: c[2] for c in self.chains}
        pairs = []
        for a, b in (("coat_front_l", "coat_side_l"), ("coat_side_l", "coat_back_l"), ("coat_back_r", "coat_side_r"),
                     ("coat_side_r", "coat_front_r"), ("cape_outer", "cape_inner")):
            n = 5 if a.startswith("cape") else 4
            pairs += [(starts[a] + k, starts[b] + k) for k in range(1, n)]
        self.sheet = np.array(pairs)
        self.sheet_length = np.linalg.norm(self.rest[self.sheet[:, 0]] - self.rest[self.sheet[:, 1]], axis=1)
        out = {"coat_front": (0.86, -0.50, 0), "coat_side": (1.0, 0.0, 0), "coat_back": (0.35, 0.95, 0), "sash_front": (0.86, -0.5, 0),
               "sash_back": (0.5, 0.87, 0), "scarf": (0, 1.0, 0), "cape_outer": (0.2, 1.0, 0), "cape_inner": (0, 1.0, 0)}
        rows = []
        for name, _p, _s, ids in self.chains:
            key = name[:-2] if name[-2:] in ("_l", "_r") else name
            direction = np.array(out[key], dtype=float)
            if name.endswith("_r"):
                direction[0] *= -1
            rows += [direction / np.linalg.norm(direction)] * (len(ids) + 1)
        self.outward = np.array(rows)
        self.bias = np.array([{"coat_front": 0.95, "coat_side": 0.6, "sash_fro": 0.9}.get(c[0][:-2], 0.45) for c in self.chains for _ in range(len(c[3]) + 1)])
        self.thin = np.array([0.0 if k == "coat" else 0.012 for k in kind])       # extra room for cloth worn over the coat
        self.on_trunk = np.array([k != "coat" for k in kind])
        self.scarf = np.array([k in ("scarf", "cape") for k in kind])

    def _bones(self, name, count):
        out = []
        for k in range(1, count + 1):
            bone = "%s_%02d%s" % (name[:-2], k, name[-2:]) if name[-2:] in ("_l", "_r") else "%s_%02d" % (name, k)
            out.append(self.rig.index[bone])
        return out

    def _targets(self, pose):
        """Where the points would be if the cloth were stiff, for one pose."""
        delta = pose[self.parent] @ self.rig.rest_inv[self.parent]
        return np.einsum("nij,nj->ni", delta[:, :3, :3], self.rest) + delta[:, :3, 3]

    def _capsules(self, pose):
        a, b, r0, r1, trunk = [], [], [], [], []
        rig = self.rig
        for s in "lr":
            for _n, bone, t0, t1, ra, rb in CAPSULES:
                i = rig.index[bone % s]
                m = pose[i]
                a.append(m[:3, 3] + m[:3, 1] * rig.length[i] * t0)
                b.append(m[:3, 3] + m[:3, 1] * rig.length[i] * t1)
                r0.append(ra)
                r1.append(rb)
                trunk.append(False)
        for bone, p, q, r in TRUNK:
            i = rig.index[bone]
            delta = pose[i] @ rig.rest_inv[i]
            base = rig.heads[i]
            for point, target in ((p, a), (q, b)):
                x = base + np.array(point)
                target.append(delta[:3, :3] @ x + delta[:3, 3])
            r0.append(r)
            r1.append(r)
            trunk.append(True)
        return np.array(a), np.array(b), np.array(r0), np.array(r1), np.array(trunk)

    def _step(self, p, v, anchor, capsules, wind, dt):
        target, outward = anchor
        free = ~self.first
        acc = (target - p) * self.shape[:, None]
        acc[:, 2] -= self.gravity
        # the modelled folds carry part of the weight: without this the coat would hang narrower than it was made
        acc[:, 2] += self.gravity * 0.22
        relative = wind - v
        speed = np.linalg.norm(relative, axis=1, keepdims=True)
        acc += relative * (self.air[:, None] * (0.35 + 0.20 * speed))
        v = v + acc * dt
        v *= np.exp(-self.damping * dt)[:, None]
        q = p + v * dt
        q[self.first] = target[self.first]
        a, b, r0, r1, trunk = capsules
        ab = b - a
        ab2 = (ab ** 2).sum(1)
        wall = np.zeros_like(q)
        for _ in range(4):
            i, j = self.links[:, 0], self.links[:, 1]
            d = q[j] - q[i]
            n = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
            fix = d * ((n - self.length) / n)[:, None]
            wi = np.where(self.first[i], 0.0, 0.35)
            wj = 1 - wi
            np.add.at(q, i, fix * wi[:, None])
            np.add.at(q, j, -fix * wj[:, None])
            i, j = self.sheet[:, 0], self.sheet[:, 1]
            d = q[j] - q[i]
            n = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
            stretch = np.where(n > self.sheet_length * 1.12, n - self.sheet_length * 1.12,
                               np.where(n < self.sheet_length * 0.55, n - self.sheet_length * 0.55, 0.0))
            fix = d * (stretch / n)[:, None] * 0.35
            np.add.at(q, i, fix)
            np.add.at(q, j, -fix)
            # capsules
            ap = q[:, None] - a[None]
            t = np.clip((ap * ab[None]).sum(-1) / ab2[None], 0, 1)
            near = a[None] + ab[None] * t[..., None]
            d = q[:, None] - near
            dist = np.maximum(np.linalg.norm(d, axis=-1), 1e-6)
            need = r0[None] + (r1 - r0)[None] * t + self.thin[:, None]
            depth = need - dist
            depth[:, trunk] = np.where(self.on_trunk[:, None], depth[:, trunk], -1)
            depth = np.where(depth > 0, depth, 0)
            worst = np.argmax(depth, axis=1)
            rows = np.arange(len(q))
            hit = depth[rows, worst] > 0
            if hit.any():
                # out on the side the panel belongs to, never through the leg to the other side
                radial = d[rows, worst] / dist[rows, worst][:, None]
                axis = ab[worst] / np.sqrt(ab2[worst])[:, None]
                side = outward - axis * (outward * axis).sum(1, keepdims=True)
                side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
                facing = (radial * side).sum(1, keepdims=True)
                way = radial + side * np.clip(self.bias[:, None] - facing, 0, 1.6) * 0.6
                tw = t[rows, worst]
                shaft = ((tw > 1e-6) & (tw < 1 - 1e-6))[:, None]              # beside the limb, not beyond its end
                way = np.where(shaft, way - axis * (way * axis).sum(1, keepdims=True), way)
                way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6)
                goal = near[rows, worst] + way * need[rows, worst][:, None]
                move = np.clip(goal - q, -0.012, 0.012)
                move *= (hit & free)[:, None]
                q += move
                wall = np.where(hit[:, None], way, wall)
            # nothing goes through the floor
            q[:, 2] = np.maximum(q[:, 2], 0.03)
        q[self.first] = target[self.first]
        # contact takes most of the speed away: cloth slides down a leg, it does not bounce off it
        v = (q - p) / dt
        v *= np.where((wall ** 2).sum(1, keepdims=True) > 0, 0.55, 1.0)
        limit = np.linalg.norm(v, axis=1, keepdims=True)
        v *= np.minimum(1.0, 8.5 / np.maximum(limit, 1e-9))
        return q, v

    @staticmethod
    def _calm(points, loop):
        """A light smoothing over three frames, against trembling where cloth rests on a leg."""
        kernel = np.array([0.22, 0.56, 0.22])
        for _ in range(2):
            if loop:
                body = points[:-1]
                body = kernel[0] * np.roll(body, 1, 0) + kernel[1] * body + kernel[2] * np.roll(body, -1, 0)
                points = np.concatenate([body, body[:1]])
            else:
                q = np.concatenate([points[:1], points, points[-1:]])
                points = kernel[0] * q[:-2] + kernel[1] * q[1:-1] + kernel[2] * q[2:]
        return points

    def run(self, poses, loop=False, velocity=None, substeps=8):
        """poses: (frames,bones,4,4), last frame included. velocity: metres per second of the whole body, (3,) or (frames,3).
        Returns the poses with the cloth bones moved."""
        poses = np.array(poses)
        frames = len(poses)
        rig = self.rig
        velocity = np.zeros((frames, 3)) if velocity is None else np.broadcast_to(np.asarray(velocity, dtype=float), (frames, 3))
        targets = np.array([self._targets(p) for p in poses])
        capsules = [self._capsules(p) for p in poses]
        dt = 1.0 / FPS / substeps
        v = np.zeros_like(targets[0])

        def between(f, w):
            g = min(f + 1, frames - 1)
            c0, c1 = capsules[f], capsules[g]
            caps = tuple(x * (1 - w) + y * w for x, y in zip(c0[:4], c1[:4])) + (c0[4],)
            return targets[f] * (1 - w) + targets[g] * w, caps, -(velocity[f] * (1 - w) + velocity[g] * w)

        turned = np.array([np.einsum("nij,nj->ni", (p_[self.parent] @ rig.rest_inv[self.parent])[:, :3, :3], self.outward) for p_ in poses])

        def out_dir(f, w):
            return turned[f] * (1 - w) + turned[min(f + 1, frames - 1)] * w

        # from the modelled pose into the first pose of the clip, slowly, so that the legs push the cloth aside
        start_caps = self._capsules(rig.rest)
        start_targets = self.rest
        p = self.rest.copy()
        steps = 150
        for i in range(steps + 90):
            w = min(1.0, i / steps)
            w = w * w * (3 - 2 * w)
            t = start_targets * (1 - w) + targets[0] * w
            caps = tuple(x * (1 - w) + y * w for x, y in zip(start_caps[:4], capsules[0][:4])) + (start_caps[4],)
            side = self.outward * (1 - w) + out_dir(0, 0.0) * w
            p, v = self._step(p, v, (t, side), caps, -velocity[0] * w if loop else velocity[0] * 0, 1 / 120.0)
            v = v * 0.93
        rounds = max(3, int(np.ceil(2.4 * FPS / (frames - 1)))) if loop else 1
        out = np.zeros((frames, len(p), 3))
        time = 0.0
        for turn in range(rounds):
            out[0] = p if turn == 0 or not loop else out[-1]
            for f in range(frames - 1):
                for s in range(substeps):
                    t, caps, wind = between(f, (s + 1) / substeps)
                    p, v = self._step(p, v, (t, out_dir(f, (s + 1) / substeps)), caps, wind, dt)
                out[f + 1] = p
        if loop:
            gap = out[-1] - out[0]
            w = np.linspace(0, 1, frames)[:, None, None]
            w = w * w * (3 - 2 * w)
            out = out - gap[None] * w                             # close the last fraction of a millimetre
            out[-1] = out[0]
        out = self._calm(out, loop)
        # points to bones: each bone turns the shortest way from where its parent carries it
        for _name, parent, start, ids in self.chains:
            for f in range(frames):
                carry = poses[f, parent]
                rest_parent = parent
                head = None
                for k, bone in enumerate(ids):
                    local = rig.rest_inv[rest_parent] @ rig.rest[bone]
                    base = carry @ local
                    if head is None:
                        head = base[:3, 3]
                    y = out[f, start + k + 1] - head
                    y /= max(np.linalg.norm(y), 1e-9)
                    old = base[:3, 1]
                    axis = np.cross(old, y)
                    c = np.clip(old @ y, -1, 1)
                    k_ = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
                    turn = np.eye(3) + k_ + k_ @ k_ / (1 + c + 1e-9)
                    m = np.eye(4)
                    m[:3, :3] = turn @ base[:3, :3]
                    m[:3, 3] = head
                    poses[f, bone] = m
                    head = head + m[:3, 1] * rig.length[bone]
                    carry, rest_parent = m, bone
        return poses
