<p align="center">
  <img src="docs/app-icon.png" alt="PhotoMate app icon" width="128" height="128">
</p>

# PhotoMate

A simple photo editor for macOS. Crop, rotate, color correct, add a film look or remove the background, then save as PNG or JPG. Everything runs on your Mac and nothing is saved except the file you export.

<p align="center">
  <img src="docs/screenshots/main.jpg" alt="PhotoMate main window" width="900">
</p>

## Do you love this project? Sponsor it!

Your sponsorship pays for PhotoMate maintenance and for building new features.

<p align="center">
<a href="https://github.com/sponsors/pkminhas"><img src="https://img.shields.io/badge/Sponsor_on_GitHub-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white&style=for-the-badge" alt="Sponsor on GitHub"></a>
  <a href="https://ko-fi.com/pkminhas"><img src="https://img.shields.io/badge/Support_on_Ko--fi-%E2%98%95-ff5e5b?logo=kofi&logoColor=white&style=for-the-badge" alt="Support on Ko-fi"></a>
</p>

## Table of contents

- [Features](#features)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Compile and install for personal use](#compile-and-install-for-personal-use)
- [License](#license)

## Features

**Simple layout**
- One window, with every tool visible at once. No tool is hidden in a menu or behind a mode switch

**Open**
- Open button or Cmd+O, drag a file onto the window, or "Open With" from Finder
- JPEG, PNG, HEIC and TIFF. RAW files are not supported

**Crop and rotate**
- Crop with draggable handles. Aspect presets: Free, Original, 1:1, 4:3 and 16:9
- Re-entering crop shows the whole image, so a crop can be widened again
- Rotate in 90 degree steps, plus an angle slider that moves 1 degree at a time. Empty corners are trimmed automatically

<p align="center">
  <img src="docs/screenshots/crop.jpg" alt="Cropping a photo" width="900">
</p>

**Color**
- Exposure, Contrast, Highlights, Shadows, Saturation, Temperature and Tint, with a live preview
- Double-click a slider to reset it, or reset all color at once

**Filters and grain**
- Built-in looks: B&W, Noir, Sepia, Warm Film, Cool Film, Faded and Vivid
- Film grain with an intensity slider

<p align="center">
  <img src="docs/screenshots/filters.jpg" alt="A film filter with grain" width="900">
</p>

**Background removal**
- Removes the background behind people, on your Mac, using Apple's Vision framework. Objects a person is holding are usually kept
- Removed areas are transparent and show as a checkerboard

<p align="center">
  <img src="docs/screenshots/background-removed.jpg" alt="Background removed" width="900">
</p>

**Undo and redo**
- Every edit can be undone and redone. One slider drag is one step
- Edits are non-destructive: the original image is never changed while you edit

**Export**
- Save as PNG or JPG, with a quality slider for JPG
- PNG keeps transparency. JPG fills transparent areas with white
- The source color profile, such as Display P3, is kept
- Optional "Keep EXIF metadata" for camera, lens and capture date details. Location is always removed

**Overwrite original**
- Saves the edited image in the original's folder, as PNG if it has transparency and JPG otherwise, without metadata, and deletes the original

**Privacy**
- Photos, previews and edit history are held in memory only. No autosave, drafts, caches or temporary files
- Nothing is uploaded. Background removal runs on your Mac
- A warning appears before closing, quitting or opening another image with edits that have not been exported

## Keyboard shortcuts

| Action | Shortcut |
|---|---|
| Open | Cmd+O |
| Export | Cmd+S |
| Overwrite original | Shift+Cmd+S |
| Undo / Redo | Cmd+Z / Shift+Cmd+Z |
| Zoom in / out / fit | Cmd+= / Cmd+- / Cmd+0 |
| Crop | C |
| Apply / cancel crop | Return / Esc |

## Compile and install for personal use

PhotoMate is not distributed through the App Store. You build it yourself and run it on your own Mac.

### Requirements

- macOS 26 or later
- Xcode 26 or later

No Apple Developer account is needed. The app is signed locally to run on your own Mac.

### Build from the command line

```bash
git clone https://github.com/pkMinhas/PhotoMate.git
cd PhotoMate
xcodebuild -project PhotoMate.xcodeproj -scheme PhotoMate -configuration Release \
  -derivedDataPath build build
```

### Install

```bash
cp -R build/Build/Products/Release/PhotoMate.app /Applications/
```

Then open PhotoMate from Applications or Spotlight.

### Build with Xcode

1. Open `PhotoMate.xcodeproj` in Xcode.
2. Choose Product > Run to build and launch the app.

### Run the tests

```bash
xcodebuild -project PhotoMate.xcodeproj -scheme PhotoMate test -destination 'platform=macOS'
```

The README screenshots are made by `PhotoMateTests/ScreenshotTests.swift`. See that file for how to run it.

## License

MIT - see [`LICENSE`](LICENSE).

The sample photos in the screenshots are from Unsplash, released under CC0: ["Adventurous Mountain Hikes"](https://commons.wikimedia.org/wiki/File:Adventurous_Mountain_Hikes_(Unsplash).jpg) and ["Smiling girl holding a blue smoke flare"](https://commons.wikimedia.org/wiki/File:Smiling_girl_holding_a_blue_smoke_flare_(Unsplash).jpg).
