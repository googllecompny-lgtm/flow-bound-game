"""Imports the generated art into Unreal Engine and measures what arrived.

One file, two ways to run it:

1. With ordinary Python (3.9 or newer, with numpy), from the repository root. This is the normal way:

       python tools/unreal/import_art.py --project-dir <an empty folder outside the repository>

   It makes a small content-only project in that folder (no C++, so nothing has to be compiled),
   starts Unreal without a window, lets it run this same file, and prints the result. The engine is
   found through --engine, the variable UE_ROOT, or the usual places. About one minute.
   With --project <file.uproject> the art is imported into an existing project instead. That project
   needs the plugins PythonScriptPlugin, EditorScriptingUtilities and GeometryScripting. Close its
   editor first.

2. Inside Unreal's editor (Tools > Execute Python Script), in a project with those three plugins.

Build the files first: tools/build_art.sh --no-previews

What it does. It imports Art/Export into /Game/Arena/Kit, /Game/VFX/Kit and /Game/Characters/TestMannequin
with the settings that docs/art/technical-art-guide.md prescribes, through Interchange (Unreal's importer
since 5.5; the older FBX factory is not used). It makes one plain parent material and the arena's six
colour instances. Then it reads back every asset and compares it with the files the art scripts wrote:
Art/Arena/arena_kit.json, Art/VFX/reports/*.json and the character's export_manifest.json.

What it writes, in <project>/Saved/ArtImport: result.json (every check, with what was expected and what
was found) and summary.txt. Exit code 0 means every check passed.

What it cannot see: anything that has to be looked at or played. Those checks stay on the lists in
docs/art/vfx-kit.md, docs/art/rig-export-pipeline.md and Art/Arena/README.md.
Never commit the .uasset files it makes; they are rebuilt by running it again.
"""
import argparse
import json
import math
import os
import subprocess
import sys

try:
    import unreal
except ImportError:
    unreal = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXPORT = os.path.join(ROOT, "Art", "Export")
PLUGINS = ("PythonScriptPlugin", "EditorScriptingUtilities", "GeometryScripting")
OUT_VARIABLE = "ART_IMPORT_OUT"

ARENA = "/Game/Arena/Kit"
VFX = "/Game/VFX/Kit"
CHARACTER = "/Game/Characters/TestMannequin"

# Textures that may repeat; everything else in the effects kit is clamped. (across U, along V)
WRAP = {"T_VFX_NoiseSoft_M": (1, 1), "T_VFX_NoiseSharp_M": (1, 1), "T_VFX_NoiseCells_M": (1, 1),
        "T_VFX_NoiseRidged_M": (1, 1), "T_VFX_NoiseStreak_M": (1, 1), "T_VFX_NoisePack_M": (1, 1),
        "T_VFX_ShapeBand_M": (1, 0)}


def read_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return json.load(handle)


# =================================================================================================
# Outside Unreal: make the project, start the editor, show the result
# =================================================================================================

def find_engine(given):
    if given:
        return given
    if os.environ.get("UE_ROOT"):
        return os.environ["UE_ROOT"]
    found = []
    for base in (os.path.join(os.environ.get("ProgramFiles", ""), "Epic Games"),
                 os.path.join(os.path.expanduser("~"), "Epic Games")):
        if os.path.isdir(base):
            found += [os.path.join(base, name) for name in os.listdir(base) if name.startswith("UE_5.")]
    return max(found, key=lambda path: int(path.rsplit(".", 1)[1])) if found else None


def write_expected_corners(path):
    """The effects meshes as the generator describes them, so the editor side needs no numpy."""
    sys.path.insert(0, os.path.join(ROOT, "Art", "VFX"))
    import kit_meshes
    kit = {}
    for name, mesh in kit_meshes.build_all().items():
        corners = []
        for face, uvs, colors in zip(mesh.faces, mesh.uvs, mesh.colors):
            corners += [list(mesh.verts[i]) + list(uv) + [color[0], color[3]]
                        for i, uv, color in zip(face, uvs, colors)]
        kit[name] = corners
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(kit, handle)


def host_main():
    parser = argparse.ArgumentParser(description="Import the generated art into Unreal and measure it.")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--project-dir", help="folder for a new content-only project (outside the repository)")
    where.add_argument("--project", help="an existing .uproject to import into")
    parser.add_argument("--engine", help="the engine's folder, for example C:/Program Files/Epic Games/UE_5.9")
    parser.add_argument("--minutes", type=float, default=15, help="stop Unreal after this long")
    args = parser.parse_args()

    engine = find_engine(args.engine)
    binaries = os.path.join(engine or "", "Engine", "Binaries")
    editor = next((path for path in (os.path.join(binaries, "Win64", "UnrealEditor-Cmd.exe"),
                                     os.path.join(binaries, "Linux", "UnrealEditor-Cmd"),
                                     os.path.join(binaries, "Mac", "UnrealEditor-Cmd")) if os.path.isfile(path)), None)
    if not editor:
        sys.exit("import_art: no Unreal Engine found. Give its folder with --engine, or set UE_ROOT.")
    if not os.path.isdir(EXPORT):
        sys.exit("import_art: Art/Export does not exist. Run tools/build_art.sh --no-previews first.")

    if args.project:
        project = os.path.abspath(args.project)
    else:
        folder = os.path.abspath(args.project_dir)
        if os.path.normcase(folder + os.sep).startswith(os.path.normcase(ROOT + os.sep)):
            sys.exit("import_art: choose a project folder outside the repository.")
        os.makedirs(folder, exist_ok=True)
        project = os.path.join(folder, "ArtImport.uproject")
        if not os.path.exists(project):
            with open(project, "w", encoding="utf-8") as handle:
                json.dump({"FileVersion": 3, "Description": "Content-only project for trying the generated art.",
                           "Plugins": [{"Name": name, "Enabled": True} for name in PLUGINS]}, handle, indent=4)
    out = os.path.join(os.path.dirname(project), "Saved", "ArtImport")
    os.makedirs(out, exist_ok=True)
    result_file = os.path.join(out, "result.json")
    if os.path.exists(result_file):
        os.remove(result_file)
    write_expected_corners(os.path.join(out, "expected_vfx.json"))

    log = os.path.join(out, "editor.log")
    # One string, because Unreal wants the quotes around the value of -script and not around the whole argument.
    command = ('"%s" "%s" -run=pythonscript -script="%s" -unattended -nullrhi -nosound -nosplash -nopause -abslog="%s"'
               % (editor, project, os.path.abspath(__file__).replace(os.sep, "/"), log.replace(os.sep, "/")))
    if os.name != "nt":
        import shlex
        command = shlex.split(command)
    print("import_art: starting %s" % editor)
    try:
        code = subprocess.run(command, env=dict(os.environ, **{OUT_VARIABLE: out}), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=args.minutes * 60).returncode
    except subprocess.TimeoutExpired:
        sys.exit("import_art: Unreal was stopped after %g minutes. Its log: %s" % (args.minutes, log))
    if not os.path.exists(result_file):
        print("import_art: Unreal ended with code %s and wrote no result. Python errors in its log:" % code)
        if os.path.exists(log):
            with open(log, encoding="utf-8", errors="replace") as handle:
                print("".join([line for line in handle if "LogPython: Error" in line][:40]))
        sys.exit("The whole log: %s" % log)
    with open(os.path.join(out, "summary.txt"), encoding="utf-8") as handle:
        print(handle.read())
    print("import_art: result in %s" % out)
    with open(result_file, encoding="utf-8") as handle:
        sys.exit(1 if json.load(handle)["failed"] else 0)


# =================================================================================================
# Inside Unreal
# =================================================================================================

CHECKS = []
FACTS = {}


def check(asset, what, expected, found, ok):
    CHECKS.append({"asset": asset, "check": what, "expected": expected, "found": found, "ok": bool(ok)})


def near(a, b, tolerance):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


def numbers(vector, digits=3):
    return [round(vector.x, digits) + 0.0, round(vector.y, digits) + 0.0, round(vector.z, digits) + 0.0]


def new_pipeline():
    """Interchange's own default pipeline, with what holds for every file of this project."""
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.set_editor_property("use_source_name_for_asset", True)
    common = pipeline.get_editor_property("common_meshes_properties")
    common.set_editor_property("vertex_color_import_option", unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE)
    common.set_editor_property("recompute_normals", False)
    mesh = pipeline.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("build_nanite", False)
    mesh.set_editor_property("generate_lightmap_u_vs", False)
    mesh.set_editor_property("fallback_collision_type", unreal.InterchangeMeshCollision.NONE)
    pipeline.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    return pipeline


def import_file(path, folder, pipeline):
    """Imports one file and returns the new assets."""
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    parameters = unreal.ImportAssetParameters()
    parameters.set_editor_property("is_automated", True)
    parameters.set_editor_property("replace_existing", True)
    parameters.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    result = manager.import_asset(folder, unreal.InterchangeManager.create_source_data(path), parameters)
    assets = result if isinstance(result, (list, unreal.Array)) else (result[-1] if isinstance(result, tuple) else [])
    if not assets:
        name = os.path.splitext(os.path.basename(path))[0]
        asset = unreal.load_asset("%s/%s" % (folder, name))
        assets = [asset] if asset else []
    check(os.path.basename(path), "imports", "at least one asset", [asset.get_name() for asset in assets], assets)
    return list(assets)


def of_class(assets, kind):
    return next((asset for asset in assets if isinstance(asset, kind)), None)


def dynamic_copy(asset):
    """The asset's source geometry as a mesh that Python can read, corner by corner."""
    copy = unreal.DynamicMesh()
    tools = unreal.GeometryScript_AssetUtils
    options, lod = unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD()
    options.set_editor_property("apply_build_settings", False)
    if isinstance(asset, unreal.StaticMesh):
        tools.copy_mesh_from_static_mesh_v2(asset, copy, options, lod)
    else:
        tools.copy_mesh_from_skeletal_mesh(asset, copy, options, lod)
    return copy


def bounds_of(dynamic):
    box = unreal.GeometryScript_MeshQueries.get_mesh_bounding_box(dynamic)
    return numbers(box.min), numbers(box.max)


def corners_of(dynamic):
    """Every triangle corner: position, UV of channel 0, vertex colour (or None)."""
    query = unreal.GeometryScript_MeshQueries
    corners = []
    for triangle in range(query.get_num_triangle_i_ds(dynamic)):
        if not query.is_valid_triangle_id(dynamic, triangle):
            continue
        points = [value for value in query.get_triangle_positions(dynamic, triangle) if isinstance(value, unreal.Vector)]
        uvs = [value for value in query.get_triangle_u_vs(dynamic, 0, triangle) if isinstance(value, unreal.Vector2D)]
        colours = [value for value in query.get_triangle_vertex_colors(dynamic, triangle) if isinstance(value, unreal.LinearColor)]
        for i in range(3):
            corners.append((points[i], uvs[i] if uvs else None, colours[i] if colours else None))
    return corners


def static_mesh_facts(mesh):
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    dynamic = dynamic_copy(mesh)
    low, high = bounds_of(dynamic)
    return dynamic, {
        "min_cm": low, "max_cm": high,
        "triangles": dynamic.get_triangle_count(),
        "uv_channels": editor.get_num_uv_channels(mesh, 0),
        "convex_hulls": editor.get_convex_collision_count(mesh),
        "other_collision_shapes": editor.get_simple_collision_count(mesh),
        "nanite": mesh.get_editor_property("nanite_settings").get_editor_property("enabled"),
        "lightmap_uv_channel": mesh.get_editor_property("light_map_coordinate_index"),
        "lightmap_resolution": mesh.get_editor_property("light_map_resolution"),
        "material_slots": [str(slot.get_editor_property("material_slot_name"))
                           for slot in mesh.get_editor_property("static_materials")],
        "recompute_normals": editor.get_lod_build_settings(mesh, 0).get_editor_property("recompute_normals"),
    }


# ---- arena --------------------------------------------------------------------------------------

def linear_colour(hex_colour):
    def channel(value):
        value /= 255.0
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(*[channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5)], 1.0)


def make_arena_materials(materials):
    """One plain parent (colour and roughness) and an instance per name in the kit table."""
    folder = ARENA + "/Materials"
    tools, edit = unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialEditingLibrary
    parent = unreal.load_asset(folder + "/M_Arena_Greybox")
    if not parent:
        parent = tools.create_asset("M_Arena_Greybox", folder, unreal.Material, unreal.MaterialFactoryNew())
        colour = edit.create_material_expression(parent, unreal.MaterialExpressionVectorParameter, -400, 0)
        colour.set_editor_property("parameter_name", "Color")
        colour.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.5, 1))
        edit.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        rough = edit.create_material_expression(parent, unreal.MaterialExpressionScalarParameter, -400, 250)
        rough.set_editor_property("parameter_name", "Roughness")
        rough.set_editor_property("default_value", 0.85)
        edit.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        edit.recompile_material(parent)
    instances = {}
    for name, row in materials.items():
        instance = unreal.load_asset("%s/%s" % (folder, name))
        if not instance:
            instance = tools.create_asset(name, folder, unreal.MaterialInstanceConstant,
                                          unreal.MaterialInstanceConstantFactoryNew())
        edit.set_material_instance_parent(instance, parent)
        edit.set_material_instance_vector_parameter_value(instance, "Color", linear_colour(row["Colour"]))
        instances[name] = instance
    return instances


def import_arena():
    kit = read_json("Art", "Arena", "arena_kit.json")
    report = read_json("Art", "Export", "Arena", "export_report.json")["Kit"]
    instances = make_arena_materials(kit["Materials"])
    for piece in kit["Pieces"]:
        name = piece["Piece"]
        solid = piece["Collision"] != "None"
        pipeline = new_pipeline()
        pipeline.get_editor_property("mesh_pipeline").set_editor_property("collision", solid)
        mesh = of_class(import_file(os.path.join(EXPORT, "Arena", name + ".fbx"), ARENA, pipeline), unreal.StaticMesh)
        if not mesh:
            check(name, "arrives as a static mesh", "StaticMesh", None, False)
            continue
        dynamic, facts = static_mesh_facts(mesh)
        FACTS[name] = facts
        x, y, z = piece["SizeX"], piece["SizeY"], piece["SizeZ"]
        check(name, "size and pivot (corners of the box, cm)", [[-x / 2, -y / 2, 0], [x / 2, y / 2, z]],
              [facts["min_cm"], facts["max_cm"]],
              near(facts["min_cm"], (-x / 2, -y / 2, 0), 0.05) and near(facts["max_cm"], (x / 2, y / 2, z), 0.05))
        check(name, "triangles", report[name]["Triangles"], facts["triangles"], facts["triangles"] == report[name]["Triangles"])
        check(name, "UV channels", 2, facts["uv_channels"], facts["uv_channels"] == 2)
        hulls = [facts["convex_hulls"], facts["other_collision_shapes"]]
        check(name, "collision: convex hulls, other shapes", [1 if solid else 0, 0], hulls, hulls == [1 if solid else 0, 0])
        check(name, "Nanite off", False, facts["nanite"], not facts["nanite"])
        check(name, "material slot", [piece["Material"]], facts["material_slots"], facts["material_slots"] == [piece["Material"]])
        if solid:
            hull = unreal.DynamicMesh()
            unreal.GeometryScript_Primitives.append_simple_collision_shapes(
                hull, unreal.GeometryScriptPrimitiveOptions(), unreal.Transform(),
                unreal.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh),
                unreal.GeometryScriptSimpleCollisionTriangulationOptions())
            low, high = bounds_of(hull)
            facts["hull_min_cm"], facts["hull_max_cm"] = low, high
            # The pillar's hull is a prism up to 3.4 cm inside the round side (Art/Arena/README.md).
            slack = 3.5 if piece["Shape"] == "Cylinder" else 0.05
            check(name, "collision hull fills the piece's box (cm)", [facts["min_cm"], facts["max_cm"]], [low, high],
                  near(low, facts["min_cm"], slack) and near(high, facts["max_cm"], slack))
        if piece["Shape"] in ("Ramp", "Steps"):
            top = [corner[0].x for corner in corners_of(dynamic) if corner[0].z > z - 0.05]
            check(name, "rises towards +X (mean X of the top edge, cm)", "above 0", round(sum(top) / len(top), 1), sum(top) > 0)
        # What the kit's README asks to set by hand.
        mesh.set_editor_property("light_map_coordinate_index", 1)
        mesh.set_editor_property("light_map_resolution", 64)
        if piece["Material"] in instances:
            mesh.set_material(0, instances[piece["Material"]])


# ---- effects ------------------------------------------------------------------------------------

def to_srgb(value):
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def compare_corners(name, dynamic, expected):
    """Every corner must have the authored UV, fade and grey of a corner at the same place."""
    worst_uv = worst_alpha = grey_plain = grey_display = 0.0
    lost = 0
    for point, uv, colour in corners_of(dynamic):
        here = [row for row in expected
                if abs(row[0] - point.x) < 0.02 and abs(row[1] - point.y) < 0.02 and abs(row[2] - point.z) < 0.02]
        if not here or uv is None or colour is None:
            lost += 1
            continue
        best = min(here, key=lambda row: abs(row[3] - uv.x) + abs(row[4] - uv.y))
        worst_uv = max(worst_uv, abs(best[3] - uv.x), abs(best[4] - uv.y))
        worst_alpha = max(worst_alpha, min(abs(row[6] - colour.a) for row in here))
        # What the graphics card gets is the stored number after Unreal's sRGB step for vertex colours.
        grey_plain = max(grey_plain, min(abs(row[5] - colour.r) for row in here))
        grey_display = max(grey_display, min(abs(row[5] - to_srgb(colour.r)) for row in here))
    check(name, "every corner has a UV and a vertex colour at an authored position", 0, lost, lost == 0)
    check(name, "UV direction and values (largest difference)", "below 0.002", round(worst_uv, 5), worst_uv < 0.002)
    check(name, "vertex-colour alpha, the fade (largest difference)", "below 0.005", round(worst_alpha, 5), worst_alpha < 0.005)
    FACTS[name]["grey_difference_if_read_as_is"] = round(grey_plain, 4)
    FACTS[name]["grey_difference_after_srgb_step"] = round(grey_display, 4)


def import_vfx(out):
    expected_file = os.path.join(out, "expected_vfx.json")
    expected = None
    if os.path.exists(expected_file):
        with open(expected_file, encoding="utf-8") as handle:
            expected = json.load(handle)
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for row in read_json("Art", "VFX", "reports", "meshes.json")["meshes"]:
        name = row["name"]
        pipeline = new_pipeline()
        pipeline.get_editor_property("mesh_pipeline").set_editor_property("collision", False)
        mesh = of_class(import_file(os.path.join(EXPORT, "VFX", name + ".fbx"), VFX + "/Meshes", pipeline), unreal.StaticMesh)
        if not mesh:
            check(name, "arrives as a static mesh", "StaticMesh", None, False)
            continue
        dynamic, facts = static_mesh_facts(mesh)
        FACTS[name] = facts
        check(name, "size and pivot (corners of the box, cm)", [row["bounds_min_cm"], row["bounds_max_cm"]],
              [facts["min_cm"], facts["max_cm"]],
              near(facts["min_cm"], row["bounds_min_cm"], 0.05) and near(facts["max_cm"], row["bounds_max_cm"], 0.05))
        check(name, "triangles", row["triangles"], facts["triangles"], facts["triangles"] == row["triangles"])
        check(name, "UV channels", 1, facts["uv_channels"], facts["uv_channels"] == 1)
        check(name, "has vertex colours", True, editor.has_vertex_colors(mesh), editor.has_vertex_colors(mesh))
        shapes = facts["convex_hulls"] + facts["other_collision_shapes"]
        check(name, "no collision", 0, shapes, shapes == 0)
        check(name, "Nanite off", False, facts["nanite"], not facts["nanite"])
        check(name, "authored normals kept (Recompute Normals off)", False, facts["recompute_normals"], not facts["recompute_normals"])
        if expected:
            compare_corners(name, dynamic, expected[name])

    for row in read_json("Art", "VFX", "reports", "textures.json")["textures"]:
        name = row["name"]
        texture = of_class(import_file(os.path.join(EXPORT, "VFX", name + ".png"), VFX + "/Textures", new_pipeline()), unreal.Texture2D)
        if not texture:
            check(name, "arrives as a texture", "Texture2D", None, False)
            continue
        FACTS[name] = {"srgb_as_imported": texture.get_editor_property("srgb"),
                       "compression_as_imported": str(texture.get_editor_property("compression_settings"))}
        wrap_x, wrap_y = WRAP.get(name, (0, 0))
        modes = {1: unreal.TextureAddress.TA_WRAP, 0: unreal.TextureAddress.TA_CLAMP}
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
        texture.set_editor_property("address_x", modes[wrap_x])
        texture.set_editor_property("address_y", modes[wrap_y])
        size = [texture.blueprint_get_size_x(), texture.blueprint_get_size_y()]
        check(name, "size (pixels)", [row["width"], row["height"]], size, size == [row["width"], row["height"]])
        found = [texture.get_editor_property("srgb"), str(texture.get_editor_property("compression_settings"))]
        check(name, "sRGB off, compression Masks (after this script set them)", [False, "TC_MASKS"], found,
              found[0] is False and "TC_MASKS" in found[1])


# ---- character ----------------------------------------------------------------------------------

def turned(angle, axis_from, axis_to):
    """The direction angle degrees away from axis_from, towards axis_to."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [c * a + s * b for a, b in zip(axis_from, axis_to)]


LEFT, FRONT, UP = (1, 0, 0), (0, 1, 0), (0, 0, 1)   # the character's own directions in its mesh asset
RIGHT, DOWN = (-1, 0, 0), (0, 0, -1)
BACK = (0, -1, 0)
# The peaks of the limb sweep: frame, name, and (bone, a direction at rest, where that direction must point).
SWEEP = [
    (10, "ArmsForward", [("upperarm_l", LEFT, FRONT), ("upperarm_r", RIGHT, FRONT)]),
    (30, "ElbowsBend", [("upperarm_l", LEFT, LEFT), ("lowerarm_l", LEFT, FRONT), ("lowerarm_r", RIGHT, FRONT)]),
    (50, "ArmsUp", [("upperarm_l", LEFT, UP), ("upperarm_r", RIGHT, UP)]),
    (70, "ForearmTwist", [("lowerarm_l", DOWN, FRONT), ("lowerarm_r", DOWN, FRONT), ("lowerarm_l", LEFT, LEFT)]),
    (90, "WristsUp", [("hand_l", LEFT, turned(45, LEFT, UP)), ("hand_r", RIGHT, turned(45, RIGHT, UP))]),
    (110, "Shrug", [("clavicle_l", LEFT, turned(20, LEFT, UP)), ("clavicle_r", RIGHT, turned(20, RIGHT, UP))]),
    (130, "LeftKneeLift", [("thigh_l", DOWN, FRONT), ("calf_l", DOWN, DOWN), ("thigh_r", DOWN, DOWN)]),
    (150, "RightKneeLift", [("thigh_r", DOWN, FRONT), ("calf_r", DOWN, DOWN), ("thigh_l", DOWN, DOWN)]),
    (170, "ToesUp", [("foot_l", FRONT, turned(30, FRONT, UP)), ("ball_l", FRONT, turned(60, FRONT, UP)),
                     ("ball_r", FRONT, turned(60, FRONT, UP))]),
    (190, "SpineTwist", [("spine_03", FRONT, LEFT), ("upperarm_l", LEFT, BACK)]),
    (210, "SpineBow", [("spine_03", UP, turned(60, UP, FRONT))]),
    (230, "HeadTurn", [("head", FRONT, turned(80, FRONT, LEFT)), ("spine_03", FRONT, FRONT)]),
]


def import_character():
    folder = os.path.join(EXPORT, "Characters", "TestMannequin")
    manifest = read_json("Art", "Export", "Characters", "TestMannequin", "export_manifest.json")
    poses = unreal.AnimPoseExtensions
    world = unreal.AnimPoseSpaces.WORLD

    def expected_head(point):               # Blender (x, y, z) cm arrives as (x, -y, z)
        return [point[0], -point[1], point[2]]

    assets = import_file(os.path.join(folder, manifest["mesh"]["file"]), CHARACTER, new_pipeline())
    mesh = of_class(assets, unreal.SkeletalMesh)
    if not mesh:
        check("SK_TestMannequin", "arrives as a skeletal mesh", "SkeletalMesh", None, False)
        return
    skeleton = mesh.get_editor_property("skeleton")
    wanted = CHARACTER + "/SKEL_TestMannequin"
    if skeleton.get_path_name().split(".")[0] != wanted and not unreal.EditorAssetLibrary.does_asset_exist(wanted):
        FACTS["skeleton_name_as_imported"] = skeleton.get_name()
        unreal.EditorAssetLibrary.rename_loaded_asset(skeleton, wanted)

    name = "SK_TestMannequin"
    reference = poses.get_reference_pose(skeleton)
    bones = [str(bone) for bone in poses.get_bone_names(reference)]
    authored = [bone["name"] for bone in manifest["bones"]]
    check(name, "bones", len(authored), len(bones), len(bones) == len(authored))
    check(name, "bone names (no Armature, no _end bones)", sorted(authored), sorted(bones), sorted(bones) == sorted(authored))
    root = poses.get_bone_pose(reference, "root", world)
    turn = root.rotation.rotator()
    FACTS[name] = {"root_scale": numbers(root.scale3d, 6), "root_rotation": [round(turn.roll, 3), round(turn.pitch, 3), round(turn.yaw, 3)],
                   "assets_made": [asset.get_class().get_name() + " " + asset.get_name() for asset in assets]}
    check(name, "root bone's scale", [1, 1, 1], numbers(root.scale3d, 6), near(numbers(root.scale3d, 6), (1, 1, 1), 1e-4))
    worst = max(math.dist(numbers(poses.get_bone_pose(reference, bone, world).translation, 4), expected_head(point))
                for bone, point in manifest["rest_heads_cm"].items() if bone in bones)
    check(name, "bones rest where Blender had them (largest distance, cm)", "below 0.05", round(worst, 4), worst < 0.05)

    dynamic = dynamic_copy(mesh)
    low, high = bounds_of(dynamic)
    want_low = [manifest["mesh"]["bounds_min_cm"][0], -manifest["mesh"]["bounds_max_cm"][1], manifest["mesh"]["bounds_min_cm"][2]]
    want_high = [manifest["mesh"]["bounds_max_cm"][0], -manifest["mesh"]["bounds_min_cm"][1], manifest["mesh"]["bounds_max_cm"][2]]
    check(name, "size: 180 tall, feet at 0, front towards +Y (corners of the box, cm)", [want_low, want_high], [low, high],
          near(low, want_low, 0.05) and near(high, want_high, 0.05))
    triangles = dynamic.get_triangle_count()
    check(name, "triangles", manifest["mesh"]["triangles"], triangles, triangles == manifest["mesh"]["triangles"])
    slots = [str(slot.get_editor_property("material_slot_name")) for slot in mesh.get_editor_property("materials")]
    check(name, "material slots", ["M_TestMannequin_" + part for part in ("Body", "Front", "Joint", "Left", "Right")], sorted(slots),
          sorted(slots) == ["M_TestMannequin_" + part for part in ("Body", "Front", "Joint", "Left", "Right")])

    for clip in manifest["animations"]:
        name = clip["action"]
        pipeline = new_pipeline()
        pipeline.get_editor_property("mesh_pipeline").set_editor_property("import_static_meshes", False)
        shared = pipeline.get_editor_property("common_skeletal_meshes_and_animations_properties")
        shared.set_editor_property("skeleton", skeleton)
        shared.set_editor_property("import_only_animations", True)
        animation = of_class(import_file(os.path.join(folder, clip["file"]), CHARACTER, pipeline), unreal.AnimSequence)
        if not animation:
            check(name, "arrives as an animation", "AnimSequence", None, False)
            continue
        library = unreal.AnimationLibrary
        length, frames = library.get_sequence_length(animation), library.get_num_frames(animation)
        rate = frames / length if length else 0
        FACTS[name] = {"length_s": round(length, 4), "frames": frames, "frames_per_second": round(rate, 3)}
        check(name, "length (seconds)", clip["duration_s"], round(length, 4), abs(length - clip["duration_s"]) < 0.001)
        check(name, "frames per second", manifest["frame_rate"], round(rate, 3), abs(rate - manifest["frame_rate"]) < 0.01)
        check(name, "plays on the imported skeleton", skeleton.get_name(), animation.get_editor_property("skeleton").get_name(),
              animation.get_editor_property("skeleton") == skeleton)
        options = unreal.AnimPoseEvaluationOptions()
        options.set_editor_property("optional_skeletal_mesh", mesh)

        def pose_at(frame):
            return poses.get_anim_pose_at_time(animation, frame / manifest["frame_rate"], options)

        worst = 0.0
        for frame, heads in clip["sample_heads_cm"].items():
            pose = pose_at(int(frame))
            worst = max([worst] + [math.dist(numbers(poses.get_bone_pose(pose, bone, world).translation, 4), expected_head(point))
                                   for bone, point in heads.items()])
        check(name, "bones at the first, middle and last frame (largest distance, cm)", "below 0.1", round(worst, 4), worst < 0.1)
        travel = [end - start for start, end in zip(numbers(poses.get_bone_pose(pose_at(0), "root", world).translation),
                                                    numbers(poses.get_bone_pose(pose_at(clip["frame_end"]), "root", world).translation))]
        check(name, "root travel over the clip (cm, straight ahead is +Y)", [0, clip["root_travel_cm"], 0],
              [round(value, 3) for value in travel], near(travel, (0, clip["root_travel_cm"], 0), 0.1))
        if clip["root_travel_cm"]:
            animation.set_editor_property("enable_root_motion", True)
        if name.endswith("_LimbSweep"):
            for frame, beat, rows in SWEEP:
                pose, worst, at = pose_at(frame), 0.0, ""
                for bone, before, after in rows:
                    rest = poses.get_bone_pose(reference, bone, world).rotation
                    now = poses.get_bone_pose(pose, bone, world).rotation
                    local = rest.unrotate_vector(unreal.Vector(*before))
                    there = numbers(now.rotate_vector(local), 6)
                    cosine = max(-1.0, min(1.0, sum(a * b for a, b in zip(there, after))))
                    angle = math.degrees(math.acos(cosine))
                    if angle >= worst:
                        worst, at = angle, bone
                check(name, "beat %s, frame %d (largest error, degrees)" % (beat, frame), "below 1",
                      "%.2f at %s" % (worst, at), worst < 1.0)


def editor_main():
    out = os.environ.get(OUT_VARIABLE) or os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ArtImport")
    os.makedirs(out, exist_ok=True)
    problems = []
    for label, step in (("arena", import_arena), ("effects", lambda: import_vfx(out)), ("character", import_character)):
        try:
            step()
        except Exception:                       # the other parts are still worth measuring
            import traceback
            problems.append("%s stopped: %s" % (label, traceback.format_exc()))
            check(label, "the script ran to its end", True, traceback.format_exc().strip().splitlines()[-1], False)
    unreal.EditorAssetLibrary.save_directory("/Game", only_if_is_dirty=False, recursive=True)

    failed = [row for row in CHECKS if not row["ok"]]
    result = {"engine": unreal.SystemLibrary.get_engine_version(), "importer": "Interchange", "checks": len(CHECKS),
              "failed": len(failed), "problems": problems, "results": CHECKS, "facts": FACTS}
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=1)
    kinds = {}
    for row in CHECKS:
        kind = kinds.setdefault(row["check"].split(" (")[0].split(", frame")[0], [0, 0])
        kind[0] += 1
        kind[1] += row["ok"]
    lines = ["Art import into Unreal Engine %s through Interchange" % result["engine"],
             "%d checks, %d passed, %d failed" % (len(CHECKS), len(CHECKS) - len(failed), len(failed)), ""]
    lines += ["  %3d of %3d  %s" % (good, total, kind) for kind, (total, good) in kinds.items()]
    lines += ["", "Failed:"] if failed else []
    lines += ["  %s: %s\n      expected %s\n      found    %s" % (row["asset"], row["check"], row["expected"], row["found"]) for row in failed]
    lines += ["", "Python errors:"] + problems if problems else []
    with open(os.path.join(out, "summary.txt"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    for line in lines:
        unreal.log(line)


if unreal is None:
    if __name__ == "__main__":
        host_main()
else:
    editor_main()
