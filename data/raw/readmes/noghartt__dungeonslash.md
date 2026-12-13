# DungeonSlash

[![A templar takes a ghoul's head in the Ossuary](docs/media/shot-ossuary-decapitation.png)](https://dungeonslash.noghartt.dev)

A gothic autobattle roguelike dungeon crawler for the browser, seen in first person through your hunter's eyes:
pixel art lit by torch and candle, a brutal grid inventory, body-part injuries (limbs come off, heads too), stress and
madness, a PoE-style passive tree, scroll spells and procedural dungeons. Every pixel and every note is generated in
code; there are no asset files.

**Play it at [dungeonslash.noghartt.dev](https://dungeonslash.noghartt.dev)** · [watch the trailer (MP4, 27 s, with
sound)](docs/media/trailer-full.mp4) · [the 13 s fight cut](docs/media/trailer.mp4)

It plays on phones and tablets too (iOS Safari, Android Chrome), in landscape, with the same art: add it to the home
screen for the whole screen without browser bars (or tap the fullscreen plate in the corner on Android and iPad).
How the shell treats small screens: [`docs/adr/0027-mobile.md`](docs/adr/0027-mobile.md).

[![The trailer, how it plays: gear up in Gravenhold, pack the grid inventory, write your tactics, watch them fight (click for the MP4 with sound)](docs/media/trailer-full-poster.png)](docs/media/trailer-full.mp4)

<table>
<tr>
<td width="50%"><img src="docs/media/shot-ember-volley.png" alt="Ember Volley in the Ossuary"><br><sub>The occultist's Ember Volley sets an Ossuary hall alight.</sub></td>
<td width="50%"><img src="docs/media/shot-cathedral-cleaver.png" alt="A cleaver in the Crimson Cathedral"><br><sub>A hunter's cleaver takes a blood cultist's arm in the Crimson Cathedral.</sub></td>
</tr>
<tr>
<td><img src="docs/media/shot-bone-warden.png" alt="The Bone Warden, Unbound"><br><sub>The Bone Warden tears its ribs away and comes apart into a storm with hands.</sub></td>
<td><img src="docs/media/shot-deaths-door.png" alt="Death's Door in the dark"><br><sub>Light 12, paranoid, at Death's Door: the dark and the mind close in.</sub></td>
</tr>
<tr>
<td><img src="docs/media/shot-equipment.png" alt="The Equipment sheet"><br><sub>The Equipment sheet (<kbd>I</kbd>): a painted hero doll in eleven relics.</sub></td>
<td><img src="docs/media/shot-title.png" alt="The title screen"><br><sub>Gravenhold under the blood moon.</sub></td>
</tr>
</table>

![The bestiary: every creature and boss of the three dungeons](docs/media/bestiary.png)
<sub>Every creature and boss, straight from the asset catalog (`/fp-catalog.html#actors`).</sub>

## Run it

```sh
nix develop -c pnpm install
nix develop -c pnpm dev      # http://localhost:5173
```

* `/` the game · `/fp-catalog.html` the first-person asset catalog (composed game frames, rooms, enemies, view models,
  animations, spell attacks, mind effects, items, uniques; `?t=<ms>` freezes time; local only, left out of the
  deployed build) · `/gallery.html` every generated
  sprite, room, icon and effect · `/jukebox.html` the score and SFX
* Useful URL parameters: `?fresh=1` (ignore the saved game), `?seed=N`, `?new=1&origin=templar` (start a game at boot),
  `&dungeon=ossuary&room=combat&choice=fight` (walk straight into a fight); all of them in
  [`src/app/README.md`](src/app/README.md)

## How it plays

You build a hero (equipment, a grid inventory, a passive tree, prepared scrolls and an ordered list of tactics) in the
village of Gravenhold, then watch that build fight its way down a procedurally generated dungeon. Fights resolve
themselves by your tactics; you can pause, change speed, use a belt item or flee. Limbs get mangled and severed, eyes
are lost, minds break. Die and you lose what you carried, except the secure pouch; the Gravedigger drags you home and
bills you for it. Kill a level's boss and choose: return with the loot, or descend.

[![The 13 s fight cut: click for the MP4 with sound](docs/media/trailer.gif)](docs/media/trailer.mp4)
<sub>The fight cut (13 s): heads, arms, the Ember Volley, the Bone Warden, the dark.</sub>

## Verify it

```sh
nix develop -c pnpm verify          # typecheck, unit tests, layer boundaries, build, smoke, every e2e scenario
nix develop -c pnpm verify --full   # + art lint, audio check, sim fuzz, expedition statistics
nix develop -c pnpm sim:balance     # seeded fight matrix against the balance targets
nix develop -c pnpm sim:expeditions # bot-played expeditions against the expedition targets
```

What each tool proves and how to read its artifacts: [`docs/TESTING.md`](docs/TESTING.md).

The trailers and the screenshots above are filmed from the built game by `nix develop -c pnpm build && nix develop -c
pnpm trailer` (the fight cut and the screenshots) and `nix develop -c pnpm trailer --cut full` (the full trailer)
([`scripts/trailer.mjs`](scripts/trailer.mjs)): seeded fights of the real sim and game states built with it, stepped
frame by frame on a virtual clock, the UI driven by real mouse input, with the game's own sound and score; it needs
Chrome and ffmpeg.

## Documents

[`docs/GDD.md`](docs/GDD.md) (design) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (layers, ownership, commands) ·
[`docs/ART_DIRECTION.md`](docs/ART_DIRECTION.md) (style bible) · [`docs/systems/`](docs/systems) (character, items,
combat, world: formulas and tables) · [`docs/adr/`](docs/adr) (decisions, with an index) · [`TODO.md`](TODO.md)
(what is done, known open items, open decisions).

## License

[CC BY-NC 4.0](LICENSE) © Guilherme Ananias ([noghartt](https://github.com/noghartt)): free to use, share and modify with
credit and a link back; no commercial use, by anyone, the author included (see the pledge in [LICENSE](LICENSE)).
