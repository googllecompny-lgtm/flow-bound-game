"""Render preview tiles of the cached third-party surfaces and skies (Blender script).

What it makes: for every surface in the download cache (a set of PBR maps: colour, normal,
roughness and so on), one picture of a one-metre ball on a floor, both wearing the
surface, lit by one of the cached sky panoramas (HDRIs), with a striped 1.8 m post for
scale. For every sky, one flat strip of the panorama. The tiles and an index file go to
tools/assets/_work/previews/ (ignored by Git); make_contact_sheets.py then lays them out
as one labelled sheet per source.

Run it with a Python that has Blender's bpy module, or with Blender itself:

    <python with bpy> tools/assets/render_surface_previews.py -- [options]
    blender --background --python tools/assets/render_surface_previews.py -- [options]

    --only SOURCE    only this manifest (repeatable)
    --sky ID         light the surfaces with this sky (default: the first sky in the cache)
    --samples N      Cycles samples per tile (default 32)
    --size N         tile width in pixels (default 640; the height is three quarters of it)
    --selftest       draw test textures and a test sky, and render those instead; needs no
                     third-party file. Everything goes under tools/assets/_work/selftest/
    --manifests DIR, --cache DIR, --tiles DIR, --work DIR   other locations

Cycles on the processor with two threads, fixed seed: the same input gives the same tiles.
Safe to run again; tiles are overwritten. Exit code 0 on success, 1 if nothing could be
rendered or a render failed, 2 for a mistake on the command line.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402
import previewlib  # noqa: E402
from previewlib import Group  # noqa: E402

REPEAT_M = previewlib.REPEAT_M   # the texture repeats about this often, on the ball and on the floor
FLOOR_M = 8.0
SEED = 20261225


# --------------------------------------------------------------------------- self-test fixture

def _value_noise(rng: Any, size: int, cells: int) -> Any:
    """Smooth random pattern in 0..1 that repeats at the image edge."""
    grid = rng.random((cells, cells))
    grid = np.concatenate([grid, grid[:1]], axis=0)
    grid = np.concatenate([grid, grid[:, :1]], axis=1)
    pos = np.arange(size) * (cells / size)
    i = pos.astype(int)
    f = pos - i
    f = f * f * (3 - 2 * f)
    top = grid[i][:, i] * (1 - f)[None, :] + grid[i][:, i + 1] * f[None, :]
    bottom = grid[i + 1][:, i] * (1 - f)[None, :] + grid[i + 1][:, i + 1] * f[None, :]
    return top * (1 - f)[:, None] + bottom * f[:, None]


def _normal_from_height(height: Any, strength: float, opengl: bool) -> Any:
    """A tangent-space normal map (0..255) from a height picture whose first row is the top."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength   # positive = rises downwards
    nx, ny, nz = -dx, dy, np.ones_like(height)
    if not opengl:
        ny = -ny
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([(nx / length) * 127.5 + 127.5, (ny / length) * 127.5 + 127.5, (nz / length) * 127.5 + 127.5], axis=-1)


def _grey(values: Any) -> Any:
    return np.repeat((np.clip(values, 0, 1) * 255.0)[..., None], 3, axis=-1)


def _zip(path: Path, folder: Path) -> None:
    """Pack folder into path with fixed dates, so the archive is the same on every run."""
    with zipfile.ZipFile(str(path), "w", zipfile.ZIP_DEFLATED) as bundle:
        for member in sorted(p for p in folder.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(member.relative_to(folder).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, member.read_bytes())


def build_selftest(root: Path) -> None:
    """Draw a small set of test files and list them in a manifest, exactly as real ones would be."""
    import shutil
    if root.exists():
        shutil.rmtree(str(root))
    cache = root / "cache" / "selftest"
    staging = root / "staging"
    rng = np.random.default_rng(SEED)
    size = 512
    made = []  # (id, title, cache file, unpack)

    # 1. A tiled surface, named the way ambientCG names its maps, as one archive.
    yy, xx = np.mgrid[0:size, 0:size]
    cell = size // 4
    edge = np.minimum(np.minimum(xx % cell, cell - 1 - xx % cell), np.minimum(yy % cell, cell - 1 - yy % cell))
    slab = np.clip(edge / 6.0, 0, 1)
    tone = rng.random((4, 4))[yy // cell, xx // cell] * 0.12 + 0.62
    speck = _value_noise(rng, size, 64) * 0.06
    colour = np.stack([(tone + speck) * slab + 0.22 * (1 - slab)] * 3, axis=-1) * np.array([1.0, 0.99, 0.96])
    height = slab * 0.9 + speck
    folder = staging / "TestTiles001_1K-PNG"
    previewlib.write_png(folder / "TestTiles001_1K-PNG_Color.png", colour * 255)
    previewlib.write_png(folder / "TestTiles001_1K-PNG_NormalGL.png", _normal_from_height(height, 3.0, True))
    previewlib.write_png(folder / "TestTiles001_1K-PNG_NormalDX.png", _normal_from_height(height, 3.0, False))
    previewlib.write_png(folder / "TestTiles001_1K-PNG_Roughness.png", _grey(0.35 * slab + 0.9 * (1 - slab)))
    cache.mkdir(parents=True)
    _zip(cache / "TestTiles001_1K-PNG.zip", folder)
    made.append(("TestTiles001_1K-PNG", "Self-test tiled surface", "selftest/TestTiles001_1K-PNG.zip", True))

    # 2. A rough ground, one file per map, named the way Poly Haven names them.
    bumps = (_value_noise(rng, size, 8) * 0.6 + _value_noise(rng, size, 32) * 0.3 + _value_noise(rng, size, 128) * 0.1)
    earth = np.stack([0.34 + bumps * 0.22, 0.30 + bumps * 0.20, 0.25 + bumps * 0.17], axis=-1)
    arm = np.stack([0.55 + bumps * 0.45, np.full_like(bumps, 0.85), np.zeros_like(bumps)], axis=-1)
    ground = cache / "test_ground"
    previewlib.write_png(ground / "test_ground_diff_1k.png", earth * 255)
    previewlib.write_png(ground / "test_ground_nor_dx_1k.png", _normal_from_height(bumps, 14.0, False))
    previewlib.write_png(ground / "test_ground_arm_1k.png", arm * 255)
    for key in ("diff", "nor_dx", "arm"):
        made.append(("test_ground_%s_1k" % key, "Self-test ground: %s map" % key,
                     "selftest/test_ground/test_ground_%s_1k.png" % key, False))

    # 3. A sky panorama with real light levels: blue gradient, grey ground, one very bright sun.
    width, rows = 1024, 512
    v = (np.arange(rows) + 0.5) / rows                       # 0 = straight down, 1 = straight up
    u = (np.arange(width) + 0.5) / width
    elevation = (v - 0.5) * math.pi
    up = np.clip(np.sin(elevation), 0, 1)[:, None]
    column = (1 - up) * np.array([0.95, 1.0, 1.1]) + up * np.array([0.22, 0.42, 0.95])
    sky = np.repeat(column[:, None, :], width, axis=1)
    sky[elevation < 0] = np.array([0.16, 0.16, 0.16])
    sun = Vector((0.55, 0.62, 0.56)).normalized()                      # ends up front-left of the camera
    sun_u = math.atan2(sun.y, -sun.x) / (2 * math.pi) + 0.5
    sun_v = math.atan2(sun.z, math.hypot(sun.x, sun.y)) / math.pi + 0.5
    du = np.minimum(np.abs(u - sun_u), 1 - np.abs(u - sun_u))[None, :] * 2 * math.pi * math.cos((sun_v - 0.5) * math.pi)
    dv = (v - sun_v)[:, None] * math.pi
    angle = np.sqrt(du * du + dv * dv)
    sky += np.exp(-(angle / 0.25) ** 2)[..., None] * 0.6                      # soft glow
    sky[angle < math.radians(1.6)] = np.array([900.0, 860.0, 780.0])          # the sun's disc
    pixels = np.concatenate([sky, np.ones((rows, width, 1))], axis=-1).astype(np.float32)
    image = bpy.data.images.new("TestSky", width, rows, alpha=False, float_buffer=True)
    image.pixels.foreach_set(pixels.ravel())                                  # Blender's first row is the bottom
    folder = staging / "TestSky001_1K"
    folder.mkdir(parents=True)
    image.file_format = "OPEN_EXR"
    image.save(filepath=str(folder / "TestSky001_1K_HDR.exr"))
    bpy.data.images.remove(image)
    _zip(cache / "TestSky001_1K.zip", folder)
    made.append(("TestSky001_1K", "Self-test sky", "selftest/TestSky001_1K.zip", True))

    # 4. Flat grid textures and a few stand-in sound files, as two archives.
    folder = staging / "test-prototype-textures"
    for name, base in (("grid_light", 0.78), ("grid_mid", 0.5), ("grid_dark", 0.24), ("grid_marker", None)):
        tile = np.full((256, 256, 3), 0.5 if base is None else base)
        if base is None:
            tile[:] = np.array([0.93, 0.55, 0.13])
        line = (xx[:256, :256] % 32 == 0) | (yy[:256, :256] % 32 == 0)
        tile[line] = tile[line] * 0.8 + 0.2 * (0.0 if (base or 0.5) > 0.4 else 1.0)
        border = (xx[:256, :256] < 3) | (yy[:256, :256] < 3) | (xx[:256, :256] > 252) | (yy[:256, :256] > 252)
        tile[border] = 0.05 if (base or 0.5) > 0.4 else 0.95
        previewlib.write_png(folder / "PNG" / (name + ".png"), tile * 255)
    _zip(cache / "test-prototype-textures.zip", folder)
    made.append(("test-prototype-textures", "Self-test flat grid textures", "selftest/test-prototype-textures.zip", True))
    folder = staging / "test-sounds"
    (folder / "Audio").mkdir(parents=True)
    for index in range(1, 6):
        (folder / "Audio" / ("click_%03d.ogg" % index)).write_bytes(rng.bytes(600))
    _zip(cache / "test-sounds.zip", folder)
    made.append(("test-sounds", "Self-test stand-in sound files", "selftest/test-sounds.zip", True))
    shutil.rmtree(str(staging))

    items = []
    for item_id, title, dest, unpack in made:
        target = root / "cache" / dest
        digest = assetlib.sha256_file(target)
        items.append({
            "id": item_id, "title": title, "author": "tools/assets/render_surface_previews.py",
            "page": "https://example.invalid/selftest", "url": "https://example.invalid/selftest/" + Path(dest).name,
            "bytes": target.stat().st_size, "sha256": digest, "licence": "CC0-1.0",
            "licence_evidence": "Drawn by this project's own self-test on 2026-12-25; not third-party material.",
            "restrictions": "none", "dest": dest, "unpack": unpack, "retrieved": "2026-12-25"})
        if unpack:
            assetlib.safe_unpack(target, assetlib.inside(root / "cache", assetlib.unpack_dir_for(Path(dest))), digest)
    assetlib.write_json(root / "manifests" / "selftest.json", {
        "source": "self-test", "notes": "Drawn by the preview tool to test itself. Not third-party material.", "items": items})


# --------------------------------------------------------------------------- scene

def _image(path: Path, colour: bool) -> Any:
    image = bpy.data.images.load(str(path), check_existing=True)
    image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return image


def _surface_material(name: str, group: Group, repeats: tuple) -> Any:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (repeats[0], repeats[1], 1.0)
    links.new(coords.outputs["UV"], mapping.inputs["Vector"])

    def texture(kind: str, colour: bool = False) -> Any:
        node = nodes.new("ShaderNodeTexImage")
        node.image = _image(group.maps[kind], colour)
        links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    links.new(texture("colour", True).outputs["Color"], shader.inputs["Base Color"])
    packed = None
    if "arm" in group.maps:
        packed = nodes.new("ShaderNodeSeparateColor")
        links.new(texture("arm").outputs["Color"], packed.inputs["Color"])
    if "roughness" in group.maps:
        links.new(texture("roughness").outputs["Color"], shader.inputs["Roughness"])
    elif packed is not None:
        links.new(packed.outputs["Green"], shader.inputs["Roughness"])
    else:
        shader.inputs["Roughness"].default_value = 0.6
    if "metallic" in group.maps:
        links.new(texture("metallic").outputs["Color"], shader.inputs["Metallic"])
    elif packed is not None:
        links.new(packed.outputs["Blue"], shader.inputs["Metallic"])
    kind = "normal_gl" if "normal_gl" in group.maps else ("normal_dx" if "normal_dx" in group.maps else None)
    if kind is not None:
        bump = nodes.new("ShaderNodeNormalMap")
        source = texture(kind).outputs["Color"]
        if kind == "normal_dx":           # Blender reads the OpenGL kind: turn the green channel over
            split = nodes.new("ShaderNodeSeparateColor")
            flip = nodes.new("ShaderNodeMath")
            flip.operation = "SUBTRACT"
            flip.inputs[0].default_value = 1.0
            join = nodes.new("ShaderNodeCombineColor")
            links.new(source, split.inputs["Color"])
            links.new(split.outputs["Green"], flip.inputs[1])
            links.new(split.outputs["Red"], join.inputs["Red"])
            links.new(flip.outputs["Value"], join.inputs["Green"])
            links.new(split.outputs["Blue"], join.inputs["Blue"])
            source = join.outputs["Color"]
        links.new(source, bump.inputs["Color"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def _plain_material(name: str, grey: float) -> Any:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (grey, grey, grey, 1.0)
    shader.inputs["Roughness"].default_value = 0.8
    return material


def build_scene(samples: int, width: int, sky_file: Optional[Path]) -> Dict[str, Any]:
    """An empty stage: ball, floor, measuring post, camera and light. Returns the parts to dress."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.cycles.samples = samples
    scene.cycles.seed = 1
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width
    scene.render.resolution_y = int(width * 3 / 4)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90

    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    scene.world = world
    background = world.node_tree.nodes["Background"]
    if sky_file is not None:
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(sky_file), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], background.inputs["Color"])
    else:                                  # no sky in the cache: plain soft light and a sun lamp
        background.inputs["Color"].default_value = (0.75, 0.8, 0.9, 1.0)
        lamp = bpy.data.lights.new("PreviewSun", "SUN")
        lamp.energy = 3.0
        lamp.angle = math.radians(2.0)
        holder = bpy.data.objects.new("PreviewSun", lamp)
        holder.rotation_euler = (math.radians(50), 0.0, math.radians(-40))
        scene.collection.objects.link(holder)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=0.5, location=(0.0, 0.0, 0.5))
    ball = bpy.context.active_object
    for polygon in ball.data.polygons:
        polygon.use_smooth = True
    bpy.ops.mesh.primitive_plane_add(size=FLOOR_M, location=(0.0, 1.5, 0.0))
    floor = bpy.context.active_object

    stripes = (_plain_material("PostLight", 0.8), _plain_material("PostDark", 0.12))
    for index in range(4):                 # four 45 cm stripes: a post as tall as a character, 1.8 m
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.95, 0.75, 0.225 + 0.45 * index))
        part = bpy.context.active_object
        part.scale = (0.09, 0.09, 0.45)
        part.data.materials.append(stripes[index % 2])

    camera = bpy.data.objects.new("PreviewCamera", bpy.data.cameras.new("PreviewCamera"))
    camera.data.lens = 40.0
    camera.location = (0.55, -3.9, 1.35)
    aim = Vector((-0.2, 0.0, 0.8)) - Vector(camera.location)
    camera.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera
    return {"scene": scene, "ball": ball, "floor": floor}


def render_surface(stage: Dict[str, Any], group: Group, target: Path) -> None:
    around = round(math.pi / REPEAT_M)                      # repeats around the ball's 3.14 m waist
    dressing = ((stage["ball"], (float(around), around / 2.0)), (stage["floor"], (FLOOR_M / REPEAT_M, FLOOR_M / REPEAT_M)))
    for thing, repeats in dressing:
        thing.data.materials.clear()
        thing.data.materials.append(_surface_material("Preview_%s_%s" % (group.label, thing.name), group, repeats))
    stage["scene"].render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def sky_strip(source: Path, target: Path, width: int) -> None:
    """A flat, tone-mapped picture of a sky panorama, small enough for a contact sheet."""
    image = bpy.data.images.load(str(source), check_existing=True)
    w, h = image.size[0], image.size[1]
    if w * h > 9000 * 4500:
        raise ValueError("%s is %d x %d pixels; use a 1K to 4K version for previews" % (source.name, w, h))
    data = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(data)
    data = data.reshape(h, w, 4)[::-1, :, :3]              # top row first
    step = max(1, w // width)
    data = data[: (h // step) * step, : (w // step) * step]
    data = data.reshape(h // step, step, w // step, step, 3).mean(axis=(1, 3))
    light = data @ np.array([0.2126, 0.7152, 0.0722])
    middle = float(np.exp(np.mean(np.log(np.clip(light, 1e-4, 50.0)))))
    data = data * (0.30 / max(middle, 1e-4))
    data = data / (1.0 + data)                              # squeeze bright values into range
    previewlib.write_png(target, np.clip(data, 0, 1) ** (1 / 2.2) * 255)


# --------------------------------------------------------------------------- command

def run(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(prog="render_surface_previews.py",
                                     description="Render preview tiles of cached third-party surfaces and skies.")
    parser.add_argument("--only", action="append", metavar="SOURCE")
    parser.add_argument("--sky", metavar="ID")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--size", type=int, default=640)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--manifests", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--tiles", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=previewlib.WORK_DIR)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0
    if not 8 <= args.samples <= 256 or not 256 <= args.size <= 1600:
        print("ERROR: --samples must be 8 to 256 and --size 256 to 1600")
        return 2

    if args.selftest:
        root = args.work / "selftest"
        build_selftest(root)
        manifest_dir, cache, tile_dir = root / "manifests", root / "cache", root / "previews"
        policy = assetlib.Policy()
    else:
        manifest_dir = args.manifests or assetlib.MANIFEST_DIR
        cache = args.cache or assetlib.CACHE_DIR
        tile_dir = args.tiles or (args.work / "previews")
        policy = assetlib.Policy.load()
    manifests, problems = assetlib.load_manifests(manifest_dir, policy)
    for problem in problems:
        print(problem)
    if assetlib.has_errors(problems):
        print("Nothing rendered: fix the manifest errors above first.")
        return 1
    chosen, unknown = assetlib.select_manifests(manifests, args.only)
    if unknown:
        print("ERROR: no manifest is called %s" % ", ".join(unknown))
        return 2

    everything = previewlib.collect_groups(manifests, cache)
    skies = [g for g in everything if g.kind == "sky"]
    light = None
    if args.sky:
        match = [g for g in skies if g.label == args.sky]
        if not match:
            print("ERROR: no sky called %s in the cache (there are: %s)" % (args.sky, ", ".join(g.label for g in skies) or "none"))
            return 2
        light = match[0]
    elif skies:
        light = skies[0]
    lit_by = light.label if light is not None else "a plain built-in light (no sky panorama in the cache)"

    wanted = set(m.stem for m in chosen)
    groups = [g for g in everything if g.source in wanted]
    tiles = []  # type: List[Dict[str, Any]]
    failures = 0
    stage = None
    for group in groups:
        if group.kind not in ("surface", "sky"):
            continue
        folder = tile_dir / group.source
        folder.mkdir(parents=True, exist_ok=True)
        try:
            if group.kind == "sky":
                target = folder / (previewlib.safe_name(group.label) + ".png")
                sky_strip(group.sky, target, args.size)
                tiles.append({"source": group.source, "id": group.label, "kind": "sky", "tile": target.relative_to(tile_dir).as_posix()})
            else:
                if stage is None:
                    stage = build_scene(args.samples, args.size, light.sky if light is not None else None)
                target = folder / (previewlib.safe_name(group.label) + ".jpg")
                render_surface(stage, group, target)
                tiles.append({"source": group.source, "id": group.label, "kind": "surface",
                              "tile": target.relative_to(tile_dir).as_posix(), "lit_by": lit_by,
                              "maps": sorted(group.maps)})
            print("  rendered %s/%s (%s)" % (group.source, group.label, group.kind))
        except Exception as error:  # one broken asset must not stop the rest
            failures += 1
            print("  FAILED  %s/%s: %s" % (group.source, group.label, error))

    kept = [t for t in previewlib.read_tile_index(tile_dir) if t.get("source") not in wanted]
    tile_dir.mkdir(parents=True, exist_ok=True)
    assetlib.write_json(tile_dir / previewlib.TILE_INDEX, {
        "about": "Written by render_surface_previews.py; read by make_contact_sheets.py.",
        "repeat_m": REPEAT_M, "tiles": kept + tiles})
    print("%d tile(s) rendered into %s, %d failure(s). Surfaces lit by: %s." % (len(tiles), tile_dir, failures, lit_by))
    if not tiles and not failures:
        print("Nothing to render: no surface or sky from the selected manifests is in the cache. "
              "Pin and fetch files first (see tools/assets/README.md), or use --selftest.")
        return 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run(previewlib.split_cli(sys.argv)))
