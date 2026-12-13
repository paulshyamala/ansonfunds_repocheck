<p align="center"><img src="docs/readme/logos/mark.svg" width="56" alt="Feega"></p>

<h1 align="center">Feega</h1>

<p align="center"><b>A free, open-source visual editor for your codebase.</b><br>Click any element of your running app, edit it like in Figma, and the change is written to your code. No AI, no tokens, every edit a diff.</p>

<p align="center">
<a href="https://marketplace.visualstudio.com/items?itemName=andreabuttarelli.feega"><img alt="VS Marketplace" src="https://img.shields.io/visual-studio-marketplace/v/andreabuttarelli.feega?label=marketplace&style=flat-square&color=ff5100&labelColor=121212"></a>
<a href="https://marketplace.visualstudio.com/items?itemName=andreabuttarelli.feega"><img alt="Installs" src="https://img.shields.io/visual-studio-marketplace/i/andreabuttarelli.feega?label=installs&style=flat-square&color=ff5100&labelColor=121212"></a>
<a href="https://open-vsx.org/extension/AndreaButtarelli/feega"><img alt="Open VSX" src="https://img.shields.io/open-vsx/v/AndreaButtarelli/feega?label=open%20vsx&style=flat-square&color=ff5100&labelColor=121212"></a>
<a href="https://www.npmjs.com/package/feega"><img alt="npm" src="https://img.shields.io/npm/v/feega?style=flat-square&color=ff5100&labelColor=121212"></a>
<a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-ff5100?style=flat-square&labelColor=121212"></a>
<img alt="Platforms" src="https://img.shields.io/badge/macOS%20%C2%B7%20Windows%20%C2%B7%20Linux-ff5100?style=flat-square&labelColor=121212&label=platforms">
</p>

<p align="center"><a href="https://feega.app/video/feega-demo.mp4"><img src="docs/readme/feega-demo.gif" alt="Feega demo: select an element, edit it, review the diff" width="720"></a><br><sub><a href="https://feega.app/video/feega-demo.mp4">Watch the full-quality video</a></sub></p>

## What it is

Feega is a VS Code extension, also available for Cursor, Windsurf and VSCodium, a standalone `npx feega` for any browser, and a desktop app for macOS, Windows and Linux. It opens your running app, lets you select any element and edit size, spacing, colour, type and layout from a design panel. Feega finds the source of the element and writes the change as Tailwind classes or real CSS.

It runs on macOS, Windows and Linux. Everything is local: no account, and nothing about your code or your app leaves your machine unless you share a live link.

| Select | Edit | Review |
|---|---|---|
| <img src="docs/readme/feega-select-edit.gif" width="260" alt="Selecting and editing an element"> | <img src="docs/readme/feega-colour.gif" width="260" alt="Changing a colour"> | <img src="docs/readme/feega-diff.gif" width="260" alt="Reviewing the changes as a diff"> |

## Three products, one account

- **Feega editor** is the desktop app, VS Code extension and `npx feega`: design and CMS on your running app.
- **Feega Studio** is a reduced editor and CMS for content editors at `oh.feega.app/studio`. It works through one script snippet on the site or the Chrome extension.
- **Feega Cloud** is the editor in the cloud.

One account, one team with roles (admin, developer, content editor, viewer), and one GitHub connection that belongs to the team. Content editors and viewers are free and unlimited: only admins and developers take a seat.

## Install

<p>
<img src="docs/readme/logos/editor-vs-code.svg" height="22" alt="VS Code"> VS Code &nbsp; <img src="docs/readme/logos/editor-cursor.svg" height="22" alt="Cursor"> Cursor &nbsp; <img src="docs/readme/logos/editor-windsurf.svg" height="22" alt="Windsurf"> Windsurf &nbsp; <img src="docs/readme/logos/editor-vscodium.svg" height="22" alt="VSCodium"> VSCodium &nbsp; <img src="docs/readme/logos/editor-npx-feega.svg" height="22" alt="npx feega"> npx feega
</p>

- **VS Code**: [Marketplace](https://marketplace.visualstudio.com/items?itemName=andreabuttarelli.feega)
- **Cursor, Windsurf, VSCodium**: [Open VSX](https://open-vsx.org/extension/AndreaButtarelli/feega)
- **Desktop app** (macOS, Windows beta, Linux): [feega.app/download](https://www.feega.app/download)
- **Any browser**: `npx feega`

## How it works

1. Run your app, open Feega and click any element.
2. Edit it from the design panel, including responsive sizes.
3. Feega writes the change to your source. Every edit is a diff you can review and undo.

## Share live

Share the app you are editing with a link. Teammates open it in the browser, with nothing to install, and see the same page. People who open the link are viewers by default, and you make a signed-in teammate an editor of the session. Their edits land in your source files as diffs you can review and undo. Content editors and viewers are free and unlimited. Live share and editing together are part of Feega Cloud. More in the [docs](https://docs.feega.app/editing/collaborate-live/).

## Frameworks

<p>
<img src="docs/readme/logos/framework-sveltekit.svg" height="22" alt="SvelteKit"> SvelteKit &nbsp; <img src="docs/readme/logos/framework-react.svg" height="22" alt="React"> React &nbsp; <img src="docs/readme/logos/framework-next-js.svg" height="22" alt="Next.js"> Next.js &nbsp; <img src="docs/readme/logos/framework-vue.svg" height="22" alt="Vue"> Vue &nbsp; <img src="docs/readme/logos/framework-tailwind.svg" height="22" alt="Tailwind"> Tailwind
</p>

SvelteKit, React, Next.js and Vue, with Tailwind or plain CSS (CSS modules, scoped `<style>`).

## Use Feega with your AI agent

Feega has no AI of its own: you design, your agent codes, same files, every change a diff. The Feega skill sets up the project, starts the editor and writes markup Feega can edit back.

```bash
npx skills add andreabuttarelli/feega
```

Installs the skill for Claude Code, Cursor, Codex, OpenCode and the other agents the [skills CLI](https://github.com/vercel-labs/skills) supports.

In Claude Code, as a plugin:

```
/plugin marketplace add andreabuttarelli/feega
/plugin install feega@feega
```

More in the [docs](https://docs.feega.app/more/ai-agents/).

<p>
<img src="docs/readme/logos/agent-chatgpt.svg" height="22" alt="ChatGPT"> ChatGPT &nbsp; <img src="docs/readme/logos/agent-claude.svg" height="22" alt="Claude"> Claude &nbsp; <img src="docs/readme/logos/agent-gemini.svg" height="22" alt="Gemini"> Gemini &nbsp; <img src="docs/readme/logos/agent-opencode.svg" height="22" alt="OpenCode"> OpenCode
</p>

## MCP server

Let your agent list your Feega projects, read and edit their code on GitHub, and see the element you selected in an open session. Remote server, sign in with OAuth the first time:

```
https://oh.feega.app/mcp
```

Or run it locally over stdio: `npx -y feega mcp`.

| Client | Install |
|---|---|
| Claude | `claude mcp add --transport http feega https://oh.feega.app/mcp`. In claude.ai or Claude Desktop: Settings, Connectors, Add custom connector, paste the URL |
| Cursor | [Add to Cursor](cursor://anysphere.cursor-deeplink/mcp/install?name=feega&config=eyJ1cmwiOiJodHRwczovL29oLmZlZWdhLmFwcC9tY3AifQ%3D%3D) |
| VS Code | [Install in VS Code](vscode:mcp/install?%7B%22name%22%3A%22feega%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A%2F%2Foh.feega.app%2Fmcp%22%7D) or `code --add-mcp '{"name":"feega","type":"http","url":"https://oh.feega.app/mcp"}'` |
| Windsurf | Add to `~/.codeium/windsurf/mcp_config.json` |
| Codex | `codex mcp add feega --url https://oh.feega.app/mcp`, then `codex mcp login feega` |
| Goose | [Add to Goose](goose://extension?url=https%3A%2F%2Foh.feega.app%2Fmcp&type=streamable_http&id=feega&name=Feega&description=Design%20your%20running%20app%20and%20edit%20its%20source&timeout=300) or, locally, [run over stdio](goose://extension?cmd=npx&arg=-y&arg=feega&arg=mcp&id=feega&name=Feega&description=Design%20your%20running%20app%20and%20edit%20its%20source&timeout=300) |
| Warp | Settings, Agents, MCP servers, Add, paste the snippet below |
| Zed | Add to `settings.json` under `context_servers` |

Windsurf, `~/.codeium/windsurf/mcp_config.json`:

```json
{ "mcpServers": { "feega": { "serverUrl": "https://oh.feega.app/mcp" } } }
```

Warp:

```json
{ "Feega": { "url": "https://oh.feega.app/mcp" } }
```

Zed, `settings.json`:

```json
{ "context_servers": { "feega": { "url": "https://oh.feega.app/mcp" } } }
```

Any other client that reads `mcpServers`:

```json
{ "mcpServers": { "feega": { "command": "npx", "args": ["-y", "feega", "mcp"] } } }
```

## Develop

The editor lives in `inspect/` (VS Code extension) and `npx/` (standalone), sharing one host core, on the [`feat/feega-inspect`](https://github.com/andreabuttarelli/feega/tree/feat/feega-inspect) branch until it lands on `main`.

```bash
cd inspect && npm install && npm test
cd npx && node --test
```

The site is in `landing/`.

## Contributing

Issues and pull requests are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Feega Cloud (GitHub sync, collaboration, sections and templates) is coming later.

### Contributors

Thanks to everyone who has shipped a fix or a feature:

- [@Francesco215](https://github.com/Francesco215): `.deb` package so the desktop app starts on Ubuntu 24.04 ([#3183](https://github.com/andreabuttarelli/feega/pull/3183))
- [@Jacky-Yeeo](https://github.com/Jacky-Yeeo): Orca plugin on Windows and in Simplified Chinese ([#3238](https://github.com/andreabuttarelli/feega/pull/3238), [#3239](https://github.com/andreabuttarelli/feega/pull/3239))

And to the people whose feedback shaped Feega:

- [@Mayhopar](https://github.com/Mayhopar), maker of [Starquix](https://github.com/Mayhopar/Starquix): a 40-minute video review in our first days, which we worked through point by point
- [@Teygeta](https://github.com/Teygeta): reported Node and pnpm not found with nvm and Homebrew ([#3269](https://github.com/andreabuttarelli/feega/pull/3269))

## License

[Apache-2.0](LICENSE)

## Support

[Star the repo](https://github.com/andreabuttarelli/feega), or [support Feega with a coffee](https://buy.stripe.com/5kQ00k2A97C08sd94LeME07).
