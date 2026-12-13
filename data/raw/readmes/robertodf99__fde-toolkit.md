# FDE Toolkit

An environment-agnostic set of packages for working with agents. Keep the shared
standard simple and add the configuration that suits each project.

Setting up with an agent? Point it to [INSTALL.md](INSTALL.md).
Adding or changing packages? See [PLAYBOOK.md](PLAYBOOK.md).

## Packages

- [Agent Workflow](packages/agent-workflow/): a shared way of working with agents in Claude Code and Codex through Herdr Core.
- [Hook Me Up](packages/hook-me-up/): answer Claude Code and Codex CLI from native macOS notifications.
- [PRD Twin](packages/prd-twin/): map requirements and capabilities to an offline architecture graph, local read-only flow chat and SQLite index.

Each package's README links its usage guide video, where it has one.

## Why this toolkit

The kit's main goal, and its biggest benefit, is being environment-agnostic: it runs
in any TUI or desktop app, with no vendor lock-in for models or harness. Rather than
a plugin built for one set of tools, it defines a reusable interface for working with
agents: one way of working and one way to answer them, whatever you run them in.

- **Any TUI or desktop app.** Work from Terminal, iTerm2, Ghostty, VS Code, Cursor,
  Herdr or whatever hosts your agent session.
- **No harness lock-in.** The same `agent-workflow` skill and roles work with Claude Code
  and Codex, with Herdr Core for orchestration. Hook Me Up answers both CLIs.
- **No model lock-in.** Each role's model is a setting, not part of the method, so
  you can switch models without changing how you work.

## License

[MIT](LICENSE).
