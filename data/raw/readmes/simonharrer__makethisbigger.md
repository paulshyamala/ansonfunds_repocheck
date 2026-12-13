# /visual

> [!WARNING]
> **After a day with /visual, it is hard to go back.** Describing a change in words, without being able
> to point at it, suddenly feels very cumbersome.

[![“Make this bigger.” Visual mode for Claude Code: talk and point at your screen, and Claude changes the code.](media/keyvisual.png)](https://visual-mode.com)

**Show Claude what you mean.** Talk while pointing at anything on your screen with the mouse: /visual
captures the whole screen, not just a browser tab, and turns it into batches your coding agent can act on. You start it by typing `/visual` in your agent.

[![A real session: talking and pointing at the example app; afterwards the agent's four changes and its pull request](media/visual-mode-real-session.gif)](https://visual-mode.com/assets/real-session.mp4)

Built for and tested with Claude Code; the skill also loads in other agents that read the Agent Skills format
(Codex, Gemini CLI, opencode, …).

## Install

```sh
curl -fsSL https://visual-mode.com/install.sh | sh
```

For macOS with [Homebrew](https://brew.sh) (tested on Apple Silicon). The [installer](install.sh):

1. installs ffmpeg, whisper-cpp and uv with Homebrew, if they are missing
2. downloads the speech model (about 1.6 GB, once)
3. puts the tool in `~/.local/share/visual-mode` and links the command into `~/.local/bin`
4. for Claude Code, installs the visual-mode plugin: the `/visual` skill, and a monitor that hands Claude each
   batch as it arrives
5. installs the skill for other coding agents (`~/.agents/skills`: Codex, Gemini CLI, opencode, GitHub Copilot
   CLI, …), and for opencode 1.x its plugin

To update, run `visual-mode update` (your agent and the widget tell you when a new version is out), or run the
installer again. You can also [install by hand](docs/reference.md#install-by-hand), and there is an
experimental [Windows version](docs/reference.md#windows-experimental).

### As a Claude Code plugin

The installer adds the plugin when it finds the `claude` command. To add it yourself, for example when you
installed the tool before the plugin existed, type this in a Claude Code session:

```
/plugin marketplace add simonharrer/visual-mode
/plugin install visual-mode@visual-mode
/reload-plugins
```

or run this in the shell:

```sh
claude plugin install visual-mode --marketplace simonharrer/visual-mode
```

The plugin brings the `/visual` skill and a monitor that hands Claude each batch as it arrives, so Claude does
not have to keep a watch running itself. It does not install the tool: run the installer above first.

Claude Code lists every plugin skill with its plugin's name, so the `/` menu shows `/visual-mode:visual`. Typing
`/visual` works all the same.

- **Coming from the skill?** `visual-mode skill install plugin` installs the plugin and removes the personal
  copy in `~/.claude/skills/visual` (a backup goes to `~/.visual-mode/skill-previous`); two skills called
  `visual` would get in each other's way.
- **Update:** `claude plugin marketplace update visual-mode` and `claude plugin update visual-mode@visual-mode`,
  then restart Claude Code or run `/reload-plugins`.
- **Remove:** `claude plugin uninstall visual-mode@visual-mode`.

### Codex

Codex reads the same plugin from this repository:

```sh
codex plugin marketplace add simonharrer/visual-mode
codex plugin add visual-mode@visual-mode
```

Codex has no monitors either, so the agent follows the batches with `visual-mode watch --once`. Without the
plugin, Codex reads the skill from `~/.agents/skills`, where the installer puts it.

### GitHub Copilot

The same repository is a plugin for GitHub Copilot too: Copilot reads its Claude Code plugin manifest and the
skill. In the Copilot CLI:

```sh
copilot plugin marketplace add simonharrer/visual-mode
copilot plugin install visual-mode@visual-mode
```

In VS Code (agent plugins enabled), run **Chat: Install Plugin from Source** and enter `simonharrer/visual-mode`;
VS Code also finds plugins that the Copilot CLI installed. Copilot has no monitors, so the agent follows the
batches itself: it runs `visual-mode watch --once` in the background and starts it again after each batch.

### opencode

opencode reads the skill from `~/.agents/skills` (the installer puts it there). For opencode 1.x, visual-mode also
has a small plugin: with it, the agent calls one tool, `visual_mode_watch`, and every batch arrives in the session
as a message, without the agent keeping a watch running. The installer adds it when it finds opencode; by hand:

```sh
visual-mode skill install opencode   # copies it to ~/.config/opencode/plugin/visual-mode.js
```

Restart opencode to load it. opencode 2.x changed its plugin API; there the skill alone does the job.

## Use

Open your coding agent in the project you want to improve and type **`/visual`** (or say "start visual
mode"). A small floating widget appears. Press **Record**, talk and point, press **Implement**. Your agent
reads the batch, changes the code, and reports back in the widget.

/visual needs **Screen Recording** and **Microphone** permission for the app your agent runs in, for
example the terminal (System Settings, Privacy & Security). The widget shows a banner while one is missing.

In the widget you also pick where the agent puts its changes (a new pull request per batch, the default; commits
on main; one branch or pull request; or no instructions at all) and, with the display button next to the gear, the display that is recorded. **Discard** throws away
what was recorded but not sent yet. The display that is recorded has a frame around it, grey when ready, red
while recording and orange while paused with something not sent yet. **Log** unfolds the agent's latest message and the last batches you sent, each with what the agent made of it (implementing, done, a question) and a button that opens its pull request; click a batch to read what was said, with its
screenshots if you like and the model that transcribed it (or `visual-mode show <n>`), to play its video with sound
(`visual-mode video <n>`, for 24 hours), and to transcribe it again.
The gear opens the options: the microphone (with voice processing as in calls: less noise, an even level; and
recording the call too, so that the other people's words come along as their own lines), automatic sending, how your speech is transcribed (languages, speech
model, words to expect), shortcuts, and how long videos are kept. Speech can be transcribed three ways: with
whisper on your Mac (default), with the Mac's own speech recognition (macOS 26 or later; fast, weaker with jargon), or
with OpenAI, with your own API key (better with German and jargon, but your voice is then sent to OpenAI and billed
per minute).

To try it, serve [`example/`](example/), a small orders page with a few flaws on purpose, and say what bothers
you while pointing at it:

```sh
python3 -m http.server 8770 --bind 127.0.0.1 --directory example   # then open http://127.0.0.1:8770
```

## How it works

The widget records the screen you pick, your microphone, and the mouse cursor. That is the whole display, not a
browser tab, so it works with anything on it: an application you are coding for the browser, an architecture
diagram, an article you are drafting in Word, a slideshow you are building in Keynote. You can switch between
windows as you go. Your agent changes what lies behind it in the folder it runs in (the app's code, the diagram's
source, the article and the slideshow), so start it there.

Every batch becomes a folder with a `timeline.md`:

- **what you said**, transcribed locally with whisper.cpp (English and German by default; other languages
  can be set), or with the Mac's own speech recognition or OpenAI if you pick one in the options
- **where you pointed while you said it**: for each sentence, the moments the cursor rested or clicked, or you
  said a pointing word ("here", "look", "hier"),
  as a zoomed crop and a full-screen frame with a red ring around the cursor
- **what the screen did**: for each click, a frame of what it changed (or a note that nothing changed); pages
  that loaded, dialogs that opened, and messages that were shown only briefly, cropped to the area that changed
- **clicks** in between (navigation context) and an **end state** frame

When the frames do not show enough (a hover, an animation), your agent takes a closer look:
`visual-mode frames <n> --at 0:12` or `--at "words you said"` renders more frames from the batch's video.
When the transcript came out wrong, `visual-mode retranscribe <n> [mac|whisper|openai]` transcribes the batch again
from its video (kept with sound for 24 hours) and makes its timeline anew.

Your agent watches for new batches, reads them, and changes the code of whatever you were showing.

## Paste into a chat

No coding agent with a shell at hand? `visual-mode send --clipboard` sends the batch and puts it on the
clipboard instead of handing it to your agent: one image with the numbered frames, and the timeline as text that
refers to them. Paste it into claude.ai, ChatGPT, Cursor or any other chat with ⌘V. `visual-mode copy [n]` copies
an earlier batch, and `visual-mode shortcut copy ctrl+alt+c` gives it a key.

## Three ways to work with it

- **Review it together.** Go through your product in a call and improve it as you talk. Every improvement
  becomes its own pull request (Deliver: *New PR per batch*).
- **Build a feature together.** Discuss a new feature, decide on the go, and watch it take shape in a single
  feature branch (Deliver: *Branch / PR*).
- **Polish it on your own.** Browse through your product and fix the small details you never reported, because
  describing them was too cumbersome.

## Troubleshooting

Every action is logged to `~/.visual-mode/visual-mode.log` (rotated to `.log.1` at 5 MB): widget
clicks, CLI calls, each recorder (ffmpeg) start and stop with its pid, exit code and file size, sends,
batch processing, and uncaught errors with tracebacks. When a batch does not arrive, look there first.
`~/.visual-mode/app.log` has the app's raw stdout and stderr.

## Privacy

Everything runs locally; transcription uses a local whisper model, unless you pick OpenAI in the options (then
the sound of each batch is sent to OpenAI). With "record the call too" on (the default), the other people in a call
are recorded and transcribed as well: tell them, or turn it off (`visual-mode call off`). The video of each batch is kept for
24 hours with its sound, so that your agent can take a closer look and you can listen again, and is deleted then
(or when the widget next starts, if it is not running; `VISUAL_MODE_VIDEO_HOURS=0` deletes it right away). The
widget's local control port only takes commands from its command line, not from web pages. Batch folders in `~/.visual-mode/batches` (frames and
transcripts) stay until you delete them, and they contain whatever was on screen. Whatever your agent reads
from a batch is sent to its model provider like any other file it reads, and a batch pasted into a chat goes
to that chat's provider.

## Reference

[docs/reference.md](docs/reference.md) has the rest: every control of the widget, the command line
(`visual-mode help` lists it too), keyboard shortcuts, the skill, configuration, how recording works and why
no batch gets lost, Windows, installing by hand, and upgrading from makethisbigger or screenfeed.

## License

MIT, see [LICENSE](LICENSE).
