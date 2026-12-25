"""Shared helpers for the animation-library survey scripts in this folder.

What it makes: nothing on its own. It is imported by inventory_library.py,
render_contact_sheet.py, make_selftest_fixture.py and selftest.py.

How to run: do not run it. Run the other scripts, for example
    blender --background --python inventory_library.py -- --help

It works in two environments: the `bpy` Python module, and a normal Blender
started with `blender --background --python <script> -- <args>`. Everything
that touches Blender imports `bpy` inside the function, so the file-reading
helpers (hashes, glTF headers) can also be used from plain Python.

Units: Blender scenes are in metres. Positions in the CSV files are metres in
Blender's axes (+Z up). The project's convention is that a point (x, y, z) m
in Blender is (100x, -100y, 100z) cm in Unreal.
"""

import csv
import hashlib
import json
import math
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_CACHE = os.path.join(REPO_ROOT, "Art", "ThirdParty", "_cache", "quaternius")
ASSET_EXTENSIONS = (".glb", ".gltf", ".fbx", ".blend")

# Frame rates a game animation file normally uses. A measured key spacing is
# snapped to one of these when it is within half a percent.
COMMON_FPS = (12.0, 15.0, 24.0, 25.0, 30.0, 48.0, 50.0, 60.0, 100.0, 120.0)


# --------------------------------------------------------------------------
# Small general helpers
# --------------------------------------------------------------------------

def script_args(argv=None):
    """Arguments meant for the script: everything after the `--` marker.

    Blender keeps its own arguments before `--`. When the script is run by a
    plain Python interpreter without a marker, all arguments belong to it.
    """
    argv = list(sys.argv if argv is None else argv)
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    exe = os.path.basename(argv[0]).lower() if argv else ""
    if exe.startswith("blender"):
        return []
    return argv[1:]


def rel_to_repo(path):
    """Path relative to the repository root when it is inside it, with `/`."""
    path = os.path.abspath(path)
    try:
        rel = os.path.relpath(path, REPO_ROOT)
    except ValueError:
        return path.replace(os.sep, "/")
    if rel.startswith(".."):
        return path.replace(os.sep, "/")
    return rel.replace(os.sep, "/")


def sha256_file(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def norm(name):
    """Lower-case letters and digits only, for forgiving name comparison."""
    return re.sub(r"[^a-z0-9]+", "", str(name).lower())


def tokens(name):
    """Lower-case words of a clip name: 'Jog_Fwd_Loop' -> ['jog', 'fwd', 'loop']."""
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name))
    return [t for t in re.split(r"[^A-Za-z0-9]+", spaced.lower()) if t]


def fmt(value, digits=4):
    """Stable short number text for CSV cells."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return ""
        text = f"{value:.{digits}f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return "0" if text in ("-0", "") else text
    return str(value)


def write_csv(path, header, rows):
    """Write a CSV file with Unix newlines; rows are dicts or sequences."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            if isinstance(row, dict):
                writer.writerow([fmt(row.get(key, "")) for key in header])
            else:
                writer.writerow([fmt(cell) for cell in row])


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def snap_fps(fps, tolerance=0.005):
    """Snap a measured rate to a common frame rate when it is very close."""
    if not fps or fps <= 0:
        return None
    for common in COMMON_FPS:
        if abs(fps - common) / common <= tolerance:
            return common
    return round(fps, 3)


def is_inside(path, folder):
    path = os.path.abspath(path)
    folder = os.path.abspath(folder)
    return os.path.commonpath([path, folder]) == folder


def safe_unzip(zip_path, dest_dir):
    """Unpack a zip archive, refusing entries that would leave dest_dir.

    Downloaded archives are untrusted data, so every entry name is checked.
    Returns the list of files written.
    """
    written = []
    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if name.endswith("/"):
                continue
            target = os.path.normpath(os.path.join(dest_dir, name))
            if os.path.isabs(name) or not is_inside(target, dest_dir):
                raise ValueError(f"unsafe path in archive {zip_path}: {info.filename!r}")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as out:
                while True:
                    block = source.read(1 << 20)
                    if not block:
                        break
                    out.write(block)
            written.append(target)
    return written


def collect_assets(inputs, unpack_root=None):
    """Turn files, folders and zip archives into a sorted list of asset files.

    Returns (assets, notes). `assets` is a list of dicts with the file path,
    the archive it came from (or ''), and a display name. Zip archives are
    unpacked next to themselves (folder named after the archive) unless
    `unpack_root` is given. An archive that already has its unpacked copy
    beside it, in a folder with the archive's name without ".zip" (that is
    where tools/assets/fetch_assets.py and pin_candidates.py put it), is not
    unpacked a second time: the existing folder is read instead.
    """
    assets, notes, seen = [], [], set()
    unpacked_by_tools = {}  # folder -> the archive it was unpacked from

    def add(path, archive=""):
        real = os.path.abspath(path)
        if real in seen or not real.lower().endswith(ASSET_EXTENSIONS):
            return
        seen.add(real)
        if not archive:
            for folder, zip_path in unpacked_by_tools.items():
                if is_inside(real, folder):
                    archive = zip_path
                    break
        assets.append({"path": real, "archive": archive})

    def walk(folder, archive=""):
        for base, dirs, files in os.walk(folder):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(base, name)
                if name.lower().endswith(".zip"):
                    unzip(full, inside_walk=True)
                else:
                    add(full, archive)

    def unzip(zip_path, inside_walk=False):
        stem = os.path.splitext(os.path.basename(zip_path))[0]
        sibling = os.path.join(os.path.dirname(os.path.abspath(zip_path)), stem)
        if os.path.isdir(sibling):
            unpacked_by_tools[sibling] = os.path.abspath(zip_path)
            if not inside_walk:  # a walk reaches the sibling folder by itself
                walk(sibling)
            return
        base = unpack_root if unpack_root else os.path.dirname(os.path.abspath(zip_path))
        dest = os.path.join(base, stem + "_unpacked")
        try:
            safe_unzip(zip_path, dest)
        except (zipfile.BadZipFile, ValueError, OSError) as error:
            notes.append(f"could not unpack {zip_path}: {error}")
            return
        walk(dest, archive=os.path.abspath(zip_path))

    for item in inputs:
        if os.path.isdir(item):
            walk(item)
        elif os.path.isfile(item) and item.lower().endswith(".zip"):
            unzip(item)
        elif os.path.isfile(item):
            add(item)
        else:
            notes.append(f"input not found: {item}")
    assets.sort(key=lambda a: a["path"].lower())
    return assets, notes


# --------------------------------------------------------------------------
# glTF / GLB: facts read straight from the file, without Blender
# --------------------------------------------------------------------------

def _read_gltf(path):
    """Return (json_dict, binary_chunk_or_None, base_dir) for .glb or .gltf."""
    base_dir = os.path.dirname(os.path.abspath(path))
    with open(path, "rb") as handle:
        head = handle.read(12)
        if head[:4] == b"glTF":
            _magic, _version, _length = struct.unpack("<4sII", head)
            doc, binary = None, None
            while True:
                chunk_head = handle.read(8)
                if len(chunk_head) < 8:
                    break
                chunk_len, chunk_type = struct.unpack("<I4s", chunk_head)
                data = handle.read(chunk_len)
                if chunk_type == b"JSON":
                    doc = json.loads(data.decode("utf-8"))
                elif chunk_type == b"BIN\x00" and binary is None:
                    binary = data
            if doc is None:
                raise ValueError("GLB file has no JSON chunk")
            return doc, binary, base_dir
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle), None, base_dir


def _gltf_buffer(doc, binary, base_dir, index, cache):
    if index in cache:
        return cache[index]
    info = doc["buffers"][index]
    uri = info.get("uri")
    if uri is None:
        data = binary or b""
    elif uri.startswith("data:"):
        import base64
        data = base64.b64decode(uri.split(",", 1)[1])
    else:
        target = os.path.normpath(os.path.join(base_dir, uri))
        if not is_inside(target, base_dir):
            raise ValueError(f"buffer uri leaves the file's folder: {uri!r}")
        with open(target, "rb") as handle:
            data = handle.read()
    cache[index] = data
    return data


def _gltf_scalar_floats(doc, binary, base_dir, accessor_index, cache):
    accessor = doc["accessors"][accessor_index]
    if accessor.get("componentType") != 5126 or accessor.get("type") != "SCALAR":
        return []
    if "bufferView" not in accessor:
        return []
    view = doc["bufferViews"][accessor["bufferView"]]
    data = _gltf_buffer(doc, binary, base_dir, view["buffer"], cache)
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", 4) or 4
    count = accessor["count"]
    if stride == 4:
        return list(struct.unpack_from(f"<{count}f", data, start))
    return [struct.unpack_from("<f", data, start + i * stride)[0] for i in range(count)]


def gltf_facts(path):
    """Facts about a glTF/GLB file: generator, skins and every animation.

    For each animation: name, first and last key time, the smallest step
    between two keys and the frame rate that step implies. glTF stores times
    in seconds and has no frame-rate field, so the rate is always an estimate.
    """
    doc, binary, base_dir = _read_gltf(path)
    cache = {}
    nodes = doc.get("nodes", [])
    skins = doc.get("skins", [])
    animations = []
    for index, anim in enumerate(doc.get("animations", [])):
        inputs = sorted({s["input"] for s in anim.get("samplers", []) if "input" in s})
        start, end, step, most_keys = None, None, None, 0
        for accessor_index in inputs:
            times = _gltf_scalar_floats(doc, binary, base_dir, accessor_index, cache)
            if not times:
                accessor = doc["accessors"][accessor_index]
                low, high = accessor.get("min", [None])[0], accessor.get("max", [None])[0]
                if low is not None and high is not None:
                    start = low if start is None else min(start, low)
                    end = high if end is None else max(end, high)
                most_keys = max(most_keys, accessor.get("count", 0))
                continue
            most_keys = max(most_keys, len(times))
            start = times[0] if start is None else min(start, times[0])
            end = times[-1] if end is None else max(end, times[-1])
            for a, b in zip(times, times[1:]):
                gap = b - a
                if gap > 1e-5 and (step is None or gap < step):
                    step = gap
        duration = (end - start) if (start is not None and end is not None) else None
        fps = snap_fps(1.0 / step) if step else None
        animations.append({
            "index": index,
            "name": anim.get("name", f"animation_{index}"),
            "start_s": start,
            "end_s": end,
            "duration_s": duration,
            "min_key_step_s": step,
            "fps_estimate": fps,
            "frames_at_fps": (int(round(duration * fps)) + 1) if (duration is not None and fps) else None,
            "max_keys_on_a_channel": most_keys,
            "channels": len(anim.get("channels", [])),
        })
    scene_index = doc.get("scene", 0)
    scenes = doc.get("scenes", [])
    roots = []
    if scenes:
        for node_index in scenes[min(scene_index, len(scenes) - 1)].get("nodes", []):
            roots.append(nodes[node_index].get("name", f"node_{node_index}"))
    return {
        "generator": doc.get("asset", {}).get("generator", ""),
        "gltf_version": doc.get("asset", {}).get("version", ""),
        "node_count": len(nodes),
        "skin_count": len(skins),
        "joints_per_skin": [len(s.get("joints", [])) for s in skins],
        "mesh_count": len(doc.get("meshes", [])),
        "scene_root_nodes": roots,
        "extensions_used": doc.get("extensionsUsed", []),
        "animations": animations,
    }


# --------------------------------------------------------------------------
# FBX: facts read with the FBX parser that ships with Blender
# --------------------------------------------------------------------------

def _fbx_child(elem, name):
    if elem is None:
        return None
    for child in elem.elems:
        if child.id == name:
            return child
    return None


def _fbx_props70(elem):
    """Properties70 block as {name: [values...]}."""
    out = {}
    block = _fbx_child(elem, b"Properties70")
    if block is None:
        return out
    for prop in block.elems:
        if prop.id == b"P" and prop.props:
            key = prop.props[0]
            key = key.decode("utf-8", "replace") if isinstance(key, bytes) else str(key)
            out[key] = list(prop.props[4:])
    return out


def _fbx_name(raw):
    if isinstance(raw, bytes):
        raw = raw.split(b"\x00\x01")[0].decode("utf-8", "replace")
    return str(raw)


def fbx_facts(path):
    """Facts about an FBX file read from its header and node tree.

    Uses `io_scene_fbx.parse_fbx`, the binary FBX reader bundled with Blender,
    so it needs `bpy`. ASCII FBX files get a reduced text scan.

    The important outputs for the Unreal round trip:
      unit_scale_factor   1.0 means the file says "my units are centimetres",
                          100.0 means "metres".
      declared_fps        the frame rate in the file's global settings.
      above_root_joint    the non-bone nodes above the first skeleton joint,
                          with their scale. A node called "Armature" with
                          scale 100 is the usual sign of a Blender export
                          that leaves a scale-100 root in Unreal.
      stacks              one entry per animation take, with its length.
    """
    facts = {
        "ascii": False, "version": None, "creator": "", "unit_scale_factor": None,
        "original_unit_scale_factor": None, "up_axis": "", "front_axis": "",
        "time_mode": None, "custom_frame_rate": None, "declared_fps": None,
        "stacks": [], "model_types": {}, "above_root_joint": [], "root_joints": [],
        "error": "",
    }
    with open(path, "rb") as handle:
        magic = handle.read(23)
    if not magic.startswith(b"Kaydara FBX Binary"):
        facts["ascii"] = True
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            text = handle.read(8 << 20)

        def find(pattern):
            match = re.search(pattern, text)
            return match.group(1) if match else None

        version = find(r"FBXVersion:\s*(\d+)")
        facts["version"] = int(version) if version else None
        facts["creator"] = find(r'Creator:\s*"([^"]*)"') or ""
        unit = find(r'P:\s*"UnitScaleFactor"[^\n]*,\s*([-0-9.eE]+)\s*\n')
        facts["unit_scale_factor"] = float(unit) if unit else None
        mode = find(r'P:\s*"TimeMode"[^\n]*,\s*(\d+)\s*\n')
        facts["time_mode"] = int(mode) if mode else None
        custom = find(r'P:\s*"CustomFrameRate"[^\n]*,\s*([-0-9.eE]+)\s*\n')
        facts["custom_frame_rate"] = float(custom) if custom else None
        facts["error"] = "ASCII FBX: header scanned as text only; node tree not read"
        _fbx_fill_fps(facts)
        return facts

    import bpy  # noqa: F401  (makes Blender's bundled add-ons importable)
    from io_scene_fbx import fbx_utils, parse_fbx

    try:
        root, version = parse_fbx.parse(path)
    except Exception as error:  # the parser raises plain exceptions on damage
        facts["error"] = f"FBX parse failed: {error}"
        return facts
    facts["version"] = version

    header = _fbx_child(root, b"FBXHeaderExtension")
    creator = _fbx_child(header, b"Creator") or _fbx_child(root, b"Creator")
    if creator is not None and creator.props:
        facts["creator"] = _fbx_name(creator.props[0])

    settings = _fbx_props70(_fbx_child(root, b"GlobalSettings"))

    def number(key):
        values = settings.get(key)
        return float(values[0]) if values else None

    facts["unit_scale_factor"] = number("UnitScaleFactor")
    facts["original_unit_scale_factor"] = number("OriginalUnitScaleFactor")
    axis_names = "XYZ"

    def axis(key):
        index, sign = number(key), number(key + "Sign")
        if index is None:
            return ""
        return ("-" if (sign is not None and sign < 0) else "+") + axis_names[int(index) % 3]

    facts["up_axis"] = axis("UpAxis")
    facts["front_axis"] = axis("FrontAxis")
    mode = number("TimeMode")
    facts["time_mode"] = int(mode) if mode is not None else None
    facts["custom_frame_rate"] = number("CustomFrameRate")
    _fbx_fill_fps(facts, fbx_utils.FBX_FRAMERATES)

    # Ticks per second, decided the same way Blender's own importer does it.
    ktime = fbx_utils.FBX_KTIME_V8 if version >= 8000 else fbx_utils.FBX_KTIME_V7
    header_version = _fbx_child(header, b"FBXHeaderVersion")
    if header_version is not None and header_version.props and header_version.props[0] >= 1004:
        definition = _fbx_child(_fbx_child(header, b"OtherFlags"), b"TCDefinition")
        if definition is not None and definition.props:
            ktime = fbx_utils.FBX_TIMECODE_DEFINITION_TO_KTIME_PER_SECOND.get(
                definition.props[0], fbx_utils.FBX_KTIME_V8)

    models, stacks = {}, []
    objects = _fbx_child(root, b"Objects")
    for elem in (objects.elems if objects is not None else []):
        if elem.id == b"Model" and len(elem.props) >= 3:
            kind = elem.props[2].decode("utf-8", "replace") if isinstance(elem.props[2], bytes) else str(elem.props[2])
            props = _fbx_props70(elem)
            scaling = props.get("Lcl Scaling", [1.0, 1.0, 1.0])
            models[elem.props[0]] = {
                "name": _fbx_name(elem.props[1]), "type": kind,
                "scaling": [float(v) for v in scaling[:3]],
            }
            facts["model_types"][kind] = facts["model_types"].get(kind, 0) + 1
        elif elem.id == b"AnimationStack" and len(elem.props) >= 2:
            props = _fbx_props70(elem)
            start = props.get("LocalStart", [0])[0]
            stop = props.get("LocalStop", [0])[0]
            stacks.append({
                "name": _fbx_name(elem.props[1]),
                "start_s": start / ktime,
                "stop_s": stop / ktime,
                "duration_s": (stop - start) / ktime,
            })
    facts["stacks"] = stacks

    parent = {}
    connections = _fbx_child(root, b"Connections")
    for elem in (connections.elems if connections is not None else []):
        if elem.id == b"C" and len(elem.props) >= 3 and elem.props[0] == b"OO":
            child_id, parent_id = elem.props[1], elem.props[2]
            if child_id in models and (parent_id in models or parent_id == 0):
                parent[child_id] = parent_id

    joint_kinds = ("LimbNode", "Root", "Limb")
    root_joints = [uid for uid, info in models.items()
                   if info["type"] in joint_kinds
                   and models.get(parent.get(uid), {}).get("type") not in joint_kinds]
    facts["root_joints"] = sorted(models[uid]["name"] for uid in root_joints)
    if root_joints:
        first = sorted(root_joints, key=lambda uid: models[uid]["name"])[0]
        chain, cursor = [], parent.get(first)
        while cursor in models:
            chain.append(models[cursor])
            cursor = parent.get(cursor)
        facts["above_root_joint"] = chain
    return facts


def _fbx_fill_fps(facts, table=None):
    """Turn TimeMode / CustomFrameRate into a frame rate, as Blender does."""
    if table is None:
        table = ((-1.0, 14), (120.0, 1), (100.0, 2), (60.0, 3), (50.0, 4), (48.0, 5),
                 (30.0, 6), (30.0, 7), (30.0 / 1.001, 9), (30.0 / 1.001, 8), (25.0, 10),
                 (24.0, 11), (24.0 / 1.001, 13), (96.0, 15), (72.0, 16),
                 (60.0 / 1.001, 17), (120.0 / 1.001, 18))
    by_mode = {mode: fps for fps, mode in table[1:]}
    mode = facts.get("time_mode")
    fps = by_mode.get(mode, facts.get("custom_frame_rate"))
    facts["declared_fps"] = fps if (fps and fps > 0) else None


# --------------------------------------------------------------------------
# Unreal's retarget templates, read from the team's own engine source
# --------------------------------------------------------------------------

def unreal_sanitize_bone_name(name):
    """Bone name as Unreal's FBX import would store it.

    Checked against Unreal Engine 5.9.0 source, UE::Interchange::SanitizeName
    (Engine/Source/Runtime/Interchange/Core/Private/InterchangeHelper.cpp):
    for joints a space becomes '-' and '+' becomes '_', then every character
    of INVALID_OBJECTNAME_CHARACTERS becomes '_'. With the default setting
    "Keep FBX Namespace" off, text before the last ':' is dropped first.
    """
    text = str(name)
    if ":" in text:
        text = text.rsplit(":", 1)[1]
    text = text.replace(" ", "-").replace("+", "_")
    for char in "\"' ,/.:|&!~\n\r\t@#(){}[]=;^%$`":
        text = text.replace(char, "_")
    return text


def load_unreal_templates(cpp_path, wanted=("UE5 Mannequin", "UE4 Mannequin", "Mixamo", "Blender Rigify")):
    """Read skeleton templates from IKRigAutoCharacterizer.cpp.

    The file is part of every Unreal Engine install:
    Engine/Plugins/Animation/IKRig/Source/IKRigEditor/Private/RigEditor/
    It lists, for well-known skeletons, the bone names and each bone's parent.
    Nothing from that file is stored in this repository; it is read at run
    time from the path the caller gives.
    Returns {template name: (bone_names, parent_indices)}.
    """
    with open(cpp_path, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    templates = {}
    pattern = re.compile(
        r'static\s+FName\s+\w+\s*=\s*"([^"]+)";\s*'
        r'static\s+TArray<FName>\s+\w+\s*=\s*\{([^}]*)\};\s*'
        r'static\s+TArray<int32>\s+\w+\s*=\s*\{([^}]*)\};', re.S)
    for label, bones, parents in pattern.findall(text):
        if wanted and label not in wanted:
            continue
        names = re.findall(r'"([^"]*)"', bones)
        indices = [int(v) for v in re.findall(r"-?\d+", parents)]
        if names and len(names) == len(indices):
            templates[label] = (names, indices)
    return templates


def _common_prefix(names):
    """Largest prefix shared by all names (what Unreal strips before matching)."""
    if not names:
        return ""
    ordered = sorted(names)
    first, last = ordered[0], ordered[-1]
    count = 0
    while count < len(first) and count < len(last) and first[count] == last[count]:
        count += 1
    return first[:count]


def template_match(template, bone_names, bone_parents):
    """Compare a skeleton with one of Unreal's known skeleton templates.

    Mirrors FAbstractHierarchy::Compare and GetNumMatchingBones in Unreal
    Engine 5.9.0 (IKRigAutoCharacterizer.cpp). Names are compared after
    Unreal's import clean-up, without a prefix shared by every bone, and
    without regard to case (Unreal names are case-insensitive).

    Returns a dict:
      template_bones     number of bones in the template
      found              template bones that exist in the skeleton
      missing            names of template bones that do not exist
      different_parent   template bones that exist but hang off another bone
      skeleton_matching  skeleton bones that exist in the template with the
                         same parent; Unreal picks the template where this
                         number is largest
      unreal_score       Unreal's "percent of template matched" (0 to 1): the
                         mean of found/total and (total - different)/total.
                         A skeleton that shares no name still scores 0.5,
                         so read it together with skeleton_matching.
    """
    template_names, template_parents = template
    cleaned = [unreal_sanitize_bone_name(n) for n in bone_names]
    prefix = _common_prefix(cleaned) if len(cleaned) > 1 else ""
    cleaned = [n[len(prefix):].lower() for n in cleaned]
    parent_of = {}
    for name, parent in zip(cleaned, bone_parents):
        parent_name = unreal_sanitize_bone_name(parent)[len(prefix):].lower() if parent else None
        parent_of.setdefault(name, parent_name)
    t_prefix = _common_prefix(template_names) if len(template_names) > 1 else ""
    t_names = [n[len(t_prefix):].lower() for n in template_names]
    t_parent_of = {}
    for index, name in enumerate(t_names):
        parent_index = template_parents[index]
        t_parent_of.setdefault(name, t_names[parent_index] if parent_index >= 0 else None)
    missing, different = [], []
    for index, name in enumerate(t_names):
        if name not in parent_of:
            missing.append(template_names[index])
        elif parent_of[name] != t_parent_of[name]:
            different.append(template_names[index])
    matching = sum(1 for name, parent in parent_of.items()
                   if name in t_parent_of and t_parent_of[name] == parent)
    total = float(len(t_names)) or 1.0
    score = ((total - len(missing)) / total + (total - len(different)) / total) / 2.0
    return {
        "template_bones": len(t_names), "found": len(t_names) - len(missing),
        "missing": missing, "different_parent": different,
        "skeleton_matching": matching, "unreal_score": score,
    }


def pick_unreal_template(templates, bone_names, bone_parents):
    """Which template Unreal's automatic retarget set-up would choose.

    As in FKnownTemplateHierarchies::GetClosestMatchingKnownHierarchy and
    FAutoCharacterizer::GenerateRetargetDefinitionFromMesh (5.9.0): the
    template with the most matching skeleton bones wins, and it is used only
    if Unreal's score for it is above 0.1.
    Returns (name or '', {template name: match dict}).
    """
    results = {name: template_match(template, bone_names, bone_parents)
               for name, template in templates.items()}
    best_name, best_count = "", 0
    for name, result in results.items():
        if result["skeleton_matching"] > best_count:
            best_name, best_count = name, result["skeleton_matching"]
    if best_name and results[best_name]["unreal_score"] <= 0.1:
        best_name = ""
    return best_name, results


# --------------------------------------------------------------------------
# Blender helpers
# --------------------------------------------------------------------------

def reset_scene(fps=30):
    """Empty scene in metres at a known frame rate. Returns the scene."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = int(fps)
    scene.render.fps_base = 1.0
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    return scene


def import_asset(path):
    """Load one asset file into the current (empty) scene.

    Returns a note about how it was loaded. `.blend` files are opened with
    Python scripts switched off, because a downloaded file is untrusted.
    """
    import bpy
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        # disable_bone_shape: the importer otherwise adds a helper icosphere mesh.
        bpy.ops.import_scene.gltf(filepath=path, disable_bone_shape=True)
        return "glTF importer"
    if ext == ".fbx":
        try:
            bpy.ops.wm.fbx_import(filepath=path, use_anim=True, ignore_leaf_bones=False)
            return "FBX importer (built in)"
        except (AttributeError, RuntimeError) as error:
            first = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
            bpy.ops.import_scene.fbx(filepath=path, use_anim=True, ignore_leaf_bones=False)
            return f"FBX importer (Python add-on; built-in one failed: {first})"
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        return "opened .blend with scripts off"
    raise ValueError(f"unsupported file type: {path}")


def armature_objects():
    import bpy
    return sorted((o for o in bpy.data.objects if o.type == 'ARMATURE'), key=lambda o: o.name)


def skinned_meshes(armature):
    """Mesh objects deformed by, or parented to, this armature."""
    import bpy
    found = []
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        uses = any(m.type == 'ARMATURE' and m.object == armature for m in obj.modifiers)
        if uses or obj.parent == armature:
            found.append(obj)
    return sorted(found, key=lambda o: o.name)


def action_fcurves(action):
    """Yield (slot, fcurve) for every F-curve of a layered (Blender 4.4+) action."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                for fcurve in bag.fcurves:
                    yield bag.slot, fcurve


_BONE_PATH = re.compile(r'pose\.bones\["((?:[^"\\]|\\.)*)"\]\.(\w+)')


def action_bone_channels(action):
    """{slot identifier: {bone name: set of animated properties}} plus object-level paths."""
    by_slot, object_paths = {}, {}
    for slot, fcurve in action_fcurves(action):
        key = slot.identifier if slot else ""
        match = _BONE_PATH.match(fcurve.data_path)
        if match:
            bone = match.group(1).replace('\\"', '"')
            by_slot.setdefault(key, {}).setdefault(bone, set()).add(match.group(2))
        elif fcurve.data_path in ("location", "rotation_euler", "rotation_quaternion", "scale"):
            object_paths.setdefault(key, set()).add(fcurve.data_path)
    return by_slot, object_paths


def actions_for_armature(armature):
    """Actions that animate at least one bone of this armature, sorted by name.

    Returns a list of (action, slot) where slot is the slot with the most
    matching bones.
    """
    import bpy
    names = {b.name for b in armature.data.bones}
    result = []
    for action in sorted(bpy.data.actions, key=lambda a: a.name):
        by_slot, _object_paths = action_bone_channels(action)
        best_slot, best_hits = None, 0
        for slot in action.slots:
            hits = len(names & set(by_slot.get(slot.identifier, {})))
            if hits > best_hits:
                best_slot, best_hits = slot, hits
        if best_hits:
            result.append((action, best_slot))
    return result


def assign_action(armature, action, slot=None):
    """Make `action` the armature's active animation (and mute the NLA)."""
    if armature.animation_data is None:
        armature.animation_data_create()
    data = armature.animation_data
    data.use_nla = False
    data.action = action
    if action is not None:
        if slot is None and action.slots:
            suitable = list(data.action_suitable_slots)
            slot = suitable[0] if suitable else action.slots[0]
        if slot is not None:
            data.action_slot = slot
    return data


def action_key_times(action, slot=None):
    """Sorted unique key times (in frames) of an action, optionally for one slot."""
    times = set()
    for curve_slot, fcurve in action_fcurves(action):
        if slot is not None and curve_slot != slot:
            continue
        count = len(fcurve.keyframe_points)
        if not count:
            continue
        buffer = [0.0] * (count * 2)
        fcurve.keyframe_points.foreach_get("co", buffer)
        times.update(round(v, 4) for v in buffer[0::2])
    return sorted(times)


def bone_rows(armature):
    """One dict per bone: name, parent, depth, deform flag, rest head in world metres."""
    world = armature.matrix_world
    rows = []
    for index, bone in enumerate(armature.data.bones):
        depth, cursor = 0, bone.parent
        while cursor is not None:
            depth += 1
            cursor = cursor.parent
        head = world @ bone.head_local
        tail = world @ bone.tail_local
        rows.append({
            "index": index, "name": bone.name,
            "parent": bone.parent.name if bone.parent else "",
            "depth": depth, "deform": bool(bone.use_deform),
            "children": len(bone.children),
            "head": (head.x, head.y, head.z), "tail": (tail.x, tail.y, tail.z),
            "length_m": (tail - head).length,
        })
    return rows


def descendants(bone):
    total = 0
    for child in bone.children:
        total += 1 + descendants(child)
    return total


def find_hips(armature):
    """The bone that carries the body: named pelvis/hips, else the busiest child of the root."""
    bones = armature.data.bones
    for wanted in ("pelvis", "hips", "hip"):
        for bone in bones:
            if norm(bone.name) in (wanted, "def" + wanted, "mixamorig" + wanted):
                return bone
    for bone in bones:
        if re.search(r"(pelvis|hips?)$", norm(bone.name)) or re.search(r"(pelvis|hips)", norm(bone.name)):
            return bone
    roots = [b for b in bones if b.parent is None]
    if not roots:
        return None
    root = max(roots, key=descendants)
    cursor = root
    while len(cursor.children) == 1:
        cursor = cursor.children[0]
    return cursor if cursor != root else (root.children[0] if root.children else root)


def world_bbox_at_rest(armature, meshes):
    """World-space bounds of the meshes with the armature in its rest pose.

    Returns ((min x, y, z), (max x, y, z)) in metres, or None without meshes.
    """
    import bpy
    previous = armature.data.pose_position
    armature.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    low, high = [math.inf] * 3, [-math.inf] * 3
    for obj in meshes:
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        count = len(mesh.vertices)
        if count:
            coords = [0.0] * (count * 3)
            mesh.vertices.foreach_get("co", coords)
            m = evaluated.matrix_world
            for i in range(0, count * 3, 3):
                x, y, z = coords[i], coords[i + 1], coords[i + 2]
                wx = m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3]
                wy = m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3]
                wz = m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3]
                low[0], low[1], low[2] = min(low[0], wx), min(low[1], wy), min(low[2], wz)
                high[0], high[1], high[2] = max(high[0], wx), max(high[1], wy), max(high[2], wz)
        evaluated.to_mesh_clear()
    armature.data.pose_position = previous
    bpy.context.view_layer.update()
    if math.isinf(low[0]):
        return None
    return tuple(low), tuple(high)


def facing_axis(armature):
    """Which way the character faces in Blender, judged from its feet.

    Looks at bones named like feet and toes and averages the horizontal
    direction from ankle to toe. Returns '+X', '-X', '+Y', '-Y' or ''.
    """
    world = armature.matrix_world
    total_x, total_y, used = 0.0, 0.0, 0
    for bone in armature.data.bones:
        name = norm(bone.name)
        if not re.search(r"(foot|toe|ball)", name) or re.search(r"(ik|pole|heel|roll|target)", name):
            continue
        head, tail = world @ bone.head_local, world @ bone.tail_local
        dx, dy = tail.x - head.x, tail.y - head.y
        if math.hypot(dx, dy) < 1e-4:
            continue
        total_x, total_y, used = total_x + dx, total_y + dy, used + 1
    if not used or math.hypot(total_x, total_y) < 1e-4:
        return ""
    if abs(total_x) > abs(total_y):
        return "+X" if total_x > 0 else "-X"
    return "+Y" if total_y > 0 else "-Y"


def mesh_stats(obj):
    """Vertex, face and triangle counts and skinning facts for one mesh object."""
    mesh = obj.data
    triangles = sum(max(len(p.vertices) - 2, 0) for p in mesh.polygons)
    most = 0
    for vertex in mesh.vertices:
        used = sum(1 for g in vertex.groups if g.weight > 1e-4)
        if used > most:
            most = used
    return {
        "vertices": len(mesh.vertices), "faces": len(mesh.polygons), "triangles": triangles,
        "materials": len([s for s in obj.material_slots if s.material]),
        "uv_layers": len(mesh.uv_layers), "vertex_groups": len(obj.vertex_groups),
        "max_bones_per_vertex": most,
        "shape_keys": len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0,
    }
