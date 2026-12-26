"""The control rig, in plain numpy: a few dozen readable controls in, a full skeleton pose out.

Controls are written in the character's own terms, in centimetres and degrees:

    forward f, right r, up u;  yaw + turns to the right, pitch + leans forward, roll + leans to the right

    pelvis   pf pr pu            offset of the hips from their rest place
             pyaw ppitch proll   turn of the hips in the world
    chest    cyaw cpitch croll   turn of the chest in the world; the spine is spread between hips and chest
    head     hyaw hpitch hroll   turn of the head in the world; the neck takes half the difference to the chest
    arms     <s>hf <s>ho <s>hu   wrist, from the point between the shoulders, in the chest's frame: forward, out, up
             <s>ef <s>eo <s>eu   direction in which the elbow points (forward, out, up), in the chest's frame
             <s>tw <s>fl <s>dv   wrist: turn (+ palm down/back), bend (+ palm towards forearm), sideways (+ to thumb)
             <s>cu <s>sp <s>th   fingers: curl 0..1, spread 0..1, thumb closed 0..1
             <s>ce <s>cf         collarbone: up, forward (degrees, added to what the arm asks for)
    legs     <s>ff <s>fr <s>fu   ball of the foot on the ground plane: forward, right, up (cm above standing)
             <s>fy <s>fp <s>fo   foot: yaw, heel up (about the ball), roll to the right
             <s>tp <s>kn         toes up, knee turned outwards

<s> is l or r. IK for arms and legs is two-bone with a pole; the elbow and knee can only bend one way.
"""

import math

import numpy as np

DEG = math.pi / 180.0

ARM = ("hf", "ho", "hu", "ef", "eo", "eu", "tw", "fl", "dv", "cu", "sp", "th", "ce", "cf")
LEG = ("ff", "fr", "fu", "fy", "fp", "fo", "tp", "kn")
CENTRE = ("pf", "pr", "pu", "pyaw", "ppitch", "proll", "cyaw", "cpitch", "croll", "hyaw", "hpitch", "hroll")
CHANNELS = CENTRE + tuple(s + c for s in "lr" for c in ARM) + tuple(s + c for s in "lr" for c in LEG)

DEFAULTS = {name: 0.0 for name in CHANNELS}
for _s, _sign in (("l", -1), ("r", 1)):
    DEFAULTS.update({_s + "hf": 8.0, _s + "ho": 30.0, _s + "hu": -50.0, _s + "ef": -0.6, _s + "eo": 0.5, _s + "eu": -0.2,
                     _s + "cu": 0.25, _s + "sp": 0.2, _s + "th": 0.3, _s + "ff": 10.0, _s + "fr": _sign * 14.0,
                     _s + "fy": _sign * 10.0})

SPINE_SHARE = (0.30, 0.64, 1.0)
WRIST_LIMITS = {"tw": (-85.0, 85.0), "fl": (-65.0, 70.0), "dv": (-32.0, 25.0)}


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def ypr(yaw, pitch, roll):
    """Yaw to the right, then pitch forward, then roll to the right, as a world rotation in Blender axes."""
    return rz(-yaw * DEG) @ rx(pitch * DEG) @ ry(-roll * DEG)


def fru(f, r, u):
    """Forward, right, up in centimetres to Blender metres."""
    return np.array([-r, -f, u]) * 0.01


def about(axis, angle):
    axis = axis / np.linalg.norm(axis)
    x, y, z = axis
    c, s = math.cos(angle), math.sin(angle)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def rotvec(matrix):
    cosine = max(-1.0, min(1.0, (np.trace(matrix) - 1) / 2))
    angle = math.acos(cosine)
    if angle < 1e-7:
        return np.zeros(3)
    if angle > math.pi - 1e-4:
        values, vectors = np.linalg.eigh((matrix + matrix.T) / 2)
        return vectors[:, -1] * angle
    axis = np.array([matrix[2, 1] - matrix[1, 2], matrix[0, 2] - matrix[2, 0], matrix[1, 0] - matrix[0, 1]])
    return axis / (2 * math.sin(angle)) * angle


def part(matrix, share):
    vector = rotvec(matrix)
    angle = np.linalg.norm(vector)
    return np.eye(3) if angle < 1e-9 else about(vector, angle * share)


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def frame(direction, normal):
    y = unit(direction)
    x = unit(normal - y * np.dot(normal, y))
    return np.stack([x, y, np.cross(x, y)], axis=1)


def twist_about(matrix, axis):
    """The part of a rotation that turns about the given axis, in radians."""
    w = math.sqrt(max(0.0, 1 + np.trace(matrix))) / 2
    if w < 1e-6:
        return math.pi
    v = np.array([matrix[2, 1] - matrix[1, 2], matrix[0, 2] - matrix[2, 0], matrix[1, 0] - matrix[0, 1]]) / (4 * w)
    angle = 2 * math.atan2(np.dot(v, unit(axis)), w)
    return (angle + math.pi) % (2 * math.pi) - math.pi


class Solver:
    def __init__(self, rig):
        self.rig = rig
        self.rot = rig.rest[:, :3, :3]
        h = rig.head
        self.up_len, self.low_len, self.thigh_len, self.calf_len = {}, {}, {}, {}
        self.arm_rest, self.leg_rest, self.foot_rest = {}, {}, {}
        for s in "lr":
            shoulder, elbow, wrist = h("upperarm_" + s), h("lowerarm_" + s), h("hand_" + s)
            normal = np.cross(wrist - elbow, elbow - shoulder)
            self.arm_rest[s] = (frame(elbow - shoulder, normal), frame(wrist - elbow, normal))
            self.up_len[s], self.low_len[s] = np.linalg.norm(elbow - shoulder), np.linalg.norm(wrist - elbow)
            hip, knee, ankle, ball = h("thigh_" + s), h("calf_" + s), h("foot_" + s), h("ball_" + s)
            normal = np.cross(ankle - hip, np.array([0.0, -1.0, 0.0]))
            self.leg_rest[s] = (frame(knee - hip, normal), frame(ankle - knee, normal))
            self.thigh_len[s], self.calf_len[s] = np.linalg.norm(knee - hip), np.linalg.norm(ankle - knee)
            # At rest the foot points a little outwards; its yaw control is measured from straight ahead.
            direction = ball - ankle
            self.foot_rest[s] = (ankle - ball, math.degrees(math.atan2(-direction[0], -direction[1])))
        self.shoulder_mid = (h("upperarm_l") + h("upperarm_r")) / 2
        self.hand_frame = {}
        for s in "lr":
            i = rig.index["hand_" + s]
            self.hand_frame[s] = (rig.rest[i, :3, 1].copy(), rig.rest[i, :3, 2].copy())     # finger direction, palm
        self.problems = []
        self._zero = {}

    # -- one pose ---------------------------------------------------------------------------

    def solve(self, c, label=""):
        """c: {channel: value}. Returns armature-space matrices (bones,4,4)."""
        rig = self.rig
        delta = np.repeat(np.eye(3)[None], len(rig.names), axis=0)       # world rotation away from the rest pose
        known = np.zeros(len(rig.names), dtype=bool)

        def put(name, matrix):
            delta[rig.index[name]] = matrix
            known[rig.index[name]] = True

        pelvis = ypr(c["pyaw"], c["ppitch"], c["proll"])
        chest = ypr(c["cyaw"], c["cpitch"], c["croll"])
        head = ypr(c["hyaw"], c["hpitch"], c["hroll"])
        put("root", np.eye(3))
        put("pelvis", pelvis)
        between = pelvis.T @ chest
        for name, share in zip(("spine_01", "spine_02", "spine_03"), SPINE_SHARE):
            put(name, pelvis @ part(between, share))
        put("neck_01", chest @ part(chest.T @ head, 0.45))
        put("head", head)

        place = {}
        place["pelvis"] = rig.head("pelvis") + fru(c["pf"], c["pr"], c["pu"])

        def follow(child, parent):
            return place[parent] + delta[rig.index[parent]] @ (rig.head(child) - rig.head(parent))

        place["spine_01"] = follow("spine_01", "pelvis")
        place["spine_02"] = follow("spine_02", "spine_01")
        place["spine_03"] = follow("spine_03", "spine_02")
        middle = place["spine_03"] + chest @ (self.shoulder_mid - rig.head("spine_03"))

        for s in "lr":
            self._arm(c, s, delta, put, place, follow, chest, middle, label)
            self._leg(c, s, put, place, follow, pelvis, label)

        pose = np.zeros((len(rig.names), 4, 4))
        pose[:, 3, 3] = 1.0
        for i, name in enumerate(rig.names):
            p = rig.parent_index[i]
            if not known[i] and p >= 0:
                delta[i] = delta[p]
            pose[i, :3, :3] = delta[i] @ self.rot[i]
            if p < 0:
                pose[i, :3, 3] = rig.heads[i]
            elif name == "pelvis":
                pose[i, :3, 3] = place["pelvis"]
            else:
                pose[i, :3, 3] = pose[p, :3, 3] + delta[p] @ (rig.heads[i] - rig.heads[p])
        return pose

    def _side(self, s, f, o, u):
        """Forward, outward, up (cm or a direction) to a chest-frame vector in Blender axes."""
        return np.array([o if s == "l" else -o, -f, u], dtype=float)

    def _arm(self, c, s, delta, put, place, follow, chest, middle, label):
        rig = self.rig
        side = 1.0 if s == "l" else -1.0
        target = middle + chest @ self._side(s, c[s + "hf"], c[s + "ho"], c[s + "hu"]) * 0.01
        pole = chest @ self._side(s, c[s + "ef"], c[s + "eo"], c[s + "eu"])
        shoulder0 = place["spine_03"] + chest @ (rig.head("upperarm_" + s) - rig.head("spine_03"))
        # The collarbone helps a raised or reaching arm.
        reach = chest.T @ (target - shoulder0)
        length = max(np.linalg.norm(reach), 1e-6)
        up = max(0.0, reach[2] / length + 0.15)
        forward = -reach[1] / length
        far = min(1.0, length / (self.up_len[s] + self.low_len[s]))
        lift = c[s + "ce"] + 24.0 * up * far
        push = c[s + "cf"] + 14.0 * max(0.0, forward) * far - 6.0 * max(0.0, -forward) * far
        clavicle = chest @ (ry(-side * lift * DEG) @ rz(-side * push * DEG))
        put("clavicle_" + s, clavicle)
        place["clavicle_" + s] = follow("clavicle_" + s, "spine_03")
        shoulder = place["clavicle_" + s] + clavicle @ (rig.head("upperarm_" + s) - rig.head("clavicle_" + s))
        upper, lower, elbow, wrist = self._two_bone(shoulder, target, pole, self.up_len[s], self.low_len[s],
                                                    self.arm_rest[s], label + " arm_" + s, 0.998)
        put("upperarm_" + s, upper)
        put("lowerarm_" + s, lower)
        # Shoulder: the skin over the joint turns only a quarter as far as the bone does.
        local = clavicle.T @ upper
        axis_rest = rig.rest[rig.index["upperarm_" + s], :3, 1]
        turn = twist_about(local, axis_rest)
        put("upperarm_twist_01_" + s, upper @ about(axis_rest, -turn * 0.72))
        # Wrist.
        limits = WRIST_LIMITS
        tw = min(max(c[s + "tw"], limits["tw"][0]), limits["tw"][1])
        fl = min(max(c[s + "fl"], limits["fl"][0]), limits["fl"][1])
        dv = min(max(c[s + "dv"], limits["dv"][0]), limits["dv"][1])
        hand, twisted = self._hand(s, lower, tw, fl, dv)
        put("lowerarm_twist_01_" + s, twisted)
        put("hand_" + s, hand)
        self._fingers(s, c, hand, put)

    def _hand(self, s, lower, tw, fl, dv):
        rig = self.rig
        side = 1.0 if s == "l" else -1.0
        axis0 = rig.rest[rig.index["lowerarm_" + s], :3, 1]
        fingers0, palm0 = self.hand_frame[s]
        # Straighten the hand along the forearm, then apply twist, bend and sideways about the forearm's own axes.
        straight = frame(axis0, palm0) @ frame(fingers0, palm0).T
        turn = side * tw * DEG + self.zero_twist(s)
        twist = about(axis0, turn)
        palm = unit(palm0 - axis0 * np.dot(palm0, axis0))
        thumb = np.cross(palm, axis0) * side
        bend = about(np.cross(axis0, palm), fl * DEG)
        sideways = about(np.cross(axis0, thumb), dv * DEG)
        hand = lower @ twist @ sideways @ bend @ straight
        half = lower @ about(axis0, turn * 0.62)
        return hand, half

    def zero_twist(self, s):
        """Turn about the forearm (rest frame) that puts the palm at right angles to the elbow hinge: thumb side up."""
        if s not in self._zero:
            rig = self.rig
            axis0 = rig.rest[rig.index["lowerarm_" + s], :3, 1]
            hinge = self.arm_rest[s][1][:, 0]
            _f, palm0 = self.hand_frame[s]
            palm = unit(palm0 - axis0 * np.dot(palm0, axis0))
            side = 1.0 if s == "l" else -1.0
            want = -unit(hinge) * side                         # the palm looks to the body's middle
            best = math.atan2(np.dot(np.cross(palm, want), axis0), np.dot(palm, want))
            self._zero[s] = best
        return self._zero[s]

    def _fingers(self, s, c, hand, put):
        rig = self.rig
        curl, spread, thumb = c[s + "cu"], c[s + "sp"], c[s + "th"]
        for number, (finger, more, fan) in enumerate((("index", 0.92, 1.0), ("middle", 1.0, 0.2), ("ring", 1.06, -0.6),
                                                      ("pinky", 1.10, -1.4))):
            matrix = hand
            for k, (straight, closed) in enumerate(((-22.0, 72.0), (-22.0, 88.0), (-12.0, 55.0))):
                name = "%s_%02d_%s" % (finger, k + 1, s)
                rest = rig.rest[rig.index[name], :3, :3]
                angle = straight + (closed - straight) * min(1.15, curl * more)
                turn = about(rest[:, 0], angle * DEG)
                if k == 0:
                    side = 1.0 if s == "l" else -1.0
                    turn = about(rest[:, 2], side * fan * (spread * 14.0 - 5.0) * DEG) @ turn
                matrix = matrix @ turn
                put(name, matrix)
        matrix = hand
        for k, (open_, closed) in enumerate(((-8.0, 34.0), (-12.0, 34.0), (-14.0, 48.0))):
            name = "thumb_%02d_%s" % (k + 1, s)
            rest = rig.rest[rig.index[name], :3, :3]
            matrix = matrix @ about(rest[:, 0], (open_ + (closed - open_) * thumb) * DEG)
            put(name, matrix)

    def _leg(self, c, s, put, place, follow, pelvis, label):
        rig = self.rig
        sign = -1.0 if s == "l" else 1.0
        hip = follow("thigh_" + s, "pelvis")
        ball0 = rig.head("ball_" + s)
        ball = np.array([-c[s + "fr"] * 0.01, -c[s + "ff"] * 0.01, ball0[2] + c[s + "fu"] * 0.01])
        to_ankle, rest_yaw = self.foot_rest[s]
        reach = self.thigh_len[s] + self.calf_len[s]
        level = ypr(c[s + "fy"], 0, 0)

        def foot_at(heel_up):
            # Pitch about the ball: heel up is a forward pitch of the foot.
            foot = level @ ypr(0, heel_up, c[s + "fo"]) @ ypr(-rest_yaw, 0, 0)
            return foot, ball + foot @ to_ankle

        heel = c[s + "fp"]
        foot, ankle = foot_at(heel)
        steps = 0
        while np.linalg.norm(ankle - hip) > reach * 0.9985 and steps < 60:       # out of reach: the heel comes up first
            heel += 1.5
            steps += 1
            foot, ankle = foot_at(heel)
        if steps >= 60:
            foot, ankle = foot_at(c[s + "fp"])
        yaw = c[s + "fy"] * 0.75 + c["pyaw"] * 0.25 + sign * c[s + "kn"]
        pole = ypr(yaw, 0, 0) @ np.array([0.0, -1.0, 0.0]) + np.array([0.0, 0.0, 0.25])
        upper, lower, _knee, _ankle = self._two_bone(hip, ankle, pole, self.thigh_len[s], self.calf_len[s],
                                                     self.leg_rest[s], label + " leg_" + s, 0.9995)
        put("thigh_" + s, upper)
        put("calf_" + s, lower)
        axis_rest = rig.rest[rig.index["thigh_" + s], :3, 1]
        turn = twist_about(pelvis.T @ upper, axis_rest)
        put("thigh_twist_01_" + s, upper @ about(axis_rest, -turn * 0.6))
        put("foot_" + s, foot)
        toe_up = c[s + "tp"]
        # On the ground the toes stay flat however far the heel is up; in the air they follow the foot.
        grounded = max(0.0, 1.0 - max(0.0, c[s + "fu"]) / 4.0)
        toes = heel * (1 - grounded) * 0.75 if heel > 0 else heel
        put("ball_" + s, level @ ypr(0, toes - toe_up, c[s + "fo"] * 0.5) @ ypr(-rest_yaw, 0, 0))

    def _two_bone(self, start, target, pole, a, b, rest, label, stretch):
        axis = target - start
        distance = np.linalg.norm(axis)
        axis = axis / max(distance, 1e-9)
        longest = (a + b) * stretch
        if distance > longest:
            if distance > (a + b) * 1.02:
                self.problems.append("%s out of reach by %.1f cm" % (label.strip(), (distance - a - b) * 100))
            distance = longest
        shortest = abs(a - b) + 0.28 * min(a, b)
        distance = max(distance, shortest)
        cosine = (a * a + distance * distance - b * b) / (2 * a * distance)
        angle = math.acos(max(-1.0, min(1.0, cosine)))
        side = pole - axis * np.dot(pole, axis)
        size = np.linalg.norm(side)
        if size < 0.05 * np.linalg.norm(pole):
            self.problems.append("%s: pole nearly along the limb" % label.strip())
        side = side / max(size, 1e-9)
        joint = start + axis * (a * math.cos(angle)) + side * (a * math.sin(angle))
        end = start + axis * distance
        normal = np.cross(axis, side)
        upper = frame(joint - start, normal) @ rest[0].T
        lower = frame(end - joint, normal) @ rest[1].T
        return upper, lower, joint, end
