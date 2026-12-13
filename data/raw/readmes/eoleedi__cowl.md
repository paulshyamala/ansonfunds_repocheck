<p align="center">
  <img src="app/Assets/app-icon.png" width="128" height="128" alt="Cowl app icon: a cowled figure with its face hidden in shadow">
</p>

<h1 align="center">Cowl</h1>

<p align="center">Hide unwanted monitor audio outputs from your Mac's audio menu</p>

<p align="center">
  <a href="https://github.com/eoleedi/cowl/releases/latest"><img src="https://img.shields.io/github/v/release/eoleedi/cowl?label=version" alt="Latest release version"></a>
  <img src="https://img.shields.io/badge/Apple_Silicon-arm64-black?logo=apple&logoColor=white" alt="Apple Silicon arm64">
  <img src="https://img.shields.io/badge/macOS-13%2B-black?logo=apple&logoColor=white" alt="macOS 13 or later">
  <a href="https://buymeacoffee.com/eoleedi"><img src="https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?logo=buymeacoffee&logoColor=000" alt="Buy Me a Coffee"></a>
</p>

Cowl hides unwanted monitor audio outputs from your Mac's audio menu. Choose which monitors to hide, and Cowl reapplies your settings when they reconnect.
It leaves built-in speakers, USB audio devices, and Bluetooth audio alone.

> Cowl is experimental. It uses private macOS APIs and temporary EDID overrides, which may briefly make your screen flicker. Some monitors, docks, adapters, and macOS versions are unsupported, so Cowl may not remove the audio output. It does not change monitor firmware.

## Installation

### Menu-bar app

To install with Homebrew:

```sh
brew install --cask eoleedi/tap/cowl
open -a Cowl
```

Or download the app from [Releases](https://github.com/eoleedi/cowl/releases).

### Command-line service

To run Cowl as a background service without the menu-bar app:

```sh
brew install --formula eoleedi/tap/cowl
cowl --setup
cowl --check
brew services start cowl
```

To change monitors, run `cowl --setup` again, then `brew services restart cowl`.
To stop and disable automatic startup, run `brew services stop cowl`.
See `cowl --help` for all CLI options.

## How it works

Cowl requests a temporary override of a selected monitor's EDID, the capabilities it advertises to macOS, with audio capabilities removed. The watcher reapplies the override when the monitor reconnects. When stopped gracefully, it requests factory EDID behavior. Cowl does not mute an output, reroute audio, or install a virtual audio driver.

- Monitors with the same exact EDID name share a setting.
- Run only one watcher: the app or the service. Stop the service before enabling the
  app. Quit the app and disable Launch at Login before switching to the service.
- Do not run another EDID override tool at the same time.
- Restoration requests factory behavior, not a previous override from another tool.

## Troubleshooting

If the audio output is still visible, check that you selected the correct monitor, then try reconnecting it. Some display paths do not expose the required APIs. If macOS restricts the private APIs, signing alone may not resolve the problem.

If the screen looks wrong or audio does not return, pause or quit Cowl (or stop the service), then disconnect and reconnect the monitor.

If another watcher is running, use either Cowl's app or its Homebrew service.
For an older installation, also stop `hide-monitor-audio` before enabling Cowl.

| Data                       | Location                                                     |
| -------------------------- | ------------------------------------------------------------ |
| Shared app/CLI preferences | `~/.config/cowl/config.json`                               |
| Original EDID backups      | `~/Library/Application Support/Cowl/backups/`              |
| App watcher log            | `~/Library/Logs/Cowl/watcher.log`                          |
| Service logs               | `$(brew --prefix)/var/log/cowl.log` and `cowl.error.log` |

App diagnostics are under **Troubleshooting**. For service status, run `brew services info cowl`. See [config.example.json](config.example.json) for advanced preferences. Custom EDID paths are resolved relative to the config file.

## Uninstall

For the app, disable **Launch at Login**, quit Cowl, then:

```sh
brew uninstall --cask cowl
```

For the service:

```sh
brew services stop cowl
brew uninstall --formula cowl
```

Preferences, logs, and backups remain on disk. For a manual app installation, disable Launch at Login, quit, and move Cowl.app to the Trash.

## Build locally

Install Xcode Command Line Tools (`xcode-select --install`), then run on an
Apple Silicon Mac:

```sh
bash scripts/build-app.sh
open dist/Cowl.app
```

Homebrew is not required for source builds. For the CLI instead:

```sh
bash cowl.sh --setup
bash cowl.sh --check
bash cowl.sh --watch
```

Press Ctrl-C to stop the foreground watcher.

## App updates

New builds include a Sparkle update feed at
[appcast.xml](https://github.com/eoleedi/cowl/releases/latest/download/appcast.xml).
Release automation signs each update archive with a separate Ed25519 key and
verifies it against the public key embedded in the app before publishing.
This does not replace Apple Developer ID signing or notarization.

The original v0.1.0 app has no feed configured. Once the next release is published,
install it through Homebrew or download it once to enable in-app update checks.
The feed starts empty until that release; v0.1.0 archives are unchanged.

## Development

```sh
python3 -m unittest discover -s tests -v
```

Tests compile the CLI and native menu tests, use temporary preferences, and do
not apply display overrides. See [CONTRIBUTING.md](CONTRIBUTING.md) for reporting
issues and testing hardware safely.

## License

[MIT](LICENSE)
