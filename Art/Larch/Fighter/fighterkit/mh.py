"""Reader of MakeHuman's CC0 data files: base mesh, targets, skeleton, weights.

Only data is read (OBJ, .target text files, JSON). Everything is returned in this project's
Blender space: metres, Z up, the character faces -Y, its left side is +X.
MakeHuman works in decimetres with Y up and the character facing +Z.
"""

import json
import os

import numpy as np

from . import paths

DM = 0.1


def to_blender(points):
    points = np.asarray(points, dtype=np.float64)
    return np.stack([points[..., 0], -points[..., 2], points[..., 1]], axis=-1) * DM


class ObjData:
    """verts (n,3), faces list of index tuples, face_uvs the same shape, uvs (m,2), groups {name: face indices}."""

    def __init__(self, path):
        verts, uvs, faces, face_uvs, face_group, names = [], [], [], [], [], []
        group = -1
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                part = line.split()
                if not part:
                    continue
                key = part[0]
                if key == "v":
                    verts.append((float(part[1]), float(part[2]), float(part[3])))
                elif key == "vt":
                    uvs.append((float(part[1]), float(part[2])))
                elif key == "g":
                    name = " ".join(part[1:])
                    if name not in names:
                        names.append(name)
                    group = names.index(name)
                elif key == "f":
                    corners = [corner.split("/") for corner in part[1:]]
                    index = [int(c[0]) - 1 for c in corners]
                    uv = [int(c[1]) - 1 if len(c) > 1 and c[1] else 0 for c in corners]
                    if len(index) == 4 and index[3] == index[0]:        # triangles are written as closed quads
                        index, uv = index[:3], uv[:3]
                    faces.append(tuple(index))
                    face_uvs.append(tuple(uv))
                    face_group.append(group)
        self.verts_mh = np.array(verts, dtype=np.float64)
        self.uvs = np.array(uvs, dtype=np.float64) if uvs else np.zeros((1, 2))
        self.faces = faces
        self.face_uvs = face_uvs
        self.face_group = np.array(face_group)
        self.group_names = names

    def group_faces(self, *names):
        wanted = [self.group_names.index(n) for n in names]
        return np.nonzero(np.isin(self.face_group, wanted))[0]

    def group_verts(self, *names):
        return np.array(sorted({v for f in self.group_faces(*names) for v in self.faces[f]}), dtype=int)


def load_base():
    return ObjData(os.path.join(paths.MAKEHUMAN, "3dobjs", "base.obj"))


def load_eyes():
    """The high-poly eye mesh and, for each vertex, how it hangs on the base mesh (three vertices, weights, offset)."""
    folder = os.path.join(paths.MAKEHUMAN, "eyes", "high-poly")
    obj = ObjData(os.path.join(folder, "high-poly.obj"))
    refs, weights, offsets, scales = [], [], [], {}
    in_verts = False
    with open(os.path.join(folder, "high-poly.mhclo"), encoding="utf-8") as handle:
        for line in handle:
            part = line.split()
            if not part:
                in_verts = False if refs else in_verts
                continue
            if part[0] in ("x_scale", "y_scale", "z_scale"):
                scales[part[0][0]] = (int(part[1]), int(part[2]), float(part[3]))
            elif part[0] == "verts":
                in_verts = True
            elif in_verts and part[0].lstrip("-").isdigit():
                if len(part) == 1:
                    refs.append((int(part[0]),) * 3)
                    weights.append((1.0, 0.0, 0.0))
                    offsets.append((0.0, 0.0, 0.0))
                else:
                    refs.append(tuple(int(p) for p in part[:3]))
                    weights.append(tuple(float(p) for p in part[3:6]))
                    offsets.append(tuple(float(p) for p in part[6:9]) if len(part) >= 9 else (0.0, 0.0, 0.0))
    return obj, np.array(refs), np.array(weights), np.array(offsets), scales


def load_target(relative, count):
    """A morph target as an (n,3) array of offsets in MakeHuman's own space."""
    out = np.zeros((count, 3))
    with open(os.path.join(paths.MAKEHUMAN, "targets", relative + ".target"), encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            part = line.split()
            if len(part) == 4:
                out[int(part[0])] = (float(part[1]), float(part[2]), float(part[3]))
    return out


def load_skeleton():
    with open(os.path.join(paths.MAKEHUMAN, "rigs", "default.mhskel"), encoding="utf-8") as handle:
        return json.load(handle)


def load_weights():
    with open(os.path.join(paths.MAKEHUMAN, "rigs", "default_weights.mhw"), encoding="utf-8") as handle:
        return json.load(handle)["weights"]
