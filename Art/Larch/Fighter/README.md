# The fighters of Larch

One body, two outfits, one skeleton, 42 animations, all made by scripts. The body is built from MakeHuman's CC0 data, which `fetch_makehuman.py` downloads from GitHub (146 MB, once); everything else is made by code.

```bash
python Art/Larch/Fighter/build_fighter.py
```

makes everything Unreal needs in `Art/Export/Larch/Fighter` and checks it. The head of that file lists the options (`--body`, `--anims`, `--textures`, `--previews`, `--check`, `--clips RunF Throw`). `tools/larch/larch.ps1 art` calls it on Windows. What it must deliver is in [docs/game/ASSET-CONTRACT.md](../../../docs/game/ASSET-CONTRACT.md).

State, known faults and what to do next: [PROGRESS.md](PROGRESS.md). Pictures: [docs/art/previews/larch](../../../docs/art/previews/larch/README.md).
