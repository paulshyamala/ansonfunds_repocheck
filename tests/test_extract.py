"""Tests for src/extract_repos.py: link rules, grouping, manual exclusions.

Inputs:  none. All test data is written in this file.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from extract_repos import apply_manual_exclusions, build_repos, find_repo, parse_github_link


@pytest.mark.parametrize("url", [
    "https://github.com/owner/repo",
    "http://github.com/owner/repo",
    "github.com/owner/repo",
    "https://www.github.com/owner/repo",
    "https://GitHub.com/Owner/Repo",
    "https://github.com/owner/repo/",
    "https://github.com//owner/repo//",
    "https://github.com/owner/repo.git",
    "https://github.com/owner/repo.git/",
    "git@github.com:owner/repo.git",
    "https://github.com/owner/repo?tab=readme-ov-file",
    "https://github.com/owner/repo#readme",
    "https://github.com/owner/repo/?a=1#top",
    "https://github.com/owner/repo/tree/main/docs",
    "https://github.com/owner/repo/blob/main/README.md#L10",
    "https://github.com/owner/repo/releases/tag/v1.0",
    "https://github.com/owner/repo.",
    "https://github.com/owner/repo,",
])
# Every way of writing the same repo link should give "owner/repo".
# Inputs: url, one version of the link.
# Returns: nothing; fails if the result is wrong.
def test_normalizes_to_owner_repo(url):
    assert parse_github_link(url) == ("owner/repo", None)


@pytest.mark.parametrize("url, expected", [
    ("https://github.com/owner/repo.js", "owner/repo.js"),
    ("https://github.com/owner/my_repo-2", "owner/my_repo-2"),
    ("https://github.com/owner/digit", "owner/digit"),                      # ends in "git"
    ("https://github.com/owner/owner.github.io", "owner/owner.github.io"),  # a real repo
    ("https://github.com/owner/settings", "owner/settings"),                # reserved only as owner
])
# Unusual but valid repo names should be kept as they are.
# Inputs: url, the link; expected, the right owner/repo.
# Returns: nothing; fails if the result is wrong.
def test_keeps_real_repo_names(url, expected):
    assert parse_github_link(url) == (expected, None)


@pytest.mark.parametrize("url, reason", [
    ("https://github.com", "github.com homepage"),
    ("https://github.com/owner", "profile only"),
    ("https://github.com/owner/", "profile only"),
    ("https://github.com/owner?tab=repositories", "profile only"),
    ("https://gist.github.com/owner/abc123", "gist"),
    ("https://owner.github.io", "github.io site"),
    ("https://owner.github.io/repo", "github.io site"),
    ("https://raw.githubusercontent.com/owner/repo/main/x.sh", "githubusercontent file"),
    ("https://docs.github.com/en/actions", "other github.com subdomain"),
    ("https://github.com/orgs/owner/repositories", "GitHub non-repo page"),
    ("https://github.com/topics/python", "GitHub non-repo page"),
    ("https://github.com/sponsors/owner", "GitHub non-repo page"),
    ("https://github.com/marketplace/actions/x", "GitHub non-repo page"),
    ("https://github.com/features/copilot", "GitHub non-repo page"),
    ("https://github.com/apps/some-app", "GitHub non-repo page"),
    ("https://github.com/search/x?q=y", "GitHub non-repo page"),
])
# GitHub links that are not repos should be excluded with a reason.
# Inputs: url, the link; reason, the expected reason.
# Returns: nothing; fails if the result is wrong.
def test_excludes_non_repo_github_links(url, reason):
    assert parse_github_link(url) == (None, reason)


@pytest.mark.parametrize("url", [
    "https://example.com/owner/repo",
    "https://notgithub.com/owner/repo",
    "https://github.com.evil.com/owner/repo",
    "https://gitlab.com/owner/repo",
    "https://pkg.go.dev/github.com/owner/repo",
])
# Links to other sites should be ignored, even if they look like GitHub.
# Inputs: url, the link.
# Returns: nothing; fails if the result is wrong.
def test_ignores_other_sites(url):
    assert parse_github_link(url) == (None, None)


# --- links in the post text ---

# Writes a link the way HN does, with escaped slashes.
# Inputs: url, the link; shown, the visible text if it differs from the url.
# Returns: the link as HTML.
def anchor(url, shown=None):
    link = f'<a href="{url}" rel="nofollow">{shown or url}</a>'
    return link.replace("://", ":&#x2F;&#x2F;").replace(".com/", ".com&#x2F;")


# If the post's url is a repo, links in its text should be ignored.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_url_wins_over_text():
    text = anchor("https://github.com/other/thing")
    assert find_repo("https://github.com/owner/repo", text) == ("owner/repo", "url", [])


# A single repo link in the text should be used and marked "text".
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_single_repo_in_text():
    text = "Try it. Code: " + anchor("https://github.com/Owner/Repo") + "<p>Thanks"
    assert find_repo("https://example.com", text) == ("owner/repo", "text", [])


# A repo written as plain text, not a clickable link, should be found.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_plain_text_mention():
    assert find_repo("", "Code at github.com/owner/repo.<p>Bye")[0] == "owner/repo"


# Two links to the same repo should count as one repo.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_same_repo_twice_is_one_repo():
    text = anchor("https://github.com/owner/repo") + anchor("https://github.com/owner/repo/issues")
    assert find_repo("", text)[0] == "owner/repo"


# HN shortens the visible text of long links; that should not look like
# a second repo.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_shortened_link_text_is_not_a_second_repo():
    text = anchor("https://github.com/owner/a-very-long-repo-name",
                  "https://github.com/owner/a-very-lo...")
    assert find_repo("", text)[0] == "owner/a-very-long-repo-name"


# Two different repos in the text should be excluded as ambiguous.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_several_repos_in_text_is_ambiguous():
    text = anchor("https://github.com/a/one") + anchor("https://github.com/b/two")
    repo, source, excluded = find_repo("https://example.com", text)
    assert (repo, source) == (None, None)
    assert "ambiguous" in excluded[0][1]


# A github.io url should be logged, and the repo in the text still used.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_github_io_url_is_logged_but_text_repo_is_used():
    text = anchor("https://github.com/owner/repo")
    repo, source, excluded = find_repo("https://owner.github.io/repo", text)
    assert (repo, source) == ("owner/repo", "text")
    assert excluded == [("https://owner.github.io/repo", "url: github.io site")]


# --- grouping ---

# Two posts of one repo should become one row, launched by the earliest.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_earliest_post_is_the_launch():
    # Makes one test post.
    # Inputs: hn_id, time posted, link source, and dead as "True" or "False".
    # Returns: the post as a dict.
    def post(hn_id, time, source, dead):
        return {"hn_id": hn_id, "title": f"t{hn_id}", "created_at_utc": time,
                "points_firebase": "5", "num_comments": "1", "dead": dead,
                "deleted": "False", "repo_key": "owner/repo", "link_source": source}

    repos = build_repos(pd.DataFrame([
        post("2", "2026-11-25T00:00:00Z", "url", "True"),
        post("1", "2026-11-24T00:00:00Z", "text", "False"),
    ]))
    row = repos.iloc[0]
    assert len(repos) == 1
    assert row["launch_hn_id"] == "1"
    assert row["all_hn_ids"] == "1;2"
    assert row["n_posts"] == 2
    assert row["link_source"] == "url"
    assert row["in_url_rule"]
    assert row["any_dead_or_deleted"]


# --- manual exclusions ---

# A listed repo should be removed and logged with its reason.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_manual_exclusion_drops_and_logs_the_repo():
    repos = pd.DataFrame({"repo_key": ["a/one", "b/two"]})
    manual = pd.DataFrame([{"repo_key": "b/two", "hn_id": "7", "reason": "not the launch"}])
    kept, log_rows = apply_manual_exclusions(repos, manual)
    assert list(kept["repo_key"]) == ["a/one"]
    assert log_rows == [{"hn_id": "7", "url": "https://github.com/b/two",
                         "reason": "manual: not the launch"}]


# A listed repo that is not in the data should stop the program.
# Inputs: none.
# Returns: nothing; fails if the program does not stop.
def test_manual_exclusion_with_a_typo_fails():
    repos = pd.DataFrame({"repo_key": ["a/one"]})
    manual = pd.DataFrame([{"repo_key": "a/oen", "hn_id": "7", "reason": "x"}])
    with pytest.raises(SystemExit):
        apply_manual_exclusions(repos, manual)
