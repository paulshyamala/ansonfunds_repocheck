# OIM

[![ci](https://github.com/oim-media/oim/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/oim-media/oim/actions/workflows/ci.yml)
[![npm](https://img.shields.io/npm/v/@oim-media/player-oim?label=npm)](https://www.npmjs.com/package/@oim-media/player-oim)
[![pub.dev](https://img.shields.io/pub/v/oim_flutter?label=pub.dev)](https://pub.dev/packages/oim_flutter)
[![crates.io](https://img.shields.io/crates/v/oim-media?label=crates.io)](https://crates.io/crates/oim-media)
[![Maven Central](https://img.shields.io/maven-central/v/media.oim/oim-sdk?label=maven)](https://central.sonatype.com/artifact/media.oim/oim-sdk)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

Documentation: [English](https://oim.media/docs/) · [Español](https://oim.media/docs/es/)

OIM is an open format for interactive images. An `.oim` file is a PNG that also
carries signed, layered and animated content in a metadata chunk. It still opens
as an ordinary image anywhere; OIM-aware players compose the layers, animations
and interactions on top of it.

![The same file shown by an img tag and by oim-player, which cycles its embedded languages](.github/assets/oim-vs-png.gif)

Both panels load the same file, [`la-luz.oim.png`](https://oim.media/la-luz.oim.png).
Download it and open it in any image viewer: it is a normal PNG. The ten
translations travel inside it. Live demos: [oim.media](https://oim.media) ·
[shop.oim.media](https://shop.oim.media) · [mark.oim.media](https://mark.oim.media).

## Packages & Applications

| Package / App | What it is |
|---|---|
| [`@oim-media/core`](packages/core/README.md) | Contract schema, binary reader, canonical form and the render rules shared by every player. |
| [`@oim-media/player-oim`](packages/player-oim/README.md) | `<oim-player>` web component for `.oim` images. |
| [`@oim-media/spec`](packages/spec/README.md) | Language-neutral contract: JSON Schema, binary and canonical specifications, conformance vectors and the public player keys. |
| [`@oim-media/cli`](packages/cli/README.md) | Command-line tool (`oim`) to inspect, verify, extract, pack and upgrade `.oim` files to 2.0. |
| [`@oim-media/remark-oim`](packages/remark-oim/README.md) | Zero-dependency Markdown plugins (`remark` / MDX and `markdown-it` / VitePress) that render `.oim.png` and `.oim` images as `<oim-player>` with `<img>` fallback. |
| [`@oim-media/react`](packages/react/README.md) | SSR-safe React component (`<OimPlayer />`) for Next.js, React 18/19, and Remix with typed events, `Blob`/`File` support, and `<img>` fallback. |
| [`@oim-media/viewer-desktop`](apps/viewer-desktop/README.md) | Native desktop viewer (Windows, macOS, Linux) built with Tauri v2, `@oim-media/player-oim`, and `@oim-media/core`. |
| [`oim_flutter`](sdks/flutter/README.md) | Native Dart/Flutter SDK: reads, verifies offline and renders `.oim` files with the `OimPlayer` widget. |
| [`oim-media` (Rust)](sdks/rust/README.md) | Rust crate (`oim` library): reads, verifies offline and interprets `.oim` files. No renderer. |
| [`oim-native` (Rust / C / C++ / C#)](https://github.com/oim-media/oim-native) | Native PC/systems CPU renderer (`oim-render`) and C ABI (`liboim` + `oim.h`) for rendering signed `.oim.png` directly to `RGBA8`/PNG with zero WebView. |
| [`viewer-flutter`](apps/viewer-flutter/README.md) | Native viewer for Android, iOS and Windows built on `oim_flutter`. |
| [`oim-sdk` (Android)](sdks/android/README.md) | Native Kotlin/Jetpack Compose SDK: reads, verifies, caches and renders `.oim` files with `OimAsyncPlayer`. |
| [`viewer-android`](apps/viewer-android/README.md) | Sample Android viewer built on the Android SDK: library gallery, full-screen viewer, device-language files. |

## Install

```bash
pnpm add @oim-media/player-oim   # npm (web component)
pnpm add @oim-media/react        # npm (React / Next.js / Remix component)
pnpm add @oim-media/remark-oim   # npm (Markdown: VitePress, Docusaurus, Astro, MDX)
flutter pub add oim_flutter       # pub.dev
cargo add oim-media               # crates.io
```

No token or registry configuration is needed.

Start with [`@oim-media/player-oim`](packages/player-oim/README.md) to embed a file in
a page, or [`@oim-media/core`](packages/core/README.md) to read or write metadata.

## Develop

This is a pnpm workspace; use pnpm only.

```bash
pnpm install
pnpm build         # core, player-oim, scene, cli, remark-oim, react and viewer-desktop
pnpm test          # unit tests of core, player-oim, scene, cli, remark-oim, react and viewer-desktop
pnpm typecheck     # the typecheck scripts of all workspace packages and viewer-desktop
pnpm conformance   # the conformance vectors in packages/spec/vectors
pnpm test:tools    # the release and packaging scripts in tools/
pnpm check:licenses
```

`pnpm conformance` must stay green for any change to the format, serialization or
rendering. The vectors are described in [`packages/spec`](packages/spec/README.md).
To check a release before tagging, run `node tools/versions.mjs vX.Y.Z` and
`node tools/pack-contents.mjs` after `pnpm build`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and [CHANGELOG.md](CHANGELOG.md) for what changed in each release.

## Versioning

The three packages, both viewers and the Rust and Flutter SDKs are released
together under one version, and a release tag
(`vX.Y.Z`) names it. That version must equal the format version, `CONTRACT_VERSION`
in `packages/core/src/compatibility.ts`. See the [spec](packages/spec/README.md#versioning).

- **Minor**: a new node type or field. Older readers ignore what they do not know.
- **Major**: only when an older `.oim` would render differently.
- **Patch**: fixes to how something is drawn, with no change to the format.

## License

Code is licensed under the [Apache License 2.0](LICENSE). The "OIM" name and the
"OIM compatible" mark are not licensed under Apache-2.0; see [NOTICE](NOTICE).

## Security

Report vulnerabilities privately to devs@oim.media, not in public issues. See
[SECURITY.md](SECURITY.md).
