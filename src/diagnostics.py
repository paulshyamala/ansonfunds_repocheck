"""Utility (not part of the pipeline): diagnostics, report only. Nothing here
changes a score, label or file.

Inputs:  data/processed/ signals.csv, scores.csv, stars_daily.csv,
         hn_comments.csv, repos_dedup.csv, commits.csv, github_repos.csv,
         annotations.csv, data/raw/firebase_items.jsonl and the HN comment
         trees in data/raw/hn_items/ (through annotate.load_comments' helpers).
Outputs: printed tables only.

Run: python src/diagnostics.py

(a) Star-day alignment: share of repos with more stars on day -1 than on
    day 0, by the HN post's hour (UTC), and whether shifting the day
    boundary by a fixed number of hours explains it.
(b) Comments fetched (Algolia tree, live comments) vs HN's descendants count
    (Firebase) per repo; gaps of more than 2.
(c) Organization-owned repos whose only (non-bot) committer looks like the
    HN poster: likely one-person organizations.
(d) Top 25 under the current order (quadrant, then follow-through) vs
    a pure follow-through order.
"""
import json
from datetime import timedelta
from pathlib import Path

import pandas as pd

from annotate import is_removed
from fetch_github import flatten_hn_tree, fetch_hn_item
from rank import apply_overrides, load_overrides, load_table, rank_repos
from signals import is_bot, names_match

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
FIREBASE = ROOT / "data" / "raw" / "firebase_items.jsonl"
MIN_STARS = 10          # (a) only repos with this many stars on days -1 to 1
OFFSETS = range(-12, 13)
GAP = 2                 # (b) list gaps larger than this
TOP = 25                # (d)


# Gets a repo's stars on the days around launch, with the day boundary
# moved by a number of hours.
# Inputs: by_date, date -> stars; t0, the launch time; offset, hours added
#   to t0 before taking its date; days, the day offsets wanted.
# Returns: a list of star counts.
def stars_around(by_date, t0, offset, days):
    day0 = (t0 + pd.Timedelta(hours=offset)).date()
    return [by_date.get(day0 + timedelta(days=d), 0) for d in days]


# (a) Prints the share of repos with day -1 > day 0, by post hour, and the
# same share for every fixed offset.
# Inputs: signals, the signals table; stars, the stars_daily table.
# Returns: nothing.
def star_alignment(signals, stars):
    stars = stars.assign(date=pd.to_datetime(stars["date"]).dt.date)
    by_repo = {k: dict(zip(g["date"], g["stars"])) for k, g in stars.groupby("repo_key")}
    rows = []
    for r in signals[signals["status"] == "ok"].itertuples():
        t0 = pd.Timestamp(r.launch_time_utc)
        by_date = by_repo.get(r.repo_key, {})
        before, day0, after = stars_around(by_date, t0, 0, [-1, 0, 1])
        if before + day0 + after < MIN_STARS:
            continue
        shifted = {h: stars_around(by_date, t0, h, [-1, 0]) for h in OFFSETS}
        rows.append({"repo_key": r.repo_key, "hour": t0.hour, "early": before > day0,
                     **{h: s[0] > s[1] for h, s in shifted.items()}})
    df = pd.DataFrame(rows)
    print(f"(a) Star-day alignment: {len(df)} live repos with {MIN_STARS}+ stars on days -1 to 1")
    print(f"    Day -1 > day 0 overall: {df['early'].sum()} of {len(df)} ({df['early'].mean():.0%})")
    blocks = pd.cut(df["hour"], [-1, 3, 7, 11, 15, 19, 23],
                    labels=["00-03", "04-07", "08-11", "12-15", "16-19", "20-23"])
    table = df.groupby(blocks, observed=False)["early"].agg(["size", "sum", "mean"])
    table.columns = ["repos", "day -1 > day 0", "share"]
    print("    By HN post hour (UTC):")
    print("    " + table.to_string(float_format="%.2f").replace("\n", "\n    "))
    share = {h: df[h].mean() for h in OFFSETS}
    best = min(share, key=share.get)
    print("    Share with day -1 > day 0 if the day boundary is moved by h hours "
          "(day 0 = date of T0 + h):")
    print("    " + "  ".join(f"{h:+d}: {share[h]:.0%}" for h in OFFSETS))
    print(f"    Lowest at h = {best:+d} ({share[best]:.0%}, vs {share[0]:.0%} at h = 0)")
    late = df[df["hour"] < 8]
    print(f"    Posts at 00-07 UTC: {late['early'].mean():.0%} early at h = 0, "
          f"{late[best].mean():.0%} at h = {best:+d}; posts at 08-23 UTC: "
          f"{df.loc[df['hour'] >= 8, 'early'].mean():.0%} at h = 0, "
          f"{df.loc[df['hour'] >= 8, best].mean():.0%} at h = {best:+d}")


# (b) Prints repos whose fetched comments differ from HN's descendants by more than GAP.
# Inputs: repos, the repos_dedup table.
# Returns: nothing.
def comment_gaps(repos):
    descendants = {}
    for line in FIREBASE.read_text().splitlines():
        item = json.loads(line)["item"] or {}
        descendants[str(item.get("id"))] = item.get("descendants") or 0
    rows = []
    for r in repos.itertuples():
        hn_ids = str(r.all_hn_ids).split(";")
        tree = [row for i in hn_ids for row in flatten_hn_tree(fetch_hn_item(i, refresh=False))]
        live = sum(not is_removed(row) for row in tree)
        expected = sum(descendants.get(i, 0) for i in hn_ids)
        rows.append({"repo_key": r.repo_key, "hn_descendants": expected, "fetched_all": len(tree),
                     "fetched_live": live, "gap": expected - live})
    df = pd.DataFrame(rows)
    big = df[df["gap"].abs() > GAP].sort_values("gap", key=abs, ascending=False)
    print(f"\n(b) Comments: HN descendants (Firebase, Dec 11) vs live comments in the "
          f"Algolia tree (Dec 12). Exact match: {(df['gap'] == 0).sum()} of {len(df)} repos; "
          f"gap of 1-{GAP}: {df['gap'].abs().between(1, GAP).sum()}; gap > {GAP}: {len(big)}")
    if len(big):
        print("    " + big.to_string(index=False).replace("\n", "\n    "))


# (c) Prints organization-owned repos with one non-bot committer, and whether
# that committer's name matches the HN poster's.
# Inputs: signals, scores and github tables.
# Returns: nothing.
def one_person_orgs(signals, scores, github):
    commits = pd.read_csv(PROCESSED / "commits.csv")
    human = pd.Series([not is_bot(login, kind) for login, kind
                       in zip(commits["author_login"], commits["author_type"])],
                      index=commits.index, dtype=bool)
    commits = commits[commits["author_login"].notna() & human]
    committers = commits.groupby("repo_key")["author_login"].agg(
        lambda s: sorted(set(s.str.lower())))
    org = github[(github["owner_type"] == "Organization") & (github["status"] == "ok")].index
    info = signals.set_index("repo_key").join(scores.set_index("repo_key")[
        ["quadrant", "confidence"]], rsuffix="_score")
    rows = []
    for key in org:
        people = committers.get(key, [])
        if len(people) != 1:
            continue
        r = info.loc[key]
        rows.append({"repo_key": key, "committer": people[0], "hn_author": r["hn_author"],
                     "matches_poster": names_match(people[0], r["hn_author"]),
                     "quadrant": r["quadrant"], "confidence": r["confidence"],
                     "outside_contributors": r["outside_contributors"],
                     "outside_issues": r["outside_issues"]})
    df = pd.DataFrame(rows)
    print(f"\n(c) Organization-owned repos: {len(org)}; with exactly one non-bot committer "
          f"(all fetched commits): {len(df)}; of those, committer name matches the HN poster: "
          f"{int(df['matches_poster'].sum()) if len(df) else 0}")
    if len(df):
        print("    " + df.sort_values(["matches_poster", "quadrant"], ascending=[False, True])
              .to_string(index=False).replace("\n", "\n    "))


# (d) Prints the top TOP repos under the current order and under pure follow-through.
# Inputs: none (reads the ranking inputs as rank.py does).
# Returns: nothing.
def top_orders():
    ranked = rank_repos(apply_overrides(load_table(), load_overrides()))
    pure = ranked.sort_values(["follow_through", "attention", "repo_key"],
                              ascending=[False, False, True]).reset_index(drop=True)
    columns = ["repo_key", "final_quadrant", "final_confidence", "follow_through"]
    left = ranked.head(TOP)[columns].reset_index(drop=True)
    right = pure.head(TOP)[columns].reset_index(drop=True)
    both = pd.concat([left.add_prefix("current_"), right.add_prefix("pure_ft_")], axis=1)
    both.insert(0, "n", range(1, TOP + 1))
    shared = len(set(left["repo_key"]) & set(right["repo_key"]))
    print(f"\n(d) Top {TOP}: current order (quadrant, then follow-through) vs pure "
          f"follow-through. In both: {shared} of {TOP}")
    print("    " + both.to_string(index=False, float_format="%.2f").replace("\n", "\n    "))


# Runs the four diagnostics.
# Inputs: none.
# Returns: nothing.
def main():
    signals = pd.read_csv(PROCESSED / "signals.csv")
    scores = pd.read_csv(PROCESSED / "scores.csv")
    github = pd.read_csv(PROCESSED / "github_repos.csv").set_index("repo_key")
    repos = pd.read_csv(PROCESSED / "repos_dedup.csv", dtype=str)
    pd.set_option("display.width", 250)
    star_alignment(signals, pd.read_csv(PROCESSED / "stars_daily.csv"))
    comment_gaps(repos)
    one_person_orgs(signals, scores, github)
    top_orders()


if __name__ == "__main__":
    main()
