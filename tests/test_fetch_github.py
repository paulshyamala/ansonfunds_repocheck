"""Tests for src/fetch_github.py: star history, issues, HN comment trees, id merges,
and the github_repos.csv columns later steps use instead of the raw responses.

Inputs:  none. All test data is written in this file (cached pages go to a
         temporary folder); no network calls.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import base64
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import fetch_github
from fetch_github import (drop_pull_requests, fetch_repo, flatten_hn_tree, flatten_star_history,
                          merge_by_repo_id, repo_row)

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


# --- columns for the later steps (github_description, readme_path, pulls_missing) ---

# Points fetch_github at a temporary folder and saves cached pages there, so
# fetch_repo reads them instead of calling GitHub.
# Inputs: tmp_path; monkeypatch; key, the repo_key; pages, name -> (status, body).
# Returns: nothing.
def cache_pages(tmp_path, monkeypatch, key, pages):
    monkeypatch.setattr(fetch_github, "ROOT", tmp_path)
    monkeypatch.setattr(fetch_github, "RAW_GITHUB", tmp_path / "data" / "raw" / "github")
    monkeypatch.setattr(fetch_github, "READMES", tmp_path / "data" / "raw" / "readmes")
    folder = tmp_path / "data" / "raw" / "github" / key.replace("/", "__")
    folder.mkdir(parents=True)
    for name, (status, body) in pages.items():
        page = {"fetched_at": "2026-12-12T06:00:00Z", "status": status, "has_next": False,
                "body": body}
        (folder / f"{name}_p1.json").write_text(json.dumps(page))


# A live repo: the description is kept (trimmed), the README is saved to
# data/raw/readmes/ with its path, and a 404 from the pulls endpoint is
# recorded as pulls_missing.
# Inputs: tmp_path and monkeypatch, from pytest.
# Returns: nothing; fails if a column is wrong.
def test_fetch_repo_keeps_description_readme_path_and_pulls_missing(tmp_path, monkeypatch):
    readme = base64.b64encode(b"# Tool\nIt works.").decode()
    cache_pages(tmp_path, monkeypatch, "a/b", {
        "repo": (200, {"full_name": "a/b", "description": "  A tool.  ",
                       "owner": {"login": "a", "type": "User"}}),
        "stargazers_history": (200, []), "commits": (200, []), "issues": (200, []),
        "pulls": (404, {"message": "Not Found"}), "forks": (200, []), "releases": (200, []),
        "readme": (200, {"content": readme, "size": 16})})
    row = repo_row(fetch_repo(None, {"repo_key": "a/b",
                                     "launch_time_utc": "2026-11-24T12:00:00Z"}, False))
    assert row["github_description"] == "A tool."
    assert row["readme_path"] == "data/raw/readmes/a__b.md"
    assert (tmp_path / row["readme_path"]).read_text() == "# Tool\nIt works."
    assert row["pulls_missing"] is True


# A deleted repo gets no description, no README path and pulls_missing False.
# Inputs: tmp_path and monkeypatch, from pytest.
# Returns: nothing; fails if a column is wrong.
def test_fetch_repo_deleted_repo_columns(tmp_path, monkeypatch):
    cache_pages(tmp_path, monkeypatch, "a/gone", {"repo": (404, {"message": "Not Found"})})
    row = repo_row(fetch_repo(None, {"repo_key": "a/gone",
                                     "launch_time_utc": "2026-11-24T12:00:00Z"}, False))
    assert (row["status"], row["github_description"], row["readme_path"],
            row["pulls_missing"]) == ("not_found", "", None, False)
