# ansonfunds_repocheck
Ranks every GitHub-linked Show HN launch from Nov 23–29, 2026 by genuine momentum vs inflated attention, using HN and GitHub APIs, star timelines and LLM-assisted judgment.

## Start here

Read in this order:

1. [MEMO.pdf](MEMO.pdf): the one-page memo. The most misleading launch and how the method works.
2. [output/RANKING.md](output/RANKING.md): all 349 repos ranked, with description, signals, judgment, rationale and confidence.
3. [docs/decisions.md](docs/decisions.md): every assumption, decision, check and limitation.

## Results in brief

- **1,028 Show HN posts → 349 GitHub repos** (Nov 23-29, 2026, UTC).
- **Final quadrants:** 23 Genuine, 12 Inflated, 116 Underrated, 198 No signal (after 2 hand overrides).
- **Most misleading launch:** petabyt/clanker-rkqemu got 60 HN points (5th of 349), yet had no outside contributors, 1 outside issue, no working forks, and only its author committing, on 2 days.
- **Most understated:** danieldaeschle/rusty-teams got 8 HN points and 19 launch stars, yet had 20 outside contributors and 66 outside issues in 10 days, and 100 commits after the window.
- **Does attention predict staying power?** For "still active after the window", HN points scored an AUC of 0.50 (a coin flip); follow-through scored 0.81.

### Charts

![Attention vs follow-through](output/quadrant_scatter.png)

Each of the 349 repos placed by its attention and follow-through scores; the dashed 60th-percentile cutoffs divide the chart into the four quadrants (final labels, after the 2 overrides).

![Star curves](output/star_curves.png)

Daily stars from 3 days before to 9 days after launch, scaled so launch days average 1: a genuine launch (gary23w/f-ck_data_brokers), the largest attention–follow-through gap (hatchet-dev/brickie) and the memo pick (petabyt/clanker-rkqemu).

## How to run

Built and tested with Python 3.12.4.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python run_pipeline.py   # reproduce every output from committed files: no API keys, no network
python -m pytest -q      # 166 tests
```

To fetch everything again:

```bash
cp .env.example .env     # then fill in GITHUB_TOKEN and ANTHROPIC_API_KEY
python run_pipeline.py --refetch
```

GitHub data changes daily, so a refetch gives different results. It also overwrites the committed raw HN files, so run it in a separate copy of the repo.

## The pipeline

| Step | Script | What it does | Network / keys |
|---:|---|---|---|
| 1 | `fetch_hn.py` | Fetches the week's Show HN posts from Algolia and confirms each on the HN Firebase API | Network (`--refetch`) |
| 2 | `verify_counts.py` | Checks posts saved per day against Algolia's own count | None |
| 3 | `extract_repos.py` | Turns posts into a clean list of unique repos; writes the funnel | None |
| 4 | `fetch_github.py` | Fetches stars, commits, issues, PRs, forks, releases, READMEs and HN comments; `--after-window` adds later commits | `GITHUB_TOKEN` (`--refetch`) |
| 5 | `check_insiders.py` | On commit-capped repos, asks GitHub whether each "outsider" committed before launch | `GITHUB_TOKEN` (`--refetch`) |
| 6 | `signals.py` | Computes every signal and flag per repo | None |
| 7 | `score.py` | Percentiles, scores, quadrants, confidence, sensitivity and out-of-sample check | None |
| 8 | `annotate.py` | LLM descriptions and comment labels for the reviewed repos | `ANTHROPIC_API_KEY` (`--refetch`; else cache) |
| 9 | `agreement.py` | Compares hand comment labels with the LLM's | None |
| 10 | `rank.py` | Applies overrides, orders all 349 repos, writes rationales and the ranking | `ANTHROPIC_API_KEY` (`--refetch`; else cache) |
| – | `probe_github.py` | Utility: probed the APIs on 3 repos before the fetcher was built | `GITHUB_TOKEN` |
| – | `diagnostics.py` | Utility: report-only checks | None |

Each script's docstring lists its inputs and outputs.

## Funnel

From `output/funnel.csv`:

| Stage | Count |
|---|---:|
| All Show HN posts | 1,028 |
| Posts with a GitHub repo URL | 323 |
| Posts with a GitHub repo only in text | 31 |
| Unique repos (URL only) | 321 |
| Unique repos (URL + text) | 352 |
| Manual exclusions | 3 |
| **Final unique repos** | **349** |
| Repos posted more than once | 2 |

## Method in brief

Attention (HN points, comments, launch stars) is cheap to get and easy to inflate. Follow-through (commits, releases and outside people engaging) is costly to fake, so each launch is judged on whether the second matched the first.

| Signal | Family | What it measures |
|---|---|---|
| HN points | Attention | Points, summed over all posts of the repo |
| HN comments | Attention | Comments, summed over all posts |
| Launch stars | Attention | Stars on the launch day and the day after |
| Commit days | Persistence | Days 2-9 with a commit by a person or AI coding agent (max 8; bots excluded) |
| Releases | Persistence | Distinct versions released in the window |
| Outside contributors | Community | Outsiders who committed or opened PRs |
| Merged outside PRs | Community | Outsiders' PRs that were merged |
| Outside issues | Community | Issues opened by outsiders |
| Working forks | Community | Forks created in the window and pushed to after creation |
| Retention | Adoption | Daily stars on days 2-9 vs days 0-1 (blank under 10 launch stars) |

**Window and outsiders.** Every repo is measured over the 10 days from its HN post (the earliest one if posted twice). Insiders are the owner and anyone who committed before the post. Everyone else is an outsider, except bots and AI coding-agent accounts, which never count as people.

**Scores.** Each signal is ranked as a percentile (0-1) among all 349 repos, and each family is the mean of its percentiles. Attention is the attention family. Follow-through is the equal-weight mean of whichever of persistence, community and adoption a repo has, so community's four signals don't outweigh the others.

**Quadrants.** "High" means at or above the 60th percentile. High attention also needs 10+ HN points or 20+ launch stars (the attention floor), because most posts got 1-3 points.

| | High follow-through | Low follow-through |
|---|---|---|
| **High attention** | Genuine | Inflated |
| **Low attention** | Underrated | No signal |

**Confidence.** Four checks: data complete; follow-through families agree; quadrant stable under five weight schemes; enough data (20+ launch stars or 20+ HN points). All pass = High, one fails = Medium, two or more = Low. Missing pull data or a possible owner/poster mismatch also means Low.

**Screen.** 118 repos were screened out (4 deleted, 114 No signal with no follow-through activity at all); 231 were reviewed with the LLM.

**Flags are context, never scored:** pre-launch burst, stars per point, hollow stars, spike off day, launch and leave, relaunch, solo maintainer, automated maintenance.

Every threshold is in [docs/decisions.md](docs/decisions.md).

## Code vs LLM

| Task | Done by | Why |
|---|---|---|
| Fetching, pagination, retries, caching | Code | Deterministic and checkable |
| Dedup and repo-to-post matching | Code | Rule-based; every exclusion logged |
| Every count, date, score, quadrant, confidence and rank | Code | Numbers must be exact and reproducible |
| Repo descriptions | LLM | Each carries a verbatim README quote, verified by code |
| Comment labels (tried it, skeptical, ...) | LLM | Code does the counting; labels are never scored |
| Rationale wording | LLM | Drafted from an evidence packet built by code; every number is fact-checked against the field it names, with a template fallback |
| Final judgment calls and overrides | Me | Need context the data lacks |

Guardrails:

- Structured output with a strict JSON schema, plus code checks.
- Every prompt is saved in `prompts/`.
- Results are cached by repo + prompt hash + model, so reruns are identical. The model does not accept `temperature`, so the cache is what makes runs repeatable.
- Hand check: on 20 comments labelled blind, 15 of my labels agreed with the LLM's (kappa 0.53). The disagreements were mostly praise vs intent (is "this is really cool" wanting to use it?). That is why labels are evidence, not scores.

## Manual review and overrides

Checked by hand:

- **andreabuttarelli/feega:** its releases are real versions with notes and screenshots. Kept Underrated.
- **scarif-labs/horus:** the 47 outside issues are templated install or crash reports from new accounts, and the repo has 0 commits. Kept No signal, Low, despite the LLM's `contradicts` flag.
- **reylosql/reylo:** the outside contributors are not staff. Kept.
- **LLM descriptions:** 5 checked against their READMEs; 5 of 5 accurate, with no invented features.

Two overrides, in `data/overrides.csv`, re-checked against the computed values on every run:

- **firstcontributions/first-contributions, Genuine → No signal:** a 10-year-old tutorial repo relaunched; its outside PRs are readers doing the tutorial's practice PR.
- **ruairidhflint/news-blocklist, confidence High → Medium:** its weekly refresh is run by github-actions, which the bot filter excludes, so persistence is understated.

## Assumptions

- **Window:** Nov 23 00:00 to Nov 29 23:59:59, 2026, in UTC.
- **Show HN:** Algolia's `show_hn` tag and a title starting with "Show HN".
- **Repo link:** the post's URL is a GitHub repo, or its text has exactly one repo link.
- **Normalisation and dedup:** links are lowercased and cut to `owner/repo`; a repo posted twice launches at its earliest post.
- **Deleted repos** are kept and marked.
- **Window per repo:** 10 days from the HN post.
- **"Most misleading"** means attention that overstated momentum. The most understated launch is noted separately.

## Limitations

- **Short after-window:** the out-of-sample check has only 2-9 days of data per repo.
- **Outsiders:** staff who first commit after launch can count as outsiders.
- **Comments are too sparse to score:** most reviewed repos have no comments other than the author's.
- **Zero-heavy percentiles:** most repos have zero on most community signals, so the scale separates "none" from "one" far more than "one" from "fifty".
- **Bot exclusion hides automated maintenance:** a repo kept up only by a scheduled bot scores no persistence (flagged, not scored).
- **Work elsewhere:** repos developed in another repo, or used as an issue tracker (e.g. scarif-labs/horus), are misread.
- **Star days:** GitHub's star history day buckets may not be UTC, so star rules allow a one-day buffer.
- **Dead posts** may be missing from Algolia.
- **Annotation cache:** keyed by prompt and model, not by inputs, so after a refetch a repo whose README changed keeps its old annotation.

## How AI tools were used to build this

I designed the method and made every judgment call: the window, the signals, the thresholds, the attention floor, the overrides, the hand labels and the memo pick. Claude Code (Anthropic) wrote most of the code to my specifications and ran the checks. I reviewed every output, and fixes found in review are logged in `docs/decisions.md`. Inside the pipeline, Claude (`claude-sonnet-5-5`) is used only for the reading tasks in the table above.

## Repository layout

```
src/              pipeline scripts (steps 1-10) and two utilities
tests/            unit tests and checks on the committed tables
prompts/          every LLM prompt, all versions kept
data/raw/         HN responses, HN comment trees and READMEs (raw GitHub responses not committed)
data/processed/   tidy tables, signals, scores and the LLM caches
data/*.csv        hand-made inputs: manual exclusions, manual context, overrides
output/           RANKING.md, ranking.csv, funnel, sensitivity, out-of-sample, charts
docs/             decisions.md
MEMO.md, MEMO.pdf the one-page memo
run_pipeline.py   runs the pipeline end to end
```
