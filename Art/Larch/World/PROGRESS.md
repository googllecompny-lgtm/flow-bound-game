# Progress of the World track

Kept current after every step, because a session can end at any moment. Newest first.

| When (UTC, 26 December 2026) | Step | State |
| --- | --- | --- |
| 09:37 | First hero, play, pieces and props pictures judged at reduced size; buttes made less regular, boulders sunk into the ground, glow and wood toned down, ground cracks widened | whole build runs (textures about 5 min, meshes 1 min), `check_world.py` says ok |
| 09:05 | Scripts for all textures, pieces, ground, props, distance, layout, manifest, check and pictures are written. First full build running | textures looked at one by one, lit; pieces looked at in close-up renders; props not yet looked at |

**The work was stopped by the owner at 10:01 UTC on 26 December 2026.** The export of 09:56 UTC was complete and fits the import's lists. After it only one line in `pieces.py` changed (the seams of the burr faced inwards); no full build has run with it. The state before is commit `fa44f6b`.

## Next

1. `build_world.py --textures --meshes` and `check_world.py` on a fresh copy must both end with exit code 0.
2. The smaller props, close up: hurdle, stone stack, second basket and rope coil, third windbreak, stakes, corner stone, plants.
3. Final pictures at full size, then one of 3840 x 2160: `build_world.py -- --previews` and `--previews hero4k`.
4. The known weaknesses at the end of [README.md](README.md).
