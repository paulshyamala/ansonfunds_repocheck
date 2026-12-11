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
- **Raw data is kept:** raw API responses are committed with fetch timestamps, so results are reproducible.

### Choosing repos

- **Which posts count:** posts whose URL is a GitHub repo (321 repos), plus posts with exactly one repo link in their text (28 repos, flagged `in_url_rule=False`).
- **Ambiguous posts:** posts with several repo links in their text are excluded (4 posts).
- **Cleaning links:** links are lowercased and cut down to `owner/repo`. This removes `www.`, `.git`, `/tree/` and `/blob/` paths, query strings, fragments and trailing slashes.
- **Excluded links:** github.io sites, gists, profile-only links, raw.githubusercontent files and GitHub's own pages. All 51 excluded links, including the ambiguous ones, are in `data/processed/excluded_links.csv` with reasons.
- **Duplicates:** posts are grouped by cleaned `owner/repo` (2 repos were posted twice). The final dedup, on GitHub's repo ID, happens in the GitHub enrichment step.
- **Manual exclusions:** 3 repos found in post text were removed because they aren't the launched project. They are listed with reasons in `data/manual_exclusions.csv` and also logged in `excluded_links.csv`.

### Scope

- **349 repos, against the brief's 40-90:** we plan to compute signals for all 349, then use a stated screen to pick about 200 for deep review.

## Checks

- **Daily counts:** posts saved match Algolia's `nbHits` on all 7 days. See `output/daily_counts.csv`.
- **Points:** Algolia and Firebase agree on all 1,028 posts (0 differences).
- **Titles:** every title starts with "Show HN" (0 dropped).
- **Unit tests:** 54 tests, mainly on link cleaning and exclusions.
- **Typo guard:** the script stops if a repo in `data/manual_exclusions.csv` isn't in the data.
- **Manual spot checks** (random seed 42, reproducible): 7 daily counts against Algolia, 5 posts, 5 repos, 5 exclusions, 3 manual exclusions and 2 reposts, all checked by hand against HN and GitHub. All correct.

## Limitations

- **Dead posts:** dead or killed posts are likely missing from Algolia's index. We expect they had near-zero attention, so the ranking should be unaffected.
