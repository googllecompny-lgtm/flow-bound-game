# Art/ThirdParty: free art made by other people

This folder is how art that the team did not make enters the project: textures, skies, sounds and animation from free libraries. On 25 December 2026 the only material allowed is **CC0** (the author has given up copyright; free for any use, no credit needed) from four sources: ambientCG, Poly Haven, Kenney and Quaternius.

**The files themselves are never stored in the repository.** The repository stores a list of them, called a manifest. A tool downloads what the manifests list and checks every file against the size and fingerprint written there. This keeps the repository small, proves where every file came from, and makes it impossible for a file to change unnoticed.

## What is here

| Path | In Git? | What it is |
| --- | --- | --- |
| `manifests/<source>.json` | yes | The lists: one file per source |
| `_cache/<source>/...` | **no** (ignored) | The downloaded files and the unpacked archives. Safe to delete; the fetch tool rebuilds it |
| `README.md` | yes | This file |

Related files elsewhere:

- `tools/assets/` holds the tools, and `tools/assets/candidates/` the shortlist of files that are proposed but not yet downloaded.
- `docs/legal/asset-licence-ledger.md` is the licence ledger: one row per manifest item.
- `docs/legal/README.md` records what each source's terms say.
- `docs/art/cc0-asset-shortlist.md` is the shortlist with reasons, and how to import each kind of file into Unreal.

## State on 25 December 2026

All four manifests are valid and **empty**. Nothing could be downloaded from a cloud session: ambientCG's files sit on a host the session's network does not allow, Poly Haven asks for a client name the project does not have yet, Kenney asks automated programs to stay away, and Quaternius links out to hosts a session cannot reach. The `notes` line in each manifest says what unblocks it. The shortlists wait as candidates.

## How a manifest works

A manifest is a JSON file (a plain-text format for structured data):

```json
{
  "source": "ambientcg.com",
  "notes": "optional free text",
  "items": [
    {
      "id": "Concrete034_1K-JPG",
      "title": "ambientCG Concrete 034 (1K JPG maps)",
      "author": "ambientCG",
      "page": "https://ambientcg.com/a/Concrete034",
      "url": "https://ambientcg.com/get?file=Concrete034_1K-JPG.zip",
      "bytes": 1234567,
      "sha256": "64 hexadecimal characters",
      "licence": "CC0-1.0",
      "licence_evidence": "Read on 2026-12-25 at the foot of https://ambientcg.com/a/Concrete034: 'All assets are released under the Creative Commons CC0 license ...'",
      "restrictions": "none",
      "dest": "Art/ThirdParty/_cache/ambientcg/Concrete034_1K-JPG.zip",
      "unpack": true,
      "retrieved": "2026-12-25"
    }
  ]
}
```

(The numbers in this example are made up; the item is not pinned yet.)

| Key | Meaning |
| --- | --- |
| `id` | Short name, unique within the manifest. The tools and the preview sheets use it |
| `title`, `author` | For people and for the ledger |
| `page` | The page a person would open to see the asset and its licence |
| `url` | The direct download address. Must be `https` |
| `bytes`, `sha256` | The file's exact size and its fingerprint. A downloaded file that differs in either is thrown away |
| `licence` | Must be `CC0-1.0`. The tools refuse anything else |
| `licence_evidence` | Where and when the licence was read, with the sentence relied on, in quotation marks |
| `restrictions` | Anything the licence or source forbids; `none` for CC0 |
| `dest` | Where the file is saved, always under `Art/ThirdParty/_cache/<source>/` |
| `unpack` | `true` for an archive that should be unpacked into a folder beside it, named like the archive without its extension |
| `retrieved` | The date the file was downloaded and measured |
| `manual` (optional) | `true` when a person must download the file in a browser because the source does not accept automatic downloads. The tools then only check and unpack it |

## Everyday use

```
python3 tools/assets/validate_manifests.py     check the manifests; no network
python3 tools/assets/fetch_assets.py           download what is missing, verify, unpack
python3 tools/assets/fetch_assets.py --verify  re-check everything on disk; no network
python3 tools/assets/make_ledger.py --check    make sure the ledger matches the manifests
```

## Adding a file

Do not write `bytes` and `sha256` by hand. Add the file to `tools/assets/candidates/<source>.json` with a reason, then let `tools/assets/pin_candidates.py` download it once, measure it, and write the manifest item and the ledger row together. `tools/assets/README.md` walks through it.

## Rules

1. Only CC0, only from the sources on record in `docs/legal/README.md`. A new source needs its terms read and quoted there first.
2. Nothing from other games.
3. Never commit anything under `_cache/`, and never copy third-party files to another place in the repository.
4. Every manifest item has a ledger row, and the ledger says where the file is used.
5. Unpacking is done by the tools, which refuse any archive that tries to write outside its own folder. Do not unpack downloads by hand into the repository.
