# Progress note: free asset tools and shortlist (track "assets")

Last updated: 25 December 2026, about 14:30 UTC. Rewritten after each finished step.

## Finished and checked

- Tools (from the first agent, 67 tests pass): `assetlib.py`, `fetch_assets.py`, `validate_manifests.py`, `make_ledger.py`, `pin_candidates.py`, `source_policy.json`, `tests/`.
- `docs/legal/README.md`: what each source's terms say, quoted with address and date, and what follows.
- Candidates (the shortlist before download): `tools/assets/candidates/ambientcg.json` (10), `polyhaven.json` (18 files for 8 assets), `kenney.json` (4).
- Manifests `Art/ThirdParty/manifests/{ambientcg,polyhaven,kenney}.json` and ledger files `docs/legal/ledger/{ambientcg,polyhaven,kenney}.csv`: valid, **empty on purpose** (see below).
- `docs/legal/asset-licence-ledger.md`: generated; `make_ledger.py --check` passes (0 rows, 4 CSV files, including the animation track's quaternius.csv).

## The important finding: nothing can be downloaded from a cloud session today

| Source | Why not | Who can unblock it |
| --- | --- | --- |
| ambientCG | Its download links forward to `acg-download.struffelproductions.com`; the cloud environment's network settings do not allow that host | Whoever edits the environment's allowed hosts; or run the pin command on any team machine |
| Poly Haven | Its terms ask for a User-Agent that names the project; sessions must not send the project's name and it has none yet | The team, after choosing the code name |
| Kenney | Its robots.txt asks automated programs (AI assistants by name) to stay away | A person with a web browser |

So there are no pinned items, no ledger rows and no previews of real assets.

## Next (in this order)

1. Tool fix: a refusal by the network proxy is retried five times as if it were a hiccup; make it fail at once and name the host. Add tests for the ledger tool and the pin tool.
2. Documents: `docs/art/cc0-asset-shortlist.md`, `Art/ThirdParty/README.md`, `tools/assets/README.md`.
3. Preview tools (contact sheet and Cycles sphere-and-plane render), proven on self-made test textures since no real file is available.
4. When a source is unblocked: `python3 tools/assets/pin_candidates.py --source <name>`, then `make_ledger.py`, then the preview commands, then look at the sheets.

## Known problems

- Poly Haven texture addresses in the candidates file follow its usual naming from memory and have never been requested.
- Kenney page addresses are from general knowledge; only the Prototype Textures page is known to exist.
