# Larch: the game we are building

Started on 26 December 2026. **Larch** is the working code name. The owner asked to start building the real game, with graphics made for 4K. This page says what the first build is. The design behind it is [the differentiation sheet](../design/differentiation-sheet-DRAFT.md) (option A, "three pieces"), taken as the working choice because the owner asked to start; the owner can still change it. This is an original game. It copies no other game's look, moves, names or arenas.

## The game in one paragraph

A duel on a dry lake bed. Each fighter owns three pieces of their element. A piece you hold is your guard; a piece you throw is your attack. It stays where it lands, tied to you by a line, until you call it back through whoever stands on that line. One piece out makes a point, two a line, three a triangle. Throw all three and you have nothing left to block with.

## Build 0.1: what it contains

| Part | In build 0.1 |
| --- | --- |
| Play | Main menu, choice of element, best of five rounds against a bot (Easy, Normal, Hard), result screen, rematch. Two players over a local network with the same code |
| Moves | Flick, Throw, Call, Go, Guard, Dash, double jump, Shove, and three moves that use lodged pieces: one (point), two (line), three (triangle) |
| Elements | **Burr** (grows while it lies) and **Coal** (hottest when it lands, then dies down) |
| Place | One yard on the lake bed, late afternoon |
| Fighters | One body, two outfits, one animation set |
| Graphics | Presets from Low (GTX 1060 class) to Ultra (Lumen light, Nanite detail, virtual shadow maps, 3840 x 2160) |

## Art direction

The draft sheet asked for flat-coloured models. The owner wants high-end graphics, so that part is replaced by this:

- **Realistic materials, cinematic light.** Low sun, long shadows, warm dust in the air, a cool sky. Real cracked clay, weathered stone, waxed canvas, rope, iron, worn leather. Everything looks used and mended.
- **Quiet world, loud pieces.** The place is pale and calm: clay, bone, dust, grey-blue distance. The fighters are dark against it. The only strong colours belong to the two sides: orange `#D4470E` (glow `#FFB05C`) and blue `#173F85` (glow `#62B0FF`).
- **Colour says whose it is, shape says what it is.** Side one: whole shapes, single lines. Side two: broken rings, double lines.
- **Marks stand up.** Anything that decides a hit is an upright shape about 0.8 m tall, never only paint on the floor. Dashed means "coming", solid means "locked".
- **Never:** pillars or walls rising from the ground, streams of fire or water, martial-arts poses, robes or insignia that suggest a nation or a faith, flat discs as pieces, a round fighting ring with stands, anything recognisable from an existing game or film.

## Where things are

| Path | What |
| --- | --- |
| `Game/Larch/` | The Unreal Engine 5.9 project |
| `Art/Larch/World/`, `Art/Larch/Fighter/` | Scripts that make the art |
| `Art/Export/Larch/` | What they write (rebuilt, not in Git) |
| [ASSET-CONTRACT.md](ASSET-CONTRACT.md) | What the art must deliver and the code expects |
| `tools/larch/` | One command each to build the art, import it, build and run the game |
