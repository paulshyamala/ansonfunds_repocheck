# Decisions log

A running record of what was assumed, decided and checked, and what the data can't tell us.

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
- **Processed GitHub tables are committed:** every table derived from those responses is committed in `data/processed/` (github_repos, stars_daily, commits, commits_after, issues, pulls, forks, releases, hn_comments, repos_dedup, id_merges). `signals.py` and `score.py` can therefore be rerun without any API calls.

### Choosing repos

- **Which posts count:** posts whose URL is a GitHub repo (321 repos), plus posts with exactly one repo link in their text (28 repos, flagged `in_url_rule=False`).
- **Ambiguous posts:** posts with several repo links in their text are excluded (4 posts).
- **Cleaning links:** links are lowercased and cut down to `owner/repo`. This removes `www.`, `.git`, `/tree/` and `/blob/` paths, query strings, fragments and trailing slashes.
- **Excluded links:** github.io sites, gists, profile-only links, raw.githubusercontent files and GitHub's own pages. All 51 excluded links, including the ambiguous ones, are in `data/processed/excluded_links.csv` with reasons.
- **Duplicates:** posts are grouped by cleaned `owner/repo` (2 repos were posted twice). The final dedup, on GitHub's repo ID, happens in the GitHub enrichment step.
- **Manual exclusions:** 3 repos found in post text were removed because they aren't the launched project. They are listed with reasons in `data/manual_exclusions.csv` and also logged in `excluded_links.csv`.

### Scope

- **349 repos, against the brief's 40-90:** we plan to compute signals for all 349, then use a stated screen to pick about 200 for deep review.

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
- **Insiders and outsiders:** insiders are the repo owner plus anyone who committed before T0 (logins compared ignoring case). Anyone else, apart from bots, is an outsider.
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

- **firstcontributions/first-contributions:** kept in the dataset. It is flagged as a relaunch (10 years old, about 57,000 stars before launch). Its `working_forks` is blanked through `data/manual_context.csv`, because the tutorial tells every reader to fork the repo, so forks measure tutorial use, not adoption.
- **Deleted repos:** repos that return 404 keep their HN points and comments. Their GitHub-based signals are blank, their flags are False, and `dq_deleted` marks them.
- **Pulls endpoint missing (3 repos):** `outside_prs_merged` is blank and `outside_contributors` counts commit authors only (`dq_pulls_missing`).
- **Capped commits (31 repos):** only the newest 1,000 commits up to T0 + 10 days were fetched. Insiders and `commits_before_t0` may be undercounted, so outsider counts are approximate (`dq_commits_capped`).
- **Out-of-sample outcomes:** the `after_` columns (commit days, outside issues, stars and forks per day) are measured after day 10, up to the fetch time. They are only for checking the ranking afterwards and are never used for scoring.

### Scoring (`src/score.py`)

- **Releases count versions:** `releases_d0_9` counts distinct versions, not release objects. A tag is lowercased, any prefix up to the last "-" or "/" is dropped when a version number follows it, and a leading "v" is dropped. So `release-v0.4.0` and `desktop-v0.4.0` count once (andreabuttarelli/feega: 25 releases became 14). The "version number follows" guard keeps tags like `v0.4.1-ai` and `v0.4.2-ai`, or `v0.1.0-beta.1` and `v0.1.0-beta.2`, apart; without it, 125 tags would have collapsed into names like "ai" or "beta.4".
- **Percentiles:** each signal goes through `log1p`, then is ranked as a percentile among all 349 repos. Ties share the average rank, and the scale runs up to 1. Blank values stay blank and are left out of that signal's ranking. `log1p` doesn't change the order, so the ranks are the same as without it. Because most repos have zero for most community signals, a zero lands mid-scale (around 0.3-0.4), not at 0.
- **Families:** attention = mean of the hn_points, hn_comments and stars_d0_1 percentiles. Persistence = active days and releases. Community = outside contributors, merged outside PRs, outside issues and working forks. Adoption = retention, with the LLM "tried it" share to be added later. Each family is the mean of the percentiles it has.
- **Why equal weights by family:** weighting families equally, rather than signals, stops community, which has four signals, from outweighing persistence (two) or adoption (one). The sensitivity check below shows the result barely depends on the exact weights. Follow-through renormalizes over the families a repo has, so a repo with too few launch stars for retention is scored on persistence and community alone.
- **Deleted repos:** follow_through = 0 (repo gone = no follow-through). Their attention still counts, but none of the 4 reaches the attention floor below, so all 4 are No signal.
- **Quadrants:** "high" means at or above the 60th percentile of that score across all 349 repos (attention cutoff 0.520, follow-through cutoff 0.519). Genuine = high attention and high follow-through, Inflated = high attention and low follow-through, Underrated = low attention and high follow-through, No signal = both low. `suspected_inflation` = 2 or more inflation flags.
- **Attention floor:** high attention also needs at least 10 HN points or 20 launch stars (days 0-1); both thresholds are constants in `score.py`. Without the floor, most posts got 1-3 points, so the 60th-percentile cutoff let launches with 3-6 points and a handful of stars count as "high attention". 80 repos were labelled Inflated, mostly small posts that simply got no follow-through. With the floor, attention means attention in absolute terms too.
  - Repos below the floor with low follow-through became No signal (68 of the former Inflated).
  - Repos below the floor with high follow-through follow the unchanged Underrated rule, so 36 former Genuine repos became Underrated.
  - Counts are now 24 Genuine, 12 Inflated, 116 Underrated and 197 No signal. Follow-through scores did not change.
- **org_owned:** True when the GitHub owner is an organization rather than a person. It is information only and not scored. It matters for reading community signals, because organization staff can count as outsiders (see Limitations).
- **Confidence:** four checks. (a) Data complete: no missing pulls and commits not capped. (b) Families agree: at least 2 of the available follow-through families, or both if only 2, sit on the same side of the follow-through cutoff as the label. (c) The quadrant is the same under every weight scheme. (d) Enough data: 20+ launch stars or 20+ HN points. High = all pass, Medium = one fails, Low = two or more fail, or pulls are missing, or the owner may not be the poster. Exception: No signal repos with no follow-through activity of any kind are High. Deleted repos have no families, which doesn't count against them. Result (with the attention floor): 135 High, 88 Medium, 126 Low. The most common failure is little data (198 repos), then families disagreeing (111). Reasons are in `confidence_reasons`.
- **Screening:** deleted repos (4) and No signal repos where every follow-through signal is zero or blank (114, after the attention floor) are screened out. That's 118 in total; they keep their code-assigned label and skip the LLM step, leaving **231 repos for review**. `no_language` marks 9 live repos where GitHub reports no primary language (possible non-code repos). It is information only.
- **Sensitivity:** follow-through was rerun with weights (persistence/community/adoption) of 1/3 each (base), 0.5/0.25/0.25, 0.25/0.5/0.25, 0.25/0.25/0.5 and 0.5/0.5/0. Spearman correlation with the base is 0.976-0.993, the top 20 overlaps by 16-19 repos, and 1.1-5.2% of repos change quadrant. 318 of 349 repos keep the same quadrant under every scheme. See `output/sensitivity.csv`.
- **Out-of-sample check:** on the 345 live repos, each predictor (follow_through, attention, hn_points, stars_d0_1) is compared with what happened after day 10, using Spearman correlation. AUC is computed for "alive after the window" (any commit after day 10), and a 1,000-resample bootstrap (seed 42) gives a 95% CI for follow_through minus attention. The outcomes were never used in scoring. The after-window period is only 2-9 days. Results (`output/out_of_sample.csv`):
  - Later commit activity: follow_through 0.58 vs attention 0.14; difference +0.45, CI [+0.33, +0.56]. Part of this is mechanical, because commits on days 2-9 predict commits after day 10.
  - Later outside issues (+0.09, CI [-0.02, +0.19]), stars (+0.10, CI [-0.03, +0.22]) and forks (+0.12, CI [+0.00, +0.25]): follow_through is ahead of attention, but not clearly.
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

## Checks

- **Daily counts:** posts saved match Algolia's `nbHits` on all 7 days. See `output/daily_counts.csv`.
- **Points:** Algolia and Firebase agree on all 1,028 posts (0 differences).
- **Titles:** every title starts with "Show HN" (0 dropped).
- **Unit tests:** 98 tests, covering link cleaning and exclusions, GitHub data flattening, id merges, every signal and flag, and the scoring (percentiles, families, weights, quadrants and every confidence rule).
- **Typo guard:** the script stops if a repo in `data/manual_exclusions.csv` isn't in the data.
- **Manual spot checks** (random seed 42, reproducible): 7 daily counts against Algolia, 5 posts, 5 repos, 5 exclusions, 3 manual exclusions and 2 reposts, all checked by hand against HN and GitHub. All correct.

## Limitations

- **Dead posts:** dead or killed posts are likely missing from Algolia's index. We expect they had near-zero attention, so the ranking should be unaffected.
- **Short out-of-sample period:** the data was fetched on Dec 12, so repos have only 2 to 9 days of history after their window. The `after_` outcomes are an early read, not a settled one.
- **Owner mismatch is noisy:** with the looser name matching, `dq_owner_mismatch` still fires on 14 of the 28 text-linked repos, often because people use unrelated names on HN and GitHub. Treat it as a prompt to check, not as evidence.
- **Outsiders:** outsiders are defined by commit history before launch, so team members or employees who first commit after launch (e.g. on organization-owned or brand-new repos) can count as outsiders. Repos with few outsiders but many merged PRs were reviewed by hand.
- **Small launches:** most posts got 1-3 HN points, so percentile attention alone overstated small launches. The attention floor (10+ points or 20+ launch stars) now handles this. Repos just above the floor still rank on relative attention within a mostly quiet cohort.
- **After-window commits are capped:** the after-window fetch took at most 3 pages, so `after_window_commits` = 300 means 300 or more (6 repos).
