# Larch: the Unreal project

The real game, begun on 26 December 2026. What it is: [docs/game/GAME.md](../../docs/game/GAME.md). Larch is a working code name.

**State (26 December 2026):** it builds, all its art is imported, and it runs. Menu, guided training, duels against the bot, rounds, result and rematch were seen working in Unreal Engine 5.9.0 on a Windows PC, played by an autopilot that presses the player's own keys. **No person has played it yet,** so how it feels is open.

## Start it on a Windows PC

You need Windows 10 or 11, Unreal Engine 5.9 from the Epic Games Launcher, Visual Studio 2022 or newer with the workload "Game development with C++", Python 3.13 from python.org, Git, and about 60 GB of free disk space including the engine. A graphics card with 8 GB of memory is a sensible minimum for the Ultra preset; at 3840 x 2160 more is better. The Low preset is meant for a GTX 1060.

In PowerShell, in the folder of the repository:

```powershell
powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 all
```

This makes the art, builds the game, imports the art, runs the tests and plays a minute without a window. Then:

```powershell
powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 play
```

The first start prepares shaders and can take many minutes. For 4K, choose Settings, Graphics, "Ultra (4K)" and the resolution, or add `-Width 3840 -Height 2160 -Fullscreen`.

The game also runs before the art is imported. It then shows plain shapes.

## Controls

| Action | Keyboard and mouse | Gamepad |
| --- | --- | --- |
| Move, look | WASD, mouse | sticks |
| Flick: a fast shot from a piece in hand; a push with empty hands | left mouse button | right trigger |
| Throw a piece; it stays where it lands | right mouse button | left trigger |
| Call it back through whoever stands on the line; hold for all of them | Q | left shoulder |
| Go to a piece and pick it up | E | Y (top) |
| Guard, as long as a piece is in hand | Ctrl or F | right shoulder |
| Point, line or triangle with the pieces that lie there | R | X (left) |
| Dash | Shift | B (right) |
| Jump, and again in the air | Space | A (bottom) |
| Look over the other shoulder | V | right stick, pressed |
| Show or hide the list of keys | H | |
| Guided training: next goal | Tab | |
| Menu | Esc | Menu |

## Two players

Menu, Duel, "Wait for a player on the network" on one PC; "Join over the network" with that PC's address on the other. Both must be in the same network, and Windows must allow the game through its firewall (UDP port 7777).

## Options for testing

Added to the map's name, for example `larch.ps1 play -Options "?Play=1?Opponent=Bot?BotLevel=Hard"`:

`?Play=1` starts a match at once. `?Opponent=Bot`, `Dummy` or `None`. `?BotLevel=Easy`, `Normal` or `Hard`. `?Element=Burr` or `Coal`, `?OpponentElement=` the same. `?Training=1` for no clock and no rounds. With `?Lesson=1` as well: the guided training. `?listen` lets a second player join.

For the command line itself, not after the map's name: `-LarchPilot` lets an autopilot play the player's fighter through the real keys (also through the whole guided training) and writes frame times to the log; `-LarchPreset=0` to `4` takes a graphics preset for one run, Low to Cinematic; `-LarchProfile` writes what the graphics card spends its time on.

## Where things are

| Folder | What |
| --- | --- |
| `Content/Data/LarchMoves.csv` | Every number of every move. Read at the start of a match; change it, start again |
| `Content/Data/LarchBotLevels.csv` | The bot's three levels |
| `Content/Data/Yard_01.json` | Where everything in the yard stands; written by the import from the art's own file |
| `Source/Larch/Combat` | Hits, damage, zones and the sums behind them |
| `Source/Larch/Abilities` | The moves |
| `Source/Larch/Pieces` | The three pieces |
| `Source/Larch/Character`, `Animation` | The fighter, how it walks and how it is animated |
| `Source/Larch/Match` | Rounds, sides, the way from menu to match and back |
| `Source/Larch/World` | The yard, the sky and the light, the scene behind the menu |
| `Source/Larch/UI` | What is on the screen, the menus |
| `Config/DefaultScalability.ini` | What each graphics preset switches on |

There are no Blueprints and no `.uasset` files in Git. The art is made by scripts under `Art/Larch` and imported by `tools/larch/import_larch.py`.
