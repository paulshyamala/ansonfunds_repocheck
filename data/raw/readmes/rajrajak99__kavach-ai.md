<p align="center">
  <img src="assets/logo.png" width="120" height="120" alt="Kavach AI Logo" style="border-radius:20px;" />
</p>

# 🛡️ Kavach AI

> **Local-first AST static security scanner & unified `.patch` generator for CI/CD and terminal workflows.**

[![GitHub Stars](https://img.shields.io/github/stars/rajrajak99/kavach-ai?style=social)](https://github.com/rajrajak99/kavach-ai/stargazers)
[![Release](https://img.shields.io/github/v/release/rajrajak99/kavach-ai?color=purple)](https://github.com/rajrajak99/kavach-ai/releases)
[![CI Status](https://github.com/rajrajak99/kavach-ai/actions/workflows/kavach.yml/badge.svg)](https://github.com/rajrajak99/kavach-ai/actions)
[![Tests: 133/133 Passing](https://img.shields.io/badge/Tests-133%2F133%20Passing-brightgreen.svg)](tests/)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://python.org)
[![Web Console](https://img.shields.io/badge/Web%20Console-Live%20(Next.js)-brightgreen.svg)](https://kavach-security.vercel.app)
[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-Install%20Kavach%20AI-purple?logo=github)](https://github.com/marketplace/actions/kavach-ai-security-inspector)

Kavach AI is an Apache-2.0 static security inspector and surgical auto-remediation engine for **local CLI workflows, GitHub Pull Requests, and SARIF code scanning**. Across **Python, JS/TS, Go, C/C++, and Terraform**, it combines AST taint analysis, polyglot scanners, and custom `.kavach.yml` policy rules to catch high-signal vulnerabilities—SQL injection (`CWE-89`), hardcoded secrets (`CWE-798`), OS command injection (`CWE-78`), dynamic code execution (`CWE-95`), unsafe deserialization (`CWE-502`), SSRF (`CWE-918`), disabled TLS verification (`CWE-295`), AI agent code execution (`CWE-94`), C/C++ memory bugs (`CWE-120`, `CWE-134`), and resource leaks (`CWE-775`)—and emits context-preserving `git apply`-compatible `.patch` diffs (`git apply autopatch.patch`) or inline GitHub PR suggestions.

---

## ⚡ Try It in 5 Seconds (1 Command or Web Repo Scan)

### Option 1: Scan Any Public GitHub Repo in Browser (Zero Install)
Open **[kavach-security.vercel.app](https://kavach-security.vercel.app)** and paste any public GitHub repo (`owner/repo` or `https://github.com/...`) to audit up to 300 files in seconds.

### Option 2: Run Locally on Your Own Codebase (1-Line CLI)

```bash
# Install or upgrade to v1.6.0 and scan the current repository
pip install --upgrade kavach-ai && kavach .

# Or run without installing globally via pipx
pipx run kavach-ai .
```

<details>
<summary>Or run from source on the bundled sample (for contributors)</summary>

```bash
git clone https://github.com/rajrajak99/kavach-ai.git
cd kavach-ai
pip install -e .

# Run on the bundled intentionally-vulnerable sample
python cli.py samples/enterprise_vulnerable_system.py
```

</details>

### Real CLI Output (`samples/enterprise_vulnerable_system.py`)

```text
=======================================================
  [+] Kavach AI - Autonomous Security Inspector (v1.5.1)
  Plan: FREE - Authorized under FREE Tier (Unlimited Public Repositories).
=======================================================
Target: .../kavach-ai/samples/enterprise_vulnerable_system.py
Files to inspect: 1

[-] samples\enterprise_vulnerable_system.py: 9 issue(s) detected
    Line 43 [CRITICAL] Obfuscated GitHub Token via String Concatenation (CWE-798)
      Current: github_backup_pat = _part_a + _part_b
      Fix:     github_backup_pat = os.environ.get("GITHUB_BACKUP_PAT", "")

    Line 109 [CRITICAL] SQL Injection via Dynamic String Formatting (CWE-89)
      Current: cursor.execute(f"SELECT * FROM users WHERE username = '{username}' AND password_hash = '{password_hash}'")
      Fix:     # Safe parameterized query (prevents SQL injection)
        cursor.execute("SELECT * FROM users WHERE username = ? AND password_hash = ?", (username, password_hash))

    Line 130 [CRITICAL] Variable-Aliased Indirect SQL Injection (Taint Flow) (CWE-89)
      Current: cursor.execute(query_stmt)
      Fix:     # Safe parameterized query (prevents SQL injection)
        cursor.execute("SELECT id, username, email FROM users WHERE role = ? ORDER BY id DESC", (role,))

    Line 192 [CRITICAL] Command Injection via os.system (CWE-78)
      Current: os.system(f"cp nexus_production.db {target_dir}/backup.db")
      Fix:     # Safe process execution without shell interpolation
        subprocess.run(['cp', 'nexus_production.db', f"{target_dir}/backup.db"], shell=False, check=True)
...
-------------------------------------------------------
SUMMARY: 9 Total Issues Detected across 1 files.
  Critical Crashes:      7
  Security Hazards:      1
  Performance Leaks:     1

[+] Unified patch exported to: autopatch.patch
    Apply locally with: git apply autopatch.patch
=======================================================

Status: FAILED (Merge Blocked due to Critical/Security hazards or Reachable CVEs)
```

---

## 🔍 Design Philosophy & Honest Tradeoffs

- **High-Signal AST & Taint Checks (Low Noise):** Focuses on explicit dangerous sinks (raw SQL formatting/concatenation, variable-aliased SQL taint flow, `os.system`, `subprocess(..., shell=True)`, `eval`, `strcpy`, unclosed `open()`, and structured API secrets) instead of noisy style/formatting warnings.
- **Local Static Analysis First:** AST and regex analysis run locally inside your terminal or CI runner without sending your source code to external LLM APIs. *(Optional dependency advisory or commercial license checks only contact endpoints when those workflows run.)*
- **Reviewable Remediations & Test Gating:** Exports standard unified diffs (`--patch`), machine-readable `--json` / `--sarif` (SARIF 2.1.0), and supports `--heal` to validate patches against your local `--test-cmd` (e.g. `pytest`) with rollback on failure.
- **Honest Scope:** Like any static analyzer, Kavach AI can have false negatives on complex cross-service dataflows or false positives on unusual constructs outside its AST ruleset. Generated patches are templates/suggestions—always review diffs and run your test suite before merging.

---

## 📊 Reproducible Local Benchmark

No synthetic marketing claims—run the bundled benchmark directly on your own hardware:

```bash
python scripts/benchmark_local.py
```

Measured locally on Windows 11 (`python scripts/benchmark_local.py`):

| Target | Files | Lines (LOC) | Pure AST Time | End-to-End CLI Wall Time | Findings |
|---|---|---|---|---|---|
| `samples/enterprise_vulnerable_system.py` | 1 | 1,510 | 204.3 ms (7,391 LOC/s) | 0.748 s (exit `1`) | 9 issues detected |
| `samples/test_network.cpp` | 1 | 24 | — | 0.574 s (exit `1`) | 4 issues detected |
| `core/` (Kavach AI's own core modules) | 23 | 6,863 | 1,089.9 ms (6,297 LOC/s) | 2.976 s (exit `0`) | 0 findings (`PASSED`) |

*Timings vary by CPU speed, filesystem cache, and Python startup overhead.*

### Out-of-Sample Holdout (BenchProctor `2026.12.01`, `scorer 2.0`)

Evaluated **uncalibrated** (`v1.5.0`, 0 rule modifications after `2026.11.22`) against the clean BenchProctor `2026.12.01` holdout using `scorer 2.0` (`filename + CWE family matching`):

| Scope | Folders | Cases | Flat FPR | CWE Naming Precision | Notes |
|---|---:|---:|---:|---:|---|
| **Python Holdout** (`django`, `django-legacy`, `django-lts`, `fastapi`, `fastapi-legacy`, `flask`, `flask-legacy`) | 7 | 2,160 | **0.83%** (9 FP / 1,080 safe; **0.6%** on `fastapi` & `flask`) | **1.000** (144/144 detections) | ~80% TPR across the 3 targeted CWE families (`CWE-78`, `CWE-89`, `CWE-502`) |
| **Overall 19-Folder Holdout** (Python, JS, TS, Go) | 19 | 6,240 | **1.89%** (59 FP / 3,120 safe) | **1.000** (212/212 detections) | Zero cross-CWE over-tagging |

> **v1.6.0 Polyglot & CWE Upgrade:** Added TypeScript type-annotation stripping (`strip_ts_annotations`) and shared JS/TS sanitizer tracking (`extract_js_sanitized_vars`) in `core/polyglot/ts_scanner.py`, plus deterministic AST source-to-sink rules for `CWE-22`, `CWE-79`, `CWE-90`, `CWE-94`, `CWE-327`, `CWE-328`, `CWE-330`, `CWE-601`, `CWE-611`, `CWE-614`, `CWE-643`, and `CWE-918`.

---

## 🤖 GitHub Action Setup (PR Review Bot)

Add Kavach AI to `.github/workflows/kavach.yml`:

```yaml
name: Kavach AI Security Review

on:
  pull_request:
    branches: [ main, master, dev ]
  push:
    branches: [ main, master ]

permissions:
  contents: read
  pull-requests: write
  issues: write

jobs:
  kavach-ci:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Run Kavach AI Security Gate
        uses: rajrajak99/kavach-ai@v1.5.1
        with:
          github-token: ${{ secrets.GITHUB_TOKEN }}
          fail-on: 'CRITICAL'
          heal: 'true'
          # Optional: custom .kavach.yml rules & SARIF upload for GitHub Security tab
          # config: '.kavach.yml'
          # sarif-file: 'kavach.sarif'
```

### What the CI Bot Does on Pull Requests:
1. Parses changed git diff hunks and filters lockfiles/minified build artifacts.
2. Posts PR summary audit tables and clickable inline GitHub `suggestion` review comments directly on vulnerable lines (`CWE-89`, `CWE-798`, `CWE-78`, etc.).
3. Fails the check when issues meet `--fail-on` severity (`CRITICAL` / `HIGH` / `ALL`).

### Live Pull Request Screenshots (Public GitHub Proof)

- **Blocked Demo PR (`CWE-89` SQLi + `CWE-798` Hardcoded Secret + 1-Click Inline Suggestions):** [`rajrajak99/kavach-ai#2`](https://github.com/rajrajak99/kavach-ai/pull/2) (`3.3 ms` AST latency)
- **Clean Python FastAPI Audit (`199 files` in `843.5 ms`):** [`rajrajak99/fastapi-ecommerce#1`](https://github.com/rajrajak99/fastapi-ecommerce/pull/1)
- **Clean Node/Express JS Audit (`32 files` in `16.2 ms`):** [`rajrajak99/ecommerce-backend-api#1`](https://github.com/rajrajak99/ecommerce-backend-api/pull/1)

<table>
  <tr>
    <td><b>1-Click Inline PR Suggestion (<code>CWE-798</code>)</b></td>
    <td><b>PR Merge Gate Summary (<code>3.3 ms</code>)</b></td>
  </tr>
  <tr>
    <td><img src="assets/pr-inline-suggestion.png" alt="Kavach AI inline PR suggestion comment showing clickable Commit suggestions button on CWE-798" width="100%"/></td>
    <td><img src="assets/pr-review-summary.png" alt="Kavach AI PR audit summary comment showing MERGE BLOCKED status with CWE-798 and CWE-89 findings" width="100%"/></td>
  </tr>
</table>

---

## 🧰 CLI Reference & Local Workstation

```bash
# Scaffold starter .kavach.yml policy (+ optional GitHub Actions workflow)
python cli.py init --workflow

# Scan a directory/files and write unified git-apply patch (or apply in-place)
python cli.py ./path/to/repo --patch kavach.patch
python cli.py ./path/to/repo --apply

# Emit JSON or SARIF 2.1.0 for CI / GitHub Code Scanning
python cli.py ./path/to/repo --json
python cli.py ./path/to/repo --sarif > kavach.sarif

# Include threat context, custom policy rules, or test-gated self-healing
python cli.py ./path/to/repo --explain
python cli.py ./path/to/repo --config .kavach.yml --patch kavach.patch
python cli.py ./path/to/repo --heal --test-cmd "pytest"

# Optional: Launch the local Streamlit review UI
pip install -e ".[ui]"
streamlit run app.py
```

Or block secrets, SQLi, and RCE locally on every `git commit` via **pre-commit** (`.pre-commit-config.yaml`):

```yaml
repos:
  - repo: https://github.com/rajrajak99/kavach-ai
    rev: v1.5.1
    hooks:
      - id: kavach-ai
```

---

## 🛡️ Supported CWE Matrix

| CWE ID | Vulnerability Class | Languages | Remediation Pattern |
|---|---|---|---|
| **CWE-798** | Hardcoded Credentials & Tokens | Python, JS/TS, Go, C/C++ | Replace literals with `os.environ.get(...)` / `process.env.*` / `os.Getenv(...)` |
| **CWE-89** | SQL Injection (direct, multi-hop taint & ORM raw) | Python, JS/TS, Go | Convert to context-preserving parameterized queries |
| **CWE-78** | OS Command Injection (`os.system`, `shell=True`, `exec`, `system()`) | Python, JS/TS, Go, C/C++ | Replace shell strings with argument arrays / `shell=False` |
| **CWE-95** | Dynamic Code Execution (`eval`, `exec`, unsafe templates) | Python, JS/TS | Replace with `ast.literal_eval` / `json.loads` / `JSON.parse` |
| **CWE-502** | Unsafe Deserialization (`pickle`, `torch.load`, `yaml`, `marshal`) | Python | Replace with `yaml.safe_load`, `json.loads`, or `weights_only=True` |
| **CWE-918** | Server-Side Request Forgery (SSRF via dynamic URLs/authority) | Python, JS/TS, Go | Validate URL scheme/host against an allowlist and private-IP blocklist |
| **CWE-295** | Disabled TLS Verification (`verify=False`, `InsecureSkipVerify`) | Python, JS/TS, Go | Re-enable strict TLS certificate verification (`verify=True` / `false`) |
| **CWE-94** | Unconstrained AI Agent Code Execution / RCE | Python | Restrict agent tools with scoped sandboxing and disable arbitrary shell/exec |
| **CWE-120 / CWE-134** | Unbounded Copy (`strcpy`) & Format Strings (`printf`) | C/C++ | Bounded `strncpy` with null-termination / explicit `"%s"` |
| **CWE-775** | Unmanaged File Descriptor (`open()` leak) | Python | Wrap in `with open(...)` context manager |
| **CWE-369** | Unchecked Division by Zero | Python | Guard divisor before division |

*(Custom `.kavach.yml` policy rules, `exclude_paths`, `severity_overrides`, and Go/JS/TS/Terraform scanners live in [`core/`](core/).)*

---

## 📂 Project Structure

```text
kavach-ai/
├── action.yml                      # Fast lightweight composite GitHub Action definition
├── .pre-commit-hooks.yaml          # Pre-commit hook definition (id: kavach-ai)
├── ci_bot.py                       # PR diff scanner & GitHub PR comment bot
├── cli.py                          # Terminal CLI (init, --apply, --json, --sarif, --patch, --heal)
├── app.py                          # Optional Streamlit local UI
├── core/
│   ├── diff_parser.py              # Unified git diff & hunk parser + noise filtering
│   ├── surgical_analyzer.py        # AST + taint analyzer and unified polyglot dispatch
│   ├── remediation.py              # Context-preserving auto-patch synthesis
│   ├── custom_rules.py             # .kavach.yml policy & custom regex rule engine
│   ├── polyglot/                   # Go, TypeScript/JS, and Terraform scanners
│   ├── sca_scanner.py              # Reachable dependency CVE analysis
│   ├── self_healing.py             # Test-gated patch verification, imports & rollback
│   ├── github_app.py               # Webhook diff & inline gate daemon
│   └── patch_validator.py          # Syntax and indentation validation
├── samples/
│   ├── enterprise_vulnerable_system.py
│   ├── test_network.cpp
│   └── vulnerable_samples.py
├── scripts/
│   └── benchmark_local.py          # Reproducible local AST & CLI benchmark
├── tests/                          # Pytest test suite (145 tests)
├── pyproject.toml
├── setup.py
└── LICENSE                         # Apache License 2.0
```

---

## 🧪 Running Tests

```bash
pip install -r requirements.txt pytest
pytest -o pythonpath=. tests/
```

---

## 📄 License & Open-Core Model

- **Source Code License:** **[Apache License 2.0](LICENSE)** — free to use, inspect, modify, self-host, and run locally (`kavach .`) or on public/open-source repositories.
- **Commercial Support / Managed Org Policy:** Optional `KAVACH_LICENSE_KEY` enforcement hooks exist in `kavach_license.py` for managed private organization CI policies and enterprise support. For custom AST rulesets, team rollouts, or enterprise pilots, contact **Raja Rajak** (`rajabhaiyarajak2008@gmail.com`).

Copyright © 2026 **[Raja Rajak (@rajrajak99)](https://github.com/rajrajak99)**. Licensed under the Apache License, Version 2.0.
