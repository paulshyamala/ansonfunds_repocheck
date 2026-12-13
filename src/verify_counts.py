"""Step 2 of 10: compare the posts saved for each UTC day with Algolia's own count.

Inputs:  data/raw/algolia_*.json (made by fetch_hn.py). No network calls.
Outputs: output/daily_counts.csv and the same table printed, with a link per
         day that shows Algolia's current nbHits in a browser.

Run: python src/verify_counts.py
"""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import pandas as pd

from fetch_hn import ALGOLIA_URL, RAW, ROOT

COUNTS_CSV = ROOT / "output" / "daily_counts.csv"


# Reads a file's time window from its name.
# Inputs: path, such as algolia_20261123T0000Z_20261124T0000Z.json.
# Returns: the start and end as UTC datetimes.
def window_from_name(path):
    times = path.stem.split("_")[1:]
    return [datetime.strptime(t, "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc) for t in times]


# Builds a link that shows Algolia's count of Show HN posts for a window.
# Inputs: start and end, UTC datetimes.
# Returns: the URL.
def count_url(start, end):
    params = {
        "tags": "show_hn",
        "numericFilters": f"created_at_i>={int(start.timestamp())},"
                          f"created_at_i<{int(end.timestamp())}",
        "hitsPerPage": 0,
    }
    return f"{ALGOLIA_URL}?{urlencode(params)}"


# Builds the table, saves it and prints it.
# Inputs: none (reads the saved files).
# Returns: nothing.
def main():
    rows = []
    for path in sorted(RAW.glob("algolia_*.json")):
        start, end = window_from_name(path)
        if end - start != timedelta(days=1):
            continue  # skip the few extra hours saved for the Toronto check
        pages = json.loads(path.read_text())["pages"]
        ids = {hit["objectID"] for page in pages for hit in page["hits"]}
        rows.append({
            "date_utc": f"{start:%Y-%m-%d}",
            "posts_saved": len(ids),
            "nbhits_at_fetch": pages[0]["nbHits"],
            "algolia_url": count_url(start, end),
        })

    table = pd.DataFrame(rows)
    COUNTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(COUNTS_CSV, index=False)

    print(table.to_string(index=False, max_colwidth=None))
    mismatches = (table["posts_saved"] != table["nbhits_at_fetch"]).sum()
    print(f"\nTotal posts saved: {table['posts_saved'].sum()}. Days that do not match: {mismatches}")


if __name__ == "__main__":
    main()
