"""Step 4 of 10: fetch and save raw GitHub and HN comment data for every repo. No signals yet.

Inputs:  data/processed/repos.csv and data/processed/show_hn_posts.csv (from
         the earlier steps), GITHUB_TOKEN from .env (never printed or saved),
         the GitHub REST API and the Algolia HN items API.
Outputs: raw responses in data/raw/github/<owner>__<repo>/ (not committed),
         READMEs in data/raw/readmes/, HN items in data/raw/hn_items/, and tidy
         tables in data/processed/: github_repos, stars_daily, commits, issues,
         pulls, forks, releases, hn_comments, plus repos_dedup.csv and
         id_merges.csv for repos that turn out to be the same GitHub repo.
         github_repos.csv also keeps the facts later steps need from the raw
         responses, so they never read data/raw/github/: github_description,
         readme_path (the saved README, blank when GitHub has none) and
         pulls_missing (the pulls endpoint returned 404).
         With --after-window it only fetches commits made after each repo's
         10-day window, to data/processed/commits_after.csv. Those are for
         the out-of-sample check and are never used for scoring.

With --limit, the tables go to data/processed/_limit_test/ instead, so a
test run never overwrites the real outputs.

Run: python src/fetch_github.py [--limit N] [--refresh]
     python src/fetch_github.py --after-window [--refresh]
"""
import argparse
import base64
import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

from fetch_hn import get_json

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
RAW_GITHUB = ROOT / "data" / "raw" / "github"
READMES = ROOT / "data" / "raw" / "readmes"   # committed
HN_ITEMS = ROOT / "data" / "raw" / "hn_items"

GITHUB = "https://api.github.com"
ALGOLIA_ITEM = "https://hn.algolia.com/api/v1/items/{}"

DELAY = 0.1        # seconds between GitHub calls
MAX_TRIES = 5
MAX_PAGES = 10
LOW_REMAINING = 100

github_calls = 0   # GitHub calls actually sent (cached reads don't count)
hn_calls = 0


# Builds the GitHub session with the token and the standard headers.
# Inputs: none (reads GITHUB_TOKEN from .env).
# Returns: a requests.Session.
def github_session():
    load_dotenv(ROOT / ".env")
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        sys.exit("ERROR GITHUB_TOKEN is empty or missing in .env")
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    return session


# Gets the current UTC time.
# Inputs: none.
# Returns: text such as "2026-11-23T00:00:00Z".
def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Sleeps until the rate limit resets.
# Inputs: response, the last response (its X-RateLimit-Reset header is used);
#   why, text for the log.
# Returns: nothing.
def sleep_until_reset(response, why):
    reset = int(response.headers.get("X-RateLimit-Reset", time.time() + 60))
    wait = max(reset - time.time(), 0) + 5
    print(f"  [rate limit] {why}: sleeping {wait:.0f}s until reset", flush=True)
    time.sleep(wait)


# Checks whether a 403 or 429 is a rate limit rather than a real refusal.
# Inputs: response.
# Returns: True or False.
def is_rate_limited(response):
    if response.status_code not in (403, 429):
        return False
    return ("Retry-After" in response.headers
            or response.headers.get("X-RateLimit-Remaining") == "0"
            or "rate limit" in response.text.lower())


# Calls GitHub once, handling rate limits and retrying server errors.
# Inputs: session; url; params, query parameters.
# Returns: the response (the last one if every try failed with 5xx), or None
#   if the network kept failing.
def github_get(session, url, params):
    global github_calls
    response = None
    for attempt in range(1, MAX_TRIES + 1):
        try:
            response = session.get(url, params=params, timeout=30)
        except requests.RequestException as error:
            print(f"  [network] {error}; retry in {2 ** attempt}s", flush=True)
            time.sleep(2 ** attempt)
            continue
        github_calls += 1
        time.sleep(DELAY)

        if is_rate_limited(response):
            if "Retry-After" in response.headers:
                wait = int(response.headers["Retry-After"]) + 1
                print(f"  [rate limit] Retry-After: sleeping {wait}s", flush=True)
                time.sleep(wait)
            elif response.headers.get("X-RateLimit-Remaining") == "0":
                sleep_until_reset(response, "no calls left")
            else:
                print("  [rate limit] secondary limit: sleeping 60s", flush=True)
                time.sleep(60)
            continue
        if response.status_code >= 500:
            print(f"  [server] HTTP {response.status_code}; retry in {2 ** attempt}s", flush=True)
            time.sleep(2 ** attempt)
            continue

        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining is not None and int(remaining) < LOW_REMAINING:
            sleep_until_reset(response, f"only {remaining} calls left")
        return response
    return response


# Gets one page from GitHub, or from the cache if it was saved before.
# Server errors and network failures are not cached, so a rerun tries again.
# Inputs: session; url; params; path, the cache file; refresh, True to ignore
#   the cache.
# Returns: a dict with status, body, has_next and fetched_at.
def get_page(session, url, params, path, refresh):
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    response = github_get(session, url, params)
    if response is None:
        return {"status": None, "body": None, "has_next": False, "fetched_at": now_iso()}
    try:
        body = response.json()
    except ValueError:
        body = response.text
    page = {
        "fetched_at": now_iso(),
        "url": response.url,
        "status": response.status_code,
        "has_next": "next" in response.links,
        "headers": {h: response.headers[h] for h in ["Link", "X-RateLimit-Remaining"]
                    if h in response.headers},
        "body": body,
    }
    if response.status_code < 500:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(page))
    return page


# Gets up to max_pages pages of a list endpoint.
# Inputs: session; folder, the repo's cache folder; name, the endpoint name
#   for file names; url; params; refresh; stop, a function that gets one page's
#   items and returns True when no more pages are needed (or None);
#   max_pages, the most pages to fetch.
# Returns: (all items, capped, error). capped is True when max_pages was hit
#   and more pages were still needed; error is the HTTP status of a failed
#   page, or None.
def get_pages(session, folder, name, url, params, refresh, stop=None, max_pages=MAX_PAGES):
    items = []
    for page_no in range(1, max_pages + 1):
        page = get_page(session, url, {**params, "page": page_no},
                        folder / f"{name}_p{page_no}.json", refresh)
        if page["status"] != 200 or not isinstance(page["body"], list):
            return items, False, page["status"]
        items += page["body"]
        if not page["has_next"] or not page["body"] or (stop and stop(page["body"])):
            return items, False, None
    return items, True, None


# Turns weekly star history into one row per day. days[0] is the Sunday
# that starts the week; dates are UTC.
# Inputs: repo_key; weeks, the stargazers/history items; last_date, the
#   newest date to keep (days after it have not happened yet), or None.
# Returns: a list of row dicts with repo_key, date, stars.
def flatten_star_history(repo_key, weeks, last_date=None):
    stars = {}
    for week in weeks:
        start = datetime.fromtimestamp(week["week"], tz=timezone.utc).date()
        for offset, count in enumerate(week["days"]):
            day = start + timedelta(days=offset)
            if last_date is None or day <= last_date:
                stars[day] = count  # a week seen on two pages counts once
    return [{"repo_key": repo_key, "date": day.isoformat(), "stars": stars[day]}
            for day in sorted(stars)]


# Removes pull requests from an issues list (GitHub returns both there).
# Inputs: issues, the items from the issues endpoint.
# Returns: only the real issues.
def drop_pull_requests(issues):
    return [issue for issue in issues if "pull_request" not in issue]


# Flattens a nested Algolia HN item into one row per comment.
# Inputs: item, the Algolia item for a post.
# Returns: a list of row dicts; depth 1 is a direct reply to the post.
def flatten_hn_tree(item):
    rows = []
    stack = [(child, 1) for child in reversed(item.get("children") or [])]
    while stack:
        comment, depth = stack.pop()
        rows.append({
            "hn_id": item["id"],
            "comment_id": comment["id"],
            "parent_id": comment.get("parent_id"),
            "depth": depth,
            "author": comment.get("author"),
            "created_at": comment.get("created_at"),
            "text": html.unescape(comment.get("text") or ""),
        })
        stack += [(child, depth + 1) for child in reversed(comment.get("children") or [])]
    return rows


# Merges repo_keys that GitHub says are the same repo (same numeric id),
# for example an old and a new name after a rename. The earliest post is
# the launch.
# Inputs: repos, the repos.csv table; github, a table with repo_key and
#   repo_id (blank when the repo was not found).
# Returns: (merged repos table, merge log table).
def merge_by_repo_id(repos, github):
    ids = github.set_index("repo_key")["repo_id"]
    repos = repos.assign(repo_id=repos["repo_key"].map(ids))
    repos = repos.sort_values(["launch_time_utc", "launch_hn_id"])
    kept, log = [], []
    for repo_id, group in repos.groupby("repo_id", dropna=False, sort=False):
        if pd.isna(repo_id) or len(group) == 1:
            kept += group.to_dict("records")
            continue
        launch = group.iloc[0].to_dict()
        # HN ids grow over time, so sorting them numerically sorts by date.
        hn_ids = sorted({i for ids_ in group["all_hn_ids"] for i in str(ids_).split(";")},
                        key=int)
        launch["all_hn_ids"] = ";".join(hn_ids)
        launch["n_posts"] = int(group["n_posts"].sum())
        launch["link_source"] = "url" if (group["link_source"] == "url").any() else "text"
        launch["in_url_rule"] = launch["link_source"] == "url"
        launch["any_dead_or_deleted"] = bool(group["any_dead_or_deleted"].astype(str)
                                             .eq("True").any())
        kept.append(launch)
        for dropped in group["repo_key"].iloc[1:]:
            log.append({"repo_id": repo_id, "kept_repo_key": launch["repo_key"],
                        "dropped_repo_key": dropped})
    merged = pd.DataFrame(kept).sort_values(["launch_time_utc", "launch_hn_id"])
    return merged, pd.DataFrame(log, columns=["repo_id", "kept_repo_key", "dropped_repo_key"])


# Fetches everything for one repo, in the order given in the brief.
# Inputs: session; repo, one row of repos.csv; refresh.
# Returns: a dict of the parsed data and counts for this repo.
def fetch_repo(session, repo, refresh):
    key = repo["repo_key"]
    folder = RAW_GITHUB / key.replace("/", "__")
    t0 = pd.Timestamp(repo["launch_time_utc"])
    out = {"key": key, "errors": []}

    # 1. Repo metadata. requests follows renames (301) on its own.
    page = get_page(session, f"{GITHUB}/repos/{key}", {}, folder / "repo_p1.json", refresh)
    status = {200: "ok", 404: "not_found", 451: "blocked"}.get(page["status"], "other")
    out.update(status=status, http_status=page["status"], fetched_at=page["fetched_at"],
               meta=page["body"] if status == "ok" else {})
    if status != "ok":
        return out
    base = f"{GITHUB}/repos/{out['meta']['full_name']}"

    # 2. Star history, newest week first.
    oldest_needed = (t0 - pd.Timedelta(days=14)).timestamp()
    out["weeks"], _, error = get_pages(
        session, folder, "stargazers_history", f"{base}/stargazers/history",
        {"per_page": 30}, refresh, stop=lambda weeks: min(w["week"] for w in weeks) < oldest_needed)
    out["errors"] += [f"stargazers_history {error}"] if error else []

    # 3. Commits up to 10 days after launch, newest first.
    until = (t0 + pd.Timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out["commits"], out["commits_capped"], error = get_pages(
        session, folder, "commits", f"{base}/commits", {"until": until, "per_page": 100},
        refresh)
    out["errors"] += [f"commits {error}"] if error and error != 409 else []  # 409 = empty repo

    # 4. Issues updated since launch (the list also contains PRs).
    since = t0.strftime("%Y-%m-%dT%H:%M:%SZ")
    issues, _, error = get_pages(session, folder, "issues", f"{base}/issues",
                                 {"state": "all", "since": since, "per_page": 100}, refresh)
    out["issues"] = drop_pull_requests(issues)
    out["errors"] += [f"issues {error}"] if error else []

    # 5 and 6. PRs and forks, newest first, until a page reaches back before launch.
    before_t0 = lambda items: pd.Timestamp(items[-1]["created_at"]) < t0  # noqa: E731
    out["pulls"], _, error = get_pages(
        session, folder, "pulls", f"{base}/pulls",
        {"state": "all", "sort": "created", "direction": "desc", "per_page": 100},
        refresh, stop=before_t0)
    out["errors"] += [f"pulls {error}"] if error else []
    out["pulls_missing"] = error == 404
    out["forks"], out["forks_capped"], error = get_pages(
        session, folder, "forks", f"{base}/forks", {"sort": "newest", "per_page": 100},
        refresh, stop=before_t0)
    out["errors"] += [f"forks {error}"] if error else []

    # 7. Releases, one page.
    page = get_page(session, f"{base}/releases", {"per_page": 100},
                    folder / "releases_p1.json", refresh)
    out["releases"] = page["body"] if page["status"] == 200 else []

    # 8. README, saved as text.
    page = get_page(session, f"{base}/readme", {}, folder / "readme_p1.json", refresh)
    out["readme_bytes"], out["readme_path"] = None, None
    if page["status"] == 200:
        text = base64.b64decode(page["body"]["content"]).decode("utf-8", errors="replace")
        path = READMES / f"{key.replace('/', '__')}.md"
        READMES.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        out["readme_bytes"] = page["body"]["size"]
        out["readme_path"] = path.relative_to(ROOT).as_posix()
    return out


# Gets one HN item from Algolia, or from the cache.
# Inputs: hn_id; refresh.
# Returns: the Algolia item.
def fetch_hn_item(hn_id, refresh):
    global hn_calls
    path = HN_ITEMS / f"{hn_id}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())["body"]
    body = get_json(ALGOLIA_ITEM.format(hn_id))
    hn_calls += 1
    HN_ITEMS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fetched_at": now_iso(), "body": body}))
    return body


# Builds github_repos.csv's row for one repo.
# Inputs: r, the dict from fetch_repo.
# Returns: a row dict.
def repo_row(r):
    meta = r["meta"]
    owner = meta.get("owner") or {}
    return {
        "repo_key": r["key"],
        "repo_id": meta.get("id"),
        "full_name_now": meta.get("full_name"),
        "github_description": (meta.get("description") or "").strip(),
        "status": r["status"],
        "created_at": meta.get("created_at"),
        "pushed_at": meta.get("pushed_at"),
        "stargazers_count_now": meta.get("stargazers_count"),
        "forks_count_now": meta.get("forks_count"),
        "open_issues_now": meta.get("open_issues_count"),
        "topics": ";".join(meta.get("topics") or []),
        "language": meta.get("language"),
        "license": (meta.get("license") or {}).get("spdx_id"),
        "archived": meta.get("archived"),
        "is_fork": meta.get("fork"),
        "owner_login": owner.get("login"),
        "owner_type": owner.get("type"),
        "homepage": meta.get("homepage"),
        "readme_bytes": r.get("readme_bytes"),
        "readme_path": r.get("readme_path"),
        "commits_capped": r.get("commits_capped", False),
        "forks_capped": r.get("forks_capped", False),
        "pulls_missing": r.get("pulls_missing", False),
        "fetched_at": r["fetched_at"],
    }


# Gets login and type from a GitHub user object that may be missing.
# Inputs: user, a user dict or None.
# Returns: (login, type), both None if there is no user.
def login_type(user):
    user = user or {}
    return user.get("login"), user.get("type")


# Turns GitHub commit objects into rows of commits.csv.
# Inputs: key, the repo_key; commits, the items from the commits endpoint.
# Returns: a list of row dicts.
def commit_rows(key, commits):
    rows = []
    for c in commits:
        login, kind = login_type(c.get("author"))
        rows.append({
            "repo_key": key, "sha": c["sha"], "author_login": login, "author_type": kind,
            "author_date": c["commit"]["author"]["date"],
            "committer_date": c["commit"]["committer"]["date"],
            "message_first_line": (c["commit"]["message"] or "").split("\n")[0]})
    return rows


# Builds every tidy table from the fetched data.
# Inputs: results, the dicts from fetch_repo; hn_items, a dict of id -> item.
# Returns: a dict of table name -> DataFrame.
def build_tables(results, hn_items):
    today = datetime.now(timezone.utc).date()
    tables = {name: [] for name in
              ["stars_daily", "commits", "issues", "pulls", "forks", "releases"]}
    for r in results:
        key = r["key"]
        tables["stars_daily"] += flatten_star_history(key, r.get("weeks", []), today)
        tables["commits"] += commit_rows(key, r.get("commits", []))
        for i in r.get("issues", []):
            login, kind = login_type(i.get("user"))
            tables["issues"].append({
                "repo_key": key, "number": i["number"], "author_login": login,
                "author_type": kind, "created_at": i["created_at"], "state": i["state"],
                "comments": i["comments"]})
        for p in r.get("pulls", []):
            login, kind = login_type(p.get("user"))
            tables["pulls"].append({
                "repo_key": key, "number": p["number"], "author_login": login,
                "author_type": kind, "created_at": p["created_at"],
                "merged_at": p.get("merged_at"), "state": p["state"]})
        for f in r.get("forks", []):
            tables["forks"].append({
                "repo_key": key, "fork_full_name": f["full_name"],
                "owner_login": login_type(f.get("owner"))[0],
                "created_at": f["created_at"], "pushed_at": f.get("pushed_at")})
        for rel in r.get("releases", []):
            tables["releases"].append({
                "repo_key": key, "tag_name": rel["tag_name"],
                "author_login": login_type(rel.get("author"))[0],
                "published_at": rel.get("published_at")})

    columns = {
        "stars_daily": ["repo_key", "date", "stars"],
        "commits": ["repo_key", "sha", "author_login", "author_type", "author_date",
                    "committer_date", "message_first_line"],
        "issues": ["repo_key", "number", "author_login", "author_type", "created_at",
                   "state", "comments"],
        "pulls": ["repo_key", "number", "author_login", "author_type", "created_at",
                  "merged_at", "state"],
        "forks": ["repo_key", "fork_full_name", "owner_login", "created_at", "pushed_at"],
        "releases": ["repo_key", "tag_name", "author_login", "published_at"],
    }
    out = {name: pd.DataFrame(rows, columns=columns[name]) for name, rows in tables.items()}
    out["github_repos"] = pd.DataFrame([repo_row(r) for r in results])
    out["github_repos"]["repo_id"] = out["github_repos"]["repo_id"].astype("Int64")
    comments = [row for item in hn_items.values() for row in flatten_hn_tree(item)]
    out["hn_comments"] = pd.DataFrame(comments, columns=[
        "hn_id", "comment_id", "parent_id", "depth", "author", "created_at", "text"])
    return out


# Prints one line about a fetched repo.
# Inputs: r, the dict from fetch_repo; n_comments, comments fetched from HN.
# Returns: nothing.
def print_repo_line(r, n_comments):
    if r["status"] != "ok":
        print(f"{r['key']:<45} {r['status']} (HTTP {r['http_status']})", flush=True)
        return
    renamed = "" if r["meta"]["full_name"].lower() == r["key"] else \
        f" -> {r['meta']['full_name']}"
    star_days = sum(sum(w["days"]) for w in r["weeks"])
    caps = "".join([" COMMITS_CAPPED" if r["commits_capped"] else "",
                    " FORKS_CAPPED" if r["forks_capped"] else ""])
    errors = f" errors={r['errors']}" if r["errors"] else ""
    print(f"{r['key']:<45} ok{renamed} | stars now {r['meta']['stargazers_count']}, "
          f"in history {star_days} ({len(r['weeks'])} wk) | commits {len(r['commits'])} | "
          f"issues {len(r['issues'])} | PRs {len(r['pulls'])} | forks {len(r['forks'])} | "
          f"releases {len(r['releases'])} | readme {r['readme_bytes']} B | "
          f"HN comments {n_comments}{caps}{errors}", flush=True)


# Fetches up to 3 pages of commits made after each ok repo's 10-day window.
# Used only for the out-of-sample check, never for scoring.
# Inputs: session; refresh.
# Returns: nothing (writes data/processed/commits_after.csv and prints a summary).
def fetch_after_window(session, refresh):
    started = time.time()
    repos = pd.read_csv(PROCESSED / "repos_dedup.csv", keep_default_na=False)
    github = pd.read_csv(PROCESSED / "github_repos.csv", keep_default_na=False)
    github = github.set_index("repo_key")
    rows, capped, errors = [], [], []
    for n, repo in enumerate(repos.to_dict("records"), start=1):
        key = repo["repo_key"]
        if github.loc[key, "status"] != "ok":
            continue
        since = (pd.Timestamp(repo["launch_time_utc"]) + pd.Timedelta(days=10))
        commits, is_capped, error = get_pages(
            session, RAW_GITHUB / key.replace("/", "__"), "commits_after",
            f"{GITHUB}/repos/{github.loc[key, 'full_name_now']}/commits",
            {"since": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "per_page": 100},
            refresh, max_pages=3)
        rows += commit_rows(key, commits)
        capped += [key] if is_capped else []
        errors += [(key, error)] if error and error != 409 else []
        if n % 50 == 0:
            print(f"  {n} of {len(repos)} repos", flush=True)

    columns = ["repo_key", "sha", "author_login", "author_type", "author_date",
               "committer_date", "message_first_line"]
    pd.DataFrame(rows, columns=columns).to_csv(PROCESSED / "commits_after.csv", index=False)
    print(f"commits_after.csv: {len(rows)} commits from "
          f"{len({r['repo_key'] for r in rows})} repos")
    print(f"Hit the 3-page cap: {len(capped)} {capped}")
    print(f"Failed: {errors}")
    print(f"GitHub calls: {github_calls}, run time: {time.time() - started:.0f}s")


# Runs the whole fetch and prints the summary.
# Inputs: none (reads the command-line options).
# Returns: nothing.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="only the first N repos")
    parser.add_argument("--refresh", action="store_true", help="ignore cached data")
    parser.add_argument("--after-window", action="store_true",
                        help="only fetch commits after each repo's 10-day window")
    args = parser.parse_args()
    if args.after_window:
        fetch_after_window(github_session(), args.refresh)
        return

    started = time.time()
    repos = pd.read_csv(PROCESSED / "repos.csv", dtype={"launch_hn_id": str, "all_hn_ids": str},
                        keep_default_na=False)
    posts = pd.read_csv(PROCESSED / "show_hn_posts.csv", dtype={"hn_id": str},
                        keep_default_na=False)
    if args.limit:
        repos = repos.head(args.limit)

    session = github_session()
    results, hn_items = [], {}
    for repo in repos.to_dict("records"):
        result = fetch_repo(session, repo, args.refresh)
        n_comments = 0
        for hn_id in repo["all_hn_ids"].split(";"):
            hn_items[hn_id] = fetch_hn_item(hn_id, args.refresh)
            n_comments += len(flatten_hn_tree(hn_items[hn_id]))
        results.append(result)
        print_repo_line(result, n_comments)

    tables = build_tables(results, hn_items)

    # Dedup on GitHub's numeric id; drop the merged-away keys from every table.
    merged, merges = merge_by_repo_id(repos, tables["github_repos"])
    dropped = set(merges["dropped_repo_key"])
    for name, table in tables.items():
        if "repo_key" in table:
            tables[name] = table[~table["repo_key"].isin(dropped)]
    for row in merges.itertuples():
        print(f"[id merge] {row.dropped_repo_key} is the same repo as {row.kept_repo_key} "
              f"(id {row.repo_id}); kept {row.kept_repo_key}")

    # A --limit run is a test: keep its tables away from the real ones.
    out_dir = PROCESSED / "_limit_test" if args.limit else PROCESSED
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(out_dir / f"{name}.csv", index=False)
    merged.to_csv(out_dir / "repos_dedup.csv", index=False)
    merges.to_csv(out_dir / "id_merges.csv", index=False)
    print(f"Tables written to {out_dir.relative_to(ROOT)}/")

    # Summary.
    gh = tables["github_repos"]
    print("\nSummary")
    print(f"  Repos by status: {gh['status'].value_counts().to_dict()}")
    print(f"  Id-dedup merges: {len(merges)}")
    print(f"  Commits capped: {list(gh.loc[gh['commits_capped'], 'repo_key'])}")
    print(f"  Forks capped:   {list(gh.loc[gh['forks_capped'], 'repo_key'])}")
    errors = [(r["key"], r["errors"]) for r in results if r["errors"]]
    print(f"  Repos with failed endpoints: {len(errors)} {errors if errors else ''}")
    print(f"  GitHub calls: {github_calls}, Algolia calls: {hn_calls}, "
          f"run time: {time.time() - started:.0f}s")
    print("  Rows per table:")
    for name, table in tables.items():
        print(f"    {name + '.csv':<20}{len(table):>8}")

    # HN comment counts vs num_comments saved in step 1.
    counted = tables["hn_comments"].groupby("hn_id").size()
    expected = posts.set_index("hn_id")["num_comments"].astype(int)
    mismatches = [(hn_id, int(counted.get(int(hn_id), 0)), int(expected[hn_id]))
                  for hn_id in hn_items if int(counted.get(int(hn_id), 0)) != expected[hn_id]]
    print(f"\nHN comments vs num_comments: {len(hn_items) - len(mismatches)} of "
          f"{len(hn_items)} posts match")
    for hn_id, got, want in mismatches:
        print(f"  {hn_id}: {got} in Algolia tree, num_comments={want}")


if __name__ == "__main__":
    main()
