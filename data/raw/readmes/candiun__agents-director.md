# Agents Director

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/candiun/agents-director/actions/workflows/ci.yml/badge.svg)](https://github.com/candiun/agents-director/actions/workflows/ci.yml)

**A desktop workspace for the instructions you give coding agents.**

Write and organize `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, and other Markdown instructions. Reuse the pieces that work across projects, compare different versions, and keep your files under your control.

Agents Director is early-stage software targeting macOS, Linux, and Windows. Cross-platform packaging and desktop workflows are still being verified; see [PLAN.md](PLAN.md). You can edit and organize instructions without an AI provider.

![Agents Director with an instruction document and reference pane](media/screenshots/reference-pane.png)

## What you can do

- Open and edit Markdown files from your computer, with tabs, draft recovery, and handling for changes made outside the app.
- Keep complete instructions as blueprints and reusable passages as snippets. Fork an item to make a separate copy, or export it to a project.
- Compose a document with references alongside it. Pick passages to insert, collect them temporarily, or save them as snippets.
- Compare two versions of your instructions in the Playground. Give both the same task and reference files, inspect their responses, and revisit earlier passes during the session. When a reference changes on disk, choose whether to update its temporary copy.
- Browse the SkillMD catalog and preview Markdown from GitHub for ideas.
- Review AI-generated edits and choose which changes to apply. Connect a remote provider or use a local model through an OpenAI-compatible endpoint.
- Explore a document outline, word counts, estimated tokens, and token distribution by section.

### Instruction Playground

Compare two instruction variants with a shared task and context.

![Playground welcome screen](media/screenshots/playground-home.png)

![Two instruction variants in the Playground](media/screenshots/playground-comparison.png)

![Highlighted differences between instruction variants](media/screenshots/playground-diff.png)

Analyze a pass to compare the responses, inspect supporting evidence, and record your own preference. The assessment covers one pass and does not establish causation.

![Playground analysis summary with a task-specific assessment](media/screenshots/playground-analysis-summary.png)

![Expanded analysis finding with response evidence](media/screenshots/playground-analysis-details.png)

![Side-by-side comparison of response behaviors and evidence](media/screenshots/playground-analysis-side-by-side.png)

### Compose with references

Keep a source beside your draft and choose where to insert a passage.

![Choosing where to insert a reference passage](media/screenshots/reference-insertion.png)

### AI assistant

Analyze an instruction document, inspect evidence for each finding, and choose which improvements to review before applying changes.

![AI assistant beside an instruction document](media/screenshots/ai-assistant.png)

Editing, library management, and export work offline. GitHub, marketplace discovery, and remote AI providers require network access. Local models can be used with an OpenAI-compatible endpoint such as LM Studio. API keys are stored in platform credential storage.

## Get started

### Install on macOS from source

After cloning the repository, install Node.js 22.12 or newer, stable Rust, and the [macOS prerequisites for Tauri](https://v2.tauri.app/start/prerequisites/). From the repository folder, run:

```sh
npm run build:macos
```

The command installs dependencies, builds a release installer, and opens its folder in Finder. Open the `.dmg` file, then drag **Agents Director** onto **Applications**. Launch it from Applications; the cloned repository is no longer needed to run the installed app.

This builds for the Mac running the command and uses ad hoc signing by default. The build is not notarized, so macOS may ask for confirmation before opening it. For distribution to others, set `APPLE_SIGNING_IDENTITY` to a Developer ID and follow the [Tauri signing and notarization guide](https://v2.tauri.app/distribute/sign/macos/). The first build can take several minutes.

### Run from source

For development, install Node.js 22.12 or newer, stable Rust, and the [Tauri 2 prerequisites](https://v2.tauri.app/start/prerequisites/) for your platform.

```sh
npm ci
npm run desktop
```

Open a local file with **Cmd+O** on macOS or **Ctrl+O** on Windows and Linux. Create a blueprint or snippet with **Cmd+N** or **Ctrl+N**. Use the reference pane to browse sources beside an editable document, and export a blueprint when it is ready to use.

Provider configuration is available in the application settings. No provider is required for local editing or composition. Remote inference sends the attached content to the selected provider when a request is submitted. Non-local OpenAI-compatible endpoints require HTTPS.

## Development

Agents Director uses React and TypeScript for the interface, CodeMirror for Markdown editing, and Tauri 2 with Rust for desktop integration. Library Markdown is stored in the platform application-data directory, alongside a SQLite index and metadata.

| Path | Responsibility |
| --- | --- |
| `ui/` | Interface, editor, composition, discovery, and AI workflows |
| `src-tauri/` | Native commands, persistence, source access, and AI providers |
| `templates/` | Bundled starter instructions and AI system prompt |
| `crates/codex-runner/` | Codex app-server protocol integration |

```sh
npm run dev             # Read-only browser preview
npm run build           # Type-check and build the frontend
npm run lint            # Frontend lint
npm run format:check    # Frontend formatting
npm run format:rust     # Format Rust
npm run lint:rust       # Rust Clippy
npm run desktop:build   # Package the desktop application
```

See [UI architecture](ui/ARCHITECTURE.md) for frontend boundaries, [screenshot capture](docs/screenshots.md) for updating README images, [PLAN.md](PLAN.md) for remaining work, and [release and CI documentation](docs/releasing.md) for build and release procedures.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidance, [SECURITY.md](SECURITY.md) for vulnerability reporting, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations. Agents Director is licensed under the [MIT License](LICENSE).

Third-party license texts are available in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) and in the app's About dialog.
The [license audit](docs/third-party-license-audit.md) tracks outstanding review of upstream notices.
