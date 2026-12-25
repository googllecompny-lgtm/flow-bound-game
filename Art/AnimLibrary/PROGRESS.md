# Animation-library survey: progress note

Last updated: 25 December 2026 (second agent on this track). Rewrite this note after each finished step.

## Finished and checked

1. **What Quaternius offers, licences, where downloads come from.** All 84 pack pages on quaternius.com were read. Result in `quaternius_packs.csv` (the humanoid packs).
   - No pack is downloadable from quaternius.com itself: 13 packs (all recent ones, including both Universal Animation Libraries and the Universal Base Characters) send the download to **itch.io**, 71 to **Google Drive**. Neither host is reachable from a cloud session. **Nothing was downloaded.**
   - 82 packs are marked CC0 on their page; 2 new ones (Characters - Fantasy Races, Bestiary - Dungeon Monsters Kit) use the author's own "QAL" licence, which is **not CC0**.
   - Both animation libraries have a free "Standard" part and paid full versions (Source 14.99 US dollars each; the first library also has Pro at 9.99).
2. **Manifest and ledger.** `Art/ThirdParty/manifests/quaternius.json` is valid and empty on purpose (its `notes` say why). `docs/legal/ledger/quaternius.csv` has the header only. The files a person must download are in `candidates/quaternius.json`. Checked: `validate_manifests.py` (0 errors), `pin_candidates.py --list` (3 candidates, "by hand"), and a full by-hand pin of a dummy zip into scratch folders (manifest item, ledger row and unpack all written correctly).
3. **Published clip list.** `read_published_clip_list.py` writes `published_clips.csv`: 126 names for the first library (44 tagged free), 134 for the second (42 tagged free). Names and tags only; no animation was read.
4. **Inventory and contact-sheet tools proven on the self-test fixture.** `selftest.py` (new): 15 of 15 checks pass. One bug fixed in `animlib_common.collect_assets`: an archive that the asset tools had already unpacked was unpacked and counted a second time. `render_contact_sheet.py` renders correctly (looked at the image); `contact_sheet_clips.csv` (new) lists the 24 library clips to show, most important first.
5. **Coverage table.** `coverage_shared_set.csv` (32 needed clips, judged from names and tags), checked and drawn by `make_coverage_chart.py` into `coverage_totals.csv` and `docs/art/previews/animlib/animlib_coverage_chart.png`. Full libraries: 17 good, 12 usable placeholder, 3 none. Free downloads only: 7 good, 12 usable placeholder, 13 none.

## Next, in this order

6. `docs/art/cc0-animation-survey.md` (the assessment and recommendation).
7. `README.md` in this folder (exact commands).

## Known problems

- The inventory of the real library (skeleton, clip lengths, frame rate, root motion, triangle counts) and the contact sheet of the real clips **cannot be made here** until a person downloads the files. The commands are ready.
- Every rating in the coverage table is from clip names and tags. Nobody has watched the motion.
- The CSV files in `docs/handoff/salvage/animlib-inventory/` describe only the self-test fixture, not the library. They can be deleted.
- `tools/assets/source_policy.json` has no rule for itch.io or Google Drive; the candidates carry `"manual": true` instead.
