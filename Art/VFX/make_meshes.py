"""Build the effects-kit meshes in Blender, export one FBX each, save a .blend
and check every FBX by reading it back.

What it makes
    Art/Export/VFX/SM_VFX_*.fbx        one static mesh per file, for Unreal Engine
    Art/Source/VFX/VFX_Kit.blend       all meshes side by side, for looking at
    Art/VFX/reports/meshes.json        triangle counts, sizes, file hashes and the
                                       result of the read-back check

How to run it (from the repository root)

    <python with bpy> Art/VFX/make_meshes.py
    blender --background --python Art/VFX/make_meshes.py

Options (after a lone "--" when started through Blender)
    --out DIR       folder for the FBX files (default: Art/Export/VFX)
    --blend FILE    path of the .blend file  (default: Art/Source/VFX/VFX_Kit.blend)
    --report FILE   path of the JSON report  (default: Art/VFX/reports/meshes.json)

The shapes themselves are defined in kit_meshes.py as plain numbers, in Unreal
space (centimetres, X forward, Y right, Z up). This script only converts them.

FBX settings and why
    * Blender scene in metres; forward -Z and up Y (Blender's defaults), which
      is the axis set Unreal's importer expects from Blender.
    * "Apply Transform" (bake_space_transform) is ON. The exporter then writes
      the metre-to-centimetre factor and the axis change into the points
      themselves: the file is in centimetres and the mesh node carries no
      scale and no rotation. A static mesh written this way cannot arrive in
      Unreal with scale 100 or 0.01, whatever the import dialog is set to.
      (This option is safe for single static meshes. It is not used for
      skeletons.)
    * Normals are written as authored (custom normals); smoothing type "Face"
      so Unreal does not warn about missing smoothing groups.
    * Vertex colours are written unchanged ("Linear"): alpha is a fade mask
      and must not be gamma-converted.
    * Meshes are already triangles, so the triangle counts in the documents
      are the counts Unreal will show.
    * The file time stamp is fixed. Blender's exporter also writes internal
      object numbers that it derives from Python's string hash, which changes
      from run to run. Start the script with the environment variable
      PYTHONHASHSEED=0 to get byte-identical FBX files on every run. Without
      it a few bytes differ; the mesh content is the same either way, and the
      report records a hash of the content ("content_sha256"), not of the file.

The read-back check (all files, not a sample)
    1. Raw file check: the FBX is parsed without importing it. The unit, the
       axes, the node transform and the raw point coordinates are read, and
       the coordinates Unreal should end up with are compared with the
       numbers in kit_meshes.py.
    2. Import check: the FBX is imported into an empty Blender scene and every
       face corner (position, UV, vertex colour, normal) is compared with
       what was exported.
    Neither is a test inside Unreal Engine; that step is the team's.
"""

from __future__ import annotations

import argparse
import datetime as _datetime
import hashlib
import json
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import kit_meshes as km  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "Art", "Export", "VFX")
DEFAULT_BLEND = os.path.join(ROOT, "Art", "Source", "VFX", "VFX_Kit.blend")
DEFAULT_REPORT = os.path.join(HERE, "reports", "meshes.json")

UV_LAYER = "UVMap"
COLOR_LAYER = "Color"
SLOT_MATERIAL = "M_VFX_Slot"     # empty material: gives the single material slot a stable name
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

FBX_OPTIONS = {
    "check_existing": False,
    "use_selection": True,
    "object_types": {"MESH"},
    "global_scale": 1.0,
    "apply_unit_scale": True,
    "apply_scale_options": "FBX_SCALE_NONE",
    "use_space_transform": True,
    "bake_space_transform": True,
    "axis_forward": "-Z",
    "axis_up": "Y",
    "use_mesh_modifiers": False,
    "mesh_smooth_type": "FACE",
    "colors_type": "LINEAR",
    "use_tspace": False,
    "use_triangles": False,
    "use_custom_props": False,
    "bake_anim": False,
    "path_mode": "AUTO",
    "embed_textures": False,
}

# Tolerances for the read-back check.
TOL_POSITION_CM = 0.001
TOL_UV = 1e-5
TOL_COLOR = 1e-4
TOL_NORMAL = 1e-3     # Blender stores authored normals at limited precision (about 0.01 degree)


def script_args(argv):
    """Arguments meant for this script.

    Started through Blender, they follow a lone "--". Started with a Python
    that has the bpy module, they are simply everything after the script name.
    """
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    if argv and argv[0].endswith(".py"):
        return argv[1:]
    return []


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


# --------------------------------------------------------------------------
# Kit data -> Blender
# --------------------------------------------------------------------------
def corner_arrays(mesh_data):
    """The mesh in Blender space as triangles.

    Returns (verts, tris, uv, color, normal): verts and tris for
    ``from_pydata``; the other three hold one row per triangle corner, in order.
    """
    b = mesh_data.to_blender()
    tris, uv, color, normal = [], [], [], []
    for f, f_uv, f_col, f_nrm in zip(b["faces"], b["uvs"], b["colors"], b["normals"]):
        for k in range(1, len(f) - 1):
            for c in (0, k, k + 1):
                uv.append(f_uv[c])
                color.append(f_col[c])
                normal.append(f_nrm[c])
            tris.append((f[0], f[k], f[k + 1]))
    return (b["verts"], tris, np.asarray(uv, dtype=np.float64),
            np.asarray(color, dtype=np.float64), np.asarray(normal, dtype=np.float64))


def slot_material():
    mat = bpy.data.materials.get(SLOT_MATERIAL)
    if mat is None:
        mat = bpy.data.materials.new(SLOT_MATERIAL)
    return mat


def build_object(mesh_data, collection=None):
    """Create one Blender object at the origin from a kit mesh."""
    verts, tris, uv, color, normal = corner_arrays(mesh_data)
    me = bpy.data.meshes.new(mesh_data.name)
    me.from_pydata(verts, [], tris)
    if me.validate(verbose=False):
        raise RuntimeError(f"{mesh_data.name}: Blender had to repair the mesh data")
    if len(me.loops) != len(uv):
        raise RuntimeError(f"{mesh_data.name}: corner count changed while building")
    uv_layer = me.uv_layers.new(name=UV_LAYER)
    uv_layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
    col_layer = me.color_attributes.new(name=COLOR_LAYER, type="FLOAT_COLOR", domain="CORNER")
    col_layer.data.foreach_set("color", color.astype(np.float32).ravel())
    me.color_attributes.active_color = col_layer
    me.color_attributes.render_color_index = 0
    if mesh_data.smooth:
        me.shade_smooth()
        me.normals_split_custom_set([tuple(n) for n in normal])
    else:
        me.shade_flat()
    me.materials.append(slot_material())
    me.update()
    obj = bpy.data.objects.new(mesh_data.name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


# --------------------------------------------------------------------------
# FBX export
# --------------------------------------------------------------------------
class _FixedClock:
    """Makes Blender's FBX exporter write a fixed time stamp instead of 'now'."""

    def __enter__(self):
        try:
            import io_scene_fbx.export_fbx_bin as exporter
        except ImportError:
            self.exporter = None
            return self

        class FixedDateTime(_datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(*FIXED_TIME)

        shim = types.ModuleType("datetime")
        shim.__dict__.update(_datetime.__dict__)
        shim.datetime = FixedDateTime
        self.exporter = exporter
        self.saved = getattr(exporter, "datetime", None)
        exporter.datetime = shim
        return self

    def __exit__(self, *exc):
        if self.exporter is not None and self.saved is not None:
            self.exporter.datetime = self.saved
        return False


def export_fbx(obj, path):
    for other in bpy.context.scene.objects:
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    with _FixedClock():
        result = bpy.ops.export_scene.fbx(filepath=path, **FBX_OPTIONS)
    if "FINISHED" not in result:
        raise RuntimeError(f"FBX export failed for {obj.name}: {result}")


# --------------------------------------------------------------------------
# Check 1: read the raw FBX file
# --------------------------------------------------------------------------
def _children(elem, name):
    return [e for e in elem.elems if e.id == name]


def _properties70(elem):
    out = {}
    for block in _children(elem, b"Properties70"):
        for p in block.elems:
            if p.id == b"P" and p.props:
                key = p.props[0].decode("utf-8", "replace") if isinstance(p.props[0], bytes) else str(p.props[0])
                out[key] = list(p.props[4:])
    return out


def raw_fbx_facts(path):
    """Unit, axes, node transform and raw points of an FBX file, without importing it."""
    from io_scene_fbx import parse_fbx
    root, version = parse_fbx.parse(path)
    facts = {"fbx_version": int(version)}
    settings = _properties70(_children(root, b"GlobalSettings")[0])
    for key in ("UnitScaleFactor", "UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign"):
        facts[key] = settings[key][0]
    stamp = _children(_children(root, b"FBXHeaderExtension")[0], b"CreationTimeStamp")[0]
    facts["time_stamp"] = [int(_children(stamp, k)[0].props[0]) for k in (b"Year", b"Month", b"Day", b"Hour", b"Minute", b"Second")]
    objects = _children(root, b"Objects")[0]
    geometries = _children(objects, b"Geometry")
    models = _children(objects, b"Model")
    facts["geometry_count"] = len(geometries)
    facts["model_count"] = len(models)
    model_props = _properties70(models[0])
    facts["node_translation"] = [float(v) for v in model_props.get("Lcl Translation", [0.0, 0.0, 0.0])]
    facts["node_rotation"] = [float(v) for v in model_props.get("Lcl Rotation", [0.0, 0.0, 0.0])]
    facts["node_scaling"] = [float(v) for v in model_props.get("Lcl Scaling", [1.0, 1.0, 1.0])]
    geom = geometries[0]
    points = np.asarray(_children(geom, b"Vertices")[0].props[0], dtype=np.float64).reshape(-1, 3)
    index = np.asarray(_children(geom, b"PolygonVertexIndex")[0].props[0], dtype=np.int64)
    facts["points"] = points
    facts["triangles"] = int((index < 0).sum())                       # a negative index ends a polygon
    facts["all_triangles"] = bool(np.all(index.reshape(-1, 3)[:, 2] < 0)) if len(index) % 3 == 0 else False
    facts["has_uv"] = bool(_children(geom, b"LayerElementUV"))
    facts["has_color"] = bool(_children(geom, b"LayerElementColor"))
    facts["has_normals"] = bool(_children(geom, b"LayerElementNormal"))
    facts["has_smoothing"] = bool(_children(geom, b"LayerElementSmoothing"))
    # Hash of the mesh content as stored in the file: points, faces, UVs, colours, normals.
    digest = hashlib.sha256()
    digest.update(points.tobytes())
    digest.update(index.tobytes())
    for layer, arrays in ((b"LayerElementUV", (b"UV", b"UVIndex")),
                          (b"LayerElementColor", (b"Colors", b"ColorIndex")),
                          (b"LayerElementNormal", (b"Normals",))):
        for block in _children(geom, layer):
            for array_name in arrays:
                for arr in _children(block, array_name):
                    digest.update(np.asarray(arr.props[0]).tobytes())
    facts["content_sha256"] = digest.hexdigest()
    return facts


def check_raw_file(mesh_data, path):
    """Compare the coordinates Unreal should end up with against kit_meshes.py.

    Uses the rule stated in the project conventions: Unreal converts the file
    to centimetres and Z up and mirrors Y. For a file with Y up and -Z forward
    that is  Unreal (X, Y, Z) = file (x, z, y) x centimetres per file unit.
    """
    facts = raw_fbx_facts(path)
    points = facts.pop("points")
    standard_axes = (facts["UpAxis"], facts["UpAxisSign"], facts["FrontAxis"], facts["FrontAxisSign"],
                     facts["CoordAxis"], facts["CoordAxisSign"]) == (1, 1, 2, 1, 0, 1)
    node_is_identity = (np.allclose(facts["node_translation"], 0.0, atol=1e-9)
                        and np.allclose(facts["node_rotation"], 0.0, atol=1e-9)
                        and np.allclose(facts["node_scaling"], 1.0, atol=1e-9))
    predicted = points[:, [0, 2, 1]] * float(facts["UnitScaleFactor"])
    expected = np.asarray(mesh_data.verts, dtype=np.float64)
    same_count = len(predicted) == len(expected)
    if same_count:
        # Points keep their order on export; fall back to nearest-point matching if they do not.
        error = float(np.abs(predicted - expected).max())
        if error > TOL_POSITION_CM:
            d = np.linalg.norm(predicted[:, None, :] - expected[None, :, :], axis=2)
            error = float(max(d.min(axis=1).max(), d.min(axis=0).max()))
    else:
        error = float("inf")
    lo, hi = predicted.min(axis=0), predicted.max(axis=0)
    facts.update({
        "axes_are_y_up_right_handed": bool(standard_axes),
        "node_transform_is_identity": bool(node_is_identity),
        "predicted_unreal_bounds_min_cm": [round(float(v), 3) for v in lo],
        "predicted_unreal_bounds_max_cm": [round(float(v), 3) for v in hi],
        "predicted_unreal_size_cm": [round(float(v), 3) for v in (hi - lo)],
        "point_count_matches": bool(same_count),
        "max_position_error_cm": round(error, 6),
        "triangle_count_matches": facts["triangles"] == mesh_data.triangle_count,
    })
    facts["passed"] = bool(standard_axes and node_is_identity and same_count and error <= TOL_POSITION_CM
                           and facts["triangle_count_matches"] and facts["all_triangles"]
                           and facts["has_uv"] and facts["has_color"] and facts["has_normals"]
                           and float(facts["UnitScaleFactor"]) == 1.0)
    return facts


# --------------------------------------------------------------------------
# Check 2: import the FBX into an empty scene
# --------------------------------------------------------------------------
def imported_corners(obj):
    """Per-corner data of an imported object, in world space: (pos, uv, color, normal)."""
    me = obj.data
    world = np.asarray(obj.matrix_world, dtype=np.float64)
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
    loop_vert = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", loop_vert)
    pos = co[loop_vert]
    uv = np.empty(len(me.loops) * 2, dtype=np.float64)
    if me.uv_layers:
        me.uv_layers[0].data.foreach_get("uv", uv)
    else:
        uv[:] = np.nan
    uv = uv.reshape(-1, 2)
    color = np.full((len(me.loops), 4), np.nan)
    if me.color_attributes:
        attr = me.color_attributes[0]
        flat = np.empty(len(attr.data) * 4, dtype=np.float64)
        attr.data.foreach_get("color", flat)
        flat = flat.reshape(-1, 4)
        color = flat if attr.domain == "CORNER" else flat[loop_vert]
    normal = np.empty(len(me.loops) * 3, dtype=np.float64)
    me.corner_normals.foreach_get("vector", normal)
    rot = world[:3, :3]
    rot = np.linalg.inv(rot).T                      # normals transform with the inverse transpose
    normal = normal.reshape(-1, 3) @ rot.T
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    return pos, uv, color, normal


def check_import(mesh_data, path):
    """Import one FBX into the (empty) scene and compare every face corner."""
    before = set(bpy.data.objects)
    result = bpy.ops.wm.fbx_import(filepath=path, import_colors="LINEAR", use_custom_normals=True)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    out = {"importer": "bpy.ops.wm.fbx_import", "finished": "FINISHED" in result, "mesh_objects": len(meshes)}
    if len(meshes) != 1:
        out["passed"] = False
        return out
    obj = meshes[0]
    bpy.context.view_layer.update()
    pos, uv, color, normal = imported_corners(obj)
    verts, tris, e_uv, e_color, e_normal = corner_arrays(mesh_data)
    e_pos = np.asarray(verts, dtype=np.float64)[np.asarray(tris).ravel()]
    if not mesh_data.smooth:
        # Flat pieces carry no authored corner normals: compare against the face normals.
        tri = e_pos.reshape(-1, 3, 3)
        fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        fn /= np.linalg.norm(fn, axis=1, keepdims=True)
        e_normal = np.repeat(fn, 3, axis=0)
    out["corner_count_exported"] = int(len(e_pos))
    out["corner_count_imported"] = int(len(pos))
    out["triangles_imported"] = int(len(obj.data.polygons))
    out["all_triangles"] = all(len(p.vertices) == 3 for p in obj.data.polygons)
    out["uv_layers"] = [layer.name for layer in obj.data.uv_layers]
    out["color_layers"] = [f"{a.name} ({a.data_type}, {a.domain})" for a in obj.data.color_attributes]
    out["object_scale"] = [round(float(s), 6) for s in obj.scale]
    lo, hi = pos.min(axis=0), pos.max(axis=0)
    out["size_m"] = [round(float(v), 5) for v in (hi - lo)]

    # Pair every exported corner with the imported corner that is closest to it in all
    # four attributes together (several corners can share a position and a UV, on debris
    # facets for example), then report the largest difference per attribute, both ways.
    def key(p, t, c, n):
        return np.concatenate([p * 100.0, t, np.nan_to_num(c, nan=-1.0), n], axis=1)   # position in centimetres

    k_exp, k_imp = key(e_pos, e_uv, e_color, e_normal), key(pos, uv, color, normal)
    d = np.linalg.norm(k_exp[:, None, :] - k_imp[None, :, :], axis=2)
    errors = {"position_cm": 0.0, "uv": 0.0, "color": 0.0, "normal": 0.0}
    for match, (a_pos, a_uv, a_col, a_nrm), (b_pos, b_uv, b_col, b_nrm) in (
            (d.argmin(axis=1), (e_pos, e_uv, e_color, e_normal), (pos, uv, color, normal)),
            (d.argmin(axis=0), (pos, uv, color, normal), (e_pos, e_uv, e_color, e_normal))):
        errors["position_cm"] = max(errors["position_cm"], float(np.abs(a_pos - b_pos[match]).max()) * 100.0)
        errors["uv"] = max(errors["uv"], float(np.abs(a_uv - b_uv[match]).max()))
        errors["color"] = max(errors["color"], float(np.nanmax(np.abs(a_col - b_col[match]))) if not np.isnan(b_col).all() and not np.isnan(a_col).all() else float("inf"))
        errors["normal"] = max(errors["normal"], float(np.abs(a_nrm - b_nrm[match]).max()))
    out["max_error"] = {k: round(v, 7) for k, v in errors.items()}
    alpha = color[:, 3]
    out["alpha_min"] = round(float(alpha.min()), 4)
    out["alpha_max"] = round(float(alpha.max()), 4)
    out["passed"] = bool(out["finished"] and out["corner_count_exported"] == out["corner_count_imported"]
                         and out["all_triangles"]
                         and errors["position_cm"] <= TOL_POSITION_CM and errors["uv"] <= TOL_UV
                         and errors["color"] <= TOL_COLOR and errors["normal"] <= TOL_NORMAL)
    # Leave the scene empty for the next file.
    for o in new:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and data.users == 0 and isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
    return out


# --------------------------------------------------------------------------
def layout_for_viewing(objects):
    """Spread the objects on a grid in the .blend (they are exported at the origin)."""
    columns, step = 6, 1.6
    for i, obj in enumerate(objects):
        row, col = divmod(i, columns)
        obj.location = (col * step, -row * step, 0.0)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build, export and check the effects-kit meshes.")
    parser.add_argument("--out", default=DEFAULT_OUT, help="folder for the FBX files")
    parser.add_argument("--blend", default=DEFAULT_BLEND, help="path of the .blend file")
    parser.add_argument("--report", default=DEFAULT_REPORT, help="path of the JSON report")
    args = parser.parse_args(script_args(sys.argv if argv is None else argv))
    out_dir, blend_path, report_path = (os.path.abspath(p) for p in (args.out, args.blend, args.report))
    for folder in (out_dir, os.path.dirname(blend_path), os.path.dirname(report_path)):
        os.makedirs(folder, exist_ok=True)

    kit = km.build_all()
    empty_scene()
    objects = {name: build_object(data) for name, data in kit.items()}

    entries = {}
    for name, obj in objects.items():
        path = os.path.join(out_dir, name + ".fbx")
        export_fbx(obj, path)
        entry = km.summary(kit[name])
        entry["file"] = rel(path) if path.startswith(ROOT) else os.path.basename(path)
        entry["bytes"] = os.path.getsize(path)
        entries[name] = entry
        print(f"wrote {entry['file']}  {entry['triangles']} triangles  {entry['bytes']} bytes")

    layout_for_viewing(list(objects.values()))
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False, compress=True)
    backup = blend_path + "1"
    if os.path.exists(backup):
        os.remove(backup)
    print(f"wrote {rel(blend_path) if blend_path.startswith(ROOT) else blend_path}")

    # Read-back checks, in an empty scene.
    empty_scene()
    failures = []
    for name, data in kit.items():
        path = os.path.join(out_dir, name + ".fbx")
        raw = check_raw_file(data, path)
        imp = check_import(data, path)
        entries[name]["content_sha256"] = raw.pop("content_sha256")
        entries[name]["raw_file_check"] = raw
        entries[name]["import_check"] = imp
        ok = raw["passed"] and imp["passed"]
        if not ok:
            failures.append(name)
        print(f"{'ok  ' if ok else 'FAIL'} {name}: predicted Unreal size {raw['predicted_unreal_size_cm']} cm, "
              f"node scale {raw['node_scaling']}, corner errors {imp.get('max_error')}")

    report = {
        "generator": "Art/VFX/make_meshes.py",
        "blender": bpy.app.version_string,
        "units": "sizes in centimetres, Unreal axes (X forward, Y right, Z up)",
        "fbx_options": {k: (sorted(v) if isinstance(v, set) else v) for k, v in FBX_OPTIONS.items()},
        "fbx_time_stamp": list(FIXED_TIME),
        "uv_layer": UV_LAYER,
        "color_layer": COLOR_LAYER,
        "tolerances": {"position_cm": TOL_POSITION_CM, "uv": TOL_UV, "color": TOL_COLOR, "normal": TOL_NORMAL},
        "checks": "raw_file_check reads the FBX without importing it; import_check imports it into an "
                  "empty Blender scene. Neither is a test inside Unreal Engine.",
        "total_triangles": sum(e["triangles"] for e in entries.values()),
        "all_checks_passed": not failures,
        "failed": failures,
        "meshes": list(entries.values()),
    }
    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(f"wrote {rel(report_path) if report_path.startswith(ROOT) else report_path}")
    print(f"{len(entries) - len(failures)} of {len(entries)} meshes passed both read-back checks")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
