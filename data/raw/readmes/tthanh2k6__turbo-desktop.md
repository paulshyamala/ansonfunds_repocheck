# Turbo Desktop

MCP server that lets an AI agent operate Windows 10 and 11 apps through UI Automation, in the background, with approve and stop from your phone.

It reads apps as a compact UIA control tree with delta diffs, executes actions in the background through UIA patterns, blocks secret windows and password fields at the code layer, and lets you supervise or stop runs from your PC or an Android phone.

Requires Windows 10 or 11 and Python 3.12 or newer. The phone hub and Android app are optional.

```powershell
uvx turbo-desktop-mcp --install --client all
```

This registers the server in Claude Desktop, Claude Code, Cursor and Windsurf. Add `--dry-run` to preview the config paths and JSON without writing files. For a single client use `--client claude-desktop`.

## Examples

The agent lists windows, then reads one as a compact tree. One line per control:

```text
[w1:e12] <Button> "Save"
```

After the first read, `inspect_compact(window, onlyChanged=true)` returns only what changed (`*` added, `~` changed, `-` removed), so a click costs a few lines instead of a screenshot.

Acting on a control by ref, waiting for the tree to settle before the next snapshot:

```text
act(ref="w1:e12", action="click", settleMs=300)
```

For a WinForms menu item that opens a modal dialog, a keyboard shortcut avoids blocking the target app:

```text
act(window="w1", action="press_keys", keys="Ctrl+S")
```

Full tool list and options: [`desktop-mcp/README.md`](desktop-mcp/README.md).

## Install other ways

From a local checkout:

```powershell
cd desktop-mcp
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\turbo-desktop-mcp.exe --install --client claude-desktop
```

Full remote hub plus phone pairing:

```powershell
cd hub
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m turbo_hub setup
.venv\Scripts\python -m turbo_hub serve
```

In a second terminal, pair the Android app (`android\app\build\outputs\apk\release\app-release.apk`):

```powershell
hub\.venv\Scripts\python.exe -m turbo_hub pair
```

## Compared with a screenshot and click loop

| Screenshot and mouse-click loop | Where it breaks | `turbo-desktop-mcp` (v0.2.0) |
| :--- | :--- | :--- |
| Full `1280x720` PNG capture on every step (`19,664` tokens, `116.4 KB` across 4 tasks) | Burns vision quota, adds seconds of latency per turn, and hits MCP 1 MB payload caps | Compact UIA tree + `onlyChanged=true` delta diffs (`2,313` tokens, `6.5 KB` across the same 4 tasks in [`desktop-mcp/BENCH.md`](desktop-mcp/BENCH.md), `8.5x` fewer tokens and `17.8x` smaller payload) |
| Moves the physical cursor (`SetCursorPos`) and steals window focus on every click | Any mouse movement or keystroke from you derails the click coordinates | Calls UIA patterns (`Invoke`, `Value`, `SelectionItem`, `Toggle`) in the background (`via: "pattern"`). When real input is required (`via: "input"`), waits for 5 s of user idle, locks physical input, lights an orange monitor frame, and releases on `Esc` x3 |
| Blind `sleep()` after clicks and raw image coordinates | Reads half-rendered dialogs, misclicks on 125%/150% DPI displays, or hangs for 40 s on a busy Electron/IDE window | Per-monitor DPI awareness, `settleMs` (`100-1000` ms) UIA quiet wait until the tree stops changing, `4.0 s` per-window UIA timeout (`TURBO_DESKTOP_WINDOW_TIMEOUT`), and `[desktop.apps] exclude_processes` |
| Captures whatever is on screen and clicks any pixel coordinate | Exposes `.env` files and password managers to the model, or clicks Send/Delete/Pay without asking | Hard-floor deny zone blocks `IsPassword` fields, `.env`/`.pem`/`.kdbx` windows, Bitwarden/1Password/KeePassXC, and self-approval prompts. Per-action rules (`easy`/`balanced`/`strict`) prompt locally or on Android via ECDSA P-256 (`Turbo Remote`) |
| Requires external VLM calls or multi-GB PyTorch/YOLO weights for custom UI | Heavy GPU install or third-party telemetry | Built-in Windows 10/11 `Windows.Media.Ocr` fallback (`treeEmpty: true`, `[w1:o3] @x,y` refs) with zero external weights and zero telemetry |


## Components

The repository has four components that work together or standalone:

| Directory | Component | Description |
| --- | --- | --- |
| `desktop-mcp/` | Standalone MCP server (`v0.2.0`, Python 3.12+) | Exposes 9 UIA + Windows OCR tools (`windows_list`, `inspect_compact`, `act`, `batch_actions`, `launch_app`, `wait_for`, `window_control`, `screenshot`, `system_state`) and a one-command installer (`turbo-desktop-mcp --install`). Works standalone in Claude Desktop, Claude Code, Cursor, Windsurf, or any stdio MCP client. Full guide: [`desktop-mcp/README.md`](desktop-mcp/README.md). |
| `hub/` | Control hub (Python FastAPI) | Runs on the PC (`127.0.0.1`, LAN, or Tailscale; never `0.0.0.0`), manages headless agent runs (`claude -p --output-format stream-json` or pluggable CLI commands), enforces ECDSA P-256 request/event signing and RFC 6238 TOTP sessions, relays dangerous-action approvals and redacted live screen frames (`/screen.jpg`), and hooks Claude Code's `PermissionRequest` prompt. Full guide (Vietnamese): [`hub/README.md`](hub/README.md). |
| `android/` | Turbo Remote (`dev.turbodesktop.remote`) | Kotlin + Jetpack Compose Android client (`minSdk 29`). Pairs via local QR code using non-exportable Android Keystore EC P-256 keys (plain + biometric-gated), dispatches tasks, answers approval prompts with cropped control previews, views redacted desktop frames with native-pixel pinch-to-zoom, inspects the audit log, and triggers emergency `STOP`. |
| `relay/` | Wake-on-LAN relay (Python stdlib) | Lightweight signed HTTP listener for an always-on LAN device (such as a Raspberry Pi or rooted tablet) to send magic packets when the PC is powered off over Ethernet. |

## How UIA automation saves tokens and avoids focus fights

1. `windows_list` enumerates top-level windows (`w1`, `w2`, ...), skips any process listed in `[desktop.apps] exclude_processes`, hides secret windows, and flags elevated processes (`elevated: true, actionable: false`).
2. `inspect_compact` walks the UIA tree on a dedicated COM thread with a `4.0 s` per-window timeout (`TURBO_DESKTOP_WINDOW_TIMEOUT`) and formats one line per actionable control (`[w1:e12] <Button> "Save"`), summarizing repeated sibling rows and supporting `onlyChanged: true` diffs (`*` added, `~` changed, `-` removed). Custom-drawn windows with an empty UIA tree automatically fall back to Windows OCR (`treeEmpty: true`, `[w1:oN]` click refs).
3. `act` and `batch_actions` invoke UIA patterns (`Invoke`, `Value`, `SelectionItem`, `Toggle`, `ExpandCollapse`, `Scroll`) first so the physical mouse cursor and window focus stay untouched (`via: "pattern"`). Pass `settleMs` (`100` to `1000` ms) to wait until the UIA tree stops changing after a click or dialog open before taking a delta snapshot. When an app requires simulated mouse or keyboard input (`via: "input"`), `desktop-mcp` waits until the owner has been idle for 5 seconds, pauses physical input with low-level hooks for that step (or the whole remote task), lights an orange border around every monitor, and restores focus afterwards.
4. All screen-derived text is wrapped in `<<<SCREEN_CONTENT ...>>>` boundaries so text inside untrusted documents or windows is marked as data.

## Security floor (active in every preset)

Turbo Desktop ships three presets (`easy`, `balanced`, `strict`, configured in `turbo-desktop.toml`), all sharing a non-configurable floor:

- Immediate `STOP` and owner takeover: `Ctrl+Alt+Shift+K` on the PC or the red `STOP` button in the Android app kills the agent job object and blocks every tool call until resumed. Pressing `Esc` three times within 1.5 s releases the physical input lock immediately (`owner_took_over: true`).
- Secret-window and password floor: UIA `IsPassword` fields are never read or typed (except via `$secret:NAME` local placeholders). Windows matching secret title patterns (`.env`, `credentials`, `.pem`, `.kdbx`, `password`, `api key`, password managers) and owner-approval dialogs (`Claude Code needs approval`, `Credential Dialog Xaml Host`) are denied across `inspect_compact`, `act`, `screenshot`, and OCR, and blacked out in `GET /screen.jpg`.
- Signed remote protocol: non-localhost requests require an ECDSA P-256 signature over `METHOD\nPATH?QUERY\nSHA256(body)\nTS\nNONCE` within a 60 s window, replay-checked nonces, and an active session (with single-use TOTP + biometric signature in `balanced`/`strict`). Hub responses and SSE events are signed by the hub's pinned P-256 key so the phone rejects spoofed endpoints. Pairing and admin routes reject proxy and tunnel headers.
- Hash-chained audit logs: both `desktop-mcp` and `hub` record every tool call, rule match, and approval decision in append-only JSONL chained with SHA-256 (`python -m turbo_hub verify-audit`).

## Verification and test results

Tests use isolated C# WinForms/WPF fixture apps (`desktop-mcp/tests/fixtures/*.cs`), acquire a shared `%TEMP%\turbo-desktop-test.lock` so suites never collide, and default to `TURBO_DESKTOP_NO_INPUT=1` so your mouse, keyboard, and open windows are never touched during test runs:

```powershell
# 1. desktop-mcp unit and fixture integration suite (237 tests)
desktop-mcp\.venv\Scripts\python.exe -m pytest desktop-mcp\tests -q

# 2. hub and Wake-on-LAN relay suite (125 tests)
hub\.venv\Scripts\python.exe -m pytest hub\tests -q
hub\.venv\Scripts\python.exe -m pytest relay\tests -q

# 3. Android JVM unit tests and release APK (22 tests; requires JDK 17)
cd android
.\gradlew.bat :app:testDebugUnitTest :app:assembleRelease
```

Field validation (`FIELD_REPORT.md` and `desktop-mcp/FIELD_REPORT.md`, 20 Nov 2026): 29/30 desktop field tasks passed (UWP `CalculatorApp.exe` inside `exebox` desktop isolation is the single known skip), alongside full Android 16 emulator E2E verification of pairing, TOTP session start, strict approval allow/deny, `STOP`, `Esc` x3 takeover, TCP-proxy network drop reconciliation, and hub restart recovery.

## Known limits

- Elevated windows (`elevated: true`), UAC prompts, and the Windows lock screen cannot be driven from a non-admin process due to Windows UIPI and the secure desktop.
- Calling UIA `Invoke` on a WinForms `ToolStripMenuItem` that opens a modal dialog blocks inside the target app's modal loop; `act` returns after 2.5 s with `pending: true` and marks the process `blocked: true` until the modal closes. Prefer keyboard shortcuts such as `Ctrl+S` for menu items that open modal dialogs.
- Windows DPAPI (`CurrentUser`) protects stored hub keys against file copying to another machine, not against malware running under the same Windows user account.
- Wake-on-LAN requires wired Ethernet, BIOS/NIC magic-packet support, and an always-on device on the same LAN running `relay/wol_relay.py`.
