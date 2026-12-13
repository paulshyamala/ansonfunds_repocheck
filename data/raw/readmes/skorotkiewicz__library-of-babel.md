# Library of Babel

A SvelteKit and Three.js exploration of a deterministic hexagonal library.

Walk between generated rooms, open volumes, search pages, and share a room with other connected readers through WebSocket presence and chat.

## Library layout

Short hallways connect the hexagonal reading rooms on each floor. Every fourth hallway has stairs to the floors above and below.

![Library floor plan showing reading rooms, connecting hallways, and stairs between floors](./library-layout.svg)

## Run

```sh
bun i
bun run dev
```

Open `http://127.0.0.1:5173/`.

Multiplayer is disabled by default. To start with chat or reader presence, set `BABEL_WEBSOCKET=1`.

```sh
BABEL_WEBSOCKET=1 bun run dev
```

The same flag works with `bun run preview`.

On Vercel, set `BABEL_WEBSOCKET=1` for the deployment and enable [Fluid compute](https://vercel.com/docs/functions/websockets). Room presence, chat, and guestbook entries are shared by readers connected to the same Function instance. Vercel can put readers on different instances, and each instance's memory is cleared when it stops.

## Scripts

```sh
bun run check
bun run build
bun run preview
```

## Notes

- Rooms use axial hex coordinates: `q`, `r`, and calculated `s`.
- Book text is generated from room, wall, shelf, volume, and page address.
- When enabled, room presence and chat use `/babel-ws` in Vite dev and preview or on Vercel.
