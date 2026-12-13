# Decisions log

## Final results at a glance

Final numbers from the committed outputs (`output/ranking.csv`, `output/sensitivity.csv`, `output/out_of_sample.csv`). They are reproduced, with no API calls, by `python run_pipeline.py`.

- **Repos:** 349 GitHub repos from the 1,028 Show HN posts of Nov 23-29, 2026 (UTC). 231 were reviewed with the LLM; 118 were screened out (4 deleted, 114 No signal with no follow-through activity).
- **Quadrants, computed:** 24 Genuine, 12 Inflated, 116 Underrated, 197 No signal. **Final, after the 2 overrides:** 23 Genuine, 12 Inflated, 116 Underrated, 198 No signal.
- **Confidence, computed:** 143 High, 85 Medium, 121 Low. **Final:** 142 High, 86 Medium, 121 Low.
- **The 2 overrides** (`data/overrides.csv`):
  - firstcontributions/first-contributions, quadrant Genuine → No signal: a 10-year-old tutorial repo relaunched, whose outside PRs are readers doing the tutorial's practice PR.
  - ruairidhflint/news-blocklist, confidence High → Medium: its weekly refresh is run by github-actions, which the bot filter excludes, so persistence is understated.
- **Sensitivity:** 317 of 349 repos keep their quadrant under every weight scheme. Spearman with the base weights is 0.976-0.993, the top 20 overlaps by 16-19 repos, and 1.1-5.4% of repos change quadrant.
- **Out-of-sample** (345 live repos, 2-9 days after the window):
  - AUC for "alive after the window": follow-through 0.81, attention 0.58, HN points 0.50, launch stars 0.63.
  - Community family alone minus attention (Spearman, 95% bootstrap CI), all CIs above zero: later commit days +0.25 [+0.14, +0.37], later outside issues +0.18 [+0.06, +0.29], later stars +0.13 [+0.01, +0.24], later forks +0.27 [+0.15, +0.40].
- **LLM comment labels vs hand labels:** 15 of 20 agree (75%), Cohen's kappa 0.53.
- **Rationales:** 231 from the LLM (0 fell back to the template after the fact check), 118 from the code template. 1 is flagged `contradicts` (scarif-labs/horus).
- **Tests:** 166 unit tests, all passing.

The sections below are a running record of what was assumed, decided and checked, and what the data can't tell us. They are in the order the work was done, so earlier sections show numbers from that stage.

**Step labels.** The sections use the labels the work had at the time. In the pipeline numbering used by `run_pipeline.py` and the script docstrings (1 fetch_hn, 2 verify_counts, 3 extract_repos, 4 fetch_github, 5 check_insiders, 6 signals, 7 score, 8 annotate, 9 agreement, 10 rank):

| Old label | What it was | Pipeline steps |
|---|---|---|
| Step 6 | LLM annotation | 8 (`annotate.py`) |
| Step 8 | Ranked assessment | 10 (`rank.py`) |
| Step 8b | Fixes found in review | 5 (`check_insiders.py`, new), then reruns of 6-10; `diagnostics.py` is a utility, not a step |
| Step 8c | More review fixes | 6 (`signals.py`), 7 (`score.py`), 10 (`rank.py`) |
| Step 10a | Reproducibility | `run_pipeline.py` (new), 4, 6, 8 and 10; a work stage, not pipeline step 10 |

## Assumptions

- **Time window:** Nov 23 00:00 to Nov 29 23:59:59, 2026, inclusive, in UTC. Using Toronto time instead would move 22 posts out and 14 in, for a total of 1,020 posts instead of 1,028.
- **What counts as Show HN:** posts with Algolia's `show_hn` tag whose title starts with "Show HN". The title check dropped 0 posts.
- **Launch:** if a repo was posted more than once, the earliest post in the window is its launch.

## Decisions

### Collecting posts

- **Two sources:** Algolia (HN's search API) lists the posts. The official HN Firebase API confirms each one.
- **One day at a time:** Algolia returns at most about 1,000 results per query, so each day is fetched separately.
- **Raw HN data is committed:** the raw Algolia and Firebase responses (fetched 2026-12-11, about 02:00 UTC) and the Algolia comment trees in `data/raw/hn_items/` (fetched 2026-12-12) are committed with their fetch timestamps.
- **Raw GitHub data is not committed:** the raw GitHub responses in `data/raw/github/` (717 MB) and the API probe in `data/raw/probe/` are left out of the repo because of their size. They were fetched on 2026-12-12 between 05:37 and 06:22 UTC and can be refetched with `python src/fetch_github.py` and `python src/fetch_github.py --after-window`. A refetch shows GitHub as it is on that day, so counts after Dec 12 will differ.
- **Processed GitHub tables are committed:** every table derived from those responses is committed in `data/processed/` (github_repos, stars_daily, commits, commits_after, issues, pulls, forks, releases, hn_comments, repos_dedup, id_merges, and insider_checks from Step 8b). Since Step 10a, the few facts later steps used to read from the raw responses are committed too (`github_description`, `readme_path` and `pulls_missing` in github_repos.csv, and every README in `data/raw/readmes/`), so steps 2-3 and 6-10 rerun from committed files with no API calls (`python run_pipeline.py`).

### Choosing repos

- **Which posts count:** posts whose URL is a GitHub repo (321 repos), plus posts with exactly one repo link in their text (28 repos, flagged `in_url_rule=False`).
- **Ambiguous posts:** posts with several repo links in their text are excluded (4 posts).
- **Cleaning links:** links are lowercased and cut down to `owner/repo`. This removes `www.`, `.git`, `/tree/` and `/blob/` paths, query strings, fragments and trailing slashes.
- **Excluded links:** github.io sites, gists, profile-only links, raw.githubusercontent files and GitHub's own pages. All 51 excluded links, including the ambiguous ones, are in `data/processed/excluded_links.csv` with reasons.
- **Duplicates:** posts are grouped by cleaned `owner/repo` (2 repos were posted twice). The final dedup, on GitHub's repo ID, happens in the GitHub enrichment step.
- **Manual exclusions:** 3 repos found in post text were removed because they aren't the launched project. They are listed with reasons in `data/manual_exclusions.csv` and also logged in `excluded_links.csv`.

### Scope

- **349 repos, against the brief's 40-90:** signals were computed for all 349, and a stated screen (see Screening) left 231 for the LLM review.

### GitHub data

- **Star timing:** the stargazers endpoint returns 403 for non-collaborators (GitHub change, June 30 2026), so star timing uses `/stargazers/history`. It gives daily counts in weeks that start Sunday 00:00 UTC. Whether the day buckets are UTC is unconfirmed, so every star rule allows a one-day buffer.
- **Commits:** taken from the List commits endpoint, which has exact dates and authors, not from `/stats`. Capped at 1,000 per repo, with a flag when the cap is hit.
- **Releases, not tags:** releases are used and tags are skipped, because tags have no dates.
- **Missing repos:** repos that return 404 or are blocked stay in the dataset with their status.
- **Test runs:** `fetch_github.py --limit N` writes its tables to `data/processed/_limit_test/`, so a test run can never overwrite the real outputs.

### Signals (`src/signals.py`)

- **Window:** T0 is the launch time (the earliest post). The window is the first 10 days, from T0 up to T0 + 10 days. Event days are counted in 24-hour steps from T0: days 0-1 are the spike, days 2-9 the tail. For stars, day 0 is the UTC date that contains T0.
- **Commit active days:** the number of distinct 24-hour days (day index 2-9) with at least one non-bot commit, so at most 8. Calendar dates are not used, because 8 days of 24 hours can touch 9 dates.
- **Commit time:** a commit's time is its `committer_date`, when it landed in the repo, rather than when it was first written. Commits with no linked GitHub account still count as activity, but not as people.
- **Bots:** a login ending in `[bot]`, author type "Bot", or one of: dependabot, renovate, github-actions, pre-commit-ci, allcontributors, imgbot, codecov, snyk-bot, greenkeeper, mergify. Bots never count as activity or as people.
- **AI coding agents** (Step 8c): the accounts claude, codex, cursoragent, Copilot, devin-ai-integration[bot] and ampagent (`AGENT_LOGINS` in `signals.py`) author commits on behalf of the maintainer. Their commits count as activity (commit days, commits on days 1-9, after-window commits), but they are never people: not insiders, contributors, outsiders, or outside PR or issue authors, and they don't break `flag_solo_maintainer`. The list comes from the commits data, by author email (noreply@anthropic.com, codex@openai.com, cursoragent@cursor.com, amp@ampcode.com, copilot-swe-agent, devin-ai-integration). Humans whose logins merely contain these words (devin-williams, SumanCodex, JulesGzl, JulesT-SI) and agenticsymphony-tech (a personal Gmail account) are not on it. Copilot and devin-ai-integration[bot] were already filtered as bots; they now count as activity instead.
- **Automated maintenance** (Step 8c, context only, not scored): `bot_commit_days_d2_9` is the number of distinct days 2-9 with a bot commit, and `automated_maintenance` is True when that is above 0 but `commit_active_days_d2_9` is 0, i.e. only bots kept the repo up after launch. It is shown in `RANKING.md`, and since Step 10a it is in the rationale packet (see Step 10a).
- **Insiders and outsiders:** insiders are the repo owner plus anyone who committed before T0 (logins compared ignoring case). Anyone else, apart from bots and AI coding agents, is an outsider.
- **Retention:** average daily stars on days 2-9 divided by average daily stars on days 0-1. It is left blank, not set to 0, when days 0-1 have fewer than 10 stars.
- **Owner match:** for text-linked repos, the GitHub owner and the HN author count as the same person if, after lowercasing and removing everything but letters and digits, one name contains the other. Otherwise `dq_owner_mismatch` is set.
- **Working fork:** a fork created in the window and pushed to more than 60 seconds after it was created.

**Flag thresholds** (constants at the top of `signals.py`):

- **Pre-launch burst:** 20+ stars on days -7 to -2, at least half as many as on days 0-1, and the repo is at most 30 days old at launch. Day -1 is skipped because day buckets may not be UTC.
- **Stars per point:** stars on days 0-1 per HN point is in the top 5% of repos, with at least 20 stars on days 0-1.
- **Hollow stars:** window stars are in the top 10%, and forks, outside issues and outside contributors per 100 window stars are all in the bottom 25%. The bottom 25% is measured among repos with 20+ window stars.
- **Spike off day:** the biggest star day between day -7 and day 9 is outside days -1 to 1 and has 10+ stars. A tie with a day from -1 to 1 does not count.
- **Launch and leave:** the repo was created at most 48 hours before T0, had at most 3 commits before T0, and has no non-bot commits on days 1-9.
- **Relaunch:** the repo is more than 180 days old at launch and had 500+ stars before it. This is context, not an inflation flag.
- **Solo maintainer:** nobody other than the owner (or a bot) authored any fetched commit up to T0 + 10 days. This is context, not an inflation flag.
- **Inflation count:** `n_inflation_flags` counts pre-launch burst, stars per point, hollow stars, spike off day and launch and leave.

**Special cases:**

- **firstcontributions/first-contributions:** kept in the dataset. It is flagged as a relaunch (10 years old, about 57,000 stars before launch). Its `working_forks` is blanked through `data/manual_context.csv`, because the tutorial tells every reader to fork the repo, so forks measure tutorial use, not adoption. Since Step 8c its quadrant is overridden from Genuine to No signal (see Manual review).
- **Deleted repos:** repos that return 404 keep their HN points and comments. Their GitHub-based signals are blank, their flags are False, and `dq_deleted` marks them.
- **Pulls endpoint missing (3 repos):** `outside_prs_merged` is blank and `outside_contributors` counts commit authors only (`dq_pulls_missing`).
- **Capped commits (31 repos):** only the newest 1,000 commits up to T0 + 10 days were fetched (`dq_commits_capped`), so someone who committed before the cap looked like an outsider. Since Step 8b, `src/check_insiders.py` asks GitHub whether each such outsider committed before T0, and those who did count as insiders (`data/processed/insider_checks.csv`). `dq_insiders_checked` is set when every remaining outsider was checked (all 31 repos). `dq_window_capped` is set when no fetched commit is older than T0, so the cap may also hide commits inside the window (2 repos: onurgumus/zero-csharp, andreabuttarelli/feega). `commits_before_t0` is still a lower bound on capped repos.
- **Out-of-sample outcomes:** the `after_` columns (commit days, outside issues, stars and forks per day) are measured after day 10, up to the fetch time. They are only for checking the ranking afterwards and are never used for scoring.

### Scoring (`src/score.py`)

- **Releases count versions:** `releases_d0_9` counts distinct versions, not release objects. A tag is lowercased, any prefix up to the last "-" or "/" is dropped when a version number follows it, and a leading "v" is dropped. So `release-v0.4.0` and `desktop-v0.4.0` count once (andreabuttarelli/feega: 25 releases became 14). The "version number follows" guard keeps tags like `v0.4.1-ai` and `v0.4.2-ai`, or `v0.1.0-beta.1` and `v0.1.0-beta.2`, apart; without it, 125 tags would have collapsed into names like "ai" or "beta.4".
- **Percentiles:** each signal goes through `log1p`, then is ranked as a percentile among all 349 repos. Ties share the average rank, and the scale runs up to 1. Blank values stay blank and are left out of that signal's ranking. `log1p` doesn't change the order, so the ranks are the same as without it. Because most repos have zero for most community signals, a zero lands mid-scale (around 0.3-0.4), not at 0.
- **Families:** attention = mean of the hn_points, hn_comments and stars_d0_1 percentiles. Persistence = active days and releases. Community = outside contributors, merged outside PRs, outside issues and working forks. Adoption = retention. The LLM "tried it" share was planned for adoption but was not added: too few repos have comments (see Step 6). Each family is the mean of the percentiles it has.
- **Why equal weights by family:** weighting families equally, rather than signals, stops community, which has four signals, from outweighing persistence (two) or adoption (one). The sensitivity check below shows the result barely depends on the exact weights. Follow-through renormalizes over the families a repo has, so a repo with too few launch stars for retention is scored on persistence and community alone.
- **Deleted repos:** follow_through = 0 (repo gone = no follow-through). Their attention still counts, but none of the 4 reaches the attention floor below, so all 4 are No signal.
- **Quadrants:** "high" means at or above the 60th percentile of that score across all 349 repos (attention cutoff 0.520, follow-through cutoff 0.519). Genuine = high attention and high follow-through, Inflated = high attention and low follow-through, Underrated = low attention and high follow-through, No signal = both low. `suspected_inflation` = 2 or more inflation flags.
- **Attention floor:** high attention also needs at least 10 HN points or 20 launch stars (days 0-1); both thresholds are constants in `score.py`. Without the floor, most posts got 1-3 points, so the 60th-percentile cutoff let launches with 3-6 points and a handful of stars count as "high attention". 80 repos were labelled Inflated, mostly small posts that simply got no follow-through. With the floor, attention means attention in absolute terms too.
  - Repos below the floor with low follow-through became No signal (68 of the former Inflated).
  - Repos below the floor with high follow-through follow the unchanged Underrated rule, so 36 former Genuine repos became Underrated.
  - Counts are now 24 Genuine, 12 Inflated, 116 Underrated and 197 No signal. Follow-through scores did not change.
- **org_owned:** True when the GitHub owner is an organization rather than a person. It is information only and not scored. It matters for reading community signals, because organization staff can count as outsiders (see Limitations).
- **Confidence:** four checks. (a) Data complete: no missing pulls, and commits either not capped or capped with the insider check done and the window itself not capped (see Step 8b). (b) Families agree: at least 2 of the available follow-through families, or both if only 2, sit on the same side of the follow-through cutoff as the label. (c) The quadrant is the same under every weight scheme. (d) Enough data: 20+ launch stars or 20+ HN points. High = all pass, Medium = one fails, Low = two or more fail, or pulls are missing, or the owner may not be the poster. Exception: No signal repos with no follow-through activity of any kind are High. Deleted repos have no families, which doesn't count against them. Result (with the attention floor and the Step 8b insider check): 143 High, 85 Medium, 121 Low. The most common failure is little data (198 repos), then families disagreeing (111). Reasons are in `confidence_reasons`.
- **Screening:** deleted repos (4) and No signal repos where every follow-through signal is zero or blank (114, after the attention floor) are screened out. That's 118 in total; they keep their code-assigned label and skip the LLM step, leaving **231 repos for review**. `no_language` marks 9 live repos where GitHub reports no primary language (possible non-code repos). It is information only.
- **Sensitivity:** follow-through was rerun with weights (persistence/community/adoption) of 1/3 each (base), 0.5/0.25/0.25, 0.25/0.5/0.25, 0.25/0.25/0.5 and 0.5/0.5/0. Spearman correlation with the base is 0.976-0.993, the top 20 overlaps by 16-19 repos, and 1.1-5.4% of repos change quadrant. 317 of 349 repos keep the same quadrant under every scheme (318 before Step 8c). See `output/sensitivity.csv`.
- **Out-of-sample check:** on the 345 live repos, each predictor (follow_through, attention, hn_points, stars_d0_1) is compared with what happened after day 10, using Spearman correlation. AUC is computed for "alive after the window" (any commit after day 10), and a 1,000-resample bootstrap (seed 42) gives a 95% CI for follow_through minus attention. The outcomes were never used in scoring. The after-window period is only 2-9 days. Results (`output/out_of_sample.csv`):
  - Later commit activity: follow_through 0.58 vs attention 0.14; difference +0.44, CI [+0.33, +0.56]. Part of this is mechanical, because commits on days 2-9 predict commits after day 10.
  - Later outside issues (+0.09, CI [-0.02, +0.19]), stars (+0.09, CI [-0.03, +0.21]) and forks (+0.12, CI [-0.00, +0.25]): follow_through is ahead of attention, but not clearly.
  - Later stars, forks and issues: launch stars alone predict them about as well as follow_through (0.47 vs 0.44 for stars). HN points alone predict almost nothing (-0.00 to 0.13).
  - Alive after the window: AUC 0.81 for follow_through, 0.58 for attention, 0.50 for HN points and 0.63 for launch stars.
- **Family-only check:** commits predicting later commits is partly mechanical, so each family was also tested alone. The question is whether follow-through still beats attention without the persistence family.
  - **Community alone** (outside contributors, merged outside PRs, outside issues, working forks; no commit counts) beats attention on all four later outcomes, with 95% bootstrap CIs above zero:
    - later commit days: +0.25 [+0.14, +0.37]
    - later outside issues: +0.18 [+0.06, +0.29]
    - later stars: +0.13 [+0.01, +0.24]
    - later forks: +0.28 [+0.15, +0.40]
  - The commit-days result is the cleanest evidence, because it predicts a different kind of activity than community measures. The issues and forks results are partly the same kinds of signal continuing.
  - **Persistence alone** predicts later commit days (0.56) and "alive after the window" (AUC 0.79), as expected, but is weaker than community on later stars, forks and issues (0.24-0.34).
  - **Adoption alone** (retention) correlates strongly with later stars (0.85), forks (0.80) and issues (0.71), but only 49 repos have it (those with 10+ launch stars). It is a star trajectory predicting more stars, so it is also partly mechanical.
  - Conclusion: follow-through's edge over attention is not only commits predicting commits.

### Step 6: LLM annotation (`src/annotate.py`)

- **Model:** `claude-sonnet-5-5` at effort medium, one call per reviewed repo (231). The current prompt is `prompts/annotate_v2.txt` (Step 8b); v1 is kept. The JSON comes from structured output (`output_config.format` with a strict schema the API enforces); code then checks the schema, the comment ids, word limits and that the evidence quote is verbatim from the README, with one retry.
- **No temperature:** Sonnet 5.5 rejects `temperature` (any value) with a 400, so answers can't be pinned that way. Reproducibility comes from caching instead: every result is stored in `data/processed/llm_annotations.json` under repo + prompt hash + model, and a rerun with the same prompt makes no calls.
- **Refusal fallback:** server-side fallback is on (`fallbacks: "default"`). It was used once: himitsushell/himitsushell was answered by `claude-sonnet-5`. The model that answered is recorded per repo (`served_model`).
- **Prompt fix after the 5-repo trial:** in the trial, all 5 first answers broke a word limit (descriptions of 28-36 words against a limit of 25), and 4 were still over after the retry. The word-limit wording in `prompts/annotate_v1.txt` was tightened before the full run. In the full run, 6 of 231 repos needed a retry and none ended over a limit.
- **Cost:** about $2.11 for the 231 repos ($2.22 including the trial) with v1; the v2 rerun in Step 8b cost $2.38 (249 calls, plus 13 description-only calls).
- **Comments are too sparse to score:** 185 of the 231 reviewed repos have no comments other than the author's own, and there are only 12 `tried_it` comments in total (across 9 repos, v2 labels; 13 across 10 with v1). A "tried it" share would be blank or zero for almost every repo.
- **Novelty is too uniform to score:** 207 repos are `incremental`, 22 `novel` and 2 `wrapper`; 158 are marked `crowded_space` (v2; v1 gave 203, 26, 2 and 161).
- **Descriptions for every repo:** the 118 screened-out repos use the GitHub description (101). The 13 with none but a README get a description-only LLM call (`prompts/describe_v1.txt`, same word limit and verbatim-quote check); the 4 deleted repos say "No description or README". `description_source` is `llm`, `github`, `readme-llm` or `none`.
- **So the LLM fields are evidence only:** description, novelty, crowded space and comment labels feed the rationales and the review in Step 8, but not the scores or the quadrants.

### Step 8: ranked assessment (`src/rank.py`)

- **Ranking:** all 349 repos, ordered by final quadrant (Genuine, Underrated, Inflated, No signal), then follow-through descending, attention descending, repo name. Deleted repos stay in, marked `deleted`. Outputs: `output/ranking.csv` (every column) and `output/RANKING.md` (one table).
- **Why the order is by quadrant first:** Genuine sits above Underrated because of evidence strength, not because attention is valued for itself. A Genuine repo has high follow-through and also cleared the attention floor, so its label rests on more data: 21 of the 24 Genuine repos are High confidence, while no Underrated repo reaches High (37 Medium, 79 Low), almost always because of little data. Within each quadrant, follow-through sets the order. A pure follow-through order would put 14 Underrated repos into the top 25 (13 Medium, 1 Low), against 1 now; 12 of the 25 are the same in both orders (diagnostic (d) in Step 8b).
- **Overrides:** hand changes to a quadrant or confidence go in `data/overrides.csv` (repo, field, old_value, new_value, reason). They are applied on every run, and the run stops if an override's old_value no longer matches the computed value, so an override can't silently outlive the numbers it was written against. Both `computed_quadrant` and `final_quadrant` are kept, with `override_reason`. Since Step 8c it holds two overrides (see Manual review).
- **Rationale:** for the 231 reviewed repos, the LLM (same setup as Step 6: `claude-sonnet-5-5`, structured output, cache keyed by repo + prompt hash + model, 8 workers with backoff) drafts 1-2 sentences from an evidence packet built by code. A cached rationale is reused only if its packet is unchanged. The 118 screened-out repos get a code template (e.g. "No signal: 2 HN points, 1 star in 10 days, no commits or outside activity after launch.").
- **Fact check (Step 8b; was a number check):** each number in a rationale must equal the packet field named by the words next to it: "12 HN points" must be `hn_points`, "40 launch stars" `launch_stars`, "15 more stars" `tail_stars`, and so on for comments, commit days, releases, outside contributors, outside issues, merged PRs, forks and the comment labels; a score must follow its name ("follow-through 0.71"). A threshold ("fewer than 20", "20+") or a number next to no known field only has to appear in the packet, as before. A confidence caveat the rationale states must be one of the code's `confidence_reasons`, and a non-High label must state one. With 5 or more releases the rationale must mention releases. On a failure the LLM gets one retry, then the template is used and `fact_check_failed` is set. Before Step 8b the check only asked whether each number existed somewhere in the packet.
- **Text vs numbers:** the LLM also says whether the text evidence (description, comment labels) is `consistent` with the label or `contradicts` it, with a reason of at most 20 words. This is a review flag only; it changes no label.
- **Tail stars:** "tail stars" is the existing `stars_d2_9` (the rest of the 10-day window after launch day and the day after).
- **Trial and prompt fix:** in a 5-repo trial, 3 rationales went over the 45-word limit on the first try, so the prompt was given a 25-35 word target and told the limit is checked by code.
- **Full run (prompt v1, before Step 8b):** 231 repos, 293 calls, about $0.84 ($0.88 including the trial). 62 repos needed a retry, mostly for a third sentence or a reason over 20 words. 0 rationales failed the number check after the retry. 3 kept a 21-word reason. 1 repo is flagged `contradicts`: scarif-labs/horus (No signal, but both commenters say they tried it, and it has 47 outside issues).
- **No High-confidence Underrated repo:** none of the 116 Underrated repos is High confidence (37 Medium, 79 Low; 33 and 83 before Step 8b). Low attention almost always fails the "enough data" check (20+ launch stars or HN points): 115 of the 116 fail it. The memo's "strongest Underrated" is therefore the highest follow-through at the best confidence any Underrated repo has (Medium): naxhq/nexq since Step 8b (it was Low before, because its commits were capped), previously navbuildz/ai-usage-menu.

### Step 8b: fixes found in review

Run order after the fixes: `check_insiders.py` (new, GitHub calls), then `signals.py`, `score.py` (with sensitivity and out-of-sample), `annotate.py` and `rank.py`. Cached LLM results were reused wherever the input was unchanged; every LLM input changed here, so all were redone.

1. **Commit-cap insiders** (`src/check_insiders.py`).
   - Why: on the 31 capped repos only the newest 1,000 commits were fetched, so anyone who committed only before that looked like an outsider.
   - What: for each capped repo and each login counted as an outsider (window commits, window PRs, and issues from T0 to the fetch), GitHub is asked for one commit by that login before T0 (`/commits?author=<login>&until=<T0>&per_page=1`, cached in `data/raw/github/insider_checks/`). Any result makes the login an insider.
   - Email fallback: a control test on 52 known pre-launch committers found that the login filter missed 4 (8%), because their commits use an email GitHub doesn't map to the login (for example a noreply address from before a rename). So when the login finds nothing, each author email that login used in the repo's fetched commits is tried too. That recovered all 4 controls. PR-only and issue-only logins have no known email (285 of 679), so they rely on the login query alone.
   - Effect: 679 logins checked with 0 errors; 9 were insiders, all found by login. Outsider counts changed on 3 repos:
     - firstcontributions/first-contributions: 436/377/4 → 431/372/1 (contributors / merged PRs / issues)
     - maximhq/bifrost: 48/10/51 → 46/9/50
     - taipei49314/checkwash: 2 → 1 outside contributors (the login found was `claude`, an AI agent account; since Step 8c it is excluded as an agent anyway)
   - Window cap: 2 repos had more than 1,000 commits inside their own window (onurgumus/zero-csharp, andreabuttarelli/feega: no fetched commit is older than T0). They keep failing confidence check (a). The other 29 no longer fail it.
   - Result: no quadrant changed, and follow-through moved by more than 0.005 on 2 repos. Confidence went from 135/88/126 to 143/85/121 (High/Medium/Low). 8 Genuine repos went Medium → High, 4 Underrated and 1 No signal went Low → Medium; each had only the cap against it. Sensitivity is unchanged (318 of 349 stable; same Spearman, overlap and change rates). Out-of-sample results are unchanged to 2 decimals: AUC 0.81 follow-through, 0.58 attention, 0.50 HN points, and the community-only CIs are all still above zero.
2. **Comment labels v2** (`prompts/annotate_v2.txt`; v1 kept).
   - Why: v1 saw each comment alone. Replies that argue with another commenter, or doubt a general idea, were read as skeptical of the project.
   - What: every comment is now sent with its context, marked as context only: the post title and the full chain of ancestor comments up to the post, each cut to 500 characters, with the post author marked. A new rule says to label by stance toward this repo: arguments between commenters, tangents, and commenters describing their own work are "other" unless they also state a view on this repo. All 231 repos were rerun (262 calls including 13 description-only calls, $2.38).
   - Effect: 31 of 235 comment labels changed, mostly toward "other" (17 of the 31). tried_it went 13 → 12, skeptical 46 → 42, alternative_mentioned 17 → 13 and other 111 → 117. petabyt/clanker-rkqemu went from 2 tried / 10 skeptical to 0 / 6, and gary23w/f-ck_data_brokers from 0 / 14 to 0 / 10. hatchet-dev/brickie (0 / 1), ruairidhflint/news-blocklist (1 / 0) and scarif-labs/horus (2 / 0) are unchanged. Descriptions were rewritten in the same call; all 231 quotes verified.
3. **Descriptions for every repo:** see Step 6. 13 description-only calls, all with a verified quote; the 4 deleted repos say "No description or README".
4. **Rationale fact check** (`prompts/rationale_v2.txt`; v1 kept). See "Fact check" in Step 8.
   - Why: the old check only asked whether a number existed somewhere in the packet, so "48 outside issues" passed when 48 was the contributor count. It also didn't check the stated confidence reason.
   - What: the packet gains `confidence_caveats` (the code's reasons as plain phrases), and the prompt asks for the field words right after each number.
   - Test: before the rerun, the new check was run on the 227 v1 LLM rationales. Its number part flagged only real changes from fix 1 (for example bifrost's 48 → 46 outside contributors) and the now-stale "capped at 1,000", with no false positives.
   - Status: in Step 8b the rerun of all 231 stopped at 169 when the Anthropic account ran out of credit (195 calls, $0.59; 1 repo needed a retry for a fact-check problem and none fell back to the template). The remaining 62 were done in Step 8c, which also rewrote `output/ranking.csv` and `output/RANKING.md`, so all 231 rationales use prompt v2.
5. **Hand-check sheet:** `handcheck_llm_labels.csv` now holds the v2 labels for the same 20 comment ids (3 changed: 50686485 skeptical → other, 50693080 tried_it → wants_to_use, 50659827 alternative_mentioned → other). `handcheck_comments.csv` gained `parent_text` (the full parent comment, or "[post] <title>" for a direct reply) and `context_link` (`https://news.ycombinator.com/context?id=<id>`). The comment ids, their order and every `human_label` are unchanged; the sheet is sampled once and only refreshed after that.
6. **Diagnostics** (`src/diagnostics.py`, report only; nothing changed).
   - (a) Star-day alignment: of 56 live repos with 10+ stars on days -1 to 1, 14 (25%) have more stars on day -1 than on day 0. By post hour (UTC) the share is 50% for 00-03, 25% for 04-07, 33% for 08-11, 21% for 12-15, 11% for 16-19 and 25% for 20-23.
     - Moving the day boundary by a fixed offset helps only a little. The best is -9 hours (18%, against 25% with no offset); for posts at 00-07 UTC the share drops from 36% to 14%.
     - So bucket timing explains part of it, consistent with US-time buckets, but most early stars are not explained by any single offset. The one-day buffer in the star rules stays.
   - (b) Comments: live comments in the fetched Algolia trees match HN's `descendants` count exactly for all 349 repos (no gaps).
   - (c) One-person organizations: 55 of the 95 organization-owned repos have exactly one non-bot committer. In 29 of these, that committer's name matches the HN poster's, so they are likely one-person organizations. 12 of those 29 are Underrated, 17 No signal, and only 1 has an outside contributor. In the other 26 the committer's name doesn't match the poster's, which is often the same person under another name.
   - (d) Top 25 by the current order (24 Genuine, then naxhq/nexq) vs pure follow-through (11 Genuine, 14 Underrated): 12 repos are in both. See "Why the order is by quadrant first" in Step 8.
7. **Memo numbers** (after the fixes):
   - 12 of the 24 Genuine repos have 3 or fewer HN points. All of them clear the attention floor on launch stars, with 23 or more.
   - Spearman correlation between HN points and follow-through across all 349 repos: -0.06.
   - petabyt/clanker-rkqemu has 60 HN points: 5th of the 349 repos and 24th of the week's 1,028 Show HN posts.
- **Cost of Step 8b:** about $2.97 of LLM calls ($2.38 annotation and descriptions, $0.59 for the 169 rationales done in Step 8b; the other 62 are counted under Step 8c). GitHub: 1,067 API calls for the insider checks (679 by login, 388 by email), plus 62 for the control tests.

### Step 8c: more review fixes

Run order: `signals.py`, `score.py` (with sensitivity and out-of-sample), `rank.py`. No GitHub calls; `check_insiders.py` was not rerun (agents are now also left out of its outsider list, which can only shrink it).

1. **AI coding-agent accounts** (see "AI coding agents" under Signals).
   - Under the Step 8b output, an agent was counted as an outsider on one repo: simonharrer/makethisbigger, where `claude` (12 window commits, none before T0) was its only outside contributor. Outside contributors 1 → 0, follow-through 0.579 → 0.521. It stays Underrated (cutoff 0.519) and Low, with "quadrant changes under some weights" added to its reasons. On taipei49314/checkwash, `claude` had already been made an insider by the Step 8b check.
   - Agents (`claude`, `cursoragent`) committed in the window on 7 other repos (adventists-ai/sophon-realtime, akshaysharma1088/dataranger, cowana-ai/yamori, dsomar/mistfall, gleaming0427/videotex-ui, oxydizer/rediwm, swperb/anvilcad), but they had also committed before T0, so they were insiders, not outsiders. Those commits already counted as activity. Copilot and devin-ai-integration[bot], the two agents previously filtered as bots, have no commits in any repo's window, so no repo's commit days changed.
   - `flag_solo_maintainer` (context, not scored) went False → True on 11 repos whose only other committer was an agent: ameesme/shoebox, cowana-ai/yamori, dsomar/mistfall, founder-ship-it/slipmark, gleaming0427/videotex-ui, penielny/selenia, pyrex41/fenrir, sassman/diffie-rs, simonharrer/makethisbigger, swperb/anvilcad, taipei49314/checkwash.
   - No quadrant or computed confidence changed; attention did not move.
2. **Automated maintenance** (see Signals). It fires on 3 repos: ruairidhflint/news-blocklist (1 bot day, Inflated), bedolpab/antoai-math (8 bot days, No signal) and kwentine/renovate-preview (1 bot day, No signal).
3. **Overrides:** two, written after checking that their old values match the recomputed output (see Manual review).
4. **Rationales finished:** 153 rationales were reused from the cache and 78 were called: the 62 left over from Step 8b, 10 whose packet changed here (flags, makethisbigger and the two overrides), and a few whose follow-through moved at the second decimal because removing makethisbigger's contributor re-ranks the outside-contributor percentile for everyone. That was 100 calls including retries, $0.32. 47 repos needed a retry, 0 fell back to the template, and 8 kept a `text_vs_numbers_reason` of 21-23 words. scarif-labs/horus is still the only `contradicts`.
5. **Result:** computed counts are unchanged: 24 Genuine, 12 Inflated, 116 Underrated, 197 No signal; 143 High, 85 Medium, 121 Low. With the overrides, final counts are 23 Genuine, 12 Inflated, 116 Underrated, 198 No signal; 142 High, 86 Medium, 121 Low. Sensitivity: 317 of 349 stable (was 318). Out-of-sample: the AUCs are unchanged to 2 decimals; the bootstrap differences moved by 0.01 at most (follow-through minus attention, and community minus attention for later forks, +0.28 → +0.27). The Out-of-sample check above shows the earlier values; the final ones are in Final results at a glance.

### Step 10a: reproducibility

Goal: rerun every step after the fetch steps from committed files alone.

1. **Raw GitHub reads replaced.** Steps 3 and 6-10 read the gitignored `data/raw/github/` in three places:
   - `signals.py` read `<repo>/pulls_p1.json` to spot a 404 from the pulls endpoint. Now it reads `pulls_missing` in github_repos.csv (3 repos: saphalpdyl/maeto, trencinodin-stack/autodidactic-credential-sovereignty, bedolpab/antoai-math).
   - `annotate.py` read `<repo>/repo_p1.json` for the GitHub description of screened-out repos. Now it reads `github_description` in github_repos.csv, which is filled for every repo (325 of the 345 live repos have a description; blank otherwise and for the 4 deleted).
   - `annotate.py` read `<repo>/readme_p1.json` and copied `data/raw/github/readmes/<repo>.md` into `data/raw/readmes/`, or fetched the README from GitHub. Now it reads the file named by `readme_path` in github_repos.csv (`data/raw/readmes/<owner>__<repo>.md`; all 345 live repos have one, blank for the 4 deleted). The 101 READMEs that had never been copied (screened-out repos with a GitHub description, which never needed one) were added; the 244 already there were byte-identical to the cache. `annotate.py` no longer calls GitHub: a missing README file stops it.
   - verify_counts, extract_repos, score, agreement and rank never read the folder.
   - `fetch_github.py` now writes the three columns and saves READMEs straight to `data/raw/readmes/`. The columns were generated once by running its own code on the raw cache (a `--limit` run, which writes to `_limit_test/`; 0 GitHub and 0 Algolia calls). Every other column of github_repos.csv, and every other table, came out identical to the committed ones.
   - `check_insiders.py` (step 5) still reads the raw commit pages for author emails. It is a fetch step and runs only with `--refetch`.
2. **`run_pipeline.py`.** By default it runs steps 2, 3, 6, 7, 8, 9 and 10 from committed files, with `annotate.py --cache-only` and `rank.py --cache-only`: no API calls, no keys loaded, and a result missing from a cache stops the run. `--refetch` runs all 10 steps with API calls and `--refresh` on the fetch steps. Each step prints "Step N/10", and the run stops at the first error.
3. **Check.** With `data/raw/github/` renamed, `GITHUB_TOKEN` and `ANTHROPIC_API_KEY` unset and every HTTP request sent to a dead proxy, `python run_pipeline.py` ran all 7 steps. Every file in `data/processed/` and `output/` came out identical (the two PNGs the same size). On the first run, the one difference was the missing final newline in `handcheck_comments.csv` (saved by hand when the human labels were filled in). `annotate.py` writes the file with that newline, and that version is kept; the content is unchanged.
4. **Automated maintenance in the rationale.** For repos where `automated_maintenance` is True, the packet gains `automated_maintenance` and `bot_commit_days_d2_9`. A note after the packet (`AUTOMATED_NOTE` in `rank.py`) asks the LLM to state the bot refresh as "N bot commit days", which the fact check compares with `bot_commit_days_d2_9`. The system prompt is unchanged, so the other 229 cached rationales stayed valid: 2 repos were called (3 calls with one retry, $0.02, 0 template fallbacks). bedolpab/antoai-math is screened out, so its code template now says the same. No label changed. The three rationales:
   - ruairidhflint/news-blocklist (LLM): "Attention 0.96 from 21 HN points and 21 launch stars, but follow-through 0.3: only 3 more stars later in the window, 0 commit days from people, and 1 bot commit day from an automated refresh."
   - kwentine/renovate-preview (LLM): "No signal: 1 HN point and 2 launch stars, with commits on 0 days from people; only an automated bot refresh kept the repo updated, with 1 bot commit day. Confidence is low: little data."
   - bedolpab/antoai-math (template): "No signal: 9 HN points, 0 stars in 10 days, no commits by people or outside activity after launch, only 8 bot commit days."
5. **Charts.**
   - `quadrant_scatter.png` now shows final quadrants (23 Genuine, 12 Inflated, 116 Underrated, 198 No signal): it is drawn by `rank.py` after the overrides (`score.draw_charts`), and firstcontributions/first-contributions is labelled "(override)".
   - `star_curves.png` now also draws the memo pick, petabyt/clanker-rkqemu, as a third line, next to gary23w/f-ck_data_brokers and hatchet-dev/brickie.

## Manual review

What was checked by hand, and the outcome.

- **andreabuttarelli/feega:** its releases are real versions with notes and screenshots, so the follow-through is genuine solo work. Kept Underrated.
- **scarif-labs/horus:** the 47 outside issues are templated install or crash reports ("Claude Code install failed") from new accounts with default profiles, and the repo has 0 commits. They were likely filed automatically by an app developed elsewhere, and the users can't be verified. Kept No signal, Low, despite the LLM's `contradicts` flag.
- **reylosql/reylo:** the outside contributors were checked and are not staff. Kept.
- **LLM descriptions:** 5 were checked against their READMEs (hatchet-dev/brickie, ruairidhflint/news-blocklist, petabyt/clanker-rkqemu, riffkit/riffsheet, beastrog/aethens): 5 of 5 accurate, with no invented features.
- **Overrides** (`data/overrides.csv`):
  - firstcontributions/first-contributions, quadrant Genuine → No signal: a 10-year-old tutorial repo relaunched. Its outside PRs are readers completing the tutorial's practice PR, and its launch stars match its normal star rate, so the launch had no measurable effect. Its confidence stays at the computed High.
  - ruairidhflint/news-blocklist, confidence High → Medium: the README's weekly refresh is run by github-actions (Nov 23, Nov 30, Dec 7), which the bot filter excludes, so persistence is understated. The Inflated call rests on adoption (21 launch stars, 3 later, no outside engagement).
- **Fixes that came out of the review:** AI coding-agent accounts and automated maintenance (Step 8c, items 1 and 2).

## Checks

- **Daily counts:** posts saved match Algolia's `nbHits` on all 7 days. See `output/daily_counts.csv`.
- **Points:** Algolia and Firebase agree on all 1,028 posts (0 differences).
- **Titles:** every title starts with "Show HN" (0 dropped).
- **Unit tests:** 166 tests, covering link cleaning and exclusions, GitHub data flattening, id merges, every signal and flag (including the insider check, the window cap, AI agent accounts and automated maintenance), the scoring (percentiles, families, weights, quadrants and every confidence rule), the LLM annotation checks (reply context, description-only answers, the hand-check refresh), the ranking (overrides, ordering, the fact check, template rationales, the Automated column and automated maintenance in the packet), the github_repos.csv columns that replace the raw GitHub reads, `--cache-only` in annotate and rank, the steps `run_pipeline.py` runs, and checks on the committed tables.
- **Offline reproduction:** `python run_pipeline.py` with the raw GitHub folder hidden and no keys reproduces every file in `data/processed/` and `output/` (see Step 10a, item 3).
- **Insider-check control:** 52 known pre-launch committers on the capped repos were looked up with the same query; the login filter found 48, the email fallback the other 4.
- **Typo guard:** the script stops if a repo in `data/manual_exclusions.csv` isn't in the data.
- **Manual spot checks** (random seed 42, reproducible): 7 daily counts against Algolia, 5 posts, 5 repos, 5 exclusions, 3 manual exclusions and 2 reposts, all checked by hand against HN and GitHub. All correct.

## Limitations

- **Dead posts:** dead or killed posts are likely missing from Algolia's index. We expect they had near-zero attention, so the ranking should be unaffected.
- **Short out-of-sample period:** the data was fetched on Dec 12, so repos have only 2 to 9 days of history after their window. The `after_` outcomes are an early read, not a settled one.
- **Owner mismatch is noisy:** with the looser name matching, `dq_owner_mismatch` still fires on 14 of the 28 text-linked repos, often because people use unrelated names on HN and GitHub. Treat it as a prompt to check, not as evidence.
- **Outsiders:** outsiders are defined by commit history before launch, so team members or employees who first commit after launch (e.g. on organization-owned or brand-new repos) can count as outsiders. Repos with few outsiders but many merged PRs were reviewed by hand.
- **Small launches:** most posts got 1-3 HN points, so percentile attention alone overstated small launches. The attention floor (10+ points or 20+ launch stars) now handles this. Repos just above the floor still rank on relative attention within a mostly quiet cohort.
- **After-window commits are capped:** the after-window fetch took at most 3 pages, so `after_window_commits` = 300 means 300 or more (6 repos).
- **Zero-heavy percentiles:** most repos have zero for most follow-through signals (81-88% for each community signal, 42% for commit days, 56% for releases). Tied zeros share the average rank, so a zero lands at about 0.41-0.45 on a community signal, and a single outside contributor, issue, merged PR or working fork jumps to about 0.88-0.91. The scale therefore separates "none" from "one" far more than "one" from "fifty". A repo with one outside issue scores close to one with dozens, and a repo with no community activity still gets a community score of about 0.4. Follow-through is best read as "how many kinds of activity happened", not "how much".
- **Agent list is by hand:** `AGENT_LOGINS` holds the agent accounts seen in this data. An agent working through the maintainer's own login (most Claude Code or Codex use) is invisible and counts as the maintainer, which is the intended reading. A new agent account would count as a person until added.
- **Bot-only upkeep scores as no persistence:** a repo whose only post-launch work is a scheduled bot job (e.g. a data refresh) gets 0 commit days. `automated_maintenance` marks these, but they are not scored differently.
- **LLM caches after a refetch:** `annotate.py` reuses a cached annotation by repo + prompt + model, not by its inputs, so after `run_pipeline.py --refetch` a repo whose README or comments changed keeps its old annotation unless its cache entry is removed. Rationales are redone whenever their packet changes.
- **Insider check is login-based for PR and issue authors:** for 285 of the 679 checked logins (PR- or issue-only), there is no commit email to fall back on, so a pre-launch committer whose commits GitHub doesn't link to their login would still count as an outsider. The control test suggests this misses about 8% of insiders found by login alone.
