# Log of content made with a generative AI tool

Started on 25 December 2026. The build plan's legal checklist ([04-online-release-legal.md](../build-plan/04-online-release-legal.md)) asks for this log: Steam's content survey has a section on generative AI that every game must answer, and the answer is shown on the store page. The survey should be answered from this file, not from memory.

**This is a record, not legal advice.** It was written by the same AI assistant whose work it lists. What a store asks for, and which kinds of content count, changes over time. The build plan's review read about Valve's wording through web search on 24 December 2026 and did not open the form itself. Before submitting anything, a person on the team must read the store's current wording and decide what has to be declared.

A few terms:

- **Generative AI tool:** a program that makes text, code, pictures, sound, 3D models or motion from a request.
- **Pre-generated content:** made with such a tool before release and shipped as a finished file.
- **Live-generated content:** made by such a tool while the game is running on a player's machine. This project has none and plans none.

## Statement for the work so far

From 24 to 26 December 2026, an AI assistant (Claude, by Anthropic) wrote the scripts, the generated meshes, the generated textures, the preview pictures, the test animation, the program code and the documents in this repository, at the owner's direction.

How the art was made matters, so it is said exactly. **No image, 3D, audio or motion generator was used.** The assistant wrote ordinary programs (Python, partly run inside Blender). The programs compute the meshes, textures and test clips from numbers and formulas in the scripts, and give the same result each time they run. Whether a store counts art made this way as AI-generated is a question for the store's current wording. Until someone has checked, treat it as yes.

No third-party art, sound or font is in the repository, and no footage, picture or file from another game was used as an input to any of it. No person's voice, face or motion was used.

## What exists, by folder

"Could players see it?" is the question the store asks. Every row marked "no" becomes "yes" the day the file, or something visibly derived from it, ships in the game or appears on the store page.

| Folder | What the assistant made | Could players see it? |
| --- | --- | --- |
| `Art/Arena/` and what it writes to `Art/Export/Arena/`, `Art/Source/Arena/` | The layout of one grey-box arena, 10 kit meshes with collision hulls, the scripts that check and build them | No. A stand-in for play tests, but the **layout** may survive into a finished arena |
| `Art/VFX/` and `Art/Export/VFX/`, `Art/Source/VFX/` | 14 greyscale textures and 17 effect meshes, and the scripts that compute them | Not yet. **The most likely part of this list to ship**, because noise textures and simple effect meshes are normally kept |
| `Art/Characters/` and `Art/Export/Characters/`, `Art/Source/Characters/` | A plain mannequin, a test skeleton, three test clips, the export and checking tools | No. Meant to be replaced |
| `Art/AnimLibrary/` | Tools that take stock of a free animation library, a coverage table, a generated block figure for testing the tools | No |
| `tools/`, `Art/ThirdParty/manifests/` | Asset download, licence ledger, move-number, build, check and import tools | No, tools only |
| `Spike/` | The learning spike: Unreal C++ code, settings and a table of move numbers | No. A throwaway project; code written later may be modelled on it |
| `docs/` | The build plan, engineering notes, design documents, **three proposals for the game's identity** (setting, elements, names), guides and records | Not the documents. **Names, setting ideas or text taken from the identity proposals into the game would be** |
| `docs/art/previews/`, `docs/design/img/`, `docs/build-plan/img/` | Preview renders, palette boards and diagrams | No, unless used on a store page or in a post |

Not made by the assistant: Unreal Engine, Blender and the Python libraries the scripts use.

## The running log

One row per shipped or shippable item, or per batch of files made the same way. The first rows cover the generated art that could end up in the game.

| Date | Item | Tool and version | Who asked for it, who accepted it | How it was made, inputs used | Changed by hand afterwards? | In the game or on the store page? |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-25 | `T_VFX_*` (14 textures) | Claude (Anthropic), writing `Art/VFX/make_textures.py` and `kit_textures.py` | The owner / not yet reviewed by an artist | Computed from noise formulas with fixed seeds. No picture as input | No | Not yet |
| 2026-12-25 | `SM_VFX_*` (17 meshes) | Claude (Anthropic), writing `Art/VFX/make_meshes.py` and `kit_meshes.py` | The owner / not yet reviewed by an artist | Computed from formulas. No model as input | No | Not yet |
| 2026-12-25 | `SM_Arena_*` (10 meshes) and the layout `Arena_Greybox_01` | Claude (Anthropic), writing the scripts and data in `Art/Arena/` | The owner / not yet play-tested | Sized from the character's movement numbers. No existing arena as a model | No | Not yet |
| 2026-12-25 | `SK_TestMannequin`, `A_TestMannequin_*` (one mesh, three clips) | Claude (Anthropic), writing `Art/Characters/charpipe/mannequin.py` | The owner / not yet reviewed by an animator | Built and keyed by code. No capture, no reference footage | No | No; test only |
| 2026-12-26 | World of Larch: all `SM_`, `T_` and `MI_` files of `Art/Larch/World`, the layout `Yard_01.json` | Claude (Anthropic), writing the scripts in `Art/Larch/World` | The owner / not yet reviewed by an artist | Computed: noise, formulas and modelling by code with fixed seeds. No picture, scan or model as input | No | Meant for the game; not yet built |
| 2026-12-26 | Fighters of Larch: `SK_Fighter_A`, `SK_Fighter_B`, their textures, all `A_Fighter_` clips | Claude (Anthropic), writing the scripts in `Art/Larch/Fighter` | The owner / not yet reviewed by an artist or animator | Body: the CC0 base mesh and shapes of MakeHuman (see [README](README.md)). Clothes, textures and movement: made by code. No capture, no reference footage | No | Meant for the game; not yet built |
| 2026-12-26 | 17 sounds `S_` | Claude (Anthropic), writing `Art/Larch/Sound/make_sounds.py` | The owner / not yet heard by a person | Computed from noise and tones. No recording as input | No | Meant for the game; not yet built |
| 2026-12-26 | Interface texts, names of moves and elements, code name in `Game/Larch` | Claude (Anthropic) | The owner / not yet confirmed | From the project's own design drafts | No | Meant for the game; the names need the owner's decision |

## What the team must record from now on

1. **Add a row the day something is made,** not at release. Do it for every texture, model, animation, sound, voice line, piece of music, name, line of story or interface text, icon, store picture and trailer that a generative tool made, or that a person made by changing a tool's result.
2. **Name the tool and its version,** and keep the request (prompt) or the script. For anything with an input, say what went in and what right the team has to use it. Never feed in material from another game, or a real person's voice, face or motion without their written consent.
3. **Say what a person changed.** "Generated, then repainted by hand" and "used as it came" are different answers.
4. **Read the tool's own terms** on commercial use before its output ships, and write down the date they were read.
5. **Include bought and outsourced work.** Asset-store listings and contractors can contain generated content; look for the listing's AI label and ask.
6. **Motion capture from video that uses machine learning** may or may not count. Log it, and ask the store's support before submitting.
7. **When something is replaced by hand-made work,** keep the row and add the date it left the game.
8. **Program code and internal tools** need no row each. The statement above covers them. Update that statement if the way of working changes.
9. Free third-party files do not belong here. They go in the [asset licence ledger](asset-licence-ledger.md).

Before each store submission, one named person compares this log with the files in the shipped build, reads the store's current wording, and answers the survey.
