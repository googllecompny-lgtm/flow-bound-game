# tools/assets: bringing free third-party art into the project

These tools download free (CC0) textures, skies and sounds, prove where each file came from, and keep the licence ledger that the build plan's legal checklist asks for. They are plain Python 3.8 or newer with no extra packages, except the two preview tools (noted below). Every tool prints help with `--help`, works from any folder, and can be run again safely.

Three ideas, once:

- A **manifest** (`Art/ThirdParty/manifests/<source>.json`) lists files with their exact size and fingerprint (sha256). See `Art/ThirdParty/README.md`.
- A **candidate** (`tools/assets/candidates/<source>.json`) is a proposed file: everything about it except size and fingerprint, plus one line on why it is wanted. The shortlist lives here until files can be downloaded.
- **Pinning** turns a candidate into a manifest item: download it once (or take a file a person downloaded), measure it, write the manifest item and the ledger row.

## The tools

| Tool | What it does | Network? |
| --- | --- | --- |
| `validate_manifests.py` | Checks every manifest: shape, links, dates, licence, no path can leave the cache folder, no two items collide | no |
| `fetch_assets.py` | Downloads what the manifests list and is missing, verifies size and sha256, unpacks archives safely. `--only <source>`, `--dry-run`, `--verify` | yes, except with `--dry-run` and `--verify` |
| `pin_candidates.py` | Pins candidates into the manifest and the ledger CSV. `--list` shows every candidate and what blocks it | yes, except `--list`, `--dry-run` and `--file` |
| `make_ledger.py` | Builds `docs/legal/asset-licence-ledger.md` from `docs/legal/ledger/*.csv`. Fails if a manifest item has no ledger row or a row has no item. `--check` fails if the document is out of date | no |
| `render_surface_previews.py` | Blender script: renders each pinned surface as a ball on a floor, and each sky as a strip, into `tools/assets/_work/previews/` | no |
| `make_contact_sheets.py` | Lays the rendered tiles and flat textures out as one labelled sheet per source in `docs/art/previews/assets/`. Needs the Pillow package | no |
| `assetlib.py` | Shared code: the manifest rules, the downloader, safe unpacking | |
| `source_policy.json` | Per download host: may the tools fetch on their own (`auto`), only with a project-naming User-Agent (`identify`), or never (`manual`). Also the list of allowed licences | |
| `previewlib.py` | Shared code of the two preview tools: works out what each cached file is | |
| `tests/` | 103 offline tests. They start a small web server on this machine only | no |

## Common jobs

**See the state of everything**

```
python3 tools/assets/pin_candidates.py --list
python3 tools/assets/validate_manifests.py
python3 tools/assets/fetch_assets.py --dry-run
```

**Get the files on a new machine**

```
python3 tools/assets/fetch_assets.py
```

**Add a new file from a source already on record**

1. Read the licence on the asset's own page.
2. Add an entry to `tools/assets/candidates/<source>.json`: `id`, `title`, `author`, `page`, `url`, `licence` (`CC0-1.0`), `licence_evidence` (where and when you read it, with the sentence in quotation marks), `restrictions`, `dest`, `unpack`, `why`.
3. `python3 tools/assets/pin_candidates.py --source <source> --id <id>`
4. `python3 tools/assets/make_ledger.py`
5. Commit the candidates file, the manifest, the CSV and the ledger document together. Not the downloaded file.

**Add a file that must be downloaded by hand** (Kenney, or any source that turns programs away)

```
python3 tools/assets/pin_candidates.py --source kenney --id prototype-textures --file ~/Downloads/kenney_prototype-textures.zip --evidence "Read on <date> on <page>: '<the licence sentence>'"
```

**Start using an asset in the game:** edit its row in `docs/legal/ledger/<source>.csv`, put where it is used in the `used_for` cell, and run `make_ledger.py`.

**Before committing anything in this area**

```
python3 tools/assets/validate_manifests.py && python3 tools/assets/make_ledger.py --check
python3 -m unittest discover -s tools/assets/tests
```

## The name the tools give to servers (User-Agent)

By default the tools introduce themselves as `asset-fetch/0.1`. That is deliberate: it says nothing about the project, whose name is not chosen yet.

Poly Haven's terms ask for more: a name that identifies the project, so that it can group requests and get in touch. Its own guidance lists `asset-fetch` among the names that do not count. So the tools refuse Poly Haven's hosts until a real name is set, in one of three ways (first found wins):

```
--user-agent "<CodeName>-asset-fetch/0.1 (<link or contact>; game art pipeline)"      on the command line
ASSET_FETCH_USER_AGENT="..."                                                           as an environment variable
tools/assets/fetch_config.json containing {"user_agent": "..."}                        as a file
```

Choosing that name is the team's decision, because it tells an outside service who the team is. A cloud session must not invent one. If the team uses the file, decide whether it is committed.

## How the tools behave towards servers

- One download at a time, with a pause of one second between two downloads.
- A failed download is tried again up to four times with growing pauses (2, 4, 8, 16 seconds), and only for faults that can pass: timeouts, dropped connections, "busy" answers. "Not found", a wrong size, a wrong fingerprint, and a refusal by this machine's own network are not retried.
- Nothing is requested that is not listed in a manifest or a candidates file.
- Redirects are followed only to `https` addresses and never to a host marked `manual`.
- A file is written under its final name only after its size and fingerprint have matched.
- Archives are unpacked into a staging folder first. Any member with an absolute path, a `..` part, a link, a special file, a duplicate name or a name Windows cannot store makes the whole archive fail, and nothing is left behind.

## What stops a cloud session today (25 December 2026)

| Source | Message you will see | Cause |
| --- | --- | --- |
| ambientCG | "this machine's network does not allow connections to acg-download.struffelproductions.com" | The session's network settings. The host must be allowed by name |
| Poly Haven | "asks every client to name itself, and 'asset-fetch/0.1' is a generic name" | Poly Haven's terms; see above |
| Kenney | "this one is downloaded by hand" | kenney.nl's robots.txt |

## Previews

```
<blender python> tools/assets/render_surface_previews.py           every pinned surface and sky
<blender python> tools/assets/render_surface_previews.py --selftest   no third-party files needed
python3 tools/assets/make_contact_sheets.py
python3 tools/assets/make_contact_sheets.py --selftest
```

`<blender python>` is a Python that has Blender's `bpy` module (`pip install bpy==5.2.6`). A normal Blender works too: `blender --background --python tools/assets/render_surface_previews.py -- --selftest`. Rendering uses Cycles on the processor with two threads, because a cloud machine has no graphics card. The self-test draws its own textures and sky, so it proves the tools work without any download; its sheet is clearly marked as a self-test.

## Tests

```
python3 -m unittest discover -s tools/assets/tests
```

They cover the manifest rules, downloading (retries, cut-off transfers, wrong sizes and fingerprints, redirects, one-at-a-time, a refusing network), unpacking (every way an archive can try to escape), the host rules, the ledger cross-check, pinning, and the preview sheets. No test touches the internet, and none needs Blender; the Blender script is checked by its own `--selftest`.
