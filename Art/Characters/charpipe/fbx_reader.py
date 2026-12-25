"""Minimal reader for binary FBX files, written for the round-trip check.

It reads the file format directly (header, node records, compressed arrays)
and does not use Blender's own FBX code, so it gives a second opinion on
what the exporter wrote: units, node names and types, bone hierarchy,
transforms, skin clusters and animation curves.

Only what the character pipeline checks is modelled. It is not a general
FBX library.

Use from Python:

    from charpipe.fbx_reader import FbxScene
    scene = FbxScene.load("SK_TestMannequin.fbx")
    print(scene.unit_scale_factor, [m.name for m in scene.models])

It has no Blender dependency and runs with any Python 3.9+.
"""

from __future__ import annotations

import struct
import zlib
from array import array

# Number of FBX time units in one second (FBX 7.x files).
KTIME_PER_SECOND = 46186158000

_HEADER = b"Kaydara FBX Binary  \x00\x1a\x00"
_ARRAY_TYPES = {b"f": "f", b"d": "d", b"l": "q", b"i": "i", b"b": "b"}
_SCALAR_TYPES = {b"Y": "<h", b"C": "<?", b"I": "<i", b"F": "<f", b"D": "<d", b"L": "<q"}


class FbxNode:
    """One record of the file: a name, a list of values and child records."""

    __slots__ = ("name", "props", "children")

    def __init__(self, name, props, children):
        self.name = name
        self.props = props
        self.children = children

    def find(self, name):
        for child in self.children:
            if child.name == name:
                return child
        return None

    def find_all(self, name):
        return [child for child in self.children if child.name == name]

    def __repr__(self):
        return "FbxNode(%r, %d props, %d children)" % (self.name, len(self.props), len(self.children))


def _read_property(data, pos):
    code = data[pos:pos + 1]
    pos += 1
    if code in _SCALAR_TYPES:
        fmt = _SCALAR_TYPES[code]
        size = struct.calcsize(fmt)
        return struct.unpack_from(fmt, data, pos)[0], pos + size
    if code in _ARRAY_TYPES:
        length, encoding, comp_len = struct.unpack_from("<III", data, pos)
        pos += 12
        raw = data[pos:pos + comp_len]
        pos += comp_len
        if encoding == 1:
            raw = zlib.decompress(raw)
        elif encoding != 0:
            raise ValueError("Unknown FBX array encoding %d" % encoding)
        values = array(_ARRAY_TYPES[code])
        values.frombytes(raw)
        if len(values) != length:
            raise ValueError("FBX array length mismatch: %d != %d" % (len(values), length))
        return values, pos
    if code in (b"S", b"R"):
        (length,) = struct.unpack_from("<I", data, pos)
        pos += 4
        raw = data[pos:pos + length]
        pos += length
        if code == b"S":
            return raw.decode("utf-8", errors="replace"), pos
        return raw, pos
    raise ValueError("Unknown FBX property type %r at byte %d" % (code, pos - 1))


def _read_node(data, pos, wide):
    """Read one record. Returns (node or None for the end marker, next position)."""
    if wide:
        end_offset, num_props, _props_len = struct.unpack_from("<QQQ", data, pos)
        pos += 24
    else:
        end_offset, num_props, _props_len = struct.unpack_from("<III", data, pos)
        pos += 12
    name_len = data[pos]
    pos += 1
    name = data[pos:pos + name_len].decode("ascii", errors="replace")
    pos += name_len
    if end_offset == 0:
        return None, pos
    props = []
    for _ in range(num_props):
        value, pos = _read_property(data, pos)
        props.append(value)
    children = []
    while pos < end_offset:
        child, pos = _read_node(data, pos, wide)
        if child is None:
            break
        children.append(child)
    return FbxNode(name, props, children), end_offset


def read_fbx(path):
    """Read a binary FBX file. Returns (root node, file format version)."""
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(_HEADER):
        raise ValueError("%s is not a binary FBX file" % path)
    (version,) = struct.unpack_from("<I", data, len(_HEADER))
    wide = version >= 7500
    pos = len(_HEADER) + 4
    children = []
    while pos < len(data):
        node, pos = _read_node(data, pos, wide)
        if node is None:
            break
        children.append(node)
    return FbxNode("", [], children), version


def _split_name(raw):
    """FBX stores 'Name\\x00\\x01Class'. Return (name, class)."""
    if "\x00\x01" in raw:
        name, cls = raw.split("\x00\x01", 1)
        return name, cls
    return raw, ""


def _properties70(node):
    """Return {property name: list of values} from a Properties70 child."""
    result = {}
    block = node.find("Properties70") if node is not None else None
    if block is None:
        return result
    for prop in block.find_all("P"):
        result[prop.props[0]] = list(prop.props[4:])
    return result


class FbxObject:
    """One entry of the Objects section (a node, a mesh, a curve and so on)."""

    __slots__ = ("uid", "name", "cls", "subtype", "kind", "node", "properties")

    def __init__(self, uid, name, cls, subtype, kind, node):
        self.uid = uid
        self.name = name
        self.cls = cls
        self.subtype = subtype
        self.kind = kind  # record name, e.g. "Model", "Geometry", "AnimationCurve"
        self.node = node
        self.properties = _properties70(node)

    def vector(self, prop_name, default):
        values = self.properties.get(prop_name)
        if values is None or len(values) < 3:
            return tuple(default)
        return (float(values[0]), float(values[1]), float(values[2]))

    def __repr__(self):
        return "FbxObject(%s %r %s)" % (self.kind, self.name, self.subtype)


class FbxScene:
    """A parsed FBX file with the look-ups the round-trip check needs."""

    def __init__(self, root, version, path=""):
        self.root = root
        self.version = version
        self.path = path
        self.objects = {}
        self._children = {}   # parent uid -> [(child uid, property name or None)]
        self._parents = {}    # child uid -> [(parent uid, property name or None)]

        objects = root.find("Objects")
        if objects is not None:
            for node in objects.children:
                if len(node.props) < 3:
                    continue
                uid = node.props[0]
                name, cls = _split_name(node.props[1])
                self.objects[uid] = FbxObject(uid, name, cls, node.props[2], node.name, node)

        connections = root.find("Connections")
        if connections is not None:
            for conn in connections.find_all("C"):
                kind, child, parent = conn.props[0], conn.props[1], conn.props[2]
                prop = conn.props[3] if (kind == "OP" and len(conn.props) > 3) else None
                self._children.setdefault(parent, []).append((child, prop))
                self._parents.setdefault(child, []).append((parent, prop))

        self.global_settings = _properties70(root.find("GlobalSettings"))

    @classmethod
    def load(cls, path):
        root, version = read_fbx(path)
        return cls(root, version, path)

    # ---- header -----------------------------------------------------------
    @property
    def creator(self):
        node = self.root.find("Creator")
        return node.props[0] if node is not None and node.props else ""

    @property
    def creation_time(self):
        node = self.root.find("CreationTime")
        return node.props[0] if node is not None and node.props else ""

    @property
    def source_file_path(self):
        """The path of the source file that the exporter wrote into the header."""
        header = self.root.find("FBXHeaderExtension")
        info = header.find("SceneInfo") if header is not None else None
        props = _properties70(info)
        values = props.get("Original|ApplicationNativeFile")
        return values[0] if values else ""

    # ---- global settings --------------------------------------------------
    def _setting(self, name, default=None):
        values = self.global_settings.get(name)
        return values[0] if values else default

    @property
    def unit_scale_factor(self):
        """Size of one file unit in centimetres (1.0 means the file is in centimetres)."""
        return float(self._setting("UnitScaleFactor", 1.0))

    @property
    def up_axis(self):
        axis = "XYZ"[int(self._setting("UpAxis", 1))]
        return ("-" if int(self._setting("UpAxisSign", 1)) < 0 else "+") + axis

    @property
    def front_axis(self):
        axis = "XYZ"[int(self._setting("FrontAxis", 2))]
        return ("-" if int(self._setting("FrontAxisSign", 1)) < 0 else "+") + axis

    @property
    def frame_rate(self):
        """Frames per second declared by the file."""
        mode = int(self._setting("TimeMode", 0))
        table = {1: 120.0, 2: 100.0, 3: 60.0, 4: 50.0, 5: 48.0, 6: 30.0, 7: 30.0, 8: 29.97,
                 9: 29.97, 10: 25.0, 11: 24.0, 13: 23.976, 15: 96.0, 16: 72.0, 17: 59.94}
        if mode in table:
            return table[mode]
        return float(self._setting("CustomFrameRate", -1.0))

    # ---- objects ----------------------------------------------------------
    def of_kind(self, kind, subtype=None):
        return [obj for obj in self.objects.values()
                if obj.kind == kind and (subtype is None or obj.subtype == subtype)]

    @property
    def models(self):
        return self.of_kind("Model")

    def model(self, name):
        for obj in self.models:
            if obj.name == name:
                return obj
        return None

    def children(self, uid, kind=None, prop=None):
        result = []
        for child_uid, child_prop in self._children.get(uid, []):
            obj = self.objects.get(child_uid)
            if obj is None:
                continue
            if kind is not None and obj.kind != kind:
                continue
            if prop is not None and child_prop != prop:
                continue
            result.append(obj)
        return result

    def children_with_props(self, uid, kind=None):
        result = []
        for child_uid, child_prop in self._children.get(uid, []):
            obj = self.objects.get(child_uid)
            if obj is None or (kind is not None and obj.kind != kind):
                continue
            result.append((obj, child_prop))
        return result

    def parents(self, uid, kind=None):
        result = []
        for parent_uid, _prop in self._parents.get(uid, []):
            obj = self.objects.get(parent_uid)
            if obj is None or (kind is not None and obj.kind != kind):
                continue
            result.append(obj)
        return result

    def parent_model(self, model):
        """The parent node of a node, or None when it sits at the top of the file."""
        found = self.parents(model.uid, "Model")
        return found[0] if found else None

    def top_level_models(self):
        return [m for m in self.models if self.parent_model(m) is None]

    def bones(self):
        """All nodes of the bone type (LimbNode), in file order."""
        return [m for m in self.models if m.subtype == "LimbNode"]

    # ---- geometry and skin --------------------------------------------------
    def meshes(self):
        """Return [(model, geometry object)] for every mesh node."""
        result = []
        for model in self.models:
            if model.subtype != "Mesh":
                continue
            for geom in self.children(model.uid, "Geometry"):
                if geom.subtype == "Mesh":
                    result.append((model, geom))
        return result

    @staticmethod
    def geometry_vertices(geom):
        node = geom.node.find("Vertices")
        values = node.props[0] if node is not None else ()
        return [(values[i], values[i + 1], values[i + 2]) for i in range(0, len(values), 3)]

    @staticmethod
    def geometry_polygon_sizes(geom):
        node = geom.node.find("PolygonVertexIndex")
        sizes = []
        count = 0
        for index in (node.props[0] if node is not None else ()):
            count += 1
            if index < 0:
                sizes.append(count)
                count = 0
        return sizes

    def skin_clusters(self, geom):
        """Return [(bone model, vertex indices, weights)] for a mesh geometry."""
        result = []
        for skin in self.children(geom.uid, "Deformer"):
            if skin.subtype != "Skin":
                continue
            for cluster in self.children(skin.uid, "Deformer"):
                if cluster.subtype != "Cluster":
                    continue
                bones = self.children(cluster.uid, "Model")
                idx_node = cluster.node.find("Indexes")
                wgt_node = cluster.node.find("Weights")
                indices = list(idx_node.props[0]) if idx_node is not None else []
                weights = list(wgt_node.props[0]) if wgt_node is not None else []
                result.append((bones[0] if bones else None, indices, weights))
        return result

    # ---- animation ----------------------------------------------------------
    def anim_stacks(self):
        """Return [(name, start seconds, stop seconds, object)] for each take."""
        result = []
        for stack in self.of_kind("AnimationStack"):
            start = stack.properties.get("LocalStart", [0])[0] / KTIME_PER_SECOND
            stop = stack.properties.get("LocalStop", [0])[0] / KTIME_PER_SECOND
            result.append((stack.name, start, stop, stack))
        return result

    def curves(self, model, prop_name):
        """Animation curves of one node property, e.g. 'Lcl Translation'.

        Returns {"X": (times in seconds, values), "Y": ..., "Z": ...}; an axis is
        missing when the file has no curve for it.
        """
        result = {}
        for curve_node, prop in self.children_with_props(model.uid, "AnimationCurveNode"):
            if prop != prop_name:
                continue
            for curve, channel in self.children_with_props(curve_node.uid, "AnimationCurve"):
                if not channel or not channel.startswith("d|"):
                    continue
                times_node = curve.node.find("KeyTime")
                values_node = curve.node.find("KeyValueFloat")
                times = [t / KTIME_PER_SECOND for t in times_node.props[0]] if times_node is not None else []
                values = list(values_node.props[0]) if values_node is not None else []
                result[channel[2:]] = (times, values)
        return result
