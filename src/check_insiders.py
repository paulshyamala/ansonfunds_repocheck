"""Step 5 of 10: check whether "outsiders" on commit-capped repos committed before launch.

Only the newest 1,000 commits up to T0 + 10 days were fetched for 31 repos,
so someone who committed before that cap looks like an outsider. For each
capped repo and each login that signals.py would count as an outsider (in
window commits, window PRs, or issues opened from T0 up to the fetch), this
asks GitHub for one commit by that login before T0. Any result = insider.
GitHub's author filter misses commits made under an email it doesn't map to
the login (for example a noreply address from before a rename), so when the
login finds nothing, each author email that login used in the repo's fetched
commits is tried too. PR- and issue-only logins have no known email.

Inputs:  data/processed/ (the tables signals.py reads), the raw commit pages
         in data/raw/github/<repo>/commits_p*.json (author emails), and
         GITHUB_TOKEN from .env.
Outputs: raw responses in data/raw/github/insider_checks/, and
         data/processed/insider_checks.csv (repo_key, login, status, insider,
         matched_by, n_emails),
         which signals.py reads.

Run: python src/check_insiders.py
"""
import json
import time

import pandas as pd

import fetch_github
from fetch_github import GITHUB, RAW_GITHUB, get_page, github_session
from signals import PROCESSED, WINDOW_DAYS, DAY, load_inputs, prepare, rows_for

CHECKS_DIR = RAW_GITHUB / "insider_checks"
CHECKS_CSV = PROCESSED / "insider_checks.csv"


# Lists the logins that signals.py would count as outsiders on one repo,
# before any insider check.
# Inputs: groups, from signals.prepare(); key; owner, the owner login;
#   t0, the launch time; fetched_at, when the repo was fetched.
# Returns: a sorted list of lowercase logins.
def outsider_candidates(groups, key, owner, t0, fetched_at):
    end = t0 + WINDOW_DAYS * DAY
    commits = rows_for(groups, "commits", key)
    insiders = {owner.lower()} | set(commits.loc[commits["committer_date"] < t0, "login"].dropna())
    found = set()
    for name, column, last in [("commits", "committer_date", end), ("pulls", "created_at", end),
                               ("issues", "created_at", fetched_at)]:
        rows = rows_for(groups, name, key)
        rows = rows[(rows[column] >= t0) & (rows[column] < last)]
        rows = rows[rows["login"].notna() & ~rows["bot"] & ~rows["agent"]]
        found |= set(rows["login"]) - insiders
    return sorted(found)


# Collects the author emails each login used in a repo's fetched commits.
# Inputs: key, the repo_key.
# Returns: a dict of lowercase login -> set of emails.
def author_emails(key):
    emails = {}
    for path in sorted((RAW_GITHUB / key.replace("/", "__")).glob("commits_p*.json")):
        body = json.loads(path.read_text())["body"]
        for commit in body if isinstance(body, list) else []:
            if commit.get("author") and commit["commit"]["author"].get("email"):
                login = commit["author"]["login"].lower()
                emails.setdefault(login, set()).add(commit["commit"]["author"]["email"])
    return emails


# Asks GitHub for one commit by an author (login or email) before T0, cached on disk.
# Inputs: session; full_name, the repo's current owner/name; author; t0.
# Returns: (HTTP status, True if a commit was found).
def committed_before(session, full_name, author, t0):
    name = author.replace("/", "_").replace("@", "_at_")
    path = CHECKS_DIR / f"{full_name.replace('/', '__').lower()}__{name}.json"
    page = get_page(session, f"{GITHUB}/repos/{full_name}/commits",
                    {"author": author, "until": t0.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "per_page": 1}, path, refresh=False)
    found = page["status"] == 200 and isinstance(page["body"], list) and len(page["body"]) > 0
    return page["status"], found


# Checks one login: by login first, then by each email it committed under.
# Inputs: session; full_name; login; emails, a set; t0.
# Returns: (worst HTTP status seen, True if any query found a commit, what matched).
def check_login(session, full_name, login, emails, t0):
    status, found = committed_before(session, full_name, login, t0)
    if found:
        return status, True, "login"
    for email in sorted(emails):
        email_status, found = committed_before(session, full_name, email, t0)
        if email_status not in (200, 409):
            status = email_status
        if found:
            return status, True, "email"
    return status, False, ""


# Runs the checks for every capped repo and saves insider_checks.csv.
# Inputs: none.
# Returns: nothing.
def main():
    started = time.time()
    data = load_inputs()
    groups = prepare(data)
    github = data["github"].set_index("repo_key")
    launch = data["repos"].set_index("repo_key")["launch_time_utc"]
    capped = github[(github["status"] == "ok") & github["commits_capped"].astype(bool)]

    session = github_session()
    rows = []
    for key, gh in capped.iterrows():
        t0 = pd.Timestamp(launch[key])
        logins = outsider_candidates(groups, key, gh["owner_login"], t0,
                                     pd.Timestamp(gh["fetched_at"]))
        emails = author_emails(key)
        for login in logins:
            status, insider, matched = check_login(session, gh["full_name_now"], login,
                                                   emails.get(login, set()), t0)
            rows.append({"repo_key": key, "login": login, "status": status, "insider": insider,
                         "matched_by": matched, "n_emails": len(emails.get(login, set()))})
        n_in = sum(r["insider"] for r in rows if r["repo_key"] == key)
        print(f"{key:<42} candidates {len(logins):>4}  insiders found {n_in:>4}", flush=True)

    table = pd.DataFrame(rows, columns=["repo_key", "login", "status", "insider", "matched_by",
                                        "n_emails"])
    table.to_csv(CHECKS_CSV, index=False)
    bad = table[~table["status"].isin([200, 409])]
    print(f"\nCapped repos: {len(capped)}; logins checked: {len(table)}; "
          f"insiders found: {int(table['insider'].sum())} "
          f"({(table['matched_by'] == 'email').sum()} only by email); "
          f"logins with no known email (login query only): {(table['n_emails'] == 0).sum()}; "
          f"failed checks: {len(bad)}")
    if len(bad):
        print(bad.to_string(index=False))
    print(f"GitHub calls sent: {fetch_github.github_calls}; run time {time.time() - started:.0f}s")
    print(f"Saved {CHECKS_CSV.relative_to(PROCESSED.parent.parent)}")


if __name__ == "__main__":
    main()
