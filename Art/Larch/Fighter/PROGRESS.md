# Fighter track: progress

Updated 26 December 2026. For whoever continues this work. Entry point: `build_fighter.py` (see its first lines).

| Step | State |
| --- | --- |
| `fetch_makehuman.py` | Works: 5 s, 146 MB, skips when present |
| Body, skeleton, weights | Work: 182 cm in boots, 94 bones |
| Outfits A and B (`outfit_a.py`, `outfit_b.py`, `coat.py`, `legs.py`) | Complete; cloth is simulated and cached in `Art/Source/Larch/Fighter/cache` |
| Textures (`paint.py`) | Complete at 4096; being tuned |
| 42 clips with cloth motion (`clips.py`, `springs.py`) | Complete as a second version; being reviewed clip by clip |
| Export, manifest, round trip, `check_fighter.py` | Work |
| Previews (`previews.py`) | Written; the pictures in `docs/art/previews/larch` are older test renders |

**The work was stopped by the owner at 10:01 UTC on 26 December 2026, in the middle of a test.**

- At 09:56 UTC a build of all 42 clips ended normally and the manifest was written.
- After that, small changes were made to `clips.py`, `outfit_a.py`, `outfit_b.py`, `paint.py`, `previews.py` and `sheet.py`. **They parse, but no build has run through to the end with them.** The state before them is commit `fa44f6b`.
- A build from nothing (without the cache in `Art/Source/Larch/Fighter/cache`) was being tried and did not finish. So nobody knows yet how long it takes or whether it needs the cache.

## To do, in this order

1. `build_fighter.py` without options on a fresh copy must end with exit code 0. If it fails because of the last changes, compare with `git diff fa44f6b 02b9a07 -- Art/Larch/Fighter`.
2. Look at both fighters close up and fix what is seen in the pictures: outfit B has a saw-toothed gap between the arm hole and the skin at the right shoulder; outfit A has small spikes at the edge of the sash and the coat on the left side.
3. Bring each fighter to 150,000 triangles or fewer.
4. Play all 42 clips and look for cloth and hands going through the body, and for clips that need another pass. The run and jump clips were looked at; not all others were.
5. Render the pictures again: `build_fighter.py -- --previews`.
