# slop-deps

> **Architected by vidit. Engineered by AI(Antigravity)**  
> Catch hallucinated, non-existent npm, PyPI, Crates.io, and Maven/Gradle packages *before* you run `install` and get owned.

**Web Scanner:** [slop-deps.pages.dev](https://slop-deps.pages.dev/) &middot; **npm:** [`npm install -g slop-deps`](https://www.npmjs.com/package/slop-deps)

```bash
# Instant scan, zero install
npx slop-deps

# Or install globally
npm install -g slop-deps
slopdeps
```

Windows standalone binary `slopdeps-installer.exe` is also available on [Releases](https://github.com/viditx/slop-deps/releases).

[![npm version](https://img.shields.io/npm/v/slop-deps?color=cb3837)](https://www.npmjs.com/package/slop-deps)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-0-success.svg)](package.json)
[![Tests: 128 Passing](https://img.shields.io/badge/Tests-128%2F128%20PASS-brightgreen.svg)](test/run-tests.js)
[![Node.js: >=18](https://img.shields.io/badge/Node.js-%3E%3D18-brightgreen.svg)](https://nodejs.org)

```text
$ slopdeps

  CRITICAL  fake-jwt-decoder-super-auth-xyz (npm)
            src/auth/jwt.ts:4
            Package DOES NOT EXIST on npm. Potential AI hallucination trap!
            Did you mean 'jsonwebtoken'?

  WARN      reqeusts (pypi)
            services/api.py:12
            Typosquat risk: 1 edit from 'requests'.

  Summary: 2 flagged (1 CRITICAL, 1 WARN), 140 clean. 
  Elapsed: 142ms. Zero dependencies. Fail-closed exit.
```

---

## Why This Exists

AI coding assistants (Claude, Cursor, Copilot) invent package names that don't exist on public registries. Attackers crawl GitHub for these 404 imports, register the exact hallucinated package on npm/PyPI with a malicious `preinstall` payload, and wait.

The moment you run `npm install` or `pip install`:
1. Package manager executes lifecycle scripts (`preinstall`, `setup.py`) before compilers or linters touch the code.
2. The payload runs in your shell, exfiltrating `.env` secrets or SSH keys.
3. Traditional tools (`npm audit`, Snyk) only inspect dependencies *after* install scripts have already executed.

`slop-deps` statically scans raw source files (`.js`, `.ts`, `.py`, `.rs`, `.kt`, `.gradle`) and manifests (`package.json`, `deno.json`, `deno.jsonc`, `requirements.txt`, `pyproject.toml`, `setup.cfg`, `Pipfile`, `Cargo.toml`) to catch hallucinations *before* anything touches your disk or package manager.

---

## How It Works

- **Static Lexer:** Zero-dependency lexical parser for JS/TS, Python, Rust, Kotlin/Gradle, Deno/Bun (`deno.json`, `deno.jsonc`), and manifests. Handles dynamic imports, static concatenation (`'a' + 'b'`), and type-only imports without compiler overhead.
- **Bundled Popularity Corpus:** 4,179 ecosystem packages verified offline in sub-millisecond time with zero telemetry.
- **Upstream Registry Probes:** Direct HTTPS checks to `npmjs.org`, `pypi.org`, `crates.io`, and Maven Central / Google Maven / Gradle Plugin Portal with local TTL disk caching.
- **Offline Typosquat Engine:** Damerau-Levenshtein and homoglyph detection for lookalike attacks targeting popular dependencies (`reqeusts` -> `requests`).
- **Private Scope Discovery:** Auto-detects internal enterprise packages from `.npmrc` and root `package.json` to prevent false alarms on internal monorepo code.

---

## Scan Profiles (Code Slop & Secrets)

`slopdeps init` asks you to pick a scanning profile, persisted to `.slopdepsrc.json`:

| Profile | Modules |
|:---|:---|
| `lean` (default) | Dependencies only |
| `full` | Dependencies + Code Slop + Secrets |
| `custom` | Pick modules individually |

- **Code Slop Scanner** flags AI placeholders committed to source: `// TODO`, `// ...rest of code`, `pass  # TODO`, `raise NotImplementedError`, and stray `debugger;` statements. A single-pass lexer keeps string literals, URLs, and template text out of the results.
- **Secrets Scanner** catches leaked credentials (OpenAI `sk-`, Anthropic `sk-ant-`, GitHub `ghp_` / `github_pat_`, AWS `AKIA`/`ASIA`, Stripe `sk_live_`) plus generic high-entropy key material via Shannon entropy — including `.env` files. Findings carry a masked preview only; raw secrets never appear in output. Leaks exit code 1 (critical).
- Scanning runs with `scan` flags in `.slopdepsrc.json`, e.g. `{ "profile": "full", "scan": { "dependencies": true, "codeSlop": true, "secrets": true } }`. Code slop and secrets toggles apply automatically to CLI and pre-commit scans (additive local analysis); the `dependencies: false` downgrade requires `--trust-config`, since it can hide hallucinated imports.

---

## CLI Reference

```bash
# Scan current repository
slopdeps

# Verify a single package BEFORE install (instant pre-install gate)
slopdeps check express
slopdeps check fake-jwt-decoder --json

# Install zero-dependency git pre-commit hook (blocks agent/human hallucinated commits)
# Interactive wizard: pick Lean & Fast / Full / Custom
slopdeps init
slopdeps init --profile full   # non-interactive alternative

# Scan only git-staged files (fast pre-commit)
slopdeps --staged

# Air-gapped mode (bundled corpus + cache only, zero network)
slopdeps --offline

# AI auto-repair with secondary hallucination guard (BYOK)
slopdeps --fix

# CI/CD integration
slopdeps --json
slopdeps --sarif > results.sarif
slopdeps --strict
```

| Command / Flag | Purpose |
|:---|:---|
| `check <name>` | Verify a single package name against registries before running `install`. |
| `init` | Interactive setup wizard: choose a scanning profile, install the zero-dependency `.git/hooks/pre-commit` hook, save the profile to `.slopdepsrc.json`. Accepts `--profile lean\\|full\\|custom` for non-interactive use. |
| `-d, --dir <path>` | Target directory to scan (default: cwd). |
| `--staged` | Pre-commit mode: only scans git-staged files. |
| `--offline` | Air-gapped verification via local corpus + cache (zero network calls). |
| `--fix` | AI-assisted import repair with atomic `.bak` backups and safety guards. |
| `--strict` | Fail-closed gate: exit code 2 on warnings, critical findings, or errors. |
| `--json / --sarif` | Machine-readable outputs for GitHub Code Scanning, agents, and CI pipelines. |
| `--update-corpus` | Refresh popularity dataset from live registries & recalculate SHA-256 manifest. |

---

## Autonomous AI Agent Guard (Cursor, Claude Code, Windsurf)

Autonomous coding agents frequently hallucinate dependencies and immediately run `npm install <fake>` or `pip install <fake>` in background tool calls before a human can inspect the command.

### 1. Pre-Commit Hook & SYSTEM.md Initialization (1-Command Install)
Run once in your repository to permanently block agents from committing hallucinated imports:
```bash
npx slop-deps init
```
This writes:
1. A lightweight, zero-dependency `.git/hooks/pre-commit` script that runs `npx slop-deps --staged --strict`.
2. An AI agent safety block in `SYSTEM.md` instructing autonomous agents never to install unverified packages.

### 2. Auto-Updating SYSTEM.md on Hallucination Detection
Whenever `slop-deps` catches a hallucinated package during local scans or pre-commit checks:
- It issues a prominent **SECURITY WARNING** advising you not to run `npm install` or `pip install`.
- It automatically injects the blocked package names into `SYSTEM.md` so the AI agent reads its own mistakes and self-corrects on its next turn.

### 3. Pre-Install Verification for Agents
Instruct your AI agent via `SYSTEM.md`, `.cursorrules`, or `CLAUDE.md`:
```markdown
Before executing `npm install <pkg>` or `pip install <pkg>`, verify the package exists:
$ npx slop-deps check <pkg>
If exit code is non-zero, DO NOT install. Choose a verified alternative.
```

---

## Exit Code Contract

`slop-deps` guarantees a strict, predictable exit code contract for CI/CD automation:

| Code | Meaning | Condition |
|:---:|:---|:---|
| `0` | **Clean** | All imports verified to exist on registries or local corpus. |
| `1` | **Findings** | At least one confirmed hallucinated/non-existent package detected. |
| `2` | **Strict Failure / Error** | In `--strict` mode: at least one `UNKNOWN` probe/lexer result; or unhandled syntax/tool error. |

---

## CI/CD GitHub Actions Integration

Block hallucinated packages in pull requests before they reach `main`. Add this 3-line step to `.github/workflows/security.yml`:

```yaml
name: Dependency Security Gate
on: [push, pull_request]

jobs:
  verify-dependencies:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - name: Gate check against hallucinated packages
        run: npx slop-deps --strict
```

---

## FAQ: Deterministic Defense vs. System Prompting (The Prologic Defense)

**Q: Why not just add "Do not invent fake packages" to the AI system prompt (`CLAUDE.md`, Cursor rules, custom instructions)?**

**A:** System prompts are *probabilistic recommendations*, not deterministic gates. Large Language Models (LLMs) operate under token entropy: under complex multi-turn context compaction, deep refactoring requests, or high temperature, LLMs routinely ignore negative constraints ("hallucination drift").

Furthermore, prompt instructions offer zero protection when:
1. **Plausible Lookalikes:** An agent hallucinates a subtle variant of an existing package (e.g., `react-router-dom-v6` or `fastapi-cors`).
2. **Copy-Pasting Developers:** A developer copies AI-generated snippets from ChatGPT, Claude, or DeepSeek web chat directly into their project without reading every import line.
3. **Automated CI Gates:** Pre-commit hooks and CI pipelines need a machine-verifiable, deterministic fail-closed exit code (`exit 1` or `exit 2`), not fuzzy probabilities.

`slop-deps` operates as an absolute compiler-level AST barrier. It doesn't ask the AI to be polite; it inspects actual AST imports and cross-references live registry indices and offline corpora before `npm install` or `pip install` can execute untrusted lifecycle scripts.

---

## Release Artifacts & Code-Signing Status

Every release publishes verified distribution artifacts on GitHub Releases:
- `slopdeps-installer.exe`: Standalone Windows desktop installer.
- `SHA256SUMS.txt`: Cryptographic SHA-256 checksums of all release binaries and assets.
- `sbom.spdx.json`: SPDX-2.3 compliant Software Bill of Materials (SBOM) cataloging all distributed source files with 0 runtime dependencies.

### Verifying Release Integrity
Verify downloaded assets against published checksums:
```powershell
# Windows PowerShell
Get-FileHash -Algorithm SHA256 slopdeps-installer.exe
```
```bash
# Linux / macOS
sha256sum -c SHA256SUMS.txt
```

### Code-Signing Status
Windows release binaries (`slopdeps-installer.exe`) are currently self-distributed and unsigned (no commercial Authenticode EV certificate). On first run, Windows SmartScreen may present a warning dialog ("Unknown Publisher"). Users can cryptographically verify the installer's authenticity before execution using the published SHA-256 digests in `SHA256SUMS.txt`.

---

## Popularity Corpus Integrity & Refresh

`slop-deps` bundles an offline popularity corpus verified against a cryptographically secured SHA-256 manifest (`corpus/manifest.json`):
- **Startup Integrity:** On startup, `slop-deps` verifies the bundled corpus file (`src/corpus.generated.js`) against the SHA-256 digest in `corpus/manifest.json`. Any modified or tampered corpus dataset is rejected immediately with an `ECORPUS_TAMPERED` error.
- **Corpus Version:** Tracked in `corpus/version`.
- **Refreshing the Corpus:** Run:
  ```bash
  slopdeps --update-corpus
  ```
  This queries registry endpoints for top packages, updates `src/corpus.generated.js`, and regenerates `corpus/manifest.json` with the updated SHA-256 checksum.

---

## How This Was Built & AI Authorship

> **Full Disclosure on AI Commits:** Every line of code, test case, and commit in this repository was authored and executed by AI coding agents (Google Antigravity, Claude, DeepSeek) under human architectural orchestration and ruthless test verification.

- **Human-Directed Architecture:** Threat modeling, scanner scope, and fail-closed exit contracts defined by Vidit.
- **AI Agent Execution:** 100% of commits, AST lexers, registry clients, and CI workflows implemented by AI agents.
- **Verification Over Trust:** Zero code accepted without passing the automated 128-test deterministic regression suite and zero-runtime-dependency CI invariant.
- **Red-Team Hardened:** Subjected to 3 rounds of adversarial audits to eliminate parser blindspots, TOML escapes, and secret leakage.
- **Native Windows Release:** Inno Setup 6 installer with verified PE resource headers and SHA-256 release checksums.

---

## My note (written by me)

slop-deps started as a throwaway weekend build: my AI agent kept inventing packages that do not exist, so I made a scanner that proves it. Two weeks later it became this. If it saved you from a fake dependency, drop a rating.

👉 **[Rate slop-deps & Drop Feedback](https://slop-deps.pages.dev/feedback.html)**

---

## License

MIT © [Vidit Patil](https://github.com/viditx)

*Made for devs who code at 2 AM with AI agents. Good luck with your hallucinated packages.*
