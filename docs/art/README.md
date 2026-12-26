# The art so far: an index for the owner

State on 26 December 2026. What exists, what it is for, and what waits for a decision.

**Everything here is a stand-in or a tool.** Nothing has a theme, because the game's setting, elements and style are not chosen. Nothing was taken from another game or from a third party. All of it was made by scripts that an AI assistant wrote ([the log](../legal/ai-assistance-log.md)), and all of it can be rebuilt with one command ([tools/README.md](../../tools/README.md#build_artsh)). **None of it has been imported into Unreal Engine yet.** The pictures are from Blender.

## The arena

![The grey-box arena seen from above and to one side](previews/arena/arena_greybox_01_overview.jpg)

A first arena for one against one, made of plain blocks: 48 m by 28 m, a tall slab in the middle so that the players do not see each other at the start, a terrace on each player's right and an open yard on the left. Light grey is high ground. The learning spike already builds this arena in the game from the same data.

![What a player sees at the start](previews/arena/arena_greybox_01_spawn_view.jpg)

- **It is for** testing whether the layout is fun, before anybody spends time on beautiful walls.
- **It is made from** ten pieces: [the kit](previews/arena/arena_kit_sheet.jpg). There is also [a map](previews/arena/arena_greybox_01_topdown.jpg).
- **Read more:** [why everything is where it is](../design/arena-greybox-01.md).

## The effects kit

![Three stand-in effects put together from the kit: a shot, an impact and a warning before an attack](previews/vfx/vfx_08_placeholder_assembly.jpg)

A box of neutral parts: 14 textures and 17 small shapes, such as rings, trails, shells and noise. An effects artist combines them in Unreal. The picture shows three stand-ins made from them. White is what the player must see, blue is decoration that may be switched off on a slow PC.

- **It is for** the effects artist's first weeks, and for giving the spike something better to show than a ball.
- **This is the part most likely to stay** in the finished game.
- **Read more:** [the kit, a recipe for its material, and assembly instructions](vfx-kit.md). All sheets: [previews/vfx](previews/vfx/).

## The stand-in character

![The grey mannequin from four sides, 180 cm tall](previews/characters/mannequin_turnaround.jpg)

A grey figure 180 cm tall with a simple skeleton and three test movements. Blue is its left hand, orange its right, so a mistake that mirrors it is seen at once.

- **It is for** proving that a character gets from Blender to Unreal in one piece. It is not a design for a hero.
- **The useful part is the tool behind it:** it checks a rig, says in plain words what is wrong, and exports it the right way. It is meant to stay.
- **Read more:** [the export route and the five tests to do in Unreal](rig-export-pipeline.md).

## Free animations and textures

- **Animations.** A free library by the artist Quaternius could stand in for a large part of the movements every character needs, going by the names of its clips: [the survey](cc0-animation-survey.md) and [the coverage chart](previews/animlib/animlib_coverage_chart.png). Nobody has seen the movements yet. A person has to download two files first.
- **Textures, skies and sounds.** [A shortlist of 32 free candidates](cc0-asset-shortlist.md) with reasons. None has been downloaded.
- Both are placeholders while the team makes its own. The licences are checked and recorded in [docs/legal](../legal/README.md).

## The rules

[The technical art guide](technical-art-guide.md): sizes, names, settings, budgets, and what is still missing. Give it to every artist who joins.

## What waits for you

| Decision | What it holds up | Where to read |
| --- | --- | --- |
| **The game's identity: option A, B or C,** and the code name | Everything a player will finally see | [identity-options.md](../design/identity-options.md) |
| Epic's skeleton or an own one, and the rig tool | All production animation | [rig-export-pipeline.md](rig-export-pipeline.md#open-decisions) |
| Git with large-file storage, or Perforce | The first file an artist makes by hand | [the plan](../build-plan/01-plan.md) |
| Baked light or none | The look and the cost of the arena | [technical-art-guide.md](technical-art-guide.md#the-pc-it-has-to-run-on) |

| Something only a person can do | Why |
| --- | --- |
| Import the art into Unreal on a Windows PC, or let the script do it | A cloud session has no Unreal. [tools/README.md](../../tools/README.md#unreal) |
| Download the two free animation packs | The site cannot be reached from a session. [Art/AnimLibrary/README.md](../../Art/AnimLibrary/README.md) |
