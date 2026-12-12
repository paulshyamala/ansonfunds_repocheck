"""Tests for src/fetch_github.py: star history, issues, HN comment trees, id merges.

Inputs:  none. All test data is written in this file; no network calls.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from fetch_github import drop_pull_requests, flatten_hn_tree, flatten_star_history, merge_by_repo_id

SUN_NOV_22 = 1795305600  # Sunday 2026-11-22 00:00 UTC
SUN_NOV_29 = 1795910400  # Sunday 2026-11-29 00:00 UTC


# A week's 7 counts should become 7 dated rows starting on its Sunday.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_star_week_becomes_seven_days_from_sunday():
    rows = flatten_star_history("a/b", [{"week": SUN_NOV_22, "total": 28,
                                         "days": [1, 2, 3, 4, 5, 6, 7]}])
    assert [r["date"] for r in rows] == [f"2026-11-{d}" for d in range(22, 29)]
    assert [r["stars"] for r in rows] == [1, 2, 3, 4, 5, 6, 7]
    assert rows[0]["repo_key"] == "a/b"


# Dates should be UTC: a week starting at Sunday 00:00 UTC must not shift to
# Saturday, whatever the computer's own time zone is.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_star_dates_are_utc():
    rows = flatten_star_history("a/b", [{"week": SUN_NOV_22, "days": [9, 0, 0, 0, 0, 0, 0]}])
    assert rows[0] == {"repo_key": "a/b", "date": "2026-11-22", "stars": 9}
    assert date.fromisoformat(rows[0]["date"]).weekday() == 6  # Sunday


# Weeks arrive newest first; the output should be in date order, keep zero
# days, count a repeated week once, and drop days that haven't happened yet.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_star_history_order_zeros_repeats_and_future_days():
    newer = {"week": SUN_NOV_29, "days": [5, 0, 0, 0, 0, 0, 0]}
    older = {"week": SUN_NOV_22, "days": [0, 0, 0, 0, 0, 0, 3]}
    rows = flatten_star_history("a/b", [newer, older, newer], last_date=date(2026, 11, 30))
    assert [r["date"] for r in rows][0] == "2026-11-22"
    assert [r["date"] for r in rows][-1] == "2026-11-30"
    assert len(rows) == 9
    assert sum(r["stars"] for r in rows) == 8
    assert sum(r["stars"] == 0 for r in rows) == 7


# Items with a pull_request key are PRs and should be removed from issues.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_drop_pull_requests():
    issues = [{"number": 1}, {"number": 2, "pull_request": {"url": "x"}}, {"number": 3}]
    assert [i["number"] for i in drop_pull_requests(issues)] == [1, 3]


# Every comment in a nested tree should become one row with its depth and
# parent, in reading order, with HTML entities turned back into text.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flatten_nested_hn_tree():
    item = {"id": 100, "children": [
        {"id": 101, "parent_id": 100, "author": "a", "created_at": "t1",
         "text": "it&#x27;s &quot;good&quot;", "children": [
             {"id": 103, "parent_id": 101, "author": "c", "created_at": "t3", "text": "x",
              "children": [{"id": 104, "parent_id": 103, "author": "d", "created_at": "t4",
                            "text": None, "children": []}]}]},
        {"id": 102, "parent_id": 100, "author": "b", "created_at": "t2", "text": "y",
         "children": []},
    ]}
    rows = flatten_hn_tree(item)
    assert [(r["comment_id"], r["parent_id"], r["depth"]) for r in rows] == [
        (101, 100, 1), (103, 101, 2), (104, 103, 3), (102, 100, 1)]
    assert rows[0]["text"] == 'it\'s "good"'
    assert rows[2]["text"] == ""
    assert all(r["hn_id"] == 100 for r in rows)


# A post with no comments should give no rows.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_flatten_hn_tree_without_comments():
    assert flatten_hn_tree({"id": 1, "children": []}) == []


# Two repo_keys with the same GitHub id should merge into one, launched by
# the earliest post; other repos and unfound repos are left alone.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_merge_by_repo_id():
    def repo(key, hn_id, time, source):
        return {"repo_key": key, "launch_hn_id": hn_id, "launch_time_utc": time,
                "link_source": source, "in_url_rule": source == "url", "n_posts": 1,
                "all_hn_ids": hn_id, "any_dead_or_deleted": False}

    repos = pd.DataFrame([
        repo("new/name", "300", "2026-11-26T00:00:00Z", "url"),
        repo("old/name", "200", "2026-11-24T00:00:00Z", "text"),
        repo("other/repo", "250", "2026-11-25T00:00:00Z", "url"),
        repo("gone/repo", "260", "2026-11-25T01:00:00Z", "url"),
    ])
    github = pd.DataFrame({"repo_key": ["new/name", "old/name", "other/repo", "gone/repo"],
                           "repo_id": pd.array([7, 7, 8, None], dtype="Int64")})
    merged, log = merge_by_repo_id(repos, github)

    assert sorted(merged["repo_key"]) == ["gone/repo", "old/name", "other/repo"]
    row = merged.set_index("repo_key").loc["old/name"]
    assert row["launch_hn_id"] == "200"
    assert row["all_hn_ids"] == "200;300"
    assert row["n_posts"] == 2
    assert row["link_source"] == "url"
    assert log.to_dict("records") == [
        {"repo_id": 7, "kept_repo_key": "old/name", "dropped_repo_key": "new/name"}]
