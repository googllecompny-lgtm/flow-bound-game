"""The fighter's clips. Every pose here was written for this game: people who throw and haul heavy lumps.

Reference in words only: shot-putters, handball players, tug-of-war teams, people carrying sacks.
No footage and no motion capture was used. Units and control names are explained in control.py.
"""

import math

from .animate import BLOW, DRAG, FPS, Clip, Curve, mirror, mix, pose

RUN_SPEED = 620.0          # cm/s, from the asset contract
RUN_FRAMES = 20            # 0.667 s for two steps

# ---------------------------------------------------------------------------
# Stances
# ---------------------------------------------------------------------------

IDLE = pose(
    pf=0.5, pr=0.5, pu=-9.5, pyaw=30, ppitch=4, proll=0, cyaw=17, cpitch=9, croll=1, hyaw=1, hpitch=2, hroll=0,
    lff=30, lfr=-15, lfy=-3, lfp=4, rff=-7, rfr=24, rfy=42, rfp=16, lkn=2, rkn=4,
    lhf=39, lho=19, lhu=-17, lef=-0.45, leo=0.50, leu=-0.75, ltw=34, lfl=-10, ldv=0, lcu=0.26, lsp=0.35, lth=0.2,
    rhf=27, rho=29, rhu=-26, ref=-0.75, reo=0.50, reu=-0.50, rtw=26, rfl=-4, rdv=0, rcu=0.34, rsp=0.3, rth=0.25)

MENU = pose(
    pf=0, pr=4.5, pu=-2.2, pyaw=6, ppitch=-3, proll=-5, cyaw=2, cpitch=1, croll=3.5, hyaw=-4, hpitch=4, hroll=-1,
    rff=15, rfr=12, rfy=14, rfp=0, lff=24, lfr=-20, lfy=-24, lfp=1, lkn=6, rkn=0,
    lhf=8, lho=22, lhu=-41, lef=-0.35, leo=0.95, leu=-0.2, ltw=30, lfl=35, ldv=-6, lcu=0.55, lth=0.35, lsp=0.1,
    rhf=4, rho=29, rhu=-51, ref=-0.8, reo=0.5, reu=-0.2, rtw=18, rfl=6, rcu=0.38, rth=0.3, rsp=0.12)

BRACE = pose(      # behind the held pieces: left shoulder in, forearms up, like holding a door shut
    IDLE, pf=5, pr=0, pu=-15, pyaw=40, ppitch=12, cyaw=36, cpitch=22, croll=4, hyaw=6, hpitch=10, hroll=4,
    lff=36, lfr=-13, rff=-14, rfr=25, rfp=26,
    lhf=29, lho=3, lhu=13, lef=-0.1, leo=0.55, leu=-0.85, ltw=-5, lfl=14, lcu=0.85, lth=0.8, lce=6, lcf=8,
    rhf=30, rho=5, rhu=0, ref=-0.2, reo=0.65, reu=-0.75, rtw=10, rfl=-18, rcu=0.3, rth=0.35, rcf=8)


def breathe(depth=1.0, period=3.0, sway=0.6):
    """Chest and shoulders rise and fall; the hips drift a little. Whole cycles only, so a loop stays closed."""
    def layer(time, c, clip):
        a = 2 * math.pi * time / period
        breath = math.sin(a)
        late = math.sin(a - 0.5)
        c["cpitch"] -= 1.5 * depth * breath
        c["hpitch"] += 0.5 * depth * late
        for s in "lr":
            c[s + "ce"] += 2.2 * depth * breath
            c[s + "hu"] += 0.5 * depth * late
            c[s + "ho"] += 0.4 * depth * breath
        c["pu"] += 0.5 * depth * math.sin(a - 0.3)
        slow = 2 * math.pi * time / clip.duration
        c["pr"] += sway * math.sin(slow)
        c["pf"] += sway * 0.7 * math.sin(2 * slow + 0.7) if clip.duration > 2.9 else 0.0
    return layer


# ---------------------------------------------------------------------------
# Standing
# ---------------------------------------------------------------------------

def idle_layer(time, c, clip):
    breathe(1.0, 1.5, 0.0)(time, c, clip)
    slow = 2 * math.pi * time / clip.duration
    # Light on the feet: the weight rolls from the back foot to the front foot and back, the heels answer.
    roll = math.sin(slow)
    c["pf"] += 1.9 * roll
    c["pr"] -= 1.1 * roll
    c["pu"] -= 0.9 * abs(math.cos(slow)) ** 2
    c["pyaw"] += 1.8 * math.sin(slow - 0.4)
    c["cyaw"] += 1.6 * math.sin(slow - 0.9)
    c["rfp"] += 3.5 * roll
    c["lfp"] += -1.5 * roll + 1.5
    c["hyaw"] += 0.9 * math.sin(slow - 1.6)
    for s, sign, phase in (("l", 1, 1.2), ("r", -1, 1.9)):
        c[s + "hf"] += 1.6 * math.sin(slow - phase)
        c[s + "hu"] += 1.3 * math.sin(2 * slow - phase)
        c[s + "ho"] += 0.9 * math.sin(slow - phase - 0.8)
        c[s + "tw"] += 5.0 * math.sin(slow - phase - 0.6)
        c[s + "fl"] += 4.0 * math.sin(2 * slow - phase - 0.9)
        c[s + "cu"] += 0.05 * math.sin(2 * slow - phase - 1.4)


def menu_clip():
    look = pose(MENU, hyaw=16, hpitch=2, cyaw=6, pr=5.2, rhf=5)
    down = pose(MENU, hyaw=-10, hpitch=9, cyaw=0, pr=3.8, croll=2.6, rcu=0.5)
    settle = pose(MENU, pr=4.9, pu=-2.6, proll=-5.6, croll=4.1, hyaw=-2, hpitch=3, lfl=30)
    return Clip("MenuIdle", 6.0, True, keys=[(0.0, MENU), (1.3, settle), (2.3, look), (3.3, look), (4.3, down), (5.1, down)],
                shift={"head": -0.12, "chest": 0.05, "arms": 0.12, "wrist": 0.2, "fingers": 0.25},
                layer=breathe(1.0, 3.0, 0.0), about="relaxed stand, weight on the right leg, left hand on the belt")


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------

#            travel, hips,  stance frames, touch-down ahead, half track width
RUNS = {
    "RunF": (0, 0, 5, 50, 5.5), "RunFR": (45, 38, 5, 50, 5.5), "RunR": (90, 63, 5, 54, 5.0), "RunBR": (135, -40, 4, 33, 8.5),
    "RunB": (180, 0, 4, 33, 9.0), "RunBL": (-135, 40, 4, 33, 8.5), "RunL": (-90, -63, 5, 54, 5.0),
    "RunFL": (-45, -38, 5, 50, 5.5),
}


class SwingPath:
    """Path of one foot during a whole run cycle, along the direction of travel. Speed is continuous everywhere."""

    def __init__(self, stance, ahead, forward):
        self.duration = RUN_FRAMES / FPS
        self.stance = stance / RUN_FRAMES
        self.ahead = ahead
        self.length = RUN_SPEED * stance / FPS
        behind = ahead - self.length
        slope = -RUN_SPEED * (1 - self.stance) * self.duration
        if forward:
            self.along = Spline([(0, behind), (0.10, behind - 10), (0.27, behind + 4), (0.47, -14), (0.68, 36), (0.86, 63),
                                 (1, ahead)], slope, slope)
            self.height = Spline([(0, 0), (0.10, 17), (0.27, 38), (0.45, 43), (0.66, 31), (0.86, 13), (1, 0)], 50, -45)
            self.pitch = Spline([(0, 62), (0.10, 84), (0.27, 104), (0.46, 78), (0.68, 26), (0.86, 1), (1, 5)], 200, 0)
            self.ground = Curve([(0, 5), (0.30, 1), (0.55, 10), (0.80, 38), (1, 62)])
        else:
            self.along = Spline([(0, behind), (0.12, behind - 13), (0.32, behind + 10), (0.55, 4), (0.80, ahead + 12),
                                 (1, ahead)], slope, slope)
            self.height = Spline([(0, 0), (0.12, 7), (0.32, 20), (0.55, 25), (0.80, 14), (1, 0)], 30, -45)
            self.pitch = Spline([(0, 12), (0.12, 14), (0.32, 30), (0.55, 52), (0.80, 56), (1, 42)], 0, -60)
            self.ground = Curve([(0, 42), (0.35, 18), (0.65, 7), (1, 12)])

    def __call__(self, u):
        u = u % 1.0
        if u <= self.stance + 1e-9:
            w = u / self.stance
            return self.ahead - self.length * w, 0.0, self.ground(w), True
        w = (u - self.stance) / (1 - self.stance)
        return self.along(w), max(0.0, self.height(w)), self.pitch(w), False


class Spline:
    """C1 cubic through points with given end slopes (Catmull-Rom inside)."""

    def __init__(self, points, start, end):
        self.x = [p[0] for p in points]
        self.y = [p[1] for p in points]
        n = len(points)
        self.m = [start] + [0.0] * (n - 2) + [end]
        for i in range(1, n - 1):
            h0, h1 = self.x[i] - self.x[i - 1], self.x[i + 1] - self.x[i]
            d0, d1 = (self.y[i] - self.y[i - 1]) / h0, (self.y[i + 1] - self.y[i]) / h1
            self.m[i] = (d0 * h1 + d1 * h0) / (h0 + h1)

    def __call__(self, x):
        i = 0
        while i < len(self.x) - 2 and x > self.x[i + 1]:
            i += 1
        h = self.x[i + 1] - self.x[i]
        s = (x - self.x[i]) / h
        return ((2 * s ** 3 - 3 * s ** 2 + 1) * self.y[i] + (s ** 3 - 2 * s ** 2 + s) * h * self.m[i]
                + (-2 * s ** 3 + 3 * s ** 2) * self.y[i + 1] + (s ** 3 - s ** 2) * h * self.m[i + 1])


def run_clip(name):
    travel, hips, stance, ahead, width = RUNS[name]
    local = math.radians(travel - hips)
    forward = math.cos(local) > 0
    path = SwingPath(stance, ahead, forward)
    phi, psi = math.radians(travel), math.radians(hips)
    direction = (math.cos(phi), math.sin(phi))
    across = (-math.sin(phi), math.cos(phi))
    hip_right = (-math.sin(psi), math.cos(psi))
    offset = hip_right[0] * across[0] + hip_right[1] * across[1]
    side = math.sin(phi)
    along = math.cos(local)
    straight = max(0.0, math.cos(phi))
    turn = travel - hips if forward else (travel - hips + 180) % 360 - 180
    turn = (turn + 180) % 360 - 180
    foot_yaw = hips + 0.65 * (turn if forward else (travel - hips - 180 + 180) % 360 - 180)
    middle = path.stance / 2

    def layer(time, c, clip):
        u = time / clip.duration
        for s, sign, phase in (("l", -1, 0.0), ("r", 1, 0.5)):
            distance, height, heel, _down = path(u + phase)
            c[s + "ff"] = direction[0] * distance + across[0] * offset * width * sign
            c[s + "fr"] = direction[1] * distance + across[1] * offset * width * sign
            c[s + "fu"] = height
            c[s + "fp"] = heel
            c[s + "fy"] = foot_yaw + sign * (4 if forward else 8)
            c[s + "tp"] = 0.0
            c[s + "kn"] = 1.0 if forward else 5.0
        beat = 2 * math.pi * u
        load = 4 * math.pi * (u - middle)
        c["pu"] = (-10.5 if forward else -13.0) - 3.0 * math.cos(load)
        c["pf"] = 0.0 - 1.0 * math.sin(load) * direction[0]
        c["pr"] = -1.4 * math.cos(beat - 2 * math.pi * middle)
        c["pyaw"] = hips + 8.0 * along * math.cos(beat)
        c["ppitch"] = 10.0 * straight + (3.0 if not forward else 4.0 * (1 - straight)) + 1.5 * math.cos(load + 0.6)
        c["proll"] = 3.6 * math.cos(beat - 2 * math.pi * middle) + 5.0 * side
        lag = beat - 0.35
        c["cyaw"] = hips * 0.20 - 7.0 * along * math.cos(lag)
        c["cpitch"] = 9.0 + 8.0 * straight + 1.8 * math.cos(load - 0.5) - (0.0 if forward else 1.0)
        c["croll"] = 8.0 * side - 2.4 * math.cos(beat - 2 * math.pi * middle - 0.3)
        c["hyaw"] = -1.0 * math.cos(lag - 0.4)
        c["hpitch"] = 3.0 + 1.2 * math.cos(load - 1.0)
        c["hroll"] = 1.5 * side
        # Arms: opposite arm to leg. Forward they pump, sideways and backwards they stay ready in front.
        pump = 0.45 + 0.55 * straight if forward else 0.42
        for s, sign in (("r", 1.0), ("l", -1.0)):
            x = sign * along * math.cos(beat - 0.22)
            drag = sign * along * math.cos(beat - 0.75)
            ready = 1.0 - pump
            c[s + "hf"] = 13 + 18.0 * pump * x + 9 * ready
            c[s + "ho"] = 20 - 7.0 * pump * x + 3 * ready
            c[s + "hu"] = -26 + 11.0 * pump * x + 1.5 * math.cos(load - 0.8) - 1 * ready
            c[s + "ef"], c[s + "eo"], c[s + "eu"] = -0.85, 0.50 + 0.25 * ready, -0.42
            c[s + "tw"] = 16 + 12 * drag + 14 * ready
            c[s + "fl"] = 4 - 12 * pump * drag
            c[s + "dv"] = 4 * drag
            c[s + "cu"] = 0.52 + 0.06 * drag
            c[s + "sp"], c[s + "th"] = 0.12, 0.45
            c[s + "ce"] = 1.5 + 1.5 * math.cos(load - 0.9)
            c[s + "cf"] = 5.0 * pump * x

    down = [("l", 0, stance), ("r", RUN_FRAMES // 2, RUN_FRAMES // 2 + stance)]
    clip = Clip(name, 0.66, True, keys=[], layer=layer, contacts=down,
                about="620 cm/s towards %d degrees, hips turned %d degrees" % (travel, hips))
    clip.travel = direction
    return clip


# ---------------------------------------------------------------------------
# In the air, dashes
# ---------------------------------------------------------------------------

AIR = pose(
    IDLE, pf=0, pr=0, pu=2, pyaw=12, ppitch=6, cyaw=6, cpitch=10, croll=0, hyaw=0, hpitch=6,
    lff=26, lfr=-12, lfu=26, lfp=18, lfy=0, rff=-14, rfr=13, rfu=12, rfp=52, rfy=12, lkn=5, rkn=6,
    lhf=20, lho=42, lhu=-14, lef=-0.6, leo=0.5, leu=-0.6, ltw=50, lfl=-10, lcu=0.2, lsp=0.6,
    rhf=6, rho=46, rhu=-18, ref=-0.7, reo=0.5, reu=-0.5, rtw=50, rfl=-6, rcu=0.25, rsp=0.6)


def jump_clips():
    crouch = pose(IDLE, pu=-25, pf=2, ppitch=16, cpitch=30, hpitch=0, lff=26, rff=2, rfp=22, lfp=10,
                  lhf=-8, lho=30, lhu=-42, rhf=-14, rho=32, rhu=-40, lef=-0.9, ref=-0.9, leu=-0.1, reu=-0.1, lfl=-20, rfl=-20)
    push = pose(AIR, pu=3, pyaw=14, ppitch=-2, cpitch=-2, hpitch=-6, lff=8, lfr=-10, lfu=-1, lfp=58, rff=-4, rfr=11, rfu=-1,
                rfp=62, rfy=16, lhf=36, lho=26, lhu=10, rhf=32, rho=28, rhu=6, leo=0.7, reo=0.7, leu=-0.7, reu=-0.7,
                lce=8, rce=8, lfl=6, rfl=6)
    start = Clip("JumpStart", 0.25, keys=[(0, IDLE), (0.075, crouch), (0.18, push), (0.25 + 1 / 60, mix(push, AIR, 0.45))],
                 shift={"arms": 0.012, "wrist": 0.03, "head": 0.01}, about="short crouch, then both legs push")

    def air_layer(time, c, clip):
        a = 2 * math.pi * time / clip.duration
        c["lfu"] += 2.2 * math.sin(a)
        c["rfu"] += 2.6 * math.sin(a + 2.2)
        c["lff"] += 1.8 * math.cos(a)
        c["rff"] += 2.0 * math.cos(a + 2.0)
        c["cpitch"] += 1.6 * math.sin(a - 0.6)
        c["croll"] += 1.4 * math.sin(a + 0.8)
        c["cyaw"] += 1.5 * math.cos(a)
        for s, p in (("l", 0.0), ("r", 1.7)):
            c[s + "hu"] += 2.6 * math.sin(a - 1.0 - p)
            c[s + "hf"] += 1.8 * math.cos(a - 1.0 - p)
            c[s + "fl"] += 7 * math.sin(a - 1.8 - p)

    air = Clip("JumpAir", 0.8, True, keys=[(0.0, AIR)], layer=air_layer, about="one knee up, arms out for balance")
    tuck = pose(AIR, pu=4, pyaw=6, ppitch=24, cpitch=50, hpitch=20, lff=26, lfu=58, lfp=24, rff=20, rfr=13, rfu=52, rfp=34,
                lhf=34, lho=22, lhu=-42, rhf=30, rho=24, rhu=-44, lfl=20, rfl=20, ltw=70, rtw=70)
    lift = pose(AIR, pu=4, ppitch=-8, cpitch=-12, hpitch=-10, lff=2, lfu=2, lfp=60, rff=-14, rfu=0, rfp=68, lhf=20, lho=40, lhu=32,
                rhf=14, rho=42, rhu=28, lce=10, rce=10)
    double = Clip("JumpDouble", 0.4, keys=[(0, AIR), (0.12, tuck), (0.25, lift), (0.4, AIR)],
                  shift={"arms": 0.02, "wrist": 0.04, "head": -0.01}, about="tucks, then kicks down once more")
    touch = pose(IDLE, pu=-8, ppitch=6, cpitch=14, lff=28, lfr=-16, rff=0, rfr=22, rfp=22, lfp=14, rfu=0.0, lhf=22, lho=40,
                 lhu=-16, rhf=10, rho=44, rhu=-18, lef=-0.6, ref=-0.7, leo=0.5, reo=0.5)
    deep = pose(IDLE, pu=-34, pf=-3, ppitch=20, cpitch=42, hpitch=8, rfp=26, lfp=4, lkn=8, rkn=8, lhf=26, lho=32, lhu=-46, rhf=8,
                rho=38, rhu=-46, ltw=75, rtw=70, lfl=-24, rfl=-22, lsp=0.7, rsp=0.7)
    land = Clip("Land", 0.3, keys=[(0, touch), (0.09, deep), (0.3, IDLE)], shift={"arms": 0.018, "wrist": 0.03, "head": 0.02},
                contacts=[("l", 2, 9)], about="knees and hips take the weight, hands drop past the thighs")
    return [start, air, double, land]


def dash_clips():
    forward = pose(IDLE, pf=8, pu=-30, pyaw=22, ppitch=30, cyaw=-6, cpitch=48, croll=0, hyaw=0, hpitch=4,
                   lff=48, lfr=-10, lfu=3, lfp=0, rff=-58, rfr=14, rfu=3, rfp=62, rfy=15,
                   lhf=20, lho=22, lhu=-30, rhf=-22, rho=34, rhu=-26, lef=-0.5, ref=-0.7, reo=0.7, reu=0.1, rfl=-14, lcu=0.5,
                   rcu=0.5)
    fly = pose(forward, pf=10, pu=-27, ppitch=26, cpitch=42, lff=40, lfu=6, rff=-52, rfu=9, rfp=78, rhf=-14, lhf=24)
    back = pose(IDLE, pf=-12, pu=-34, pyaw=16, ppitch=-16, cyaw=8, cpitch=6, hpitch=10, lff=58, lfr=-14, lfu=9, lfp=-20, lfy=-6,
                rff=-52, rfr=20, rfu=2, rfp=54, rfy=26, lhf=50, lho=24, lhu=-4, rhf=44, rho=30, rhu=-10, lfl=-24, rfl=-18,
                ltw=66, rtw=60, lsp=0.6, rsp=0.6, leu=-0.8)
    fly_back = pose(back, pu=-30, lff=50, lfu=14, rff=-44, rfu=6, cpitch=12, lhf=48, rhf=40)
    right = pose(IDLE, pf=2, pr=8, pu=-28, pyaw=30, proll=14, ppitch=8, cyaw=6, cpitch=20, croll=26, hyaw=0, hroll=8, hpitch=4,
                 rff=8, rfr=52, rfu=3, rfp=4, rfy=50, lff=4, lfr=-50, lfu=2, lfp=52, lfy=30, lfo=0,
                 lhf=20, lho=42, lhu=-14, rhf=24, rho=18, rhu=-30, leo=0.7, lcu=0.35, rcu=0.4)
    fly_right = pose(right, pu=-25, rfr=42, rfu=7, lfr=-42, lfu=9, lfp=64, croll=20, lho=46, lhu=-10)
    left = pose(IDLE, pf=2, pr=-8, pu=-28, pyaw=-14, proll=-14, ppitch=8, cyaw=4, cpitch=20, croll=-26, hyaw=0, hroll=-8,
                hpitch=4, lff=12, lfr=-52, lfu=3, lfp=4, lfy=-42, rff=0, rfr=48, rfu=2, rfp=52, rfy=-8,
                rhf=14, rho=44, rhu=-14, lhf=26, lho=16, lhu=-30, reo=0.7, rcu=0.35, lcu=0.4)
    fly_left = pose(left, pu=-25, lfr=-42, lfu=7, rfr=40, rfu=9, rfp=64, croll=-20, rho=48, rhu=-10)
    out = []
    for name, first, second in (("DashF", forward, fly), ("DashB", back, fly_back), ("DashL", left, fly_left),
                                ("DashR", right, fly_right)):
        brake = mix(mix(second, IDLE, 0.55), pose(IDLE, pu=-22, cpitch=20), 0.45, ("hips", "chest"))
        brake.update(lfu=0.5, rfu=0.5)
        out.append(Clip(name, 0.35, keys=[(0, IDLE), (0.07, first), (0.185, second), (0.26, brake), (0.35 + 1 / 60, IDLE)],
                        shift={"arms": 0.012, "wrist": 0.025, "head": 0.008}, about="low and long, the feet skim the ground"))
    return out


# ---------------------------------------------------------------------------
# Attacks
# ---------------------------------------------------------------------------

def flick_clips():
    end = 0.36 + 1 / 150
    cock = pose(IDLE, pyaw=37, cyaw=32, cpitch=9, pf=-1.5, rhf=6, rho=30, rhu=-9, ref=-0.7, reo=0.75, reu=-0.3, rtw=30, rfl=-46,
                rcu=0.62, rth=0.6, lhf=36, lho=10, lhu=-20, rfp=20, rce=6)
    snap = pose(IDLE, pyaw=10, cyaw=-15, cpitch=17, croll=-3, pf=6, pu=-12, hyaw=0, rhf=51, rho=10, rhu=0, ref=-0.3, reo=0.8,
                reu=-0.45, rtw=66, rfl=30, rcu=0.05, rsp=0.75, rth=0.05, rcf=12, lhf=18, lho=26, lhu=-32, lef=-0.8, rfp=34, rfy=26)
    after = pose(snap, pyaw=12, cyaw=-19, cpitch=19, rhf=42, rho=1, rhu=-14, rfl=48, rcu=0.2, rsp=0.4, pf=5)
    one = Clip("Flick1", 0.36, key=0.12, keys=[(0, IDLE), (0.05, cock), (0.12, snap), (0.18, after), (end, IDLE)],
               shift={"hips": -0.018, "chest": -0.010, "wrist": 0.006, "fingers": 0.010, "legs": -0.012},
               contacts=[("l", 0, 11)], about="right hand, overhand snap")
    cock = pose(IDLE, pyaw=12, cyaw=-26, cpitch=20, croll=4, pf=-1, pu=-13, lhf=22, lho=-24, lhu=-6, lef=-0.1, leo=0.75, leu=-0.6, ltw=58,
                lfl=40, lcu=0.6, lth=0.55, rhf=2, rho=38, rhu=-34)
    snap = pose(IDLE, pyaw=42, cyaw=46, cpitch=9, croll=5, pf=7, pu=-13, lhf=48, lho=34, lhu=4, lef=-0.35, leo=0.7, leu=-0.6,
                ltw=48, lfl=-36, ldv=8, lcu=0.05, lsp=0.8, lth=0.05, lcf=12, rhf=-8, rho=36, rhu=-32)
    after = pose(snap, cyaw=54, lhf=32, lho=52, lhu=2, lfl=-22, lcu=0.18, pf=6)
    two = Clip("Flick2", 0.36, key=0.12, keys=[(0, IDLE), (0.05, cock), (0.12, snap), (0.18, after), (end, IDLE)],
               shift={"hips": -0.018, "chest": -0.010, "wrist": 0.006, "fingers": 0.010, "legs": -0.012},
               contacts=[("l", 0, 11), ("r", 0, 11)], about="left hand, backhand snap from the right hip")
    cock = pose(IDLE, pyaw=42, cyaw=44, cpitch=16, croll=7, pf=-3, pu=-14, rhf=-8, rho=42, rhu=-30, ref=-0.8, reo=0.5, reu=-0.3,
                rtw=-22, rfl=-42, rcu=0.55, rth=0.55, lhf=38, lho=12, lhu=-22, rfp=18)
    snap = pose(IDLE, pyaw=2, cyaw=-26, cpitch=20, croll=-8, pf=8, pu=-15, hyaw=0, rhf=48, rho=14, rhu=-13, ref=-0.35, reo=0.6,
                reu=-0.7, rtw=-30, rfl=36, rcu=0.05, rsp=0.7, rth=0.05, rcf=14, lhf=8, lho=34, lhu=-30, lef=-0.8, rfp=40, rfy=20,
                rff=-3)
    after = pose(snap, cyaw=-36, pyaw=0, rhf=36, rho=-10, rhu=4, rfl=30, rtw=-10, rcu=0.25)
    three = Clip("Flick3", 0.36, key=0.12, keys=[(0, IDLE), (0.05, cock), (0.12, snap), (0.185, after), (end, IDLE)],
                 shift={"hips": -0.020, "chest": -0.011, "wrist": 0.006, "fingers": 0.010, "legs": -0.012},
                 contacts=[("l", 0, 11)], about="right hand, low sweep from beside the hip")
    return [one, two, three]


def throw_clip():
    settle = pose(IDLE, pf=-4, pr=2, pu=-13, pyaw=40, cyaw=34, cpitch=10, croll=5, rhf=6, rho=32, rhu=-26, rtw=20, lhf=34, lho=14,
                  lhu=-18, lfp=10)
    load = pose(IDLE, pf=-15, pr=7, pu=-24, pyaw=66, ppitch=2, proll=8, cyaw=84, cpitch=14, croll=24, hyaw=16, hpitch=2, hroll=8,
                lff=18, lfr=-13, lfu=3, lfp=28, lfy=8, rff=-7, rfr=24, rfy=72, rfp=4, rkn=6,
                rhf=2, rho=36, rhu=-2, ref=-0.55, reo=0.7, reu=-0.65, rtw=-52, rfl=-46, rcu=0.45, rsp=0.7, rth=0.25, rce=4, rcf=-8,
                lhf=26, lho=38, lhu=4, lef=-0.2, leo=0.4, leu=-0.85, ltw=50, lfl=-6, lcu=0.2, lsp=0.5, lce=6)
    hold = pose(load, pu=-26.5, cyaw=88, croll=26, rhf=0, rhu=-4, lhf=28, lff=22, lfu=7)
    plant = pose(load, pf=9, pr=2, pu=-22, pyaw=26, ppitch=0, proll=2, cyaw=62, cpitch=6, croll=14, hyaw=4, hpitch=2, hroll=2,
                 lff=58, lfr=-14, lfu=0, lfp=0, lfy=-2, rff=-7, rfr=24, rfy=40, rfp=34,
                 rhf=0, rho=38, rhu=6, rfl=-58, lhf=30, lho=34, lhu=-2)
    drive = pose(plant, pf=20, pr=-2, pu=-16, pyaw=-2, cyaw=16, cpitch=7, croll=-2, rfy=18, rfp=52, rhf=16, rho=26, rhu=16, ref=-0.3,
                 reo=0.95, reu=-0.25, rtw=-10, rfl=-50, rce=14, lhf=14, lho=34, lhu=-20, lef=-0.6)
    release = pose(plant, pf=30, pr=-6, pu=-11, pyaw=-22, ppitch=10, proll=-2, cyaw=-34, cpitch=18, croll=-14, hyaw=-2, hpitch=2,
                   hroll=-4, lff=58, lfp=2, rff=4, rfr=20, rfy=4, rfp=66,
                   rhf=49, rho=16, rhu=16, ref=-0.2, reo=0.9, reu=-0.35, rtw=42, rfl=34, rdv=-8, rcu=0.04, rsp=0.8, rth=0.05, rce=8,
                   rcf=16, lhf=-6, lho=30, lhu=-30, lef=-0.9, leo=0.5, leu=0.1, ltw=20, lcu=0.6, lth=0.5)
    follow = pose(release, pf=33, pu=-19, pyaw=-38, ppitch=22, cyaw=-58, cpitch=42, croll=-14, hyaw=-4, hpitch=10, hroll=-5,
                  rff=10, rfr=17, rfu=9, rfp=74, rfy=-4, rhf=36, rho=-15, rhu=-24, rtw=52, rfl=42, rcu=0.25, rsp=0.3,
                  lhf=-14, lho=32, lhu=-24)
    stay = pose(follow, pf=29, pu=-18, pyaw=-26, cyaw=-42, cpitch=36, rff=8, rfr=19, rfu=5, rfp=64, rhf=30, rho=-6, rhu=-32,
                lhf=-4, lhu=-32)
    recover = pose(mix(stay, IDLE, 0.62), lff=40, lfu=3.5, lfp=12, rff=-5, rfr=23, rfu=0, rfp=24, rfy=30)
    return Clip("Throw", 0.95, key=0.45,
                keys=[(0, IDLE), (0.09, settle), (0.23, load), (0.31, hold), (0.375, plant), (0.415, drive), (0.45, release),
                      (0.54, follow), (0.66, stay), (0.82, recover), (0.95 + 1 / 60, IDLE)],
                shift={"hips": -0.018, "chest": -0.006, "legs": -0.012, "wrist": 0.006, "fingers": 0.010, "head": 0.0},
                contacts=[("l", 13, 19), ("r", 0, 8)], about="wind-up over the back leg, step, hips, chest, arm")


# --- hauling -----------------------------------------------------------------------------

HAUL_NEAR = pose(
    IDLE, pf=-14, pr=1, pu=-24, pyaw=34, ppitch=-10, proll=0, cyaw=22, cpitch=-15, croll=3, hyaw=2, hpitch=0, hroll=0,
    lff=46, lfr=-15, lfy=2, lfp=0, rff=-22, rfr=26, rfy=64, rfp=0, lkn=2, rkn=8,
    lhf=33, lho=-3, lhu=-20, lef=-0.3, leo=0.75, leu=-0.55, ltw=6, lfl=6, lcu=0.98, lth=0.9, lsp=0, lcf=-6,
    rhf=17, rho=5, rhu=-24, ref=-0.6, reo=0.8, reu=-0.2, rtw=6, rfl=8, rcu=0.98, rth=0.9, rsp=0, rcf=-10)
HAUL_FAR = pose(
    HAUL_NEAR, pf=-7, pu=-26, pyaw=26, ppitch=-2, cyaw=6, cpitch=-2, hpitch=2,
    lhf=49, lho=-5, lhu=-15, rhf=39, rho=0, rhu=-19, ref=-0.35, reu=-0.5, lcf=12, rcf=10, lfl=0, rfl=0)


def call_clips():
    reach = pose(HAUL_FAR, pf=2, pu=-20, cpitch=12, ppitch=6, lff=40, lfu=2, lcu=0.2, rcu=0.25, lth=0.1, rth=0.1, lhf=50, rhf=44)
    start = Clip("CallStart", 0.2, keys=[(0, IDLE), (0.09, reach), (0.2, HAUL_FAR)], shift={"wrist": 0.01, "hips": -0.01},
                 about="plants the feet wide and takes hold")
    slip = pose(mix(HAUL_NEAR, HAUL_FAR, 0.55), pu=-24.5)

    def strain(time, c, clip):
        a = 2 * math.pi * time / clip.duration
        c["hpitch"] += 2.0 * math.sin(a + 0.6)
        c["croll"] += 1.8 * math.sin(a - 0.4)
        c["lce"] += 2 + 2.0 * math.sin(a - 0.3)
        c["rce"] += 2 + 2.0 * math.sin(a - 0.5)

    loop = Clip("CallLoop", 0.6, True, keys=[(0, HAUL_FAR), (0.30, HAUL_NEAR), (0.40, HAUL_NEAR), (0.52, slip)],
                shift={"hips": -0.035, "legs": 0, "chest": -0.01, "head": 0.0, "arms": 0.02, "wrist": 0.02, "fingers": 0.0},
                layer=strain, contacts=[("l", 0, 18), ("r", 0, 18)], about="one heave with legs, back and arms, then a new grip")
    catch = pose(IDLE, pf=-10, pu=-20, pyaw=30, cyaw=20, cpitch=10, hpitch=8, lff=42, rff=-20, rfr=26, rfy=56, rfp=2, lhf=22, lho=2,
                 lhu=-30, rhf=20, rho=6, rhu=-32, ltw=-10, rtw=-10, lcu=0.6, rcu=0.6, lth=0.5, rth=0.5)
    end = Clip("CallEnd", 0.3, keys=[(0, HAUL_FAR), (0.1, catch), (0.3, IDLE)], shift={"arms": 0.01, "wrist": 0.02, "head": 0.01},
               about="takes it in at the belly and stands up")
    return [start, loop, end]


def go_clip():
    grip = pose(IDLE, pu=-16, cpitch=20, rhf=44, rho=14, rhu=-6, rcu=0.9, rth=0.85, rtw=40, cyaw=2, pyaw=18, reu=-0.6)
    yank = pose(IDLE, pf=8, pr=-2, pu=-8, pyaw=-14, ppitch=30, cyaw=-30, cpitch=52, croll=-10, hyaw=-4, hpitch=14, hroll=-4,
                rhf=50, rho=13, rhu=22, ref=-0.2, reo=0.9, reu=-0.4, rtw=52, rfl=-6, rcu=1.0, rth=0.95, rce=14, rcf=18,
                lhf=-16, lho=36, lhu=-22, lef=-0.8, leo=0.6, leu=0.2, ltw=20, lcu=0.4,
                lff=2, lfr=-11, lfu=8, lfp=60, lfy=-4, rff=-40, rfr=12, rfu=12, rfp=80, rfy=8)
    fly = pose(yank, pf=10, pu=-6, ppitch=42, cpitch=60, hpitch=8, lff=-34, lfu=22, lfp=86, rff=-52, rfu=30, rfp=96, lhf=-24, lho=32,
               lhu=-14)
    gather = pose(IDLE, pf=4, pu=-18, pyaw=8, ppitch=18, cyaw=-6, cpitch=30, hpitch=4, lff=34, lfu=6, lfp=-6, rff=-26, rfr=16, rfu=8,
                  rfp=60, rfy=20, rhf=34, rho=16, rhu=-12, rcu=0.9, rth=0.8, rtw=30, lhf=8, lho=34, lhu=-28)
    return Clip("Go", 0.45, keys=[(0, IDLE), (0.05, grip), (0.12, yank), (0.24, fly), (0.345, gather), (0.45 + 1 / 60, IDLE)],
                shift={"arms": -0.012, "chest": 0.0, "hips": 0.010, "legs": 0.016, "head": 0.02, "wrist": 0.0},
                about="the right arm goes first, the body is dragged after it")


# --- guard -------------------------------------------------------------------------------

def guard_clips():
    start = Clip("GuardStart", 0.12, keys=[(0, IDLE), (4 / FPS, BRACE)], shift={"arms": -0.008}, about="closes up")

    def hold(time, c, clip):
        a = 2 * math.pi * time / clip.duration
        c["pu"] -= 0.8 * math.sin(a)
        c["cpitch"] += 1.3 * math.sin(a - 0.4)
        c["pf"] += 0.8 * math.sin(a - 0.2)
        for s, p in (("l", 0.7), ("r", 1.0)):
            c[s + "hu"] += 0.8 * math.sin(a - p)
            c[s + "hf"] += 0.7 * math.cos(a - p)
            c[s + "ce"] += 1.2 * math.sin(a - p)
    loop = Clip("GuardLoop", 1.2, True, keys=[(0, BRACE)], layer=hold, contacts=[("l", 0, 36), ("r", 0, 36)],
                about="shoulder in, forearms up, weight pushing forwards")
    jolt = pose(BRACE, pf=-7, pu=-20, pyaw=46, ppitch=6, cyaw=46, cpitch=12, croll=8, hyaw=2, hpitch=18, hroll=6, rfp=8,
                lhf=20, lho=4, lhu=11, rhf=20, rho=6, rhu=-1, lfl=4, lce=12, rce=10)
    back = pose(BRACE, pf=7, pu=-16, cpitch=24)
    hit = Clip("GuardHit", 0.3, keys=[(0, BRACE), (0.055, jolt), (0.19, back), (0.3, BRACE)],
               shift={"arms": -0.006, "chest": 0.008, "head": 0.02, "legs": 0.01}, contacts=[("l", 0, 9), ("r", 0, 9)],
               about="takes it on the forearms, the back leg gives and pushes again")
    burst = pose(BRACE, pf=-16, pr=3, pu=-14, pyaw=48, ppitch=-10, cyaw=44, cpitch=-20, croll=10, hyaw=10, hpitch=-14, hroll=6,
                 lhf=14, lho=56, lhu=10, lef=-0.6, leo=0.5, leu=-0.6, ltw=40, lfl=-34, lcu=0.12, lsp=0.8, lth=0.1, lce=12,
                 rhf=4, rho=58, rhu=2, ref=-0.7, reo=0.5, reu=-0.5, rtw=40, rfl=-34, rcu=0.12, rsp=0.8, rth=0.1, rce=8,
                 lff=30, lfu=4, lfp=-16, rff=-20, rfr=26, rfp=10)
    stagger = pose(burst, pf=-22, pu=-22, pyaw=40, ppitch=4, cyaw=30, cpitch=14, croll=4, hpitch=12, lhf=22, lho=44, lhu=-26,
                   rhf=6, rho=48, rhu=-26, lff=26, lfu=0, lfp=0, rff=-46, rfr=28, rfu=0, rfp=30, lfl=10, rfl=10)
    recover = pose(mix(stagger, IDLE, 0.6), lff=20, lfu=2, rff=-30, rfr=26, rfu=1)
    broken = Clip("GuardBreak", 0.6, keys=[(0, BRACE), (0.09, burst), (0.26, stagger), (0.44, recover), (0.6, IDLE)],
                  shift={"arms": -0.008, "chest": 0.005, "head": 0.03, "wrist": 0.02, "legs": 0.015},
                  about="the arms are thrown open, one step back")
    return [start, loop, hit, broken]


def shove_clip():
    coil = pose(IDLE, pf=-5, pu=-17, pyaw=24, ppitch=8, cyaw=14, cpitch=17, lhf=16, lho=17, lhu=-13, rhf=15, rho=18, rhu=-14,
                lef=-0.6, leo=0.6, leu=-0.6, ref=-0.6, reo=0.6, reu=-0.6, ltw=66, rtw=66, lfl=-52, rfl=-52, lcu=0.12, rcu=0.12,
                lsp=0.5, rsp=0.5, lcf=-8, rcf=-8, lff=34, lfu=3)
    push = pose(IDLE, pf=16, pr=-1, pu=-15, pyaw=2, ppitch=16, cyaw=-2, cpitch=24, hyaw=0, hpitch=2, lff=48, lfr=-14, lfp=0,
                rfp=52, rfy=20, rff=-4,
                lhf=48, lho=12, lhu=-7, rhf=48, rho=12, rhu=-7, lef=-0.3, leo=0.8, leu=-0.5, ref=-0.3, reo=0.8, reu=-0.5,
                ltw=66, rtw=66, lfl=-56, rfl=-56, lcu=0.02, rcu=0.02, lsp=0.6, rsp=0.6, lth=0.05, rth=0.05, lcf=14, rcf=14)
    hold = pose(push, pf=18, cpitch=27, lhf=50, rhf=50, lfl=-44, rfl=-44)
    recover = pose(mix(hold, IDLE, 0.6), lff=36, lfu=2)
    return Clip("Shove", 0.5, key=0.16, keys=[(0, IDLE), (0.075, coil), (0.16, push), (0.225, hold), (0.285, hold), (0.39, recover), (0.5, IDLE)],
                shift={"hips": -0.02, "legs": -0.02, "chest": -0.01, "wrist": 0.0}, contacts=[("l", 5, 7)],
                about="both palms, the whole weight behind them")


# --- the lodged pieces answer --------------------------------------------------------------

def piece_clips():
    offer = pose(IDLE, pf=4, pu=-11, pyaw=20, cyaw=-4, cpitch=11, croll=-2, rhf=45, rho=18, rhu=-12, ref=-0.35, reo=0.6, reu=-0.75,
                 rtw=72, rfl=-30, rcu=0.03, rsp=1.0, rth=0.0, rcf=12, lhf=16, lho=26, lhu=-34, lef=-0.8)
    clench = pose(IDLE, pf=-4, pr=2, pu=-18, pyaw=40, cyaw=26, cpitch=20, croll=10, hyaw=2, hpitch=4, rhf=31, rho=15, rhu=-21, ref=-0.45,
                  reo=0.45, reu=-0.8, rtw=-66, rfl=34, rcu=1.05, rsp=0.0, rth=1.0, rcf=-4, rce=-3, lhf=22, lho=30, lhu=-36, lcu=0.6, lth=0.5,
                  rfp=6)
    tight = pose(clench, pu=-19.5, croll=12, rhf=29, rhu=-23, rtw=-76, cpitch=22)
    point = Clip("Point", 0.7, key=0.3, keys=[(0, IDLE), (0.16, offer), (0.21, offer), (0.30, clench), (0.43, tight), (0.7, IDLE)],
                 shift={"hips": -0.03, "chest": -0.018, "legs": -0.02, "wrist": 0.0, "fingers": -0.02},
                 contacts=[("l", 0, 21), ("r", 0, 21)], about="an open hand closes and turns, as if wringing something heavy")
    meet = pose(IDLE, pf=2, pu=-14, pyaw=18, cyaw=4, cpitch=22, hpitch=8, lhf=28, lho=-3, lhu=-16, rhf=28, rho=2, rhu=-20, lef=-0.2,
                leo=0.9, leu=-0.35, ref=-0.2, reo=0.9, reu=-0.35, ltw=20, rtw=20, lfl=10, rfl=10, lcu=0.95, rcu=0.95, lth=0.9, rth=0.9,
                lcf=10, rcf=10)
    drawn = pose(IDLE, pf=-2, pr=0, pu=-17, pyaw=26, ppitch=0, cyaw=10, cpitch=-4, croll=0, hyaw=0, hpitch=-1, rff=-10, rfp=6,
                 lhf=20, lho=52, lhu=-9, rhf=12, rho=54, rhu=-14, lef=-0.75, leo=0.45, leu=-0.4, ref=-0.8, reo=0.45, reu=-0.35,
                 ltw=20, rtw=20, lfl=16, rfl=16, lcu=1.0, rcu=1.0, lth=0.95, rth=0.95, lcf=-12, rcf=-14, lce=4, rce=4)
    held = pose(drawn, cpitch=-7, lho=55, rho=57, pu=-18, lcf=-14, rcf=-16)
    line = Clip("Line", 0.8, key=0.35, keys=[(0, IDLE), (0.17, meet), (0.24, meet), (0.35, drawn), (0.50, held), (0.8, IDLE)],
                shift={"hips": -0.03, "chest": -0.012, "legs": -0.02, "wrist": 0.01},
                contacts=[("l", 0, 24)], about="fists meet, then pull a cord tight across the chest")
    sink = pose(IDLE, pf=2, pr=0, pu=-26, pyaw=22, ppitch=16, cyaw=6, cpitch=36, hpitch=4, lff=32, lfr=-20, rff=-10, rfr=28, rfp=18, lkn=8,
                rkn=8, lhf=26, lho=46, lhu=-44, rhf=20, rho=48, rhu=-46, lef=-0.7, leo=0.6, leu=0.0, ref=-0.7, reo=0.6, reu=0.0,
                ltw=-34, rtw=-34, lfl=24, rfl=24, lcu=0.3, rcu=0.3, lsp=0.8, rsp=0.8)
    scoop = pose(sink, pu=-20, cpitch=24, ppitch=8, lhf=40, lho=24, lhu=-34, rhf=38, rho=26, rhu=-36, ltw=-60, rtw=-60, lfl=30, rfl=30,
                 leo=0.75, leu=-0.6, reo=0.75, reu=-0.6)
    rise = pose(sink, pf=-3, pu=-9, ppitch=-2, cyaw=8, cpitch=-2, hpitch=-3, lhf=26, lho=44, lhu=0, rhf=20, rho=46, rhu=-2, lef=-0.5,
                leo=0.7, leu=-0.5, ref=-0.5, reo=0.7, reu=-0.5, ltw=-20, rtw=-20, lfl=0, rfl=0, lce=6, rce=6)
    spread = pose(rise, pf=-6, pu=-7, ppitch=-6, cpitch=-15, hpitch=-6, lhf=2, lho=59, lhu=8, rhf=-4, rho=59, rhu=6, lcf=-12, rcf=-12,
                  ltw=10, rtw=10, lfl=-26, rfl=-26, lcu=0.15, rcu=0.15, rfp=10, lce=10, rce=10)
    top = pose(spread, pu=-6, cpitch=-18, lhf=0, lhu=12, rhf=-6, rhu=10)
    slam = pose(IDLE, pf=8, pr=0, pu=-29, pyaw=14, ppitch=20, cyaw=0, cpitch=38, hyaw=0, hpitch=6, lff=38, lfr=-20, rff=-10, rfr=28,
                rfp=34, lkn=8, rkn=8, lhf=39, lho=5, lhu=-17, rhf=39, rho=5, rhu=-17, lef=-0.2, leo=0.95, leu=-0.3, ref=-0.2,
                reo=0.95, reu=-0.3, ltw=-6, rtw=-6, lfl=8, rfl=8, lcu=0.9, rcu=0.9, lth=0.8, rth=0.8, lsp=0, rsp=0, lcf=14, rcf=14)
    press = pose(slam, pu=-33, cpitch=43, hpitch=10, lhf=35, rhf=35, lhu=-22, rhu=-22)
    triangle = Clip("Triangle", 1.6, key=1.2,
                    keys=[(0, IDLE), (0.26, sink), (0.50, scoop), (0.76, rise), (0.97, spread), (1.07, top), (1.20, slam), (1.30, press),
                          (1.60, IDLE)],
                    shift={"hips": -0.03, "chest": -0.02, "legs": -0.02, "wrist": 0.01, "fingers": 0.0, "head": 0.01},
                    contacts=[("r", 9, 38)], about="gathers low and wide, opens, then brings both arms together with the whole body")
    return [point, line, triangle]


# ---------------------------------------------------------------------------
# Being hit
# ---------------------------------------------------------------------------

def hit_clips():
    base = dict(lhf=30, lho=24, lhu=-22, rhf=20, rho=36, rhu=-28, lcu=0.4, rcu=0.4)
    front = pose(IDLE, pf=-12, pu=-15, ppitch=-11, cpitch=-24, cyaw=26, hpitch=-14, hyaw=6, lfp=-12, rfp=4, **dict(base, lhf=46, rhf=42, lho=34,
                 rho=44, lhu=-2, rhu=-6, lce=10, rce=10))
    behind = pose(IDLE, pf=7, pu=-15, ppitch=16, cpitch=30, cyaw=12, hpitch=-16, rfp=30, **dict(base, lhf=8, rhf=-6, lhu=-32, rhu=-32, lho=34,
                  rho=40))
    left = pose(IDLE, pr=7, pu=-14, proll=8, croll=24, cyaw=30, cpitch=14, hroll=-10, hyaw=-12, hpitch=8, lfp=14, **dict(base, lho=6, lhu=-22,
                rho=48, rhu=-20))
    right = pose(IDLE, pr=-7, pu=-14, proll=-8, croll=-22, cyaw=-4, cpitch=14, hroll=10, hyaw=14, hpitch=8, rfp=28, **dict(base, rho=8, rhf=26,
                 rhu=-24, lho=44, lhu=-16))
    out = []
    for name, first, contacts, about in (
            ("HitF", front, [("l", 0, 9), ("r", 0, 9)], "struck from the front"),
            ("HitB", behind, [("l", 0, 9), ("r", 0, 9)], "struck from behind"),
            ("HitL", left, [("l", 0, 9), ("r", 0, 9)], "struck from the left"),
            ("HitR", right, [("l", 0, 9), ("r", 0, 9)], "struck from the right")):
        rebound = mix(first, IDLE, 0.72)
        rebound["hpitch"] = 2 * IDLE["hpitch"] - first["hpitch"] * 0.35
        out.append(Clip(name, 0.3, keys=[(0, IDLE), (0.06, first), (0.17, rebound), (0.3, IDLE)],
                        shift={"arms": 0.014, "wrist": 0.03, "head": 0.016, "hips": 0.0, "chest": -0.006}, contacts=contacts, about=about))
    fold = pose(IDLE, pf=-14, pr=1, pu=-16, pyaw=34, ppitch=22, cyaw=26, cpitch=46, croll=6, hyaw=2, hpitch=34, hroll=4, lff=30, lfp=-14,
                rff=-10, rfu=5, rfp=20, lhf=44, lho=16, lhu=-20, rhf=40, rho=20, rhu=-24, lef=-0.3, leo=0.7, leu=-0.6, ref=-0.3, reo=0.7,
                reu=-0.6, lfl=26, rfl=26, lcu=0.15, rcu=0.15, lsp=0.6, rsp=0.6, lcf=14, rcf=14)
    step = pose(fold, pf=-24, pu=-22, ppitch=8, cpitch=20, hpitch=10, lff=26, lfp=-10, rff=-54, rfr=26, rfu=0, rfp=34, lhf=30, lho=36, lhu=-24,
                rhf=16, rho=44, rhu=-24, lfl=0, rfl=0)
    catch = pose(step, pf=-20, pu=-27, ppitch=14, cpitch=30, hpitch=6, lff=26, lfp=0, rff=-54, rfp=26, lhf=26, lho=30, lhu=-34, rhf=10, rho=38,
                 rhu=-36)
    recover = pose(mix(catch, IDLE, 0.62), lff=27, rff=-28, rfu=3, rfp=30)
    out.append(Clip("HitHeavy", 0.6, keys=[(0, IDLE), (0.09, fold), (0.23, step), (0.32, catch), (0.47, recover), (0.6, IDLE)],
                    shift={"arms": 0.012, "wrist": 0.03, "head": 0.024, "hips": -0.012, "legs": 0.0},
                    contacts=[("r", 7, 10)], about="folds over the blow, one long step back"))
    return out


def knockout_clip():
    struck = pose(IDLE, pf=-8, pu=-12, pyaw=36, ppitch=0, cyaw=30, cpitch=-14, croll=10, hyaw=22, hpitch=-20, hroll=14, lfp=-6, lhf=26, lho=40,
                  lhu=-8, rhf=16, rho=48, rhu=-14, lcu=0.15, rcu=0.15, lsp=0.6, rsp=0.6)
    totter = pose(IDLE, pf=-20, pr=2, pu=-22, pyaw=38, ppitch=4, cyaw=34, cpitch=18, croll=8, hyaw=16, hpitch=30, hroll=10, lff=30, lfr=-15,
                  lfp=0, rff=-34, rfr=22, rfy=44, rfp=24, lhf=26, lho=30, lhu=-40, rhf=10, rho=38, rhu=-42, lcu=0.35, rcu=0.35, lfl=16, rfl=16)
    buckle = pose(totter, pf=-34, pr=5, pu=-52, pyaw=42, ppitch=-6, cyaw=38, cpitch=16, croll=12, hyaw=20, hpitch=34, lkn=14, rkn=20, lfp=2,
                  rfp=36, rff=-30, lhf=24, lho=38, lhu=-34, rhf=-4, rho=48, rhu=-36)
    sit = pose(totter, pf=-52, pr=8, pu=-86, pyaw=48, ppitch=-32, cyaw=46, cpitch=-8, croll=14, hyaw=30, hpitch=22, hroll=10, lff=14, lfr=-18,
               lfy=0, lfp=-4, lkn=14, rff=-20, rfr=30, rfy=70, rfp=0, rkn=26, lhf=30, lho=36, lhu=-24, rhf=-20, rho=46, rhu=-44, rfl=-50, lcu=0.3)
    back = pose(sit, pf=-54, pr=9, pu=-87.5, pyaw=50, ppitch=-74, proll=6, cyaw=52, cpitch=-74, croll=8, hyaw=46, hpitch=-46, hroll=6, lff=12,
                lfr=-18, lfp=-2, lkn=16, rff=0, rfr=44, rfy=82, rfp=0, rkn=30, lhf=22, lho=40, lhu=-10, rhf=0, rho=58, rhu=-10, lef=-0.6, ref=-0.8,
                leo=0.5, leu=-0.6, reu=-0.3)
    lie = pose(back, pu=-88.5, ppitch=-84, proll=4, cyaw=54, cpitch=-87, croll=4, hyaw=66, hpitch=-80, hroll=14, lff=8, lfr=-20, lkn=10, lfp=0,
               lhf=12, lho=34, lhu=-32, lef=-0.45, leo=0.9, leu=0.0, ltw=60, lfl=20, rhf=-6, rho=60, rhu=6, ref=-0.75, reo=0.1, reu=-0.8,
               rtw=-50, rfl=14, rcu=0.42, lcu=0.4, lsp=0.2, rsp=0.2, lth=0.35, rth=0.3)
    rest = pose(lie, hyaw=72, hroll=18, lff=6, lfr=-26, lkn=26, rhf=-7, rhu=7)
    return Clip("Knockout", 1.5, keys=[(0, IDLE), (0.08, struck), (0.30, totter), (0.52, buckle), (0.76, sit), (0.98, back), (1.12, lie),
                                       (1.32, rest), (1.5, rest)],
                shift={"arms": 0.03, "wrist": 0.05, "head": 0.04, "chest": 0.01, "fingers": 0.06},
                contacts=[("l", 1, 15)], about="staggers, the legs give way, sits, falls on the back and stays down")


def end_clips():
    reach = pose(IDLE, pf=4, pu=-8, pyaw=16, cyaw=-6, cpitch=14, hpitch=6, rhf=46, rho=22, rhu=-12, rtw=10, rcu=0.1, rsp=0.6, lhf=26, lho=16)
    gather = pose(MENU, pf=0, pr=2, pu=-5, pyaw=10, ppitch=0, cyaw=8, cpitch=10, croll=2, hpitch=16, hyaw=6, rff=6, rfr=16, rfy=24, rfp=0, lff=26,
                  lfr=-15, lfy=-8, lhf=26, lho=4, lhu=-34, lef=-0.4, leo=0.85, leu=-0.3, ltw=-30, lfl=10, lcu=0.35, rhf=24, rho=6, rhu=-30,
                  ref=-0.4, reo=0.85, reu=-0.3, rtw=-20, rfl=10, rcu=0.35)
    tall = pose(MENU, pf=0, pr=1.5, pu=-3, pyaw=8, cyaw=3, cpitch=-3, croll=1, hyaw=0, hpitch=-3, hroll=0, rff=6, rfr=16, rfy=24, rfp=0, lff=26, lfr=-15,
                lfy=-8, lhf=12, lho=27, lhu=-46, lef=-0.6, leo=0.7, leu=-0.2, ltw=20, lfl=6, lcu=0.35, rhf=20, rho=20, rhu=-36, ref=-0.6, reo=0.7,
                reu=-0.2, rtw=16, rcu=0.4)
    up = pose(tall, pu=-1.5, cpitch=-12, croll=-4, hpitch=-12, hyaw=-4, rhf=16, rho=26, rhu=50, ref=-0.2, reo=0.9, reu=-0.3, rtw=10, rcu=0.95, rth=0.8,
              rsp=0.0, rce=14, lhf=14, lho=24, lhu=-34, lcu=0.8)
    final = pose(tall, hpitch=0, cpitch=0, rhf=8, rho=28, rhu=-48)
    win = Clip("Win", 2.5, keys=[(0, IDLE), (0.40, reach), (0.55, reach), (0.92, gather), (1.06, gather), (1.38, up), (1.98, up),
                                 (2.5, final)],
               shift={"head": 0.03, "chest": 0.02, "arms": 0.05, "wrist": 0.09, "fingers": 0.10},
               contacts=[("l", 32, 75), ("r", 32, 75)], about="reaches out, takes the pieces in, stands tall, one fist goes up")
    slump = pose(IDLE, pf=-2, pu=-10, cpitch=26, hpitch=30, lhf=22, lho=24, lhu=-44, rhf=14, rho=30, rhu=-46)
    knees = pose(IDLE, pf=-15, pr=0, pu=-16, pyaw=4, ppitch=34, cyaw=0, cpitch=62, croll=0, hyaw=0, hpitch=58, lff=22, lfr=-20, lfy=-14, lfp=0,
                 rff=14, rfr=21, rfy=16, rfp=0, lkn=6, rkn=6, lhf=29, lho=21, lhu=-41, rhf=26, rho=22, rhu=-43, lef=-0.35, leo=0.95, leu=0.1,
                 ref=-0.35, reo=0.95, reu=0.1, ltw=44, rtw=44, lfl=-46, rfl=-46, lcu=0.42, rcu=0.42, lsp=0.6, rsp=0.6, lce=12, rce=12)
    shake_a = pose(knees, hyaw=11, hpitch=62)
    shake_b = pose(knees, hyaw=-10, hpitch=62)

    def pant(time, c, clip):
        w = max(0.0, min(1.0, (time - 0.75) / 0.4))
        a = 2 * math.pi * (time - 0.8) / 0.72
        c["cpitch"] -= 2.6 * w * math.sin(a)
        c["lce"] += 3.0 * w * math.sin(a)
        c["rce"] += 3.0 * w * math.sin(a)
        c["pu"] += 0.6 * w * math.sin(a - 0.5)
        c["hpitch"] -= 2.0 * w * math.sin(a - 0.9)
    lose = Clip("Lose", 2.5, keys=[(0, IDLE), (0.35, slump), (0.80, knees), (1.40, knees), (1.70, shake_a), (2.0, shake_b), (2.3, knees), (2.5, knees)],
                shift={"head": 0.03, "arms": 0.0, "wrist": 0.0}, layer=pant, contacts=[("l", 26, 75), ("r", 26, 75)],
                about="hands on the knees, out of breath, shakes the head")
    return [win, lose]


def all_clips():
    clips = [Clip("Idle", 3.0, True, keys=[(0.0, IDLE)], layer=idle_layer, contacts=[("l", 0, 90), ("r", 0, 90)],
                  about="combat-ready, breathing, weight rolling between the feet"), menu_clip()]
    clips += [run_clip(name) for name in ("RunF", "RunB", "RunL", "RunR", "RunFL", "RunFR", "RunBL", "RunBR")]
    clips += jump_clips() + dash_clips() + flick_clips() + [throw_clip()] + call_clips() + [go_clip()] + guard_clips()
    clips += [shove_clip()] + piece_clips() + hit_clips() + [knockout_clip()] + end_clips()
    return clips
