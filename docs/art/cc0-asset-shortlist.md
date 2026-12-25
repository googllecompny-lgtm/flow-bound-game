# Free (CC0) asset shortlist

Written on 25 December 2026. Companion files: the terms record in [docs/legal/README.md](../legal/README.md), the ledger in [docs/legal/asset-licence-ledger.md](../legal/asset-licence-ledger.md), the folder guide in [Art/ThirdParty/README.md](../../Art/ThirdParty/README.md) and the tool guide in [tools/assets/README.md](../../tools/assets/README.md).

## Read this first

**No third-party file has been downloaded yet, so this is a list of candidates, not of assets in hand, and there are no pictures of them.** Each of the three sources is closed to a cloud session for its own reason:

| Source | What stops a cloud session | What opens it | Then run |
| --- | --- | --- | --- |
| ambientCG | The download links forward to a second host, `acg-download.struffelproductions.com`, which the cloud machine's network settings do not allow | Add that host to the environment's allowed hosts, or use any team computer | `python3 tools/assets/pin_candidates.py --source ambientcg` |
| Poly Haven | Its terms ask every request to carry a name that identifies the project. The project has no name yet, and cloud sessions must not send one | The team chooses the code name and a User-Agent | `python3 tools/assets/pin_candidates.py --source polyhaven --user-agent "..."` |
| Kenney | Its robots.txt asks automated programs, AI assistants by name, to stay away | A person downloads four packs in a web browser | `python3 tools/assets/pin_candidates.py --source kenney --id ... --file ... --evidence "..."` |

None of the three is a licence problem. The tools, the checks and the documents are ready; the list below becomes real with those three commands. "Pinning" means: download a candidate once, measure its exact size and fingerprint, and write it into the manifest and the ledger so that every other machine can fetch and verify the same file.

Some terms, once: a **surface** (or PBR material) is a set of matching images that describe one material: its colour, its small bumps (normal map), how rough or shiny it is, and so on. An **HDRI** is a 360-degree photograph of a sky that stores real light levels, used to light a scene. **Grey-boxing** is building a level out of plain blocks to test the play before any art is made. **CC0** means the author has given up copyright: free for any use, no credit needed.

## The shortlist

It is small on purpose. The setting and art style are not decided, so everything here is neutral: plain ground, plain walls, plain skies, and placeholder sounds. Nothing here is meant to survive into the finished game unchanged.

Sizes are what the source's page states, rounded; exact sizes are recorded when a file is pinned. The whole list should come to roughly 100 to 150 MB, under the 300 MB limit set for this first pass; the pin tool prints the real figure.

### ambientCG (10 files: about 50 MB of surfaces, plus three sky archives)

Surfaces come as one archive of 1K JPG maps each (1K means 1024 pixels square: small, and enough for grey-boxing). Each archive holds colour, normal (in both conventions), roughness and height maps; some also hold ambient occlusion.

| Id | Kind | Size | Why it is on the list |
| --- | --- | --- | --- |
| `Concrete034_1K-JPG` | Surface, floor or wall | 3 MB | Smooth light-grey concrete, the plainest surface on the list: a neutral default for floors and walls |
| `Asphalt031_1K-JPG` | Surface, floor | 8 MB | Light-grey stony asphalt with fine grain: an arena floor that shows scuffs and decals without a pattern of its own |
| `PavingStones110_1K-JPG` | Surface, floor | 4 MB | Grey herringbone pavers (about 3.5 m by 1.75 m): a floor with a regular pattern, useful for judging distance and speed |
| `Gravel040_1K-JPG` | Surface, ground | 10 MB | Grey rocky gravel: rough natural ground for the area outside the fighting floor |
| `Grass001_1K-JPG` | Surface, ground | 10 MB | Short dense lawn: the one soft, coloured natural ground, to compare against the stone surfaces |
| `Plaster001_1K-JPG` | Surface, wall | 7 MB | Clean off-white stucco: a plain wall that takes any tint |
| `Rock030_1K-JPG` | Surface, wall | 9 MB | Grey layered cliff rock: a natural wall, to compare against the built ones |
| `DaySkyHDRI021A_2K` | Sky | not stated | Overcast sky: soft, even light with almost no shadows, the fairest light for judging shapes and materials |
| `DaySkyHDRI035A_2K` | Sky | not stated | Clear sky with a high sun: hard shadows, for checking how surfaces and characters read in direct light |
| `DaySkyHDRI055A_2K` | Sky | not stated | Blue sky with scattered clouds: the middle case between the other two |

How they were chosen: the site's own preview pictures of about fifty candidates were looked at on 25 December 2026, and the plainest, greyest and least recognisable were kept. The three skies were added here because Poly Haven's skies cannot be fetched yet; a first lit scene needs at least one. The sky archives are expected to be 5 to 15 MB each.

Pages: `https://ambientcg.com/a/<name>`, for example <https://ambientcg.com/a/Concrete034>.

### Poly Haven (8 assets as 18 files, expected to be about 30 MB)

Poly Haven serves each map as its own file. For each surface the list takes the three maps Unreal needs: colour (`diff`), normal in the DirectX convention (`nor_dx`) and the packed map (`arm`, explained below). All eight were chosen from the list of assets Poly Haven publishes on GitHub, with their authors.

| Asset | Kind | Author | Why it is on the list |
| --- | --- | --- | --- |
| `overcast_soil_puresky` (2K) | Sky | Jarod Guest, Sergej Majboroda | Overcast sky only, no landscape: soft even light for judging shapes and materials |
| `kloofendal_48d_partly_cloudy_puresky` (2K) | Sky | Greg Zaal, Jarod Guest | Midday sky with sun and some cloud, no landscape: a neutral daylight default |
| `autumn_field_puresky` (2K) | Sky | Jarod Guest, Sergej Majboroda | Clear blue sky with a strong low sun, no landscape: hard shadows for readability tests |
| `concrete_floor_worn_001` (1K) | Surface, floor | Dimitrios Savva, Rico Cilliers | Worn grey concrete slab, 3 m wide: a plain arena floor |
| `asphalt_02` (1K) | Surface, floor | Rob Tuytel | Weathered grey asphalt, 3 m wide: a second plain floor with more grain |
| `forest_ground_06` (1K) | Surface, ground | Charlotte Baglioni | Compacted dark soil with pebbles, about 2 m wide: natural ground outside the fighting floor |
| `white_stucco` (1K) | Surface, wall | Amal Kumar | Off-white stucco, 2 m wide: a plain wall that takes any tint |
| `rock_face_03` (1K) | Surface, wall | Dario Barresi, Rico Cilliers | Rugged grey rock face, 2.7 m wide: a natural wall |

"Puresky" skies show only sky, with no ground or buildings, which keeps them free of any recognisable place. Nobody has looked at these eight: they were chosen from Poly Haven's written descriptions. Look at them when they are pinned and drop any that does not fit.

Pages: `https://polyhaven.com/a/<asset>`, for example <https://polyhaven.com/a/asphalt_02>.

### Kenney (4 packs, size unknown, each expected to be a few MB)

| Id | Kind | Why it is on the list |
| --- | --- | --- |
| `prototype-textures` | Flat grid and checker textures | The standard way to make grey-box geometry readable and to judge scale: one grid square per metre |
| `interface-sounds` | Short interface sounds | Clicks, confirms and error blips for menus and the training room, so the first playable build is not silent |
| `impact-sounds` | Short impact sounds | Neutral hits and footsteps on several materials: placeholder hit feedback until real sound design exists |
| `ui-audio` | Short interface sounds | A second, smaller set of interface sounds, to choose between the two by ear |

This part of the list was written from general knowledge of Kenney's packs, not from the site. The person who downloads confirms that each page exists, what the pack holds and what its licence line says. Pages: `https://kenney.nl/assets/<id>`.

## Previews

There are no previews of the shortlisted assets, because none could be downloaded. The picture below is the preview tool's **self-test**: it shows the layout the real sheets will have, using textures and a sky that the tool draws itself. Nothing in it is third-party material.

![Self-test of the preview tool: made-up textures, not third-party assets](previews/assets/selftest_contact_sheet.jpg)

When files are pinned, these two commands make one sheet per source in `docs/art/previews/assets/`:

```
<blender python> tools/assets/render_surface_previews.py        (or: blender --background --python tools/assets/render_surface_previews.py)
python3 tools/assets/make_contact_sheets.py
```

Each surface is shown as a one-metre ball on a floor, both wearing the surface, lit by one of the pinned skies; each sky as a flat strip; each flat texture as a swatch; sounds as a count. Every tile is labelled with the asset's id. Look at every sheet before committing it.

## How to fetch

On a machine with Python 3.8 or newer, from the repository root:

```
python3 tools/assets/validate_manifests.py        check the manifests (no network)
python3 tools/assets/fetch_assets.py --dry-run    say what would be downloaded
python3 tools/assets/fetch_assets.py              download what is missing, verify, unpack
python3 tools/assets/fetch_assets.py --only ambientcg
python3 tools/assets/fetch_assets.py --verify     re-check every file on disk (no network)
```

Files land in `Art/ThirdParty/_cache/<source>/`, which Git ignores. Today the manifests are empty, so these commands have nothing to do. Pinning comes first:

**ambientCG**, from a machine whose network reaches `acg-download.struffelproductions.com`:

```
python3 tools/assets/pin_candidates.py --source ambientcg
python3 tools/assets/make_ledger.py
```

**Poly Haven**, after the team has chosen the User-Agent (see "Decisions" below):

```
python3 tools/assets/pin_candidates.py --source polyhaven --user-agent "<CodeName>-asset-fetch/0.1 (<link or contact>; game art pipeline)"
python3 tools/assets/make_ledger.py
```

Fifteen of the eighteen file addresses were written from memory of Poly Haven's naming and never tried. If one answers "not found", open `https://api.polyhaven.com/files/<asset>` (with the same User-Agent) to read the right address and correct `tools/assets/candidates/polyhaven.json`.

**Kenney**, by a person: open the pack's page in a web browser, download the archive, read the licence line on the page and the `License.txt` inside the archive, then for each pack:

```
python3 tools/assets/pin_candidates.py --source kenney --id prototype-textures --file ~/Downloads/kenney_prototype-textures.zip --evidence "Read on <date> on https://kenney.nl/assets/prototype-textures: '<the licence sentence>'; License.txt in the archive says '<its sentence>'"
python3 tools/assets/make_ledger.py
```

If the licence is not CC0, stop and do not pin.

After any pinning, commit the manifest, the CSV file and the regenerated ledger together. Never commit the downloaded files.

## Importing into Unreal Engine 5.9

**Nothing below has been tried in Unreal.** A cloud session cannot run the engine. The settings are the usual ones for Unreal 5; the team confirms them on the first import (checklist at the end).

Drag the image files into the Content Browser, or use Import. Suggested folder: `Content/ThirdParty/<Source>/<AssetName>/`, so third-party art is never mixed with the team's own. Names follow the project's prefixes.

| What the file is | How to recognise it | Unreal name | Compression setting | sRGB | Notes |
| --- | --- | --- | --- | --- | --- |
| Colour (base colour, albedo, diffuse) | ambientCG `..._Color.jpg`; Poly Haven `..._diff_1k.jpg` | `T_<Name>_D` | Default | **On** | The only map that is a picture for the eye, so the only one with sRGB on |
| Normal | ambientCG `..._NormalDX.jpg` (not `NormalGL`); Poly Haven `..._nor_dx_1k.jpg` (not `nor_gl`) | `T_<Name>_N` | Normalmap | Off | Unreal uses the DirectX convention. If only a GL version exists, tick "Flip Green Channel" in the texture's settings |
| Packed occlusion, roughness, metallic | Poly Haven `..._arm_1k.jpg` | `T_<Name>_ORM` | Masks (no sRGB) | Off | Red = ambient occlusion, green = roughness, blue = metallic. Poly Haven's `arm` file already has this order |
| Roughness, ambient occlusion, metalness as separate grey images | ambientCG `..._Roughness.jpg`, `..._AmbientOcclusion.jpg`, `..._Metalness.jpg` | Pack into one `T_<Name>_ORM`, or import as `T_<Name>_M` | Masks (no sRGB), or Grayscale for a single one | Off | See "Packed maps" below |
| Height (displacement) | ambientCG `..._Displacement.jpg`; Poly Haven `..._disp_...` (not on the list) | `T_<Name>_H` | Grayscale | Off | Not needed for grey-boxing. Leave it out until the team decides to use displacement |
| Sky panorama (HDRI) | Poly Haven `..._2k.hdr`; ambientCG `..._HDR.exr` | `T_Sky_<Name>` | HDR | Off | A `.hdr` file becomes a cube map on import and can be put straight into a Sky Light ("Specified Cubemap") or the HDRI Backdrop. An `.exr` may arrive as a flat texture instead: if so, re-save it as `.hdr` first (in Blender: open the image, Image, Save As, Radiance HDR) |
| Tone-mapped sky picture | ambientCG `..._TONEMAPPED.jpg` | Do not import | | | It is only a preview for people; it carries no real light levels |
| Flat prototype texture | Kenney `.png` grids | `T_Proto_<Name>` | Default | On | Use it in a world-aligned material so that one grid square is one metre whatever the size of the block |
| Sound | Kenney `.ogg` | to be decided | | | Unreal 5 imports `.wav`, and `.ogg` as well; if 5.9 refuses a file, convert it to 16-bit `.wav`. The project has no prefix for sounds yet |

Why sRGB matters: sRGB tells Unreal the image is a picture that needs converting before lighting maths. Colour maps are; normal, roughness, occlusion, metallic and height maps are measurements, and converting them makes surfaces look washed out or wrongly shiny. The Normalmap and Masks compression settings switch sRGB off by themselves; check it anyway.

Other settings for every surface texture: leave mip maps on, texture group "World", and keep the sizes as they are (1024 pixels, a power of two).

### Packed maps

Unreal projects usually keep occlusion, roughness and metallic in the three colour channels of one texture ("ORM"), because one texture is cheaper to store and sample than three.

- **Poly Haven:** the `arm` file is already packed in the right order. Import it as `T_<Name>_ORM` with Masks compression.
- **ambientCG:** the maps are separate. Either pack them before import (red = AmbientOcclusion, or white if the archive has none; green = Roughness; blue = Metalness, or black if the archive has none), or, for grey-boxing, import only Roughness as a single grey texture and leave occlusion and metallic at fixed values in the material. No packing script exists yet; it is a small job for the next session once files are in hand.

### Material

One master material is enough for every surface here: `M_Surface_Basic` with three texture parameters (`D`, `N`, `ORM`), a tint colour, a tiling value in metres, and world-aligned mapping so that a texture keeps its real size on blocks of any size. Each surface is then a material instance, `MI_<Name>`. The real width of each texture, where the source states one, is in the tables above; use it as the tiling value so that paving stones are the size of paving stones.

### To confirm on the first import (team)

1. A colour map imports with sRGB on and Default compression; a `NormalDX` or `nor_dx` map is recognised as a normal map and looks raised, not dented, under a moving light.
2. An `arm` file with Masks compression has sRGB off, and its channels are occlusion, roughness, metallic in that order.
3. Whether an ambientCG `.exr` sky imports as a cube map or as a flat texture in 5.9, and that a `.hdr` sky lights the scene through a Sky Light.
4. Whether Kenney's `.ogg` files import directly.
5. That a grid square of the prototype texture measures one metre against the 180 cm mannequin.

## What must not be done

- **Do not commit third-party files.** Not the archives, not the unpacked images, not copies under another name. They are fetched by manifest into `Art/ThirdParty/_cache/`, which Git ignores. (Unreal assets made from them will live in the game project; how those are stored is part of the open version-control decision.)
- **Nothing from other games.** No models, textures, sounds, fonts or interface art extracted from, or recorded from, any existing game, whatever a website claims about them.
- **Only CC0, only from sources whose terms are on record** in `docs/legal/README.md`. A new source needs its terms read and quoted there first.
- **Keep the ledger current.** Every manifest item has a ledger row; when an asset is first used in the game, write where in its `used_for` cell; run `python3 tools/assets/make_ledger.py --check` before committing.
- **Do not get round a source's rules.** No browser-like User-Agent to slip past Kenney's robots.txt, no made-up project name for Poly Haven, no scraping of pages a source asks programs to leave alone.
- **Do not let placeholder art set the style.** These surfaces are realistic photographs; the game's look is not decided. Treat them as scaffolding.

## Credit

CC0 needs no credit. A line in the game's credits is still fair and costs nothing. Suggested wording, to adjust to what is actually used:

> Some placeholder textures and skies from ambientCG (ambientcg.com) and Poly Haven (polyhaven.com), and placeholder sounds and prototype textures from Kenney (kenney.nl), all released under CC0.

## Decisions for the team

1. **The User-Agent for Poly Haven.** It needs the code name. Poly Haven recommends the form `Name/version (link or contact; a few words on the purpose)`.
2. **Whether to allow `acg-download.struffelproductions.com`** in the cloud environment, so that sessions can fetch ambientCG files and render previews, or to pin on a team machine instead.
3. **Who downloads the Kenney packs**, and whether sounds get a name prefix (the conventions list none).
4. **Which of the candidates to keep** once they can be seen. The list deliberately has more than a first arena needs.
5. **Whether placeholder surfaces should be realistic at all.** If the art direction turns out stylised, flat prototype textures alone may serve better than photographic ones.

## What was checked and what was not

- Checked: the terms of each source as far as they could be read (see the legal README); that each ambientCG candidate's page carries the CC0 statement; that each Poly Haven candidate is in Poly Haven's published list with a CC0 licence line; that the tools refuse the three blocked routes with a clear message; 103 offline tests of the tools; the preview tools on self-made textures (the sheet above), with and without a sky.
- Not checked: any real file (size, contents, whether an archive unpacks, what the maps are called inside it; the preview tool recognises the map names ambientCG and Poly Haven are known to use, and that too is unproven until a real archive arrives); the preview script under a normal Blender program (only the `bpy` module was available); fifteen Poly Haven file addresses; three of the four Kenney page addresses; anything in Unreal.
