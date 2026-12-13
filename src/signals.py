"""Compute every signal and flag per repo. No percentiles or scores yet.

Inputs:  data/processed/ repos_dedup, github_repos, stars_daily, commits,
         commits_after, issues, pulls, forks, releases, show_hn_posts (CSV),
         insider_checks.csv (from check_insiders.py; optional),
         data/raw/github/<repo>/pulls_p1.json (to spot repos whose pulls
         endpoint returned 404), and data/manual_context.csv (hand edits).
Outputs: data/processed/signals.csv (one row per repo) and a printed summary.

Run: python src/signals.py

Definitions
- T0 = launch_time_utc (earliest post). Window = first 10 days = [T0, T0 + 10 days).
- Day index for timestamped events = floor((t - T0) / 24h). Spike = days 0-1.
  Tail = days 2-9.
- Stars: day 0 = the stars_daily date that contains T0 (UTC); day d = that
  date + d days.
- Commit time = committer_date. Commits with no author_login are ignored for
  people counts but still count for active days.
- AI coding agent = login in AGENT_LOGINS below. Agents commit on behalf of
  the maintainer, so their commits count as activity (active days, commits
  on days 1-9, after-window commits) but they are never people: not
  insiders, contributors, outsiders, or outside PR/issue authors.
- Bot = login ends with "[bot]", or author_type == "Bot", or login is in
  BOT_LOGINS below, and the login is not an agent.
- Insiders = owner_login plus anyone who authored a commit before T0
  (case-insensitive logins). Outsider = any non-bot login that is not an insider.
  On commit-capped repos, logins that check_insiders.py found committing
  before T0 are insiders too. dq_window_capped = capped and no fetched commit
  is older than T0 (so window commits may be missing); dq_insiders_checked =
  capped and every remaining outsider login was checked.

Context (not scored): bot_commit_days_d2_9 (distinct day indices 2-9 with a
  bot commit) and automated_maintenance (bot commits on days 2-9 but
  commit_active_days_d2_9 = 0, so the repo was only kept up by automation).
Attention: hn_points and hn_comments (summed over all posts of the repo),
  stars_d0_1.
Follow-through: commit_active_days_d2_9 (distinct day indices 2-9 with a
  non-bot commit, so at most 8), releases_d0_9 (distinct versions, see
  release_version), outside_contributors,
  outside_prs_merged, outside_prs_per_contributor, outside_issues,
  working_forks, retention.
  retention = (stars_d2_9 / 8) / (stars_d0_1 / 2), blank unless stars_d0_1 >= 10.
Flags: see the thresholds below and add_flags(). Data-quality flags start dq_.
Out-of-sample outcomes (after day 10, never used for scoring) start after_.
Deleted repos keep their HN values; their GitHub-based signals are blank.
"""
import json
import re
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
RAW_GITHUB = ROOT / "data" / "raw" / "github"
MANUAL_CONTEXT_CSV = ROOT / "data" / "manual_context.csv"
SIGNALS_CSV = PROCESSED / "signals.csv"

WINDOW_DAYS = 10
DAY = pd.Timedelta(days=1)

BOT_LOGINS = {"dependabot", "renovate", "github-actions", "pre-commit-ci", "allcontributors",
              "imgbot", "codecov", "snyk-bot", "greenkeeper", "mergify"}

# AI coding-agent accounts (lowercase), found in the commits data by their
# author emails (noreply@anthropic.com, codex@openai.com, cursoragent@cursor.com,
# amp@ampcode.com, copilot-swe-agent, devin-ai-integration). Humans whose names
# merely contain these words (devin-williams, SumanCodex, JulesGzl) are not here.
AGENT_LOGINS = {"claude", "codex", "cursoragent", "copilot", "devin-ai-integration[bot]",
                "ampagent"}

# Thresholds
RETENTION_MIN_SPIKE = 10          # stars on days 0-1 needed to compute retention
WORKING_FORK_SECONDS = 60         # fork pushed this long after creation = working fork
PRELAUNCH_MIN_STARS = 20          # stars on days -7 to -2
PRELAUNCH_SHARE_OF_SPIKE = 0.5    # ... and at least this share of stars_d0_1
PRELAUNCH_MAX_AGE_DAYS = 30
STARS_PER_POINT_TOP = 0.95        # top 5% of the cohort
STARS_PER_POINT_MIN_STARS = 20
HOLLOW_TOP = 0.90                 # window stars in the top 10%
HOLLOW_BOTTOM = 0.25              # per-100-star rates all in the bottom 25%
HOLLOW_MIN_STARS = 20             # rates compared among repos with this many window stars
SPIKE_OFF_MIN_STARS = 10
LAUNCH_LEAVE_MAX_HOURS = 48
LAUNCH_LEAVE_MAX_COMMITS = 3
RELAUNCH_MIN_AGE_DAYS = 180
RELAUNCH_MIN_STARS = 500

INFLATION_FLAGS = ["flag_prelaunch_burst", "flag_stars_per_point", "flag_hollow_stars",
                   "flag_spike_off_day", "flag_launch_and_leave"]
ALL_FLAGS = INFLATION_FLAGS + ["flag_relaunch", "flag_solo_maintainer"]


# Checks whether a GitHub account is an AI coding agent.
# Inputs: login (may be blank).
# Returns: True or False.
def is_agent(login):
    return isinstance(login, str) and login.lower() in AGENT_LOGINS


# Checks whether a GitHub account is a bot. Agents are not bots: their
# commits count as activity.
# Inputs: login (may be blank); kind, the author_type (may be blank).
# Returns: True or False.
def is_bot(login, kind):
    if is_agent(login):
        return False
    if kind == "Bot":
        return True
    if not isinstance(login, str) or not login:
        return False
    login = login.lower()
    return login.endswith("[bot]") or login in BOT_LOGINS


# Reduces a release tag to its version, so one version released under
# several tags counts once: lowercase, drop any prefix up to the last "-" or
# "/" that is followed by a version number, then drop a leading "v".
# "release-v0.4.0" and "desktop-v0.4.0" both give "0.4.0"; "v0.4.2-ai" stays
# "0.4.2-ai", because "ai" is not a version number.
# Inputs: tag, the tag name.
# Returns: the version text.
def release_version(tag):
    tag = str(tag).lower()
    match = re.match(r"^.*[-/](v?\d.*)$", tag)
    if match:
        tag = match.group(1)
    return tag.removeprefix("v")


# Checks whether a GitHub owner and an HN author look like the same person:
# lowercase, keep only letters and digits, then one must contain the other.
# Inputs: a and b, the two names.
# Returns: True or False.
def names_match(a, b):
    a, b = (re.sub(r"[^a-z0-9]", "", str(name).lower()) for name in (a, b))
    return bool(a and b) and (a in b or b in a)


# Reads every input table.
# Inputs: none (reads the files listed in the module docstring).
# Returns: a dict of name -> DataFrame, plus "pulls_missing", a set of repo_keys.
def load_inputs():
    def read(name, **kwargs):
        return pd.read_csv(PROCESSED / f"{name}.csv", **kwargs)

    data = {
        "repos": read("repos_dedup", dtype={"launch_hn_id": str, "all_hn_ids": str}),
        "github": read("github_repos"),
        "posts": read("show_hn_posts", dtype={"hn_id": str}),
    }
    for name in ["stars_daily", "commits", "commits_after", "issues", "pulls", "forks",
                 "releases"]:
        data[name] = read(name)

    checks_path = PROCESSED / "insider_checks.csv"
    data["insider_checks"] = (pd.read_csv(checks_path, keep_default_na=False)
                              if checks_path.exists() else None)

    data["pulls_missing"] = set()
    for key in data["repos"]["repo_key"]:
        path = RAW_GITHUB / key.replace("/", "__") / "pulls_p1.json"
        if path.exists() and json.loads(path.read_text())["status"] == 404:
            data["pulls_missing"].add(key)
    return data


# Parses time columns as UTC and marks bots and agents, so each table is
# ready to use.
# Inputs: data, the dict from load_inputs.
# Returns: a dict of table name -> {repo_key: that repo's rows}.
def prepare(data):
    times = {"commits": ["committer_date"], "commits_after": ["committer_date"],
             "issues": ["created_at"], "pulls": ["created_at", "merged_at"],
             "forks": ["created_at", "pushed_at"], "releases": ["published_at"]}
    groups = {}
    for name, columns in times.items():
        table = data[name].copy()
        for column in columns:
            table[column] = pd.to_datetime(table[column], utc=True)
        if "author_type" in table:
            table["login"] = table["author_login"].str.lower()
            # dtype=bool matters: an empty object column breaks ~table["bot"]
            table["bot"] = pd.Series([is_bot(login, kind) for login, kind
                                      in zip(table["author_login"], table["author_type"])],
                                     index=table.index, dtype=bool)
            table["agent"] = pd.Series([is_agent(login) for login in table["author_login"]],
                                       index=table.index, dtype=bool)
        groups[name] = {key: rows for key, rows in table.groupby("repo_key")}
        groups[name]["_empty"] = table.iloc[0:0]
    stars = data["stars_daily"]
    groups["stars"] = {key: dict(zip(pd.to_datetime(rows["date"]).dt.date, rows["stars"]))
                       for key, rows in stars.groupby("repo_key")}
    return groups


# Gets one repo's rows from a prepared table.
# Inputs: groups, from prepare(); name, the table; key, the repo_key.
# Returns: a DataFrame (empty if the repo has no rows).
def rows_for(groups, name, key):
    return groups[name].get(key, groups[name]["_empty"])


# Computes the star columns from daily star counts.
# Inputs: by_date, a dict of date -> stars; t0, the launch time;
#   stars_now, the current star count; fetched_at, when the data was fetched.
# Returns: a dict of star columns.
def star_columns(by_date, t0, stars_now, fetched_at):
    day0 = t0.date()

    def stars_on(d):
        return by_date.get(day0 + timedelta(days=d), 0)

    # Biggest day from -7 to 9; on a tie, days -1 to 1 win (so not "off day").
    days = [-1, 0, 1] + [d for d in range(-7, 10) if d not in (-1, 0, 1)]
    peak_day = max(days, key=stars_on)  # max keeps the first of equal values

    last_complete = fetched_at.date() - timedelta(days=1)
    after_dates = pd.date_range(day0 + timedelta(days=WINDOW_DAYS), last_complete).date
    from_day0 = sum(n for d, n in by_date.items() if d >= day0)
    return {
        "stars_d0_1": stars_on(0) + stars_on(1),
        "stars_d2_9": sum(stars_on(d) for d in range(2, 10)),
        "stars_dm7_m2": sum(stars_on(d) for d in range(-7, -1)),
        "peak_star_day": peak_day,
        "peak_star_count": stars_on(peak_day),
        "stars_before_launch": max(stars_now - from_day0, 0),
        "after_stars_per_day": (sum(by_date.get(d, 0) for d in after_dates) / len(after_dates)
                                if len(after_dates) else np.nan),
    }


# Reads the insider checks into two sets per repo.
# Inputs: checks, the insider_checks table (or None).
# Returns: (repo_key -> logins found committing before T0,
#   repo_key -> logins checked without an error).
def insider_sets(checks):
    found, checked = {}, {}
    if checks is None:
        return found, checked
    for r in checks.to_dict("records"):
        login = str(r["login"]).lower()
        if int(r["status"]) in (200, 409):
            checked.setdefault(r["repo_key"], set()).add(login)
        if str(r["insider"]) == "True":
            found.setdefault(r["repo_key"], set()).add(login)
    return found, checked


# Computes all GitHub-based columns for one repo that exists.
# Inputs: groups, from prepare(); key; gh, the repo's github_repos row;
#   t0, the launch time; pulls_missing, True if the pulls endpoint 404ed;
#   checked_insiders, logins found committing before T0 by check_insiders.py;
#   checked, every login check_insiders.py checked for this repo.
# Returns: a dict of columns.
def github_columns(groups, key, gh, t0, pulls_missing, checked_insiders=(), checked=()):
    end = t0 + WINDOW_DAYS * DAY
    fetched_at = pd.Timestamp(gh["fetched_at"])
    owner = str(gh["owner_login"]).lower()
    created = pd.Timestamp(gh["created_at"])
    out = star_columns(groups["stars"].get(key, {}), t0, gh["stargazers_count_now"], fetched_at)

    commits = rows_for(groups, "commits", key)
    commits = commits.assign(day=np.floor((commits["committer_date"] - t0) / DAY))
    before = commits[commits["committer_date"] < t0]
    window = commits[(commits["committer_date"] >= t0) & (commits["committer_date"] < end)]
    human = window[~window["bot"]]    # people and agents: the activity that counts
    bots = window[window["bot"]]

    def people(rows):
        return rows[rows["login"].notna() & ~rows["bot"] & ~rows["agent"]]

    insiders = {owner} | set(people(before)["login"]) | set(checked_insiders)

    def outsiders(rows):
        rows = people(rows)
        return set(rows.loc[~rows["login"].isin(insiders), "login"])

    def in_window(rows, column):
        return rows[(rows[column] >= t0) & (rows[column] < end)]

    pulls = in_window(rows_for(groups, "pulls", key), "created_at")
    issues = in_window(rows_for(groups, "issues", key), "created_at")
    forks = in_window(rows_for(groups, "forks", key), "created_at")
    releases = in_window(rows_for(groups, "releases", key), "published_at")

    pr_outsiders = outsiders(pulls)
    outside_prs = pulls[pulls["login"].isin(pr_outsiders)]
    working = forks["pushed_at"] > forks["created_at"] + pd.Timedelta(seconds=WORKING_FORK_SECONDS)

    others = people(commits)
    others = others[others["login"] != owner]
    age_days = (t0 - created) / DAY
    # Capped repos: is every outsider left (commits, PRs, issues up to the
    # fetch) covered by the insider check?
    capped = bool(gh["commits_capped"])
    all_issues = rows_for(groups, "issues", key)
    issues_since_t0 = all_issues[(all_issues["created_at"] >= t0)
                                 & (all_issues["created_at"] < fetched_at)]
    remaining = outsiders(window) | pr_outsiders | outsiders(issues_since_t0)
    out.update({
        "commit_active_days_d2_9": human.loc[human["day"].between(2, 9), "day"].nunique(),
        "bot_commit_days_d2_9": bots.loc[bots["day"].between(2, 9), "day"].nunique(),
        "releases_d0_9": releases["tag_name"].map(release_version).nunique(),
        "outside_contributors": len(outsiders(window) | (set() if pulls_missing
                                                         else pr_outsiders)),
        "outside_prs_merged": np.nan if pulls_missing else
        int((outside_prs["merged_at"] < end).sum()),
        "outside_issues": int(issues["login"].isin(outsiders(issues)).sum()),
        "working_forks": int(working.sum()),
        "repo_age_days_at_launch": age_days,
        "commits_before_t0": len(before),
        "commits_d1_9": int(human["day"].between(1, 9).sum()),
        "forks_d0_9": len(forks),
        "flag_solo_maintainer": others.empty,
        "dq_window_capped": capped and (commits.empty or commits["committer_date"].min() >= t0),
        "dq_insiders_checked": capped and remaining <= set(checked),
    })
    out["automated_maintenance"] = (out["bot_commit_days_d2_9"] > 0
                                    and out["commit_active_days_d2_9"] == 0)
    out["outside_prs_per_contributor"] = (out["outside_prs_merged"] / out["outside_contributors"]
                                          if out["outside_contributors"] else np.nan)
    spike = out["stars_d0_1"]
    out["retention"] = ((out["stars_d2_9"] / 8) / (spike / 2)
                        if spike >= RETENTION_MIN_SPIKE else np.nan)

    # Out-of-sample: from the end of the window up to the fetch time.
    days_after = (fetched_at - end) / DAY
    after_commits = rows_for(groups, "commits_after", key)
    after_commits = after_commits[(after_commits["committer_date"] >= end)
                                  & (after_commits["committer_date"] < fetched_at)
                                  & ~after_commits["bot"]]
    after_issues = all_issues[(all_issues["created_at"] >= end)
                              & (all_issues["created_at"] < fetched_at)]
    all_forks = rows_for(groups, "forks", key)
    after_forks = all_forks[(all_forks["created_at"] >= end)
                            & (all_forks["created_at"] < fetched_at)]
    out.update({
        "days_after": days_after,
        "after_commit_days_per_day": after_commits["committer_date"].dt.date.nunique()
        / days_after,
        "after_outside_issues_per_day": int(after_issues["login"].isin(
            outsiders(after_issues)).sum()) / days_after,
        "after_forks_per_day": len(after_forks) / days_after,
    })
    return out


# Computes the per-repo columns for every repo (flags that compare repos
# with each other come later, in add_flags).
# Inputs: data, the dict from load_inputs.
# Returns: a DataFrame with one row per repo.
def compute_signals(data):
    groups = prepare(data)
    found, checked = insider_sets(data.get("insider_checks"))
    github = data["github"].set_index("repo_key")
    posts = data["posts"].set_index("hn_id")
    rows = []
    for repo in data["repos"].to_dict("records"):
        key = repo["repo_key"]
        t0 = pd.Timestamp(repo["launch_time_utc"])
        hn_ids = str(repo["all_hn_ids"]).split(";")
        gh = github.loc[key] if key in github.index else None
        status = gh["status"] if gh is not None else "missing"
        owner_login = gh["owner_login"] if status == "ok" else repo["owner"]
        row = {
            "repo_key": key,
            "status": status,
            "link_source": repo["link_source"],
            "owner_login": owner_login,
            "hn_author": posts.loc[repo["launch_hn_id"], "author"],
            "launch_time_utc": repo["launch_time_utc"],
            "hn_points": int(posts.loc[hn_ids, "points_firebase"].sum()),
            "hn_comments": int(posts.loc[hn_ids, "num_comments"].sum()),
            "dq_deleted": status != "ok",
            "dq_pulls_missing": key in data["pulls_missing"],
            "dq_commits_capped": bool(gh is not None and gh["commits_capped"]),
            "dq_window_capped": False,       # set by github_columns for live repos
            "dq_insiders_checked": False,
            "dq_forks_capped": bool(gh is not None and gh["forks_capped"]),
            "dq_owner_mismatch": (repo["link_source"] == "text" and not names_match(
                owner_login, posts.loc[repo["launch_hn_id"], "author"])),
        }
        if status == "ok":
            row.update(github_columns(groups, key, gh, t0, key in data["pulls_missing"],
                                      found.get(key, set()), checked.get(key, set())))
        rows.append(row)
    # Every column exists even if no repo is ok (deleted repos get blanks).
    df = pd.DataFrame(rows)
    return df.reindex(columns=list(df.columns) + [c for c in COLUMNS if c not in df])


# Adds the flag columns. Some flags compare a repo with the rest of the
# cohort (repos that exist on GitHub), so they need the whole table.
# Inputs: df, the table from compute_signals.
# Returns: the table with flag columns and n_inflation_flags.
def add_flags(df):
    df = df.copy()
    ok = df["status"] == "ok"
    for column in ["stars_d0_1", "stars_d2_9", "stars_dm7_m2", "peak_star_day",
                   "peak_star_count", "repo_age_days_at_launch", "commits_before_t0",
                   "commits_d1_9", "stars_before_launch", "forks_d0_9", "outside_issues",
                   "outside_contributors", "flag_solo_maintainer"]:
        if column not in df:
            df[column] = np.nan  # e.g. every repo in a test is deleted

    df["flag_prelaunch_burst"] = (
        (df["stars_dm7_m2"] >= PRELAUNCH_MIN_STARS)
        & (df["stars_dm7_m2"] >= PRELAUNCH_SHARE_OF_SPIKE * df["stars_d0_1"])
        & (df["repo_age_days_at_launch"] <= PRELAUNCH_MAX_AGE_DAYS))

    per_point = df["stars_d0_1"] / df["hn_points"].clip(lower=1)
    df["flag_stars_per_point"] = (
        (per_point >= per_point[ok].quantile(STARS_PER_POINT_TOP))
        & (df["stars_d0_1"] >= STARS_PER_POINT_MIN_STARS))

    window_stars = df["stars_d0_1"] + df["stars_d2_9"]
    rated = ok & (window_stars >= HOLLOW_MIN_STARS)
    low = pd.Series(rated, index=df.index)
    for column in ["forks_d0_9", "outside_issues", "outside_contributors"]:
        rate = 100 * df[column] / window_stars
        low &= rate <= rate[rated].quantile(HOLLOW_BOTTOM)
    df["flag_hollow_stars"] = (window_stars >= window_stars[ok].quantile(HOLLOW_TOP)) & low

    df["flag_spike_off_day"] = (~df["peak_star_day"].isin([-1, 0, 1]) & ok
                                & (df["peak_star_count"] >= SPIKE_OFF_MIN_STARS))
    df["flag_launch_and_leave"] = (
        (df["repo_age_days_at_launch"] * 24 <= LAUNCH_LEAVE_MAX_HOURS)
        & (df["commits_before_t0"] <= LAUNCH_LEAVE_MAX_COMMITS)
        & (df["commits_d1_9"] == 0))
    df["flag_relaunch"] = ((df["repo_age_days_at_launch"] > RELAUNCH_MIN_AGE_DAYS)
                           & (df["stars_before_launch"] >= RELAUNCH_MIN_STARS))
    for flag in ALL_FLAGS:
        df[flag] = df[flag].eq(True) & ok  # blank and deleted repos: False
    df["n_inflation_flags"] = df[INFLATION_FLAGS].sum(axis=1)
    return df


# Applies hand edits from data/manual_context.csv, after everything else.
# Stops the program if a row names an unknown repo, column or action.
# Inputs: df, the signals table; manual, the manual_context table.
# Returns: (edited table, list of log lines).
def apply_manual_context(df, manual):
    df = df.copy().set_index("repo_key")
    log = []
    for row in manual.itertuples():
        if row.repo_key not in df.index or row.field not in df.columns or row.action != "blank":
            sys.exit(f"ERROR bad manual_context row: {row.repo_key}, {row.field}, {row.action}")
        old = df.loc[row.repo_key, row.field]
        df.loc[row.repo_key, row.field] = np.nan
        log.append(f"{row.repo_key}: {row.field} {old} -> blank ({row.reason})")
    return df.reset_index(), log


# The columns of signals.csv, in order.
COLUMNS = [
    "repo_key", "status", "link_source", "owner_login", "hn_author", "launch_time_utc",
    # attention
    "hn_points", "hn_comments", "stars_d0_1",
    # follow-through
    "commit_active_days_d2_9", "releases_d0_9", "outside_contributors",
    "outside_prs_merged", "outside_prs_per_contributor", "outside_issues", "working_forks",
    "retention",
    # context
    "repo_age_days_at_launch", "commits_before_t0", "stars_before_launch", "stars_d2_9",
    "forks_d0_9", "stars_dm7_m2", "peak_star_day", "peak_star_count", "commits_d1_9",
    "bot_commit_days_d2_9", "automated_maintenance",
    # flags
    *ALL_FLAGS, "n_inflation_flags",
    "dq_deleted", "dq_pulls_missing", "dq_commits_capped", "dq_window_capped",
    "dq_insiders_checked", "dq_forks_capped", "dq_owner_mismatch",
    # out-of-sample
    "days_after", "after_commit_days_per_day", "after_outside_issues_per_day",
    "after_stars_per_day", "after_forks_per_day",
]


# Puts the columns in a fixed, readable order.
# Inputs: df, the finished signals table.
# Returns: the table with its columns ordered.
def order_columns(df):
    return df[[c for c in COLUMNS if c in df] + [c for c in df if c not in COLUMNS]]


# Prints the summary asked for in the brief.
# Inputs: df, the finished signals table; log, the manual_context log lines.
# Returns: nothing.
def print_summary(df, log):
    print(f"Rows: {len(df)} ({(df['status'] == 'ok').sum()} ok, "
          f"{(df['status'] != 'ok').sum()} deleted)")
    print("\nManual context:")
    for line in log:
        print(f"  {line}")

    signals = ["hn_points", "hn_comments", "stars_d0_1", "commit_active_days_d2_9",
               "releases_d0_9", "outside_contributors", "outside_prs_merged",
               "outside_prs_per_contributor", "outside_issues", "working_forks", "retention"]
    print("\nRepos with a non-zero value (blank values in brackets):")
    for column in signals:
        print(f"  {column:<26}{(df[column] > 0).sum():>5}  [{df[column].isna().sum()} blank]")

    print("\nFlag counts:")
    for column in ALL_FLAGS + ["dq_deleted", "dq_pulls_missing", "dq_commits_capped",
                               "dq_window_capped", "dq_insiders_checked", "dq_forks_capped",
                               "dq_owner_mismatch"]:
        print(f"  {column:<26}{df[column].sum():>5}")
    print(f"  repos with >= 1 inflation flag: {(df['n_inflation_flags'] > 0).sum()}")

    follow = ["repo_key", "stars_d0_1", "hn_points", "commit_active_days_d2_9",
              "releases_d0_9", "outside_contributors", "outside_prs_merged",
              "outside_issues", "working_forks", "retention", "n_inflation_flags"]
    print("\nTop 10 by stars_d0_1:")
    print(df.nlargest(10, "stars_d0_1")[follow].to_string(index=False, float_format="%.2f"))
    print("\nTop 5 by commit_active_days_d2_9:")
    top = df.sort_values(["commit_active_days_d2_9", "stars_d0_1"], ascending=False).head(5)
    print(top[follow].to_string(index=False, float_format="%.2f"))


# Runs everything and saves signals.csv.
# Inputs: none.
# Returns: nothing.
def main():
    df = add_flags(compute_signals(load_inputs()))
    manual = pd.read_csv(MANUAL_CONTEXT_CSV, keep_default_na=False)
    df, log = apply_manual_context(df, manual)
    df = order_columns(df)
    df.to_csv(SIGNALS_CSV, index=False)
    print_summary(df, log)
    print(f"\nSaved {SIGNALS_CSV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
