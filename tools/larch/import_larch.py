"""Imports the game's art into Game/Larch, from the manifests the art scripts write.

Normal use, through the one tool for everything:   tools\\larch\\larch.ps1 import
By hand, with ordinary Python from the repository:  python tools/larch/import_larch.py [--only textures,...]

One file, two lives. Outside Unreal it prepares the plain data files, starts the editor without a window
and lets it run this same file, then prints what happened. Inside the editor it
  1. makes the parent materials in /Game/Larch/Masters (listed under "Parent materials" below),
  2. imports textures, makes the material instances, imports meshes, fighters, clips and sounds,
  3. checks each against its manifest (docs/game/ASSET-CONTRACT.md),
and writes Game/Larch/Saved/LarchImport/result.json and summary.txt.

A file that has not changed since the last import is skipped (--force imports everything).
The .uasset files are not stored in Git; running this again makes them again.
"""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import zlib

try:
    import unreal
except ImportError:
    unreal = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJECT = os.path.join(ROOT, "Game", "Larch", "Larch.uproject")
DATA = os.path.join(ROOT, "Game", "Larch", "Content", "Data")
OUT = os.path.join(ROOT, "Game", "Larch", "Saved", "LarchImport")
EXPORT = os.path.join(ROOT, "Art", "Export")
MASTERS = "/Game/Larch/Masters"
STEPS = ("masters", "textures", "materials", "meshes", "fighters", "animations", "effects", "sounds")
TRACKS = {"World": "/Game/Larch/World", "Fighter": "/Game/Larch/Fighter"}


def read_json(path, otherwise=None):
    if not os.path.exists(path):
        return otherwise
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


# =================================================================================================
# Outside Unreal
# =================================================================================================

def find_editor(given):
    folders = [given, os.environ.get("UE_ROOT")]
    for base in (os.environ.get("ProgramFiles", ""), os.path.expanduser("~")):
        base = os.path.join(base, "Epic Games")
        if os.path.isdir(base):
            folders += [os.path.join(base, name) for name in sorted(os.listdir(base), reverse=True) if name.startswith("UE_5.")]
    for folder in folders:
        for parts in (("Win64", "UnrealEditor-Cmd.exe"), ("Linux", "UnrealEditor-Cmd"), ("Mac", "UnrealEditor-Cmd")):
            path = os.path.join(folder or "", "Engine", "Binaries", *parts)
            if folder and os.path.isfile(path):
                return path
    return None


def copy_yard():
    """The layout the art side wrote, with every mesh's size added, to where the game reads it."""
    yard = read_json(os.path.join(EXPORT, "Larch", "World", "yard.json"))
    manifest = read_json(os.path.join(EXPORT, "Larch", "World", "manifest.json"))
    if not yard or not manifest:
        return "The world has not been built yet (Art/Export/Larch/World); the game keeps its bare yard."
    sizes = {mesh["name"]: mesh.get("size_cm") for mesh in manifest.get("static_meshes", [])}
    unknown = set()
    for row in yard["Placements"]:
        if sizes.get(row["Mesh"]):
            row["Size"] = [round(float(value), 2) for value in sizes[row["Mesh"]]]
        else:
            unknown.add(row["Mesh"])
    target = os.path.join(DATA, "Yard_01.json")
    text = json.dumps(yard, separators=(",", ":")).replace('{"Mesh"', '\n{"Mesh"') + "\n"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    note = "Yard: %d placements copied to Content/Data/Yard_01.json." % len(yard["Placements"])
    return note + (" Not in the manifest: %s." % ", ".join(sorted(unknown)) if unknown else "")


def write_png(path, width, height, pixel):
    """A tiny picture without any library. pixel(x, y) gives (r, g, b)."""
    rows = b"".join(b"\0" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


# What the instances may set on each parent. make_masters() builds exactly these; check_manifest() compares.
COMMON = ({"BaseColor", "Normal", "ORM"}, {"Tiling", "NormalStrength", "RoughnessScale"}, {"Tint"})
MASTER_INPUTS = {
    "Surface": COMMON, "Cloth": COMMON, "Hair": COMMON,
    "Ground": (COMMON[0] | {"Macro", "Height"}, COMMON[1] | {"MacroTiling", "MacroStrength", "HeightCm"}, COMMON[2]),
    "Skin": (COMMON[0], COMMON[1] | {"Subsurface"}, COMMON[2]),
    "Eye": (COMMON[0], COMMON[1] | {"Wet"}, COMMON[2]),
    "Piece": (COMMON[0] | {"Emissive"}, COMMON[1] | {"Glow"}, COMMON[2] | {"GlowColor"}),
}


def check_manifest(track):
    """Everything that can be seen to be wrong before Unreal starts. Returns a list of sentences."""
    folder = os.path.join(EXPORT, "Larch", track)
    manifest = read_json(os.path.join(folder, "manifest.json"))
    if not manifest:
        return ["%s: no manifest yet" % track]
    wrong = []
    for kind in ("textures", "static_meshes", "skeletal_meshes", "animations"):
        names = [row["name"] for row in manifest.get(kind, [])]
        wrong += ["%s: %s twice in %s" % (track, name, kind) for name in sorted(set(names)) if names.count(name) > 1]
        for row in manifest.get(kind, []):
            if not os.path.exists(os.path.join(folder, row["file"])):
                wrong.append("%s: %s is missing" % (track, row["file"]))
            if os.path.splitext(os.path.basename(row["file"]))[0] != row["name"]:
                wrong.append("%s: %s has another name than its file" % (track, row["name"]))
    textures = {row["name"]: row["kind"] for row in manifest.get("textures", [])}
    materials = {row["name"] for row in manifest.get("materials", [])}
    kinds = {"BaseColor": ("color",), "Normal": ("normal",), "ORM": ("orm",), "Emissive": ("mask", "emissive"), "Macro": ("mask",), "Height": ("mask",)}
    for row in manifest.get("materials", []):
        allowed = MASTER_INPUTS.get(row["master"])
        if not allowed:
            wrong.append("%s: %s wants the unknown parent %s" % (track, row["name"], row["master"]))
            continue
        for index, part in enumerate(("textures", "scalars", "vectors")):
            wrong += ["%s: %s sets %s, which %s does not have" % (track, row["name"], slot, row["master"]) for slot in row.get(part, {}) if slot not in allowed[index]]
        for slot, name in row.get("textures", {}).items():
            if name not in textures:
                wrong.append("%s: %s uses %s, which is not in the list" % (track, row["name"], name))
            elif slot in kinds and textures[name] not in kinds[slot]:
                wrong.append("%s: %s has %s, a %s texture, as %s" % (track, row["name"], name, textures[name], slot))
    for row in manifest.get("static_meshes", []) + manifest.get("skeletal_meshes", []):
        wrong += ["%s: %s has the slot %s, and there is no such material" % (track, row["name"], slot) for slot in row.get("slots", []) if slot not in materials]
    return wrong


def write_defaults():
    """What a parent material shows before an instance gives it a texture. Each has the kind its slot expects."""
    folder = os.path.join(OUT, "defaults")
    os.makedirs(folder, exist_ok=True)
    write_png(os.path.join(folder, "T_Default_D.png"), 16, 16, lambda x, y: (150, 140, 128))
    write_png(os.path.join(folder, "T_Default_N.png"), 16, 16, lambda x, y: (128, 128, 255))
    write_png(os.path.join(folder, "T_Default_ORM.png"), 16, 16, lambda x, y: (255, 190, 0))
    write_png(os.path.join(folder, "T_Default_H.png"), 16, 16, lambda x, y: (128, 128, 128))
    write_png(os.path.join(folder, "T_Default_M.png"), 64, 64, lambda x, y: (((x * 37 + y * 71) ^ (x * y)) % 256,) * 3)


def host_main():
    parser = argparse.ArgumentParser(description="Import the game's art into Game/Larch.")
    parser.add_argument("--engine", help="the engine's folder, for example C:/Program Files/Epic Games/UE_5.9")
    parser.add_argument("--only", help="some of: %s" % ", ".join(STEPS))
    parser.add_argument("--force", action="store_true", help="import files again that have not changed")
    parser.add_argument("--minutes", type=float, default=90, help="stop Unreal after this long")
    parser.add_argument("--data-only", action="store_true", help="copy the plain data files and stop")
    args = parser.parse_args()

    os.makedirs(OUT, exist_ok=True)
    print("import_larch: " + copy_yard())
    wrong = [line for track in TRACKS for line in check_manifest(track)]
    print("import_larch: " + ("\n  ".join(["the lists of the art have %d mistakes:" % len(wrong)] + wrong) if wrong else "the lists of the art are complete and fit the materials."))
    if args.data_only:
        sys.exit(1 if wrong else 0)
    editor = find_editor(args.engine)
    if not editor:
        sys.exit("import_larch: no Unreal Engine found. Give its folder with --engine, or set UE_ROOT.")
    write_defaults()
    only = args.only.split(",") if args.only else list(STEPS)
    bad = [step for step in only if step not in STEPS]
    if bad:
        sys.exit("import_larch: unknown step %s. The steps are: %s" % (", ".join(bad), ", ".join(STEPS)))
    with open(os.path.join(OUT, "job.json"), "w", encoding="utf-8") as handle:
        json.dump({"only": only, "force": args.force}, handle)
    result = os.path.join(OUT, "result.json")
    if os.path.exists(result):
        os.remove(result)
    log = os.path.join(OUT, "editor.log")
    # -AllowCommandletRendering and not -nullrhi: without a graphics device Unreal refuses to compile materials.
    # One string, because Unreal wants the quotes round the value of -script and not round the whole argument.
    command = '"%s" "%s" -run=pythonscript -script="%s" -unattended -AllowCommandletRendering -nosound -nosplash -nopause -abslog="%s"' % (
        editor, PROJECT, os.path.abspath(__file__).replace(os.sep, "/"), log.replace(os.sep, "/"))
    if os.name != "nt":
        import shlex
        command = shlex.split(command)
    print("import_larch: Unreal is importing. The first time takes a while (large textures).")
    try:
        code = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=args.minutes * 60).returncode
    except subprocess.TimeoutExpired:
        sys.exit("import_larch: Unreal was stopped after %g minutes. Its log: %s" % (args.minutes, log))
    if not os.path.exists(result):
        print("import_larch: Unreal ended with code %s and wrote no result. Errors in its log:" % code)
        if os.path.exists(log):
            with open(log, encoding="utf-8", errors="replace") as handle:
                print("".join([line for line in handle if ": Error:" in line][:40]))
        sys.exit("The whole log: %s" % log)
    with open(os.path.join(OUT, "summary.txt"), encoding="utf-8") as handle:
        print(handle.read())
    sys.exit(1 if read_json(result)["failed"] else 0)


# =================================================================================================
# Inside Unreal: bookkeeping
# =================================================================================================

CHECKS = []
SEEN = {}
JOB = {"only": list(STEPS), "force": False}


def check(asset, what, expected, found, ok):
    CHECKS.append({"asset": asset, "check": what, "expected": str(expected), "found": str(found), "ok": bool(ok)})
    return bool(ok)


def fingerprint(path):
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def is_unchanged(path, asset_path, extra=""):
    """True when this very file was imported before and the asset is still there."""
    mark = fingerprint(path) + extra
    same = not JOB["force"] and SEEN.get(asset_path) == mark and unreal.EditorAssetLibrary.does_asset_exist(asset_path)
    SEEN[asset_path] = mark
    return same


def new_pipeline():
    """Interchange's own pipeline, with what holds for every file of this project."""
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
    name = os.path.splitext(os.path.basename(path))[0]
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    parameters = unreal.ImportAssetParameters()
    parameters.set_editor_property("is_automated", True)
    parameters.set_editor_property("replace_existing", True)
    parameters.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    manager.import_asset(folder, unreal.InterchangeManager.create_source_data(path), parameters)
    asset = unreal.load_asset("%s/%s" % (folder, name))
    check(name, "imports", "an asset of that name", asset.get_class().get_name() if asset else None, asset)
    return asset


# =================================================================================================
# Inside Unreal: parent materials
# =================================================================================================

class Graph(object):
    """Builds a material node by node. Everything is wired by name and every wire is checked."""

    def __init__(self, name):
        self.name = name
        path = "%s/%s" % (MASTERS, name)
        self.edit = unreal.MaterialEditingLibrary
        self.material = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
        if not self.material:
            self.material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
        self.edit.delete_all_material_expressions(self.material)
        self.row = 0

    def set(self, **properties):
        for key, value in properties.items():
            self.material.set_editor_property(key, value)

    def use_for(self, *usages):
        for usage in usages:
            self.edit.set_base_material_usage(self.material, usage, True)

    def node(self, kind, **properties):
        self.row += 1
        made = self.edit.create_material_expression(self.material, kind, -1800 + 200 * (self.row % 8), 160 * (self.row // 8))
        for key, value in properties.items():
            made.set_editor_property(key, value)
        return made

    def wire(self, source, target, pin):
        """source: a node, or (node, "output name")."""
        node, output = source if isinstance(source, tuple) else (source, "")
        if not self.edit.connect_material_expressions(node, output, target, pin):
            check(self.name, "wire %s to %s.%s" % (output or "out", target.get_class().get_name(), pin), True, False, False)
        return target

    def out(self, source, prop):
        node, output = source if isinstance(source, tuple) else (source, "")
        if not self.edit.connect_material_property(node, output, prop):
            check(self.name, "wire to %s" % prop, True, False, False)

    # small words for sums
    def two(self, kind, a, b):
        made = self.node(kind)
        for pin, value, constant in (("A", a, "const_a"), ("B", b, "const_b")):
            if isinstance(value, (int, float)):
                made.set_editor_property(constant, float(value))
            else:
                self.wire(value, made, pin)
        return made

    def times(self, a, b): return self.two(unreal.MaterialExpressionMultiply, a, b)
    def plus(self, a, b): return self.two(unreal.MaterialExpressionAdd, a, b)
    def minus(self, a, b): return self.two(unreal.MaterialExpressionSubtract, a, b)

    def one(self, kind, source):
        return self.wire(source, self.node(kind), "Input")

    def saturate(self, source): return self.one(unreal.MaterialExpressionSaturate, source)
    def inverse(self, source): return self.one(unreal.MaterialExpressionOneMinus, source)

    def mix(self, a, b, alpha):
        made = self.node(unreal.MaterialExpressionLinearInterpolate)
        for pin, value, constant in (("A", a, "const_a"), ("B", b, "const_b"), ("Alpha", alpha, "const_alpha")):
            if isinstance(value, (int, float)):
                made.set_editor_property(constant, float(value))
            else:
                self.wire(value, made, pin)
        return made

    def join(self, a, b):
        made = self.node(unreal.MaterialExpressionAppendVector)
        self.wire(a, made, "A")
        return self.wire(b, made, "B")

    def pick(self, source, channels):
        made = self.node(unreal.MaterialExpressionComponentMask, **{c: c in channels for c in "rgba"})
        return self.wire(source, made, "Input")

    def number(self, name, value): return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(value))
    def colour(self, name, r, g, b, a=1.0): return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(r, g, b, a))
    def constant(self, value): return self.node(unreal.MaterialExpressionConstant, r=float(value))
    def uv(self, tiling=1.0): return self.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=float(tiling), v_tiling=float(tiling))

    def picture(self, name, default, sampler, uv=None):
        made = self.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name)
        made.set_editor_property("texture", unreal.load_asset("%s/%s" % (MASTERS, default)))
        made.set_editor_property("sampler_type", sampler)
        # Shared samplers: a material may read more than sixteen textures this way.
        made.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if uv is not None:
            self.wire(uv, made, "Coordinates")
        return made

    def finish(self):
        problems = self.edit.recompile_material(self.material) or []
        check(self.name, "compiles", "no errors", "; ".join(problems) or "no errors", not problems)
        unreal.EditorAssetLibrary.save_loaded_asset(self.material)


def make_masters():
    folder = os.path.join(OUT, "defaults")
    for name, kind in (("T_Default_D", "color"), ("T_Default_N", "normal"), ("T_Default_ORM", "orm"), ("T_Default_M", "mask"), ("T_Default_H", "mask")):
        path = os.path.join(folder, name + ".png")
        if not is_unchanged(path, "%s/%s" % (MASTERS, name)):
            set_texture(import_file(path, MASTERS, new_pipeline()), kind)

    sampler, prop, usage = unreal.MaterialSamplerType, unreal.MaterialProperty, unreal.MaterialUsage
    colour_map, normal_map, mask_map = sampler.SAMPLERTYPE_COLOR, sampler.SAMPLERTYPE_NORMAL, sampler.SAMPLERTYPE_MASKS

    def surface(name, two_sided=False, macro=False, skin=False, hair=False, piece=False, eye=False, skeletal=False):
        """Colour, normal and packed occlusion, roughness, metallic, plus what the kind of thing needs."""
        g = Graph(name)
        g.set(two_sided=two_sided)
        uv = g.times(g.uv(), g.number("Tiling", 1))
        if macro:
            # Parallax: the cracks lie deeper than the plates, seen from the side. Flat without a height map.
            height = g.picture("Height", "T_Default_H", mask_map, uv)
            sunk = g.node(unreal.MaterialExpressionBumpOffset, reference_plane=0.8)
            ratio = g.times(g.times(g.number("HeightCm", 0), g.number("Tiling", 1)), 0.01) # as a part of the picture's width
            for source, pin in ((uv, "Coordinate"), ((height, "R"), "Height"), (ratio, "HeightRatioInput")):
                g.wire(source, sunk, pin)
            uv = sunk
        base = g.picture("BaseColor", "T_Default_D", colour_map, uv)
        orm = g.picture("ORM", "T_Default_ORM", mask_map, uv)
        normal = g.picture("Normal", "T_Default_N", normal_map, uv)
        tint = g.colour("Tint", 1, 1, 1)
        shade = g.times((base, "RGB"), (tint, "RGB"))
        rough = g.times((orm, "G"), g.number("RoughnessScale", 1))
        if macro:
            # Large soft variation over the ground, so that its repeat disappears. The same sums as in the artist's
            # own pictures (Art/Larch/World/preview.py). Red: lighter or darker, green: loose dust, blue: warmer or cooler.
            large = g.picture("Macro", "T_Default_H", mask_map, g.times(g.uv(), g.number("MacroTiling", 0.03)))
            strength = g.number("MacroStrength", 1)
            level = g.plus(g.times(g.times(g.minus((large, "R"), 0.5), 0.9), strength), 1.0)
            warm = g.times(g.times(g.minus((large, "B"), 0.5), 0.22), strength)
            shade = g.times(shade, g.join(g.join(g.plus(level, warm), level), g.minus(level, warm)))
            loose = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.485, 0.397, 0.275, 1.0))
            shade = g.mix(shade, loose, g.saturate(g.times(g.times((large, "G"), 0.38), strength)))
        g.out(shade, prop.MP_BASE_COLOR)
        g.out(g.saturate(rough), prop.MP_ROUGHNESS)
        g.out((orm, "B"), prop.MP_METALLIC)
        g.out((orm, "R"), prop.MP_AMBIENT_OCCLUSION)
        strength = g.number("NormalStrength", 1)
        slope = g.times(g.pick((normal, "RGB"), "rg"), strength)
        g.out(g.join(slope, g.pick((normal, "RGB"), "b")), prop.MP_NORMAL)
        if skin:
            g.set(shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
            g.out(g.number("Subsurface", 0.75), prop.MP_OPACITY)
        if hair:
            g.set(blend_mode=unreal.BlendMode.BLEND_MASKED)
            g.out((base, "A"), prop.MP_OPACITY_MASK)
        if eye:
            g.out(g.number("Wet", 0.6), prop.MP_SPECULAR)
        if piece:
            glow = g.picture("Emissive", "T_Default_M", mask_map, uv)
            hot = g.times(g.times((glow, "R"), (g.colour("GlowColor", 1, 0.45, 0.12), "RGB")), g.times(g.number("Glow", 1), 6))
            g.out(hot, prop.MP_EMISSIVE_COLOR)
        kinds = [usage.MATUSAGE_NANITE, usage.MATUSAGE_INSTANCED_STATIC_MESHES]
        if skeletal:
            kinds.append(usage.MATUSAGE_SKELETAL_MESH)
        g.use_for(*kinds)
        g.finish()

    surface("M_Larch_Surface", skeletal=True)
    surface("M_Larch_Ground", macro=True)
    surface("M_Larch_Cloth", two_sided=True, skeletal=True)
    surface("M_Larch_Skin", skin=True, skeletal=True)
    surface("M_Larch_Hair", two_sided=True, hair=True, skeletal=True)
    surface("M_Larch_Eye", eye=True, skeletal=True)
    surface("M_Larch_Piece", piece=True)

    # Effects: solid shapes worn away by a noise that slides over them (docs/art/vfx-kit.md, "One master material").
    g = Graph("M_Larch_Fx")
    g.set(shading_model=unreal.MaterialShadingModel.MSM_UNLIT, blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True)
    pan = g.node(unreal.MaterialExpressionPanner, speed_x=-1.4, speed_y=0.0)
    g.wire(g.uv(), pan, "Coordinate")
    noise = g.picture("Noise", "T_Default_M", mask_map, pan)
    fade = g.inverse((g.node(unreal.MaterialExpressionVertexColor), "A"))
    threshold = g.times(g.plus(g.number("Erosion", 0), fade), 1.02)
    kept = g.minus((noise, "R"), threshold)
    g.out(g.plus(kept, 0.3333), prop.MP_OPACITY_MASK)
    rim = g.saturate(g.minus(1.0, g.times(kept, 9)))
    light = g.times((g.colour("Color", 1, 0.7, 0.35), "RGB"), g.number("Glow", 4))
    g.out(g.times(light, g.plus(1.0, g.times(rim, 1.6))), prop.MP_EMISSIVE_COLOR)
    g.use_for(usage.MATUSAGE_INSTANCED_STATIC_MESHES)
    g.finish()

    # Marks: a bright edge and a thin body one can see through, so that a line does not hide the fighter behind it.
    # Fades away close to the camera. A dark rim makes it read on pale clay and on dark cloth alike.
    g = Graph("M_Larch_Mark")
    g.set(shading_model=unreal.MaterialShadingModel.MSM_UNLIT, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=False)
    centred = g.one(unreal.MaterialExpressionAbs, g.minus(g.uv(), 0.5))
    reach = g.two(unreal.MaterialExpressionMax, g.pick(centred, "r"), g.pick(centred, "g"))
    rim = g.saturate(g.times(g.minus(reach, 0.47), 60))
    line = g.saturate(g.times(g.minus(reach, 0.36), 14))
    strength = g.number("Glow", 1)
    body = g.plus(g.times((g.colour("Color", 0.66, 0.06, 0.004), "RGB"), 1.5), g.times((g.colour("GlowColor", 1, 0.45, 0.12), "RGB"), g.times(strength, 0.8)))
    g.out(g.times(body, g.mix(1.0, 0.05, rim)), prop.MP_EMISSIVE_COLOR)
    near = g.saturate(g.times(g.minus(g.node(unreal.MaterialExpressionPixelDepth), 140.0), 0.006))
    g.out(g.times(g.mix(g.number("Body", 0.34), 0.95, line), near), prop.MP_OPACITY)
    g.use_for(usage.MATUSAGE_INSTANCED_STATIC_MESHES)
    g.finish()


# =================================================================================================
# Inside Unreal: everything that has a manifest
# =================================================================================================

def set_texture(texture, kind):
    if not texture:
        return
    compression = unreal.TextureCompressionSettings
    values = {"color": (True, compression.TC_DEFAULT), "emissive": (False, compression.TC_MASKS), "normal": (False, compression.TC_NORMALMAP),
              "orm": (False, compression.TC_MASKS), "mask": (False, compression.TC_MASKS)}[kind]
    texture.set_editor_property("srgb", values[0])
    texture.set_editor_property("compression_settings", values[1])
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if kind == "normal" else unreal.TextureGroup.TEXTUREGROUP_WORLD)
    unreal.EditorAssetLibrary.save_loaded_asset(texture)


def import_textures(track, folder, manifest):
    for row in manifest.get("textures", []):
        path = os.path.join(EXPORT, "Larch", track, row["file"])
        target = "%s/Textures/%s" % (folder, row["name"])
        if not os.path.exists(path):
            check(row["name"], "file is there", path, None, False)
            continue
        if is_unchanged(path, target, row["kind"]):
            continue
        texture = import_file(path, folder + "/Textures", new_pipeline())
        set_texture(texture, row["kind"])
        if texture and row.get("size"):
            check(row["name"], "size", row["size"], texture.blueprint_get_size_x(), texture.blueprint_get_size_x() == row["size"])


def make_instances(track, folder, manifest):
    edit = unreal.MaterialEditingLibrary
    for row in manifest.get("materials", []):
        path = "%s/Materials/%s" % (folder, row["name"])
        instance = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
        if not instance:
            instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(row["name"], folder + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        parent = unreal.load_asset("%s/M_Larch_%s" % (MASTERS, row["master"]))
        if not check(row["name"], "has its parent", row["master"], bool(parent), parent):
            continue
        edit.set_material_instance_parent(instance, parent)
        for slot, name in row.get("textures", {}).items():
            texture = unreal.load_asset("%s/Textures/%s" % (folder, name))
            check(row["name"], "texture %s" % slot, name, bool(texture), texture and edit.set_material_instance_texture_parameter_value(instance, slot, texture))
        for slot, value in row.get("scalars", {}).items():
            edit.set_material_instance_scalar_parameter_value(instance, slot, float(value))
        for slot, value in row.get("vectors", {}).items():
            edit.set_material_instance_vector_parameter_value(instance, slot, unreal.LinearColor(*[float(part) for part in value]))
        edit.update_material_instance(instance)
        unreal.EditorAssetLibrary.save_loaded_asset(instance)


def count_hulls(mesh):
    """Simple collision shapes of a mesh. Read from the mesh itself: the editor's own helper for this
    (StaticMeshEditorSubsystem) does not exist while a script runs without the full editor."""
    body = mesh.get_editor_property("body_setup")
    shapes = body.get_editor_property("agg_geom") if body else None
    return sum(len(shapes.get_editor_property(kind)) for kind in ("convex_elems", "box_elems", "sphere_elems", "sphyl_elems")) if shapes else 0


def import_static_meshes(track, folder, manifest):
    for row in manifest.get("static_meshes", []):
        path = os.path.join(EXPORT, "Larch", track, row["file"])
        target = "%s/Meshes/%s" % (folder, row["name"])
        if not os.path.exists(path):
            check(row["name"], "file is there", path, None, False)
            continue
        if not is_unchanged(path, target, json.dumps([row.get("collision"), row.get("nanite")])):
            pipeline = new_pipeline()
            part = pipeline.get_editor_property("mesh_pipeline")
            part.set_editor_property("collision", row.get("collision") == "hulls")
            part.set_editor_property("build_nanite", bool(row.get("nanite")))
            mesh = import_file(path, folder + "/Meshes", pipeline)
            if not mesh:
                continue
            box = mesh.get_bounding_box()
            size = [box.max.x - box.min.x, box.max.y - box.min.y, box.max.z - box.min.z]
            want = row.get("size_cm")
            if want:
                close = all(abs(a - b) <= max(1.0, 0.02 * abs(b)) for a, b in zip(size, want))
                check(row["name"], "size in cm", [round(v, 1) for v in want], [round(v, 1) for v in size], close)
            if row.get("collision") == "hulls":
                hulls = count_hulls(mesh)
                check(row["name"], "has collision hulls", "1 or more", hulls, hulls > 0)
        mesh = unreal.load_asset(target)
        for index, slot in enumerate(mesh.get_editor_property("static_materials") if mesh else []):
            name = str(slot.get_editor_property("material_slot_name"))
            material = unreal.load_asset("%s/Materials/%s" % (folder, name)) if unreal.EditorAssetLibrary.does_asset_exist("%s/Materials/%s" % (folder, name)) else None
            if check(row["name"], "material slot %s" % name, "an instance of that name", bool(material), material):
                mesh.set_material(index, material)
        if mesh:
            unreal.EditorAssetLibrary.save_loaded_asset(mesh)


def import_fighters(track, folder, manifest):
    skeleton = None
    for row in manifest.get("skeletal_meshes", []):
        path = os.path.join(EXPORT, "Larch", track, row["file"])
        target = "%s/Meshes/%s" % (folder, row["name"])
        if not os.path.exists(path):
            check(row["name"], "file is there", path, None, False)
            continue
        if not is_unchanged(path, target):
            pipeline = new_pipeline()
            if skeleton:
                pipeline.get_editor_property("common_skeletal_meshes_and_animations_properties").set_editor_property("skeleton", skeleton)
            pipeline.get_editor_property("mesh_pipeline").set_editor_property("create_physics_asset", False)
            import_file(path, folder + "/Meshes", pipeline)
        mesh = unreal.load_asset(target)
        if not isinstance(mesh, unreal.SkeletalMesh):
            check(row["name"], "is a skeletal mesh", "SkeletalMesh", type(mesh).__name__, False)
            continue
        skeleton = skeleton or mesh.get_editor_property("skeleton")
        check(row["name"], "shares one skeleton", skeleton.get_name(), mesh.get_editor_property("skeleton").get_name(), mesh.get_editor_property("skeleton") == skeleton)
        bones = len(unreal.AnimPoseExtensions.get_bone_names(unreal.AnimPoseExtensions.get_reference_pose(skeleton)))
        check(row["name"], "bones", row.get("bones"), bones, not row.get("bones") or bones == row["bones"])
        slots = list(mesh.get_editor_property("materials"))
        for slot in slots:
            name = str(slot.get_editor_property("material_slot_name"))
            wanted = "%s/Materials/%s" % (folder, name)
            material = unreal.load_asset(wanted) if unreal.EditorAssetLibrary.does_asset_exist(wanted) else None
            if check(row["name"], "material slot %s" % name, "an instance of that name", bool(material), material):
                slot.set_editor_property("material_interface", material)
        mesh.set_editor_property("materials", slots)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)


def import_animations(track, folder, manifest):
    rows = manifest.get("skeletal_meshes", [])
    mesh = unreal.load_asset("%s/Meshes/%s" % (folder, rows[0]["name"])) if rows else None
    if not manifest.get("animations"):
        return
    if not check("animations", "have a fighter to belong to", "a skeletal mesh", bool(mesh), mesh):
        return
    skeleton = mesh.get_editor_property("skeleton")
    for row in manifest["animations"]:
        path = os.path.join(EXPORT, "Larch", track, row["file"])
        target = "%s/Anims/%s" % (folder, row["name"])
        if not os.path.exists(path):
            check(row["name"], "file is there", path, None, False)
            continue
        if is_unchanged(path, target):
            continue
        pipeline = new_pipeline()
        pipeline.get_editor_property("mesh_pipeline").set_editor_property("import_static_meshes", False)
        shared = pipeline.get_editor_property("common_skeletal_meshes_and_animations_properties")
        shared.set_editor_property("skeleton", skeleton)
        shared.set_editor_property("import_only_animations", True)
        clip = import_file(path, folder + "/Anims", pipeline)
        if isinstance(clip, unreal.AnimSequence):
            length = unreal.AnimationLibrary.get_sequence_length(clip)
            check(row["name"], "length in seconds", row["length_s"], round(length, 3), abs(length - row["length_s"]) < 0.04)
            clip.set_editor_property("enable_root_motion", False)
            unreal.EditorAssetLibrary.save_loaded_asset(clip)


def import_effects():
    """The neutral effects kit of docs/art/vfx-kit.md, which the game's bursts are made of."""
    folder = os.path.join(EXPORT, "VFX")
    if not check("effects kit", "has been built", folder, os.path.isdir(folder), os.path.isdir(folder)):
        return
    for name in sorted(os.listdir(folder)):
        path, stem = os.path.join(folder, name), os.path.splitext(name)[0]
        if name.endswith(".fbx") and not is_unchanged(path, "/Game/VFX/Kit/Meshes/" + stem):
            pipeline = new_pipeline()
            pipeline.get_editor_property("mesh_pipeline").set_editor_property("collision", False)
            mesh = import_file(path, "/Game/VFX/Kit/Meshes", pipeline)
            if mesh:
                unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        elif name.endswith(".png") and not is_unchanged(path, "/Game/VFX/Kit/Textures/" + stem):
            set_texture(import_file(path, "/Game/VFX/Kit/Textures", new_pipeline()), "mask")
    # The effects material shows the kit's noise from now on.
    noise = unreal.load_asset("/Game/VFX/Kit/Textures/T_VFX_NoisePack_M")
    master = unreal.load_asset(MASTERS + "/M_Larch_Fx")
    if check("M_Larch_Fx", "gets the kit's noise", "both assets", [bool(noise), bool(master)], noise and master):
        for node in unreal.MaterialEditingLibrary.get_material_expressions(master):
            if isinstance(node, unreal.MaterialExpressionTextureSampleParameter2D):
                node.set_editor_property("texture", noise)
        unreal.MaterialEditingLibrary.recompile_material(master)
        unreal.EditorAssetLibrary.save_loaded_asset(master)


def import_sounds():
    folder = os.path.join(EXPORT, "Larch", "Sound")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        path, stem = os.path.join(folder, name), os.path.splitext(name)[0]
        if name.endswith(".wav") and not is_unchanged(path, "/Game/Larch/Sound/" + stem):
            task = unreal.AssetImportTask()
            for key, value in {"filename": path, "destination_path": "/Game/Larch/Sound", "destination_name": stem, "automated": True, "replace_existing": True, "save": True}.items():
                task.set_editor_property(key, value)
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = unreal.load_asset("/Game/Larch/Sound/" + stem)
            if check(stem, "imports", "SoundWave", type(sound).__name__, isinstance(sound, unreal.SoundWave)) and stem in ("S_Wind", "MU_Menu", "MU_Duel_Low", "MU_Duel_High"):
                sound.set_editor_property("looping", True)
                if stem.startswith("MU_Duel"):
                    # The two layers must start in the same moment. Loaded piece by piece, one could wait for its first piece.
                    sound.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.FORCE_INLINE)
                unreal.EditorAssetLibrary.save_loaded_asset(sound)


def editor_main():
    os.makedirs(OUT, exist_ok=True)
    JOB.update(read_json(os.path.join(OUT, "job.json"), {}))
    seen_file = os.path.join(OUT, "imported.json")
    SEEN.update(read_json(seen_file, {}))
    problems = []

    def each_track(step):
        def run():
            for track, folder in TRACKS.items():
                manifest = read_json(os.path.join(EXPORT, "Larch", track, "manifest.json"))
                if check(track, "has a manifest", "Art/Export/Larch/%s/manifest.json" % track, bool(manifest), manifest):
                    step(track, folder, manifest)
        return run
    work = {"masters": make_masters, "textures": each_track(import_textures), "materials": each_track(make_instances), "meshes": each_track(import_static_meshes),
            "fighters": each_track(import_fighters), "animations": each_track(import_animations), "effects": import_effects, "sounds": import_sounds}
    for step in STEPS:
        if step not in JOB["only"]:
            continue
        unreal.log("import_larch: %s" % step)
        try:
            work[step]()
        except Exception:                       # the other steps are still worth doing
            import traceback
            problems.append("%s stopped: %s" % (step, traceback.format_exc()))
            check(step, "ran to its end", True, traceback.format_exc().strip().splitlines()[-1], False)
        with open(seen_file, "w", encoding="utf-8") as handle:
            json.dump(SEEN, handle, indent=1)
    unreal.EditorAssetLibrary.save_directory("/Game", only_if_is_dirty=True, recursive=True)

    failed = [row for row in CHECKS if not row["ok"]]
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as handle:
        json.dump({"engine": unreal.SystemLibrary.get_engine_version(), "checks": len(CHECKS), "failed": len(failed), "problems": problems, "results": CHECKS}, handle, indent=1)
    lines = ["Larch import, Unreal Engine %s: %d checks, %d failed." % (unreal.SystemLibrary.get_engine_version(), len(CHECKS), len(failed))]
    lines += ["  %s: %s\n      expected %s\n      found    %s" % (row["asset"], row["check"], row["expected"], row["found"]) for row in failed[:80]]
    lines += ["", "Python errors:"] + problems if problems else []
    with open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    for line in lines:
        unreal.log(line)


if unreal is None:
    if __name__ == "__main__":
        host_main()
else:
    editor_main()
