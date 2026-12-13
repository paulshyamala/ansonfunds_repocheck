"""Step 3 of 10: turn the Show HN posts into a clean list of unique GitHub repos.

Inputs:  data/processed/show_hn_posts.csv (made by fetch_hn.py) and
         data/manual_exclusions.csv (repos removed by hand).
Outputs: data/processed/repos.csv, data/processed/excluded_links.csv,
         output/funnel.csv, and a printed funnel and points check.

Run: python src/extract_repos.py
"""
import html
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
POSTS_CSV = ROOT / "data" / "processed" / "show_hn_posts.csv"
REPOS_CSV = ROOT / "data" / "processed" / "repos.csv"
MANUAL_CSV = ROOT / "data" / "manual_exclusions.csv"
EXCLUDED_CSV = ROOT / "data" / "processed" / "excluded_links.csv"
FUNNEL_CSV = ROOT / "output" / "funnel.csv"

# First path segments that GitHub uses for its own pages, not for users.
NON_REPO_PATHS = {
    "about", "account", "advisories", "apps", "codespaces", "collections",
    "contact", "copilot", "customer-stories", "dashboard", "discussions",
    "enterprise", "events", "explore", "features", "gist", "home", "issues",
    "join", "login", "logout", "marketplace", "mcp", "mobile", "new",
    "notifications", "organizations", "orgs", "pricing", "pulls", "readme",
    "resources", "search", "security", "sessions", "settings", "signup",
    "site", "solutions", "sponsors", "stars", "team", "topics", "trending",
    "users", "watching",
}

# Links inside post text: <a href="..."> tags, then any plain-text mentions.
ANCHOR = re.compile(r'<a\s[^>]*href="([^"]*)"[^>]*>.*?</a>', re.I | re.S)
PLAIN_LINK = re.compile(
    r"(?<![\w.@/-])(?:https?://)?(?:[\w-]+\.)*"
    r"(?:github\.com|github\.io|githubusercontent\.com)\b[^\s<>\"'()\[\]]*", re.I)


# Works out which GitHub repo, if any, a link points to.
# Inputs: url, the link.
# Returns: a pair (repo_key, reason):
#   ("owner/repo", None)     for a repo link
#   (None, "why excluded")   for a GitHub link that is not a repo
#   (None, None)             for a link to any other site
def parse_github_link(url):
    url = re.sub(r"^(ssh://)?git@github\.com[:/]", "https://github.com/", url.strip(), flags=re.I)
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    try:
        parts = urlsplit(url)
    except ValueError:
        return None, None

    host = (parts.hostname or "").removeprefix("www.")
    if host == "gist.github.com":
        return None, "gist"
    if host == "github.io" or host.endswith(".github.io"):
        return None, "github.io site"
    if host.endswith("githubusercontent.com"):
        return None, "githubusercontent file"
    if host.endswith(".github.com"):
        return None, "other github.com subdomain"
    if host != "github.com":
        return None, None

    # urlsplit has already removed ?query and #fragment from the path.
    segments = [s for s in unquote(parts.path).lower().split("/") if s]
    if not segments:
        return None, "github.com homepage"
    owner = segments[0]
    if owner in NON_REPO_PATHS:
        return None, "GitHub non-repo page"
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", owner):
        return None, "invalid owner name"
    if len(segments) == 1:
        return None, "profile only"

    # Keep valid name characters, so "repo," or "repo**" become "repo".
    repo = re.match(r"[a-z0-9._-]*", segments[1]).group().rstrip(".")
    repo = repo.removesuffix(".git")
    if not repo:
        return None, "invalid repo name"
    return f"{owner}/{repo}", None


# Finds the links in a post's text that might point to GitHub.
# Inputs: story_text, the post's text as HTML.
# Returns: a list of links.
def links_in_text(story_text):
    text = html.unescape(story_text)
    links = ANCHOR.findall(text)
    # HN shortens the visible part of long links ("github.com/a/long-na..."),
    # so drop the whole <a> tag before looking for plain-text mentions.
    links += PLAIN_LINK.findall(ANCHOR.sub(" ", text))
    return links


# Finds the repo for one post: from its url first, then from its text.
# Inputs: url and story_text, both from the post.
# Returns: repo_key and link_source ("url" or "text"), both None if there is
#   no repo, and a list of (link, reason) pairs for links that were excluded.
def find_repo(url, story_text):
    repo, reason = parse_github_link(url) if url else (None, None)
    if repo:
        return repo, "url", []

    excluded = [(url, f"url: {reason}")] if reason else []
    found = {}
    for link in links_in_text(story_text):
        text_repo, reason = parse_github_link(link)
        if text_repo:
            found[text_repo] = link
        elif reason:
            excluded.append((link, f"text: {reason}"))

    if len(found) == 1:
        return list(found)[0], "text", excluded
    if len(found) > 1:
        excluded.append((" ".join(found.values()), "text: ambiguous, several repos"))
    return None, None, excluded


# Groups posts by repo. The earliest post counts as the launch.
# Inputs: linked, a table of the posts that have a repo.
# Returns: a table with one row per repo, earliest launch first.
def build_repos(linked):
    rows = []
    linked = linked.sort_values(["created_at_utc", "hn_id"])
    for repo_key, group in linked.groupby("repo_key"):
        launch = group.iloc[0]
        owner, repo = repo_key.split("/")
        rows.append({
            "repo_key": repo_key,
            "owner": owner,
            "repo": repo,
            # "url" if any of the repo's posts links to it directly
            "link_source": "url" if (group["link_source"] == "url").any() else "text",
            "in_url_rule": (group["link_source"] == "url").any(),
            "launch_hn_id": launch["hn_id"],
            "launch_title": launch["title"],
            "launch_time_utc": launch["created_at_utc"],
            "launch_points": launch["points_firebase"],
            "launch_comments": launch["num_comments"],
            "n_posts": len(group),
            "all_hn_ids": ";".join(group["hn_id"]),
            "any_dead_or_deleted": (group[["dead", "deleted"]] == "True").any(axis=None),
        })
    return pd.DataFrame(rows).sort_values(["launch_time_utc", "launch_hn_id"])


# Removes the repos listed in manual_exclusions.csv.
# Stops the program if a listed repo is not in the data (likely a typo).
# Inputs: repos, the repo table; manual, the exclusions table.
# Returns: the repos that are left, and the rows to add to excluded_links.csv.
def apply_manual_exclusions(repos, manual):
    unknown = set(manual["repo_key"]) - set(repos["repo_key"])
    if unknown:
        sys.exit(f"ERROR manual exclusions not found in repos (typo?): {sorted(unknown)}")
    kept = repos[~repos["repo_key"].isin(manual["repo_key"])]
    log_rows = [{"hn_id": row.hn_id,
                 "url": f"https://github.com/{row.repo_key}",
                 "reason": f"manual: {row.reason}"} for row in manual.itertuples()]
    return kept, log_rows


# Prints how far apart the Algolia and Firebase points are.
# Inputs: posts, the table of posts.
# Returns: nothing.
def print_points_check(posts):
    algolia = pd.to_numeric(posts["points_algolia"])
    firebase = pd.to_numeric(posts["points_firebase"])
    diff = (algolia - firebase).abs()
    print("\nPoints check (Algolia vs Firebase)")
    print(f"  Posts compared:       {diff.notna().sum()} of {len(posts)}")
    print(f"  Different points:     {(diff > 0).sum()}")
    print(f"  Median difference:    {diff.median():g}")
    print(f"  Max difference:       {diff.max():g}")


# Runs every step, saves the CSVs and prints the funnel.
# Inputs: none (reads the CSV files named at the top).
# Returns: nothing.
def main():
    # Read as plain strings so a repo called "null" or "001" is not mangled.
    posts = pd.read_csv(POSTS_CSV, dtype=str, keep_default_na=False)

    repo_keys, sources, excluded_rows = [], [], []
    for post in posts.itertuples():
        repo_key, source, excluded = find_repo(post.url, post.story_text)
        repo_keys.append(repo_key)
        sources.append(source)
        for link, reason in excluded:
            excluded_rows.append({"hn_id": post.hn_id, "url": link, "reason": reason})
    posts["repo_key"] = repo_keys
    posts["link_source"] = sources

    linked = posts[posts["repo_key"].notna()]
    all_repos = build_repos(linked)
    manual = pd.read_csv(MANUAL_CSV, dtype=str, keep_default_na=False)
    repos, manual_rows = apply_manual_exclusions(all_repos, manual)
    excluded_rows += manual_rows
    excluded = pd.DataFrame(excluded_rows, columns=["hn_id", "url", "reason"])

    url_posts = linked[linked["link_source"] == "url"]
    text_posts = linked[linked["link_source"] == "text"]
    funnel = pd.DataFrame([
        ("All Show HN posts", len(posts)),
        ("Posts with a GitHub repo URL", len(url_posts)),
        ("Posts with a GitHub repo only in text", len(text_posts)),
        ("Unique repos (url only)", url_posts["repo_key"].nunique()),
        ("Unique repos (url + text)", len(all_repos)),
        ("Manual exclusions", len(all_repos) - len(repos)),
        ("Final unique repos", len(repos)),
        ("Repos posted more than once", (repos["n_posts"] > 1).sum()),
    ], columns=["stage", "count"])

    FUNNEL_CSV.parent.mkdir(parents=True, exist_ok=True)
    repos.to_csv(REPOS_CSV, index=False)
    excluded.to_csv(EXCLUDED_CSV, index=False)
    funnel.to_csv(FUNNEL_CSV, index=False)

    print("Funnel")
    for stage, count in funnel.itertuples(index=False):
        print(f"  {stage:<40}{count:>6}")
    print(f"\nPosts with no usable repo: {len(posts) - len(linked)}")
    print(f"Repos with a dead or deleted post: {repos['any_dead_or_deleted'].sum()}")
    print(f"\nExcluded links: {len(excluded)}")
    for reason, count in excluded["reason"].value_counts().items():
        print(f"  {reason:<40}{count:>6}")
    print_points_check(posts)


if __name__ == "__main__":
    main()
