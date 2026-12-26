"""Where everything stands. Unreal space: centimetres, y to the right, angles in degrees. Written to yard.json."""

from __future__ import annotations

import math

import numpy as np

import yard_ground as yg

M = 100.0


def rng(*seed):
    return np.random.default_rng([2026, *seed])


class Plan:
    def __init__(self):
        self.items = []
        self.busy = []                                     # (x, y, radius) in metres, Unreal axes

    def put(self, mesh, x, y, z=0.0, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, blocks=True, group="Near", ground=False, radius=None):
        """x, y, z in metres (Unreal axes). ground: add the height of the lake bed at this place."""
        if ground:
            z += float(yg.ground_height(x, -y)[0])
        self.items.append({"Mesh": mesh, "X": round(x * M, 1), "Y": round(y * M, 1), "Z": round(z * M, 2), "Pitch": round(pitch, 2),
                           "Yaw": round((yaw + 180) % 360 - 180, 2), "Roll": round(roll, 2), "Scale": round(scale, 3), "Blocks": bool(blocks), "Group": group})
        if radius:
            self.busy.append((x, y, radius))

    def free(self, x, y, r):
        return all(math.hypot(x - a, y - b) > r + c for a, b, c in self.busy)


def kerb_run(p, a, b, r, whole=False):
    """Kerb stones end to end from a to b (metres), never quite in line."""
    a, b = np.array(a, float), np.array(b, float)
    length = float(np.linalg.norm(b - a))
    d = (b - a) / length
    n = np.array([-d[1], d[0]])
    twos = int(length // 2.0)
    rest = length - twos * 2.0
    kinds = ["A", "B", "A", "B", "C", "A", "B", "D", "B", "A", "C", "B", "A"]
    lens = [2.0] * twos + ([rest] if rest > 0.75 else [])
    for i in range(len(lens)):                              # here and there two short stones instead of a long one
        if lens[i] == 2.0 and r.random() < 0.14:
            lens[i:i + 1] = [1.0, 1.0]
    r.shuffle(lens)
    slack = (length - sum(lens)) / max(1, len(lens))
    at = 0.0
    last = ""
    for q in lens:
        q2 = q + slack
        c = a + d * (at + q2 / 2) + n * r.uniform(-0.018, 0.018)
        at += q2
        kind = "S" if q < 1.6 else last
        while kind == last and q >= 1.6:
            kind = kinds[r.integers(len(kinds))]
        last = kind
        yaw = math.degrees(math.atan2(d[1], d[0])) + r.uniform(-0.9, 0.9) + (180 if r.random() < 0.5 else 0)
        p.put("SM_Yard_Kerb" + kind, c[0], c[1], r.uniform(-0.022, 0.012), yaw, r.uniform(-0.5, 0.5), r.uniform(-1.2, 1.2),
              q2 / 2.0 * 1.0 if q >= 1.6 else q2 / 1.0, group="Play")


def build():
    p = Plan()
    r = rng(1)
    # ---------------------------------------------------------------- the floor and what is let into it
    p.put("SM_Yard_Ground", 0, 0, group="Play")
    p.put("SM_Yard_Flats", 0, 0, blocks=False, group="Near")
    p.put("SM_Yard_Block", -4.6, 5.0, -0.004, 7.0, group="Play", radius=2.0)
    p.put("SM_Yard_Block", 4.6, -5.0, -0.004, 187.0, group="Play", radius=2.0)
    ox, oy, cut = yg.HALF_X + 0.20, yg.HALF_Y + 0.20, yg.CUT
    corners = [(ox, -(oy - cut)), (ox, oy - cut), (ox - cut, oy), (-(ox - cut), oy), (-ox, oy - cut), (-ox, -(oy - cut)), (-(ox - cut), -oy), (ox - cut, -oy)]
    for i in range(8):
        a, b = np.array(corners[i]), np.array(corners[(i + 1) % 8])
        d = (b - a) / np.linalg.norm(b - a)
        kerb_run(p, a + d * 0.20, b - d * 0.20, r)
        e = np.array(corners[i - 1])
        d2 = (a - e) / np.linalg.norm(a - e)
        turn = math.degrees(math.atan2((d + d2)[1], (d + d2)[0]))
        p.put("SM_Yard_KerbCorner", a[0], a[1], r.uniform(-0.03, 0.02), turn + r.choice([0, 180]) + r.uniform(-4, 4), r.uniform(-1.5, 1.5), r.uniform(-1.5, 1.5), r.uniform(0.96, 1.08), group="Play")
    for x in yg.STRIPS:
        reach = yg.strip_limit(x) - 0.02
        count = int(round(2 * reach / 2.0))
        step = 2 * reach / count
        for k in range(count):
            y = -reach + step * (k + 0.5)
            kind = "ABACAAB"[r.integers(7)]
            # The middle line is a double one.
            for dx in ((-0.075, 0.075) if x == 0 else (0.0,)):
                p.put("SM_Yard_Strip" + kind, x + dx, y, float(yg.lake_height(x, -y)) + r.uniform(-0.0015, 0.0010), 90 + (180 if r.random() < 0.5 else 0) + r.uniform(-0.12, 0.12),
                      scale=step / 2.0, blocks=False, group="Play")
    for x, y, a, s in [(-13.5, 8.2, 20, 1.1), (-8.7, -7.6, 160, 1.0), (-2.2, 10.6, 5, 1.25), (1.8, 2.4, 75, 0.8), (7.2, 8.8, 10, 1.2), (12.6, -6.2, 140, 1.1),
                       (9.4, -11.2, 0, 1.2), (-6.0, -11.4, 175, 1.15), (15.4, 3.6, 95, 1.05), (-15.8, -3.9, 85, 1.1), (-10.4, 2.7, 40, 0.75), (6.1, -1.2, 120, 0.8), (3.0, -9.5, 30, 0.9)]:
        p.put("SM_Dust_P", x, y, float(yg.lake_height(x, -y)) + 0.0006, a, scale=s, blocks=False, group="Play")
    # Drifts lean against the kerb; the wind comes from +y, so they are deeper there and in the lee of the far side.
    for x, y, yaw, s, k in [(-9.5, 12.99, 0, 1.0, "A"), (-3.2, 13.0, 0, 0.8, "B"), (4.9, 12.98, 0, 1.1, "A"), (10.8, 13.0, 0, 0.9, "B"), (-6.1, -13.42, 0, 1.0, "A"), (2.4, -13.42, 0, 1.0, "B"), (8.9, -13.42, 0, 1.1, "A"),
                            (17.98, 2.6, -90, 1.0, "B"), (18.0, -5.2, -90, 0.9, "A"), (-17.98, 4.6, 90, 1.0, "A"), (-18.0, -2.8, 90, 0.8, "B"), (15.75, 10.35, -45, 1.0, "A"), (-15.75, 10.35, 45, 1.0, "B"),
                            (-1.0, 13.42, 180, 1.1, "A"), (7.9, 13.42, 180, 1.0, "B"), (-11.9, 13.42, 180, 1.0, "A")]:
        side = 0.36 if k == "A" else 0.24
        a = math.radians(yaw)
        p.put("SM_Dust_" + k, x + math.sin(a) * side * s * 0.75, y - math.cos(a) * side * s * 0.75, 0.0, yaw + r.uniform(-3, 3), scale=s, blocks=False, group="Play")

    # ---------------------------------------------------------------- the crews' gear
    def near(mesh, x, y, yaw, rad=1.0, scale=1.0, z=0.0, pitch=0, roll=0):
        p.put(mesh, x, y, z, yaw, pitch, roll, scale, True, "Near", True, rad)
    # Marker poles: orange and whole on A's half, blue and broken on B's half.
    for s, kind in ((-1, "A"), (1, "B")):
        for q in (-1, 1):
            near("SM_Marker" + kind, s * 19.15, q * 8.9, r.uniform(-14, 14), 0.5)
            near("SM_Marker" + kind, s * 13.9, q * 14.25, r.uniform(-14, 14), 0.5)
        for x in (4, 8, 12):
            for q in (-1, 1):
                near("SM_Stake" + kind, s * x, q * 13.95, r.uniform(0, 360), 0.35, r.uniform(0.92, 1.06))
    # Behind B: a line of windbreaks, store of crates and water.
    near("SM_WindbreakA", 24.4, -7.4, 97, 1.9)
    near("SM_WindbreakC", 25.5, -3.2, 84, 2.1)
    near("SM_WindbreakB", 24.9, 1.4, 94, 1.7)
    near("SM_WindbreakA", 24.2, 6.4, 80, 1.9)
    near("SM_CrateA", 22.5, 9.2, 22, 0.7)
    near("SM_CrateA", 23.1, 10.3, -8, 0.7)
    near("SM_CrateA", 22.8, 9.7, 48, 0.1, z=0.585)
    near("SM_CrateB", 21.6, 10.6, -35, 0.7)
    near("SM_Barrel", 23.4, 3.5, 0, 0.5)
    near("SM_Barrel", 23.2, 4.3, 130, 0.5, 0.96)
    near("SM_BasketA", 22.3, -3.4, 40, 0.5)
    near("SM_BasketB", 22.0, -4.4, 210, 0.5)
    near("SM_RopeCoilA", 22.1, 2.0, 60, 0.7)
    near("SM_Hurdle", 23.6, -11.2, 128, 1.3)
    near("SM_Hurdle", 21.8, -13.2, 142, 1.3)
    # Behind A: the shelter, the hoist, stones waiting to be set.
    near("SM_Shelter", -26.2, 5.6, -86, 3.0)
    near("SM_Hoist", -24.6, -6.6, 24, 2.1)
    near("SM_StoneStack", -22.4, -11.6, 38, 1.4)
    near("SM_CrateB", -22.8, -4.0, 70, 0.7)
    near("SM_BasketB", -22.2, -8.6, 15, 0.5)
    near("SM_BasketA", -23.0, 9.6, 80, 0.5)
    near("SM_Barrel", -23.3, 1.6, 45, 0.5)
    near("SM_CrateA", -23.6, 10.7, 12, 0.7)
    near("SM_WindbreakB", -25.0, -0.6, -92, 1.6)
    near("SM_RopeCoilB", -22.0, -2.6, 0, 0.6)
    near("SM_Hurdle", -21.6, 14.0, -36, 1.3)
    # Long sides.
    near("SM_Sledge", 3.2, 17.6, 172, 2.3)
    near("SM_RopeCoilA", 6.6, 16.2, 200, 0.7)
    near("SM_BasketA", 5.6, 18.6, 0, 0.5)
    near("SM_WindbreakC", -4.6, 19.4, 176, 2.1)
    near("SM_WindbreakA", -9.4, 19.0, 187, 1.9)
    near("SM_Barrel", -7.0, 17.4, 0, 0.5)
    near("SM_CrateA", -2.2, 17.2, 28, 0.7)
    near("SM_Hurdle", 10.6, 18.0, 170, 1.4)
    near("SM_Hurdle", 13.2, 17.5, 163, 1.4)
    near("SM_WindbreakB", -3.4, -18.8, 4, 1.6)
    near("SM_WindbreakA", 1.0, -19.2, -5, 1.9)
    near("SM_WindbreakC", 5.6, -18.7, 6, 2.1)
    near("SM_CrateB", -6.1, -17.4, 14, 0.7)
    near("SM_CrateA", -7.3, -17.8, 100, 0.7)
    near("SM_RopeCoilB", -5.0, -16.4, 140, 0.6)
    near("SM_Barrel", 8.6, -17.3, 0, 0.5)
    near("SM_Barrel", 9.4, -17.8, 200, 0.5, 0.97)
    near("SM_StoneStack", 13.2, -17.2, -14, 1.5)
    near("SM_Hurdle", -12.4, -17.6, 14, 1.4)

    # ---------------------------------------------------------------- what lies about by itself
    def strew(meshes, count, lo, hi, rad, scales, seed, blocks, near_kerb=1.0):
        q = rng(seed)
        done = tries = 0
        while done < count and tries < 6000:
            tries += 1
            o = lo + (hi - lo) * q.random() ** (1.7 * near_kerb)
            t = q.random() * 2 * math.pi
            # Walk out from the middle until the distance from the yard fits.
            c, s = math.cos(t), math.sin(t)
            d = 13.0
            while float(yg.outside(d * c, d * s)) < o:
                d += 0.1
            x, y = d * c, d * s
            if not p.free(x, y, rad):
                continue
            m, s = meshes[q.integers(len(meshes))], q.uniform(*scales)
            sink = {"SM_BoulderA": 0.20, "SM_BoulderB": 0.15, "SM_BoulderC": 0.38}.get(m, 0.01)          # boulders lie half in the clay
            p.put(m, x, y, -sink * s, q.random() * 360, q.uniform(-6, 6), q.uniform(-6, 6), s, blocks, "Near", True, rad)
            done += 1
    strew(["SM_BoulderA", "SM_BoulderB", "SM_BoulderB"], 15, 7, 60, 1.6, (0.55, 1.25), 11, True)
    strew(["SM_BoulderC"], 5, 24, 80, 3.0, (0.8, 1.6), 12, True, 0.7)
    strew(["SM_StonesA", "SM_StonesB", "SM_StonesC"], 44, 0.9, 34, 0.7, (0.7, 1.35), 13, False)
    strew(["SM_BrushC"], 34, 0.7, 22, 0.35, (0.75, 1.4), 14, False)
    strew(["SM_BrushA", "SM_BrushB", "SM_BrushA"], 36, 1.6, 42, 0.8, (0.8, 1.7), 15, False)

    # ---------------------------------------------------------------- the distance
    p.put("SM_Far_Flats", 0, 0, blocks=False, group="Far")

    def far(mesh, distance, bearing, yaw, scale, z=-1.0):
        """bearing: Unreal yaw seen from the middle of the yard."""
        a = math.radians(bearing)
        p.put(mesh, distance * math.cos(a), distance * math.sin(a), z, yaw, scale=scale, blocks=False, group="Far")
    for i, (d, b, s, k) in enumerate([(350, 12, 1.1, "A"), (330, 47, 1.0, "B"), (380, 78, 1.3, "A"), (345, 112, 1.0, "B"), (360, 150, 1.2, "A"), (335, 181, 0.9, "B"), (385, 209, 1.3, "A"),
                                      (340, 243, 1.0, "A"), (365, 280, 1.2, "B"), (350, 308, 1.1, "A"), (395, 338, 1.3, "A")]):
        far("SM_Far_Dune" + k, d, b, b + 90 + rng(50, i).uniform(-22, 22), s, 0.6)
    # Near rocks: few, off the line between the two fighters, so that each view has one side open.
    far("SM_Far_ButteB", 560, 24, 40, 0.90, 1)
    far("SM_Far_ButteA", 690, 338, 160, 1.0, 1)
    far("SM_Far_ButteC", 610, 163, 80, 0.95, 1)
    far("SM_Far_ButteA", 650, 204, 300, 0.85, 1)
    far("SM_Far_ButteB", 640, 262, 210, 1.05, 1)
    far("SM_Far_ButteC", 780, 96, 15, 1.0, 1)
    # Middle distance.
    far("SM_Far_MesaA", 1500, 5, 70, 1.25, 4)
    far("SM_Far_ButteA", 1280, 46, 20, 1.55, 4)
    far("SM_Far_MesaB", 1650, 70, 130, 1.2, 4)
    far("SM_Far_ButteC", 1400, 131, 250, 1.6, 4)
    far("SM_Far_MesaA", 1550, 184, 210, 1.2, 4)
    far("SM_Far_ButteB", 1350, 226, 330, 1.9, 4)
    far("SM_Far_MesaB", 1700, 290, 20, 1.25, 4)
    far("SM_Far_ButteA", 1420, 316, 100, 1.5, 4)
    # The last line, half lost in haze.
    for i, (b, s, k) in enumerate([(18, 2.6, "MesaB"), (38, 2.2, "MesaA"), (60, 3.0, "MesaB"), (88, 2.4, "MesaA"), (118, 2.8, "MesaB"), (146, 2.3, "MesaA"), (171, 2.9, "MesaB"), (197, 2.4, "MesaA"),
                                   (222, 2.7, "MesaB"), (251, 2.5, "MesaA"), (276, 3.0, "MesaB"), (303, 2.3, "MesaA"), (330, 2.8, "MesaB"), (352, 2.4, "MesaA")]):
        q = rng(60, i)
        far("SM_Far_" + k, q.uniform(3300, 4300), b, q.uniform(0, 360), s, 8)
    for i in range(14):
        q = rng(70, i)
        d, t, s = q.uniform(110, 420), q.uniform(0, 2 * math.pi), q.uniform(1.4, 3.4)
        p.put("SM_BoulderC", d * math.cos(t), d * math.sin(t), -0.55 * s, q.uniform(0, 360), q.uniform(-8, 8), q.uniform(-8, 8), s, False, "Far", True)
    for i in range(22):
        q = rng(80, i)
        d, t = 46 + 190 * q.random() ** 1.5, (i + q.random()) / 22 * 2 * math.pi
        p.put("SM_Scrub" + "AB"[i % 2], d * math.cos(t), d * math.sin(t), 0.0, q.uniform(0, 360), scale=q.uniform(0.9, 1.3), blocks=False, group="Far", ground=True)
    return p


def yard_json():
    p = build()
    return {
        "Schema": "larch-yard", "Version": 1, "Units": "cm", "HalfX": 1790, "HalfY": 1290, "CornerCut": 490,
        "Spawns": [{"Id": "A", "X": -1300, "Y": 0, "Z": 0, "Yaw": 0}, {"Id": "B", "X": 1300, "Y": 0, "Z": 0, "Yaw": 180}],
        "Sun": {"Elevation": 10.0, "Yaw": 62.0, "Note": "Unreal yaw of the direction towards the sun, seen from the yard. Neither fighter looks into it."},
        "Placements": p.items,
    }


if __name__ == "__main__":
    import collections
    y = yard_json()
    print(len(y["Placements"]), collections.Counter(q["Group"] for q in y["Placements"]))
    print(collections.Counter(q["Mesh"] for q in y["Placements"]))
