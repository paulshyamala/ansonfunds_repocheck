"""Utility (not part of the pipeline): probe the GitHub and HN APIs on 3 repos
before building the GitHub fetcher.

Inputs:  data/processed/repos.csv (made by extract_repos.py) and GITHUB_TOKEN
         from .env. The token is never printed or saved.
Outputs: data/raw/probe/*.json (one raw response per call) and a printed
         table of endpoint, HTTP status, items returned and field names.

Run: python src/probe_github.py
"""
import base64
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
REPOS_CSV = ROOT / "data" / "processed" / "repos.csv"
PROBE_DIR = ROOT / "data" / "raw" / "probe"

GITHUB = "https://api.github.com"
ALGOLIA_ITEM = "https://hn.algolia.com/api/v1/items/{}"
STAR_JSON = "application/vnd.github.star+json"

# (name, path after /repos/{o}/{r}, query parameters, Accept header or None)
ENDPOINTS = [
    ("repo", "", {}, None),
    ("stargazers", "/stargazers", {"per_page": 5}, None),
    ("stargazers star+json", "/stargazers", {"per_page": 5}, STAR_JSON),
    ("stargazers/history", "/stargazers/history", {"per_page": 30}, None),
    ("commits", "/commits", {"per_page": 5}, None),
    ("issues", "/issues", {"state": "all", "per_page": 5}, None),
    ("pulls", "/pulls", {"state": "all", "per_page": 5}, None),
    ("forks", "/forks", {"sort": "newest", "per_page": 5}, None),
    ("releases", "/releases", {"per_page": 5}, None),
    ("tags", "/tags", {"per_page": 5}, None),
    ("stats/commit_activity", "/stats/commit_activity", {}, None),
    ("readme", "/readme", {}, None),
]

calls_made = 0  # GitHub API calls, not counting /rate_limit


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


# Reads how many core API calls are left. This call is free.
# Inputs: session, the GitHub session.
# Returns: the remaining count, or the HTTP status if the call failed.
def rate_remaining(session):
    response = session.get(f"{GITHUB}/rate_limit", timeout=30)
    if response.status_code != 200:
        return f"HTTP {response.status_code}"
    return response.json()["resources"]["core"]["remaining"]


# Picks the 3 repos to probe: most launch points, a text-linked one,
# and one with 3 points or fewer.
# Inputs: none (reads repos.csv).
# Returns: a list of 3 (why chosen, repo row) pairs.
def pick_repos():
    repos = pd.read_csv(REPOS_CSV, dtype={"launch_hn_id": str}, keep_default_na=False)
    repos = repos.sort_values(["launch_points", "launch_time_utc"], ascending=[False, True])
    top = repos.iloc[0]
    text = repos[(repos["link_source"] == "text") & (repos["repo_key"] != top["repo_key"])].iloc[0]
    low = repos[(repos["launch_points"] <= 3) & (repos["link_source"] == "url")]
    low = low.sort_values("launch_time_utc").iloc[0]
    return [("most launch points", top), ("text-linked, most points", text),
            ("<= 3 points, earliest", low)]


# Saves one raw response to data/raw/probe/.
# Inputs: name, the file name; response, the requests response.
# Returns: nothing.
def save_raw(name, response):
    try:
        body = response.json()
    except ValueError:
        body = response.text
    keep = ["X-RateLimit-Remaining", "Link", "Content-Type", "ETag", "Last-Modified"]
    raw = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "url": response.url,
        "status": response.status_code,
        "headers": {h: response.headers[h] for h in keep if h in response.headers},
        "body": body,
    }
    (PROBE_DIR / f"{name}.json").write_text(json.dumps(raw, indent=1))


# Calls one GitHub endpoint. Waits and retries while GitHub answers 202,
# which it does while it is still computing stats.
# Inputs: session; url; params; accept, a different Accept header or None.
# Returns: the requests response.
def github_get(session, url, params, accept):
    global calls_made
    headers = {"Accept": accept} if accept else {}
    for _ in range(5):
        response = session.get(url, params=params, headers=headers, timeout=30)
        calls_made += 1
        if response.status_code != 202:
            break
        time.sleep(3)
    return response


# Describes a response body: how many items and the first item's fields.
# Inputs: body, the parsed JSON.
# Returns: (number of items, field names as text).
def describe(body):
    if isinstance(body, list):
        first = body[0] if body else None
        count = len(body)
    else:
        first, count = body, 1
    if isinstance(first, dict):
        fields = list(first)
        text = ", ".join(fields[:8]) + (f" (+{len(fields) - 8} more)" if len(fields) > 8 else "")
    else:
        text = "" if first is None else type(first).__name__
    return count, text


# Reports a README's size and whether its base64 content decodes.
# Inputs: body, the /readme response.
# Returns: a short note.
def readme_note(body):
    try:
        decoded = base64.b64decode(body["content"]).decode("utf-8")
        return f"size {body['size']} bytes, decodes OK ({len(decoded)} chars)"
    except (KeyError, ValueError, TypeError):
        return f"size {body.get('size')} bytes, does NOT decode"


# Guesses whether the history's day buckets line up with UTC midnight,
# from any date or time values in the entries.
# Inputs: entries, a list of history entries.
# Returns: a short note.
def utc_note(entries):
    text = json.dumps(entries)
    times = re.findall(r"\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)", text)
    if times:
        midnight = [t for t in times if re.search(r"T00:00:00(\.0+)?(Z|\+00:00)$", t)]
        return f"{len(midnight)} of {len(times)} timestamps are exactly 00:00 UTC"
    if re.search(r"\d{4}-\d\d-\d\d", text):
        return "plain dates with no time zone; can't tell from the data alone"
    if re.search(r"\b1[6-9]\d{8}\b", text):
        return "contains Unix timestamps; check whether they divide by 86400"
    return "no dates found"


# Counts every comment in an Algolia item tree, however deeply nested.
# Inputs: item, an Algolia item.
# Returns: the number of descendants.
def count_children(item):
    return sum(1 + count_children(child) for child in item.get("children") or [])


# Runs the probe and prints the table.
# Inputs: none.
# Returns: nothing.
def main():
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    session = github_session()
    start_remaining = rate_remaining(session)
    print(f"X-RateLimit-Remaining at start: {start_remaining}\n")

    rows, notes, histories = [], [], []
    for why, repo in pick_repos():
        key = repo["repo_key"]
        print(f"Probing {key} ({why}, {repo['launch_points']} points)")
        for name, path, params, accept in ENDPOINTS:
            response = github_get(session, f"{GITHUB}/repos/{key}{path}", params, accept)
            save_raw(f"{key.replace('/', '__')}__{name.replace('/', '_').replace(' ', '_')}",
                     response)
            try:
                body = response.json()
            except ValueError:
                body = None
            ok = response.status_code == 200
            count, fields = describe(body) if ok else (0, "")
            if not ok and isinstance(body, dict):
                fields = f"message: {body.get('message')}"
            rows.append({"repo": key, "endpoint": name, "status": response.status_code,
                         "items": count, "first item fields": fields})
            if name == "readme" and ok:
                notes.append(f"{key} readme: {readme_note(body)}")
            if name == "stargazers/history":
                histories.append((key, response.status_code, body))

        # HN comment tree from Algolia, compared with the saved count.
        response = requests.get(ALGOLIA_ITEM.format(repo["launch_hn_id"]), timeout=30)
        save_raw(f"{key.replace('/', '__')}__algolia_item", response)
        tree = count_children(response.json()) if response.ok else None
        notes.append(f"{key} HN {repo['launch_hn_id']}: {tree} comments in Algolia tree "
                     f"vs launch_comments={repo['launch_comments']} in repos.csv")

    table = pd.DataFrame(rows)
    print("\n" + table.to_string(index=False, max_colwidth=90))
    print("\nNotes")
    for note in notes:
        print(f"  {note}")

    print("\nstargazers/history")
    for key, status, body in histories:
        if status == 200 and isinstance(body, list):
            print(f"  {key}: first 14 entries:")
            print(json.dumps(body[:14], indent=1))
            print(f"  UTC check: {utc_note(body)}")
        else:
            message = body.get("message") if isinstance(body, dict) else body
            print(f"  {key}: HTTP {status}, no history returned ({message})")

    print(f"\nX-RateLimit-Remaining at end: {rate_remaining(session)}")
    print(f"GitHub calls used: {calls_made}")
    print(f"Raw responses saved to {PROBE_DIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
