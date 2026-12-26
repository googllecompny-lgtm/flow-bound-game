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
| Previews (`previews.py`) | Being made |
| Still to do | Triangle count to 150,000; clipping test and fixes; last review of all clips; README |
