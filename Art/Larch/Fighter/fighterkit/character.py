"""Puts a fighter together: clothes, visible skin, eyes, hair; one mesh with its material slots and painted textures."""

import os
import time

import bpy
import numpy as np

from . import face, outfit_a, outfit_b, paint, paths, shade, studio, unwrap
from .figure import shaped
from .mesh import PANEL, Mesh, join
from .parts import PARTS, noise
from .rig import limit_weights

SLOTS = {"Cloth": "Cloth", "Gear": "Surface", "Side": "Cloth", "Skin": "Skin", "Eye": "Eye", "Hair": "Hair"}

# How much texture a part gets compared with the others.
IMPORTANCE = {
    "trousers": 0.80, "shirt": 0.90, "shirt flap": 1.0, "scarf": 1.15, "head wrap": 1.25, "collar": 1.1, "boot sole": 0.45,
    "boot cuff": 0.7, "goggle frame": 1.5, "goggle glass": 1.6, "goggle pads": 1.2, "goggle strap": 1.2, "glove": 1.1, "glove palm": 0.9,
    "belt": 1.15, "straps": 0.95, "pouches": 0.95, "quilt": 0.85, "mask": 1.9, "mask edge": 1.3, "tape": 1.2, "jerkin": 1.1,
    "jerkin panels": 1.2, "shoulder guard": 1.15, "iron": 0.9,
}


def slot_name(which, slot):
    return {"Skin": "MI_Fighter_Skin", "Eye": "MI_Fighter_Eye", "Hair": "MI_Fighter_Hair"}.get(slot, "MI_Fighter%s_%s" % (which, slot))


def zones(which):
    if which == "A":
        return lambda p: ((p[:, 2] > 1.60) & (np.abs(p[:, 0]) < 0.12)) | ((p[:, 0] > 0.40) & (p[:, 2] < 1.3) & (p[:, 2] > 0.8))
    return lambda p: ((p[:, 2] > 1.50) & (np.abs(p[:, 0]) < 0.13)) | ((np.abs(p[:, 0]) > 0.20) & (p[:, 2] > 0.8))


class Character:
    def __init__(self, fig, which, layout, log=print):
        self.fig, self.which = fig, which
        started = time.time()
        clothes = (outfit_a if which == "A" else outfit_b).build(fig, log)
        for name, m in clothes.items():
            if m.uv is None:
                raise RuntimeError("%s has no texture coordinates" % name)
        self.clothes = clothes
        whole = join(list(clothes.values()))
        whole = self.drop_hidden(whole)
        self.slots = {}
        slot_of = np.array([PARTS[int(k) % PANEL]["slot"] for k in whole.mat])
        for slot in ("Cloth", "Gear", "Side"):
            self.slots[slot] = whole.keep_faces(slot_of == slot)
        skin, faces = layout
        keep = face.visible_skin(fig, list(clothes.values()), zones(which), 5 if which == "A" else 10)
        chosen = np.where(fig.skin.f >= 0, keep[np.maximum(fig.skin.f, 0)], True).all(axis=1)[faces]
        self.skin_faces = chosen
        self.slots["Skin"] = skin.keep_faces(chosen)
        self.slots["Eye"] = join([face.eyeball(fig, "l"), face.eyeball(fig, "r")])
        hairs = [face.both_sides(face.lashes(fig)), face.both_sides(face.brows(fig))]
        for h in hairs:
            h.w = np.zeros((len(h.v), len(fig.rig.names)))
            h.w[:, fig.rig.index["head"]] = 1
        if which == "B":
            hairs.append(face.hair(fig))
        soft = np.concatenate([np.zeros(len(h.v)) if "soft" not in h.data else h.data["soft"] for h in hairs])
        self.slots["Hair"] = join(hairs)
        self.slots["Hair"].data["soft"] = soft
        self.parts = [dict(p) for p in PARTS]
        self.pack(log)
        log("  %s: shapes in %.0f s" % (which, time.time() - started))

    def drop_hidden(self, m):
        """Removes faces that nothing can ever see: deep under other layers, away from every opening."""
        from .near import Surface
        n = m.normals()
        surface = Surface(m)
        names = np.array([PARTS[int(k) % PANEL]["name"] for k in m.mat])
        movable = np.isin(names, ["trousers", "shirt", "shirt flap", "quilt", "jerkin", "coat", "sash", "waist cloth"])
        verts = np.zeros(len(m.v), dtype=bool)
        verts[np.unique(m.f[movable][m.f[movable] >= 0])] = True
        # legs swing: below the hips everything stays
        verts &= m.v[:, 2] > 0.985
        index = np.nonzero(verts)[0]
        origin = m.v[index] + n[index] * 0.0012
        blocked = np.ones(len(index), dtype=bool)
        t1 = np.cross(n[index], [0.3, 0.5, 0.8])
        t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
        t2 = np.cross(n[index], t1)
        for tilt, turn in ((0, 0), (0.9, 0), (0.9, 1.57), (0.9, 3.14), (0.9, 4.71)):
            d = n[index] * np.cos(tilt) + (t1 * np.cos(turn) + t2 * np.sin(turn)) * np.sin(tilt)
            _h, ok, _t = surface.ray(origin, d, 0.055)
            blocked &= ok
        hidden = np.zeros(len(m.v), dtype=bool)
        hidden[index[blocked]] = True
        edges, _ = m.neighbours()
        open_ = ~hidden
        for _ in range(3):
            grown = open_.copy()
            grown[edges[open_[edges[:, 0]], 1]] = True
            grown[edges[open_[edges[:, 1]], 0]] = True
            open_ = grown
        faces = np.where(m.f >= 0, open_[np.maximum(m.f, 0)], False).any(axis=1)
        return m.keep_faces(faces)

    def shade(self, samples=40):
        names = [k for k in self.slots if k != "Hair"]
        baked = shade.occlusion([self.slots[k] for k in names], samples=samples, others=[self.slots["Hair"]])
        for k, ao in zip(names, baked):
            m = self.slots[k]
            m.data["ao"] = ao
            m.data["ridge"] = shade.convexity(m, 2)
            m.data["fold"] = shade.convexity(m, 14)
        self.slots["Hair"].data["ao"] = np.ones(len(self.slots["Hair"].v))

    def pack(self, log=print):
        """Lays out the three atlases of the outfit."""
        self.factors = {i: IMPORTANCE.get(p["name"], 1.0) for i, p in enumerate(PARTS)}
        self.scale = {}
        for slot in ("Cloth", "Gear", "Side"):
            self.scale[slot], fill = unwrap.pack(self.slots[slot], self.factors)
            log("  %s %s: %.0f %% of the texture used, %.0f pixels per metre at 4096" % (self.which, slot, fill * 100,
                                                                                     self.scale[slot] * 4096))

    def paint(self, sizes, log=print):
        """Paints the three atlases. Returns {texture name: size}."""
        made = {}
        for slot in ("Cloth", "Gear", "Side"):
            started = time.time()
            painter = paint.Painter(self.slots[slot], sizes[slot], self.scale[slot], self.factors)
            painter.paint(self.parts)
            base = "T_Fighter%s_%s" % (self.which, slot)
            for suffix, picture in zip(("_D", "_N", "_ORM"), painter.pictures()):
                paint.save(picture, os.path.join(paths.EXPORT, "Textures", base + suffix + ".png"))
                made[base + suffix] = sizes[slot]
            log("  %s: %d px, %.0f s" % (base, sizes[slot], time.time() - started))
        return made

    def mesh(self):
        """Everything in one mesh, with the slot number of each face."""
        order = [k for k in ("Cloth", "Gear", "Side", "Skin", "Eye", "Hair") if len(self.slots[k].f)]
        parts = []
        for number, k in enumerate(order):
            m = self.slots[k].copy()
            m.mat[:] = number
            m.data = {"soft": self.slots[k].data.get("soft", np.zeros(len(m.v)))}
            parts.append(m)
        out = join(parts)
        out.w = limit_weights(out.w)
        return out, order

    def blender_object(self, armature=None, name=None):
        from . import rig as rigging
        m, order = self.mesh()
        name = name or "SK_Fighter_" + self.which
        data = bpy.data.meshes.new(name)
        data.from_pydata(m.v.tolist(), [], [tuple(int(i) for i in f if i >= 0) for f in m.f])
        size = (m.f >= 0).sum(axis=1)
        layer = data.uv_layers.new(name="UVMap")
        flat = m.uv[m.f >= 0]
        layer.data.foreach_set("uv", flat.ravel())
        for k in order:
            data.materials.append(bpy.data.materials.get(slot_name(self.which, k)) or bpy.data.materials.new(slot_name(self.which, k)))
        data.polygons.foreach_set("material_index", m.mat.astype(np.int32))
        data.polygons.foreach_set("use_smooth", np.ones(len(m.f), dtype=bool))
        data.update()
        soft = m.data["soft"] > 0.5
        if soft.any():
            normals = np.zeros((len(data.vertices), 3), dtype=np.float32)
            data.vertices.foreach_get("normal", normals.ravel())
            normals = m.normals()
            centre = np.array([0.0, -0.045, 1.725])
            away = m.v[soft] - centre
            away /= np.linalg.norm(away, axis=1, keepdims=True)
            normals[soft] = away
            data.normals_split_custom_set_from_vertices(normals.tolist())
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
        if armature is not None:
            rigging.add_weights(obj, self.fig.rig, m.w)
            rigging.bind(obj, armature)
        return obj, m


def build_layout(fig, log=print):
    """The shared skin: its texture layout, packed once for both outfits, with its own shading data."""
    skin, faces = face.skin_layout(fig)
    factor, label = skin.face_factor, skin.face_label
    skin.scale, fill = unwrap.pack(skin, {})
    skin.face_factor = factor
    log("  skin: %.0f %% filled, %.0f px per metre of face at 4096" % (fill * 100, skin.scale * 4096 * 2.1))
    return skin, faces


def paint_shared(fig, layout, sizes, log=print):
    """Skin, eye and hair textures."""
    started = time.time()
    skin, _faces = layout
    skin.data["ao"] = shade.occlusion([skin], distance=0.05, samples=48)[0]
    skin.data["ridge"] = shade.convexity(skin, 2)
    skin.data["fold"] = shade.convexity(skin, 14)
    made = {}
    for name, pictures, size in (("T_Fighter_Skin", paint.paint_skin(fig, skin, sizes["Skin"], face.SKIN), sizes["Skin"]),
                                 ("T_Fighter_Eye", paint.paint_eye(sizes["Eye"]), sizes["Eye"]),
                                 ("T_Fighter_Hair", paint.paint_hair(sizes["Hair"]), sizes["Hair"])):
        for suffix, picture in zip(("_D", "_N", "_ORM"), pictures):
            paint.save(picture, os.path.join(paths.EXPORT, "Textures", name + suffix + ".png"))
            made[name + suffix] = size
    log("  skin, eyes and hair painted in %.0f s" % (time.time() - started))
    return made
