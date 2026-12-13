"""Tests for src/signals.py, using small made-up repos.

Inputs:  none. All test data is written in this file; no files are read.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from signals import add_flags, apply_manual_context, compute_signals, names_match, release_version

T0 = pd.Timestamp("2026-11-24T12:00:00Z")  # a Tuesday, midday UTC
KEY = "o/r"


# Gives a time a number of hours after launch, as ISO text.
# Inputs: hours (may be negative).
# Returns: text such as "2026-11-24T12:00:00Z".
def t(hours):
    return (T0 + pd.Timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


# Gives the UTC date a number of days after launch day.
# Inputs: days (may be negative).
# Returns: text such as "2026-11-24".
def d(days):
    return (T0 + pd.Timedelta(days=days)).strftime("%Y-%m-%d")


# Makes one commit row.
# Inputs: login (None for no login), hours after launch, author type.
# Returns: a row dict.
def commit(login, hours, kind="User"):
    return {"repo_key": KEY, "author_login": login, "author_type": kind,
            "committer_date": t(hours)}


# Builds the input tables for one repo, "o/r", owned by "Owner".
# Inputs: tables to replace (lists of row dicts), plus repo settings:
#   status, age_days (repo age at launch), stars_now, pulls_missing,
#   capped (commits capped), insider_checks (rows of insider_checks.csv).
# Returns: the data dict compute_signals expects.
def make_data(status="ok", age_days=30, stars_now=0, pulls_missing=False, capped=False,
              insider_checks=None, **tables):
    data = {
        "repos": pd.DataFrame([{
            "repo_key": KEY, "owner": "owner", "launch_hn_id": "1", "all_hn_ids": "1;2",
            "launch_time_utc": t(0), "link_source": "url"}]),
        "github": pd.DataFrame([{
            "repo_key": KEY, "status": status, "owner_login": "Owner",
            "created_at": t(-24 * age_days), "stargazers_count_now": stars_now,
            "fetched_at": t(24 * 18), "commits_capped": capped, "forks_capped": False}]),
        "posts": pd.DataFrame([
            {"hn_id": "1", "author": "owner", "points_firebase": 30, "num_comments": 4},
            {"hn_id": "2", "author": "owner", "points_firebase": 5, "num_comments": 1}]),
        "pulls_missing": {KEY} if pulls_missing else set(),
        "insider_checks": None if insider_checks is None else pd.DataFrame(
            insider_checks, columns=["repo_key", "login", "status", "insider"]),
    }
    columns = {
        "stars_daily": ["repo_key", "date", "stars"],
        "commits": ["repo_key", "author_login", "author_type", "committer_date"],
        "commits_after": ["repo_key", "author_login", "author_type", "committer_date"],
        "issues": ["repo_key", "author_login", "author_type", "created_at"],
        "pulls": ["repo_key", "author_login", "author_type", "created_at", "merged_at"],
        "forks": ["repo_key", "created_at", "pushed_at"],
        "releases": ["repo_key", "tag_name", "author_login", "published_at"],
    }
    for name, cols in columns.items():
        data[name] = pd.DataFrame(tables.get(name, []), columns=cols)
    return data


# Computes the signals and flags for the made-up repo.
# Inputs: the same as make_data.
# Returns: the repo's row.
def run(**kwargs):
    return add_flags(compute_signals(make_data(**kwargs))).set_index("repo_key").loc[KEY]


# Makes star rows from a dict of day -> stars.
# Inputs: by_day, day offsets from launch day to star counts.
# Returns: a list of row dicts.
def stars(by_day):
    return [{"repo_key": KEY, "date": d(day), "stars": n} for day, n in by_day.items()]


# --- day indexing ---

# Commits fall into 24-hour days counted from T0, not calendar days.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_commit_day_index():
    row = run(commits=[commit("owner", 47.9), commit("owner", 48), commit("owner", 239),
                       commit("owner", 240)])
    assert row["commits_d1_9"] == 3            # 47.9h is day 1; 240h is day 10, outside
    assert row["commit_active_days_d2_9"] == 2  # 48h and 239h


# Active days count 24-hour days from T0, not calendar dates: two commits on
# different dates but within the same 24 hours count once, so the most is 8.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_active_days_use_day_index_not_dates():
    # T0 is 12:00 UTC: 48h = Nov 26 12:00 and 70h = Nov 27 10:00 are both day 2
    assert run(commits=[commit("owner", 48), commit("owner", 70)])[
        "commit_active_days_d2_9"] == 1
    every_12h = [commit("owner", h) for h in range(48, 240, 12)]
    assert run(commits=every_12h)["commit_active_days_d2_9"] == 8


# Commits with no login still count as activity.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_commit_without_login_counts_for_active_days():
    row = run(commits=[commit(None, 50)])
    assert row["commit_active_days_d2_9"] == 1
    assert row["outside_contributors"] == 0


# Star day 0 is the UTC date that contains T0; day 10 is outside the window.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_star_days():
    row = run(stars_daily=stars({-1: 1, 0: 6, 1: 4, 2: 3, 9: 2, 10: 50}), stars_now=66)
    assert row["stars_d0_1"] == 10
    assert row["stars_d2_9"] == 5
    assert row["stars_before_launch"] == 1


# --- people ---

# Bot commits don't count as activity or as contributors.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_bots_are_excluded():
    row = run(commits=[commit("dependabot[bot]", 50), commit("Renovate", 60),
                       commit("helper", 70, kind="Bot")])
    assert row["commit_active_days_d2_9"] == 0
    assert row["outside_contributors"] == 0
    assert row["flag_solo_maintainer"]


# AI coding agents count as activity but never as people; humans whose names
# contain an agent's name are people.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_agents_count_as_activity_not_people():
    row = run(
        commits=[commit("owner", -50), commit("claude", -40), commit("Claude", 50),
                 commit("Copilot", 80, kind="Bot"), commit("devin-ai-integration[bot]", 110,
                                                            kind="Bot")],
        pulls=[{"repo_key": KEY, "author_login": "cursoragent", "author_type": "User",
                "created_at": t(10), "merged_at": t(20)}],
        issues=[{"repo_key": KEY, "author_login": "codex", "author_type": "User",
                 "created_at": t(5)}])
    assert row["commit_active_days_d2_9"] == 3
    assert row["bot_commit_days_d2_9"] == 0
    assert row["outside_contributors"] == 0
    assert row["outside_prs_merged"] == 0
    assert row["outside_issues"] == 0
    assert row["flag_solo_maintainer"]

    row = run(commits=[commit("owner", -50), commit("devin-williams", 50)],
              issues=[{"repo_key": KEY, "author_login": "SumanCodex", "author_type": "User",
                       "created_at": t(5)}])
    assert row["outside_contributors"] == 1
    assert row["outside_issues"] == 1
    assert not row["flag_solo_maintainer"]


# Automated maintenance: bot commits on days 2-9 but no human or agent commit day.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_automated_maintenance():
    row = run(commits=[commit("owner", -5), commit("github-actions[bot]", 50),
                       commit("github-actions[bot]", 55), commit("dependabot[bot]", 24 * 5)])
    assert row["bot_commit_days_d2_9"] == 2
    assert row["commit_active_days_d2_9"] == 0
    assert row["automated_maintenance"]

    row = run(commits=[commit("github-actions[bot]", 50), commit("claude", 24 * 5)])
    assert row["bot_commit_days_d2_9"] == 1
    assert not row["automated_maintenance"]

    row = run(commits=[commit("github-actions[bot]", 10)])   # day 0: outside days 2-9
    assert row["bot_commit_days_d2_9"] == 0
    assert not row["automated_maintenance"]


# Pre-launch committers and the owner are insiders (any case); others are outsiders.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_insiders_and_outsiders():
    row = run(
        commits=[commit("Alice", -5), commit("alice", 30), commit("OWNER", 30),
                 commit("bob", 30)],
        pulls=[{"repo_key": KEY, "author_login": "carol", "author_type": "User",
                "created_at": t(10), "merged_at": t(20)},
               {"repo_key": KEY, "author_login": "dave", "author_type": "User",
                "created_at": t(10), "merged_at": t(24 * 11)},   # merged after the window
               {"repo_key": KEY, "author_login": "alice", "author_type": "User",
                "created_at": t(10), "merged_at": t(20)}],
        issues=[{"repo_key": KEY, "author_login": "bob", "author_type": "User",
                 "created_at": t(5)},
                {"repo_key": KEY, "author_login": "Alice", "author_type": "User",
                 "created_at": t(5)}])
    assert row["outside_contributors"] == 3   # bob, carol, dave
    assert row["outside_prs_merged"] == 1     # carol
    assert row["outside_issues"] == 1         # bob
    assert not row["flag_solo_maintainer"]


# On a capped repo, a login the insider check found committing before launch
# is an insider; the check is complete only if every outsider left was checked.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_insider_checks_on_capped_repo():
    tables = dict(
        commits=[commit("owner", -5), commit("Bob", 30)],
        pulls=[{"repo_key": KEY, "author_login": "carol", "author_type": "User",
                "created_at": t(10), "merged_at": t(20)},
               {"repo_key": KEY, "author_login": "bob", "author_type": "User",
                "created_at": t(10), "merged_at": t(20)}],
        issues=[{"repo_key": KEY, "author_login": "bob", "author_type": "User",
                 "created_at": t(5)}])
    checks = [(KEY, "bob", 200, True), (KEY, "carol", 200, False)]
    row = run(capped=True, insider_checks=checks, **tables)
    assert row["outside_contributors"] == 1      # carol only
    assert row["outside_prs_merged"] == 1
    assert row["outside_issues"] == 0            # bob is an insider
    assert row["dq_insiders_checked"] and not row["dq_window_capped"]
    # carol not checked (or her check failed): not complete
    assert not run(capped=True, insider_checks=checks[:1], **tables)["dq_insiders_checked"]
    assert not run(capped=True, insider_checks=[checks[0], (KEY, "carol", 500, False)],
                   **tables)["dq_insiders_checked"]
    # without the check file bob is an outsider again
    row = run(capped=True, **tables)
    assert row["outside_contributors"] == 2 and not row["dq_insiders_checked"]
    # checks never apply to the flag on uncapped repos
    assert not run(insider_checks=checks, **tables)["dq_insiders_checked"]


# The window itself is capped when no fetched commit is older than launch.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_window_capped():
    assert run(capped=True, commits=[commit("owner", 1), commit("owner", 30)])["dq_window_capped"]
    assert not run(capped=True, commits=[commit("owner", -1), commit("owner", 30)])[
        "dq_window_capped"]
    assert not run(capped=False, commits=[commit("owner", 30)])["dq_window_capped"]


# Without pull request data, PR counts are blank and contributors come from commits.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_pulls_missing():
    row = run(pulls_missing=True, commits=[commit("bob", 30)],
              pulls=[{"repo_key": KEY, "author_login": "carol", "author_type": "User",
                      "created_at": t(10), "merged_at": t(20)}])
    assert np.isnan(row["outside_prs_merged"])
    assert row["outside_contributors"] == 1
    assert row["dq_pulls_missing"]


# PRs per contributor is blank when there are no outside contributors.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_outside_prs_per_contributor():
    pr = {"repo_key": KEY, "author_login": "carol", "author_type": "User",
          "created_at": t(10), "merged_at": t(20)}
    assert run(pulls=[pr, pr, pr])["outside_prs_per_contributor"] == 3
    assert np.isnan(run()["outside_prs_per_contributor"])


# Owner and HN author match ignoring case and symbols, or if one contains the other.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_names_match():
    assert names_match("jaysonvirissimo", "virissimo")
    assert names_match("Games-Fair", "games_fair")
    assert names_match("gt5050", "GT5050")
    assert not names_match("mapbox", "cognitivefilms")
    assert not names_match("", "x")


# One version released under several tags counts once; tags whose suffix is
# not a version keep their own identity.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_release_version():
    assert release_version("release-v0.4.0") == release_version("desktop-v0.4.0") == "0.4.0"
    assert release_version("V1.2.3") == "1.2.3"
    assert release_version("app/v2.0") == "2.0"
    assert release_version("v0.4.2-ai") != release_version("v0.4.1-ai")
    assert release_version("v0.1.0-beta.1") != release_version("v0.1.0-beta.2")


# releases_d0_9 counts distinct versions published in the window.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_releases_count_distinct_versions():
    def rel(tag, hours):
        return {"repo_key": KEY, "tag_name": tag, "author_login": "x", "published_at": t(hours)}
    row = run(releases=[rel("release-v0.4.0", 5), rel("desktop-v0.4.0", 5.1),
                        rel("v0.5.0", 30), rel("v0.6.0", -5), rel("v0.7.0", 241)])
    assert row["releases_d0_9"] == 2


# --- adoption ---

# Retention is blank below 10 spike stars, and computed from 10 up.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_retention():
    assert np.isnan(run(stars_daily=stars({0: 9, 2: 8}))["retention"])
    assert run(stars_daily=stars({0: 10, 2: 8}))["retention"] == pytest.approx(0.2)


# A working fork is created in the window and pushed more than 60 seconds later.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_working_forks():
    forks = [{"repo_key": KEY, "created_at": t(5), "pushed_at": t(5 + 30 / 3600)},
             {"repo_key": KEY, "created_at": t(5), "pushed_at": t(5 + 120 / 3600)},
             {"repo_key": KEY, "created_at": t(-5), "pushed_at": t(50)}]
    row = run(forks=forks)
    assert row["working_forks"] == 1
    assert row["forks_d0_9"] == 2


# --- flags ---

# Pre-launch burst: 20+ stars on days -7 to -2, at least half the spike, young repo.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_prelaunch_burst():
    burst = stars({-5: 25, 0: 40})
    assert run(stars_daily=burst, age_days=10)["flag_prelaunch_burst"]
    assert not run(stars_daily=burst, age_days=40)["flag_prelaunch_burst"]
    assert not run(stars_daily=stars({-1: 25, 0: 40}), age_days=10)["flag_prelaunch_burst"]


# Spike off day: the biggest day is outside days -1 to 1 and has 10+ stars;
# a tie with a launch day does not count.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_spike_off_day():
    assert run(stars_daily=stars({0: 5, 5: 15}))["flag_spike_off_day"]
    assert not run(stars_daily=stars({0: 15, 5: 15}))["flag_spike_off_day"]
    assert not run(stars_daily=stars({0: 1, 5: 9}))["flag_spike_off_day"]


# Launch and leave: brand new repo, few commits, nothing on days 1-9.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_launch_and_leave():
    early = [commit("owner", -3), commit("owner", -2)]
    assert run(age_days=1, commits=early)["flag_launch_and_leave"]
    assert not run(age_days=1, commits=early + [commit("owner", 80)])["flag_launch_and_leave"]
    assert not run(age_days=3, commits=early)["flag_launch_and_leave"]


# Relaunch: an old repo that already had 500+ stars.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_relaunch():
    assert run(age_days=200, stars_now=600)["flag_relaunch"]
    assert not run(age_days=100, stars_now=600)["flag_relaunch"]


# Solo maintainer: nobody but the owner (and bots) ever committed.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_solo_maintainer():
    assert run(commits=[commit("owner", -50), commit("dependabot[bot]", 5)])[
        "flag_solo_maintainer"]
    assert not run(commits=[commit("owner", -50), commit("friend", -40)])[
        "flag_solo_maintainer"]


# Builds a cohort of repos for the flags that compare repos with each other.
# Inputs: none.
# Returns: a DataFrame shaped like compute_signals output.
def cohort():
    rows = [{"repo_key": f"r/{i}", "status": "ok", "stars_d0_1": 20 + 5 * i,
             "stars_d2_9": 10, "hn_points": 20 + 5 * i, "forks_d0_9": 3 + i % 4,
             "outside_issues": 1 + i % 3, "outside_contributors": 1 + i % 2}
            for i in range(20)]
    rows += [
        # many stars per point, and hollow: no forks, issues or contributors
        {"repo_key": "x/hollow", "status": "ok", "stars_d0_1": 500, "stars_d2_9": 50,
         "hn_points": 5, "forks_d0_9": 0, "outside_issues": 0, "outside_contributors": 0},
        # many stars but real activity
        {"repo_key": "x/busy", "status": "ok", "stars_d0_1": 480, "stars_d2_9": 60,
         "hn_points": 200, "forks_d0_9": 40, "outside_issues": 10, "outside_contributors": 5},
        # high ratio but too few stars
        {"repo_key": "x/tiny", "status": "ok", "stars_d0_1": 15, "stars_d2_9": 0,
         "hn_points": 0, "forks_d0_9": 0, "outside_issues": 0, "outside_contributors": 0},
    ]
    return add_flags(pd.DataFrame(rows)).set_index("repo_key")


# Stars per point: top 5% of the cohort and 20+ spike stars.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_stars_per_point():
    df = cohort()
    assert df.loc["x/hollow", "flag_stars_per_point"]
    assert not df.loc["x/busy", "flag_stars_per_point"]
    assert not df.loc["x/tiny", "flag_stars_per_point"]


# Hollow stars: top 10% of window stars, with forks, issues and contributors
# per 100 stars all in the bottom 25%.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flag_hollow_stars():
    df = cohort()
    assert df.loc["x/hollow", "flag_hollow_stars"]
    assert not df.loc["x/busy", "flag_hollow_stars"]
    assert df["flag_hollow_stars"].sum() == 1


# --- manual context, deleted repos, out-of-sample ---

# A manual row blanks the named value and is logged; a bad row stops the program.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_manual_context():
    df = pd.DataFrame([{"repo_key": "a/b", "working_forks": 7},
                       {"repo_key": "c/d", "working_forks": 3}])
    manual = pd.DataFrame([{"repo_key": "a/b", "field": "working_forks", "action": "blank",
                            "reason": "tutorial"}])
    out, log = apply_manual_context(df, manual)
    assert np.isnan(out.set_index("repo_key").loc["a/b", "working_forks"])
    assert out.set_index("repo_key").loc["c/d", "working_forks"] == 3
    assert log == ["a/b: working_forks 7 -> blank (tutorial)"]
    with pytest.raises(SystemExit):
        apply_manual_context(df, manual.assign(field="typo"))


# A deleted repo keeps its HN values; GitHub signals are blank and flags False.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_deleted_repo():
    row = run(status="not_found", stars_daily=stars({0: 50}))
    assert row["hn_points"] == 35 and row["hn_comments"] == 5   # both posts summed
    assert np.isnan(row["stars_d0_1"])
    assert np.isnan(row["commit_active_days_d2_9"])
    assert row["dq_deleted"]
    assert not row[["flag_prelaunch_burst", "flag_spike_off_day", "flag_relaunch",
                    "flag_solo_maintainer"]].any()
    assert row["n_inflation_flags"] == 0


# Outcomes use only what happened after day 10, up to the fetch time.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_out_of_sample_outcomes():
    row = run(commits_after=[commit("owner", 24 * 10 + 1), commit("owner", 24 * 10 + 2),
                             commit("owner", 24 * 12), commit("owner", 24 * 5),
                             commit("dependabot[bot]", 24 * 13)],
              stars_daily=stars({10: 7, 16: 7, 17: 99}))
    assert row["days_after"] == pytest.approx(8)
    assert row["after_commit_days_per_day"] == pytest.approx(2 / 8)
    # fetched on day 18, so the last complete day is day 17: days 10-17 = 8 days
    assert row["after_stars_per_day"] == pytest.approx((7 + 7 + 99) / 8)
