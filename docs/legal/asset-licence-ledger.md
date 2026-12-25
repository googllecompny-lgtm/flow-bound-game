# Asset licence ledger

**Generated file. Do not edit it by hand.** It is built by `tools/assets/make_ledger.py` from the CSV files in `docs/legal/ledger/`, and checked against the manifests in `Art/ThirdParty/manifests/`. To change it, change those files (or pin an item with `tools/assets/pin_candidates.py`) and run the tool again.

This is the ledger the build plan's legal checklist asks for: one row for every third-party file the project uses, saying where it came from, under which licence, and where that licence was read. It is a record, not legal advice. How the sources' terms were read, and what they allow, is in [README.md](README.md).

None of these files is stored in the repository. Each is downloaded into `Art/ThirdParty/_cache/` by `tools/assets/fetch_assets.py` and checked against the fingerprint (sha256) recorded here.

## Summary

| Source | Items | Download size | Licences | Last retrieved |
| --- | --- | --- | --- | --- |
| ambientcg (ambientcg.com) | 0 | none | none | none |
| kenney (kenney.nl) | 0 | none | none | none |
| polyhaven (polyhaven.com) | 0 | none | none | none |
| quaternius (quaternius.com) | 0 | none | none | none |
| **All sources** | **0** | **none** | | |

What the columns below mean: **Used for** says where the file is used in the project, **In repository** says whether the file itself is committed (it should say no), and **Restrictions** lists anything the licence or the source forbids.

## ambientcg.com

Ledger file: `docs/legal/ledger/ambientcg.csv`. Manifest: `Art/ThirdParty/manifests/ambientcg.json`.

Note from the manifest: State on 2026-12-25: nothing pinned yet. The ten shortlisted files are in tools/assets/candidates/ambientcg.json. ambientCG's download links forward to acg-download.struffelproductions.com, which the cloud machine's network settings do not allow, so no file could be measured. Pin them with tools/assets/pin_candidates.py --source ambientcg from a machine that can reach that host. See docs/legal/README.md and docs/art/cc0-asset-shortlist.md.

No items yet.

## kenney.nl

Ledger file: `docs/legal/ledger/kenney.csv`. Manifest: `Art/ThirdParty/manifests/kenney.json`.

Note from the manifest: State on 2026-12-25: nothing pinned yet. The shortlisted packs are in tools/assets/candidates/kenney.json. kenney.nl's robots.txt asks automated programs to stay away, so the tools never contact it: a person downloads each pack in a web browser and pins it with tools/assets/pin_candidates.py --source kenney (with --id, --file and --evidence; the exact command is in the shortlist document). See docs/legal/README.md and docs/art/cc0-asset-shortlist.md.

No items yet.

## polyhaven.com

Ledger file: `docs/legal/ledger/polyhaven.csv`. Manifest: `Art/ThirdParty/manifests/polyhaven.json`.

Note from the manifest: State on 2026-12-25: nothing pinned yet. The shortlisted files are in tools/assets/candidates/polyhaven.json. Poly Haven's terms ask every request to carry a User-Agent that names the project; the project has no name yet, so nothing was requested. Pin them with tools/assets/pin_candidates.py --source polyhaven --user-agent "..." once the team has chosen one. See docs/legal/README.md and docs/art/cc0-asset-shortlist.md.

No items yet.

## quaternius.com

Ledger file: `docs/legal/ledger/quaternius.csv`. Manifest: `Art/ThirdParty/manifests/quaternius.json`.

Note from the manifest: Empty on purpose. Checked on 2026-12-25: no pack on quaternius.com is downloadable from quaternius.com itself. Of its 84 pack pages, 13 (all the recent ones, including both Universal Animation Libraries and the Universal Base Characters) send the download to itch.io and 71 to Google Drive folders. Neither host can be reached from a cloud session, so nothing was downloaded and there is no file to pin. The files a person should download are listed in Art/AnimLibrary/candidates/quaternius.json; pinning them with tools/assets/pin_candidates.py fills this manifest and docs/legal/ledger/quaternius.csv. See docs/art/cc0-animation-survey.md.

No items yet.
