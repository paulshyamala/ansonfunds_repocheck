"""Step 1 of 10: fetch all Show HN posts in a date range (UTC days) and save them to a CSV.

Inputs:  the Algolia HN search API (lists the posts) and the official HN
         Firebase API (gives each post's current values). Responses already
         saved in data/raw/ are reused unless --refresh is passed.
Outputs: data/raw/algolia_*.json, data/raw/firebase_items.jsonl,
         data/processed/show_hn_posts.csv, and a printed summary.

Run: python src/fetch_hn.py --start 2026-11-23 --end 2026-11-29 [--refresh]
"""
import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from tqdm import tqdm

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
POSTS_CSV = ROOT / "data" / "processed" / "show_hn_posts.csv"
FIREBASE_CACHE = RAW / "firebase_items.jsonl"

ALGOLIA_URL = "https://hn.algolia.com/api/v1/search_by_date"
FIREBASE_URL = "https://hacker-news.firebaseio.com/v0/item/{}.json"

ALGOLIA_CAP = 1000  # Algolia never returns more than 1,000 hits for one query
DELAY = 0.1         # seconds between API calls
MAX_TRIES = 5

log = logging.getLogger("fetch_hn")


# Fetches a URL, retrying with a growing wait when the request fails.
# Inputs: url; params, optional query parameters.
# Returns: the response as parsed JSON.
def get_json(url, params=None):
    for attempt in range(1, MAX_TRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            time.sleep(DELAY)
            return response.json()
        except requests.RequestException as error:
            status = getattr(error.response, "status_code", None)
            # A 4xx (other than 429 rate limit) will not fix itself.
            bad_request = status is not None and 400 <= status < 500 and status != 429
            if bad_request or attempt == MAX_TRIES:
                raise
            wait = 2 ** attempt
            log.warning("Request failed (%s), retrying in %ss", error, wait)
            time.sleep(wait)


# Gets the current UTC time.
# Inputs: none.
# Returns: text such as "2026-11-23T00:00:00Z".
def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Gets every Show HN post created from start up to (not including) end.
# Stops the program if the number of posts does not match Algolia's nbHits.
# Inputs: start and end, UTC datetimes; refresh, True to ignore the saved copy.
# Returns: a list of Algolia hits (dicts).
def fetch_window(start, end, refresh):
    name = f"algolia_{start:%Y%m%dT%H%MZ}_{end:%Y%m%dT%H%MZ}.json"
    path = RAW / name

    if path.exists() and not refresh:
        pages = json.loads(path.read_text())["pages"]
    else:
        pages = []
        while True:
            params = {
                "tags": "show_hn",
                "numericFilters": f"created_at_i>={int(start.timestamp())},"
                                  f"created_at_i<{int(end.timestamp())}",
                "hitsPerPage": 100,
                "page": len(pages),
            }
            pages.append(get_json(ALGOLIA_URL, params))
            if len(pages) >= pages[-1]["nbPages"]:
                break
        raw = {"fetched_at": now_iso(), "pages": pages}
        path.write_text(json.dumps(raw, indent=1))

    # Fail loudly if we did not get everything.
    hits = [hit for page in pages for hit in page["hits"]]
    expected = pages[0]["nbHits"]
    unique = len({hit["objectID"] for hit in hits})
    if expected >= ALGOLIA_CAP:
        sys.exit(f"ERROR {name}: nbHits={expected} reaches Algolia's {ALGOLIA_CAP} cap")
    if not len(hits) == unique == expected:
        sys.exit(f"ERROR {name}: {len(hits)} hits ({unique} unique) but nbHits={expected}. "
                 "Rerun with --refresh.")
    return hits


# Checks that a post's title starts with "Show HN" (any case).
# Inputs: hit, one Algolia hit.
# Returns: True or False.
def is_show_hn(hit):
    return (hit.get("title") or "").strip().lower().startswith("show hn")


# Reads the Firebase items saved by earlier runs.
# If an id was saved twice, the latest one is used.
# Inputs: none (reads data/raw/firebase_items.jsonl).
# Returns: a dict of id -> {id, fetched_at, item}.
def load_firebase_cache():
    cache = {}
    if FIREBASE_CACHE.exists():
        for line in FIREBASE_CACHE.read_text().splitlines():
            row = json.loads(line)
            cache[row["id"]] = row
    return cache


# Gets each post from the official HN API and saves it as it arrives.
# Inputs: ids, a list of HN ids; refresh, True to ignore saved items.
# Returns: a dict of id -> {id, fetched_at, item}.
def fetch_firebase(ids, refresh):
    cache = load_firebase_cache()
    todo = [i for i in ids if refresh or i not in cache]
    with FIREBASE_CACHE.open("a") as f:
        for i in tqdm(todo, desc="Firebase items"):
            row = {"id": i, "fetched_at": now_iso(), "item": get_json(FIREBASE_URL.format(i))}
            cache[i] = row
            f.write(json.dumps(row) + "\n")
            f.flush()
    return {i: cache[i] for i in ids}


# Combines the Algolia and Firebase data for one post.
# Inputs: hit, the Algolia hit; firebase, that post's {id, fetched_at, item}.
# Returns: a dict holding one row of show_hn_posts.csv.
def make_row(hit, firebase):
    item = firebase["item"]
    if item is None:
        log.warning("Firebase has no item for %s", hit["objectID"])
        item = {}
    dead, deleted = item.get("dead", False), item.get("deleted", False)

    # Firebase is the current value, but it blanks out dead/deleted posts,
    # so use the Algolia copy for those.
    live = bool(item) and not dead and not deleted
    title = item.get("title") if live else hit.get("title")
    url = item.get("url") if live else hit.get("url")
    text = item.get("text") if live else hit.get("story_text")

    return {
        "hn_id": int(hit["objectID"]),
        "title": title,
        "url": url,
        "story_text": text,
        "author": hit["author"],
        "created_at_utc": hit["created_at"],
        "points_algolia": hit.get("points"),
        "points_firebase": item.get("score"),
        "num_comments": item.get("descendants", hit.get("num_comments")),
        "dead": dead,
        "deleted": deleted,
        "fetched_at": firebase["fetched_at"],
    }


# Finds posts that would move in or out if the dates were Toronto days.
# Inputs: first_day and last_day, dates; utc_hits, the posts in the UTC
#   window; refresh, True to ignore saved data.
# Returns: posts moving out, posts moving in, and the Toronto window's start
#   and end in UTC.
def toronto_difference(first_day, last_day, utc_hits, refresh):
    toronto = ZoneInfo("America/Toronto")
    day_after = last_day + timedelta(days=1)
    utc_start = first_day.replace(tzinfo=timezone.utc)
    utc_end = day_after.replace(tzinfo=timezone.utc)
    tor_start = first_day.replace(tzinfo=toronto).astimezone(timezone.utc)
    tor_end = day_after.replace(tzinfo=toronto).astimezone(timezone.utc)

    # Toronto is behind UTC, so its window starts and ends a few hours later.
    moved_out = [h for h in utc_hits if h["created_at_i"] < tor_start.timestamp()]
    moved_in = [h for h in fetch_window(utc_end, tor_end, refresh) if is_show_hn(h)]
    return moved_out, moved_in, tor_start, tor_end


# Runs the whole fetch, saves the CSV and prints the summary.
# Inputs: none (reads the command-line options).
# Returns: nothing.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", required=True, help="first UTC day, YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="last UTC day, inclusive")
    parser.add_argument("--refresh", action="store_true", help="ignore cached data")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    RAW.mkdir(parents=True, exist_ok=True)
    POSTS_CSV.parent.mkdir(parents=True, exist_ok=True)

    first_day = datetime.strptime(args.start, "%Y-%m-%d")
    last_day = datetime.strptime(args.end, "%Y-%m-%d")
    if last_day < first_day:
        sys.exit("ERROR --end is before --start")

    # 1. Algolia, one UTC day at a time.
    kept, dropped, per_day = [], [], []
    day = first_day
    while day <= last_day:
        start = day.replace(tzinfo=timezone.utc)
        hits = fetch_window(start, start + timedelta(days=1), args.refresh)
        if not hits:
            sys.exit(f"ERROR no posts found on {day:%Y-%m-%d}")
        good = [h for h in hits if is_show_hn(h)]
        kept += good
        dropped += [h for h in hits if not is_show_hn(h)]
        per_day.append((f"{day:%Y-%m-%d}", len(hits), len(good)))
        day += timedelta(days=1)

    for hit in dropped:
        log.info("Dropped by title check: %s %r", hit["objectID"], hit.get("title"))

    # 2. Firebase, one call per post.
    firebase = fetch_firebase([int(h["objectID"]) for h in kept], args.refresh)

    # 3. Save the CSV.
    rows = [make_row(h, firebase[int(h["objectID"])]) for h in kept]
    posts = pd.DataFrame(rows).sort_values(["created_at_utc", "hn_id"])
    if not posts["hn_id"].is_unique:
        sys.exit("ERROR duplicate hn_id in the dataset")
    for column in ["points_algolia", "points_firebase", "num_comments"]:
        posts[column] = posts[column].astype("Int64")  # whole numbers, blanks allowed
    posts.to_csv(POSTS_CSV, index=False)

    # 4. Toronto comparison (does not change the saved dataset).
    moved_out, moved_in, tor_start, tor_end = toronto_difference(
        first_day, last_day, kept, args.refresh)

    # 5. Summary.
    print(f"\nShow HN posts, {args.start} to {args.end} (UTC)")
    print(f"{'day':<12}{'nbHits':>8}{'kept':>8}")
    for name, n_hits, n_kept in per_day:
        print(f"{name:<12}{n_hits:>8}{n_kept:>8}")
    print(f"{'total':<12}{sum(d[1] for d in per_day):>8}{len(posts):>8}")
    print(f"\nDropped by title check: {len(dropped)}")
    print(f"Dead: {posts['dead'].sum()}, deleted: {posts['deleted'].sum()}")
    changed = (posts["points_algolia"] != posts["points_firebase"]).sum()
    print(f"Posts where Algolia and Firebase points differ: {changed}")
    print(f"\nIf the dates were America/Toronto ({tor_start:%Y-%m-%d %H:%M} to "
          f"{tor_end:%Y-%m-%d %H:%M} UTC):")
    print(f"  posts moving out: {len(moved_out)}")
    print(f"  posts moving in:  {len(moved_in)}")
    print(f"  total would be:   {len(posts) - len(moved_out) + len(moved_in)}")
    print(f"\nSaved {POSTS_CSV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
