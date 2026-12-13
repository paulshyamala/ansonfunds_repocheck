"""Step 7 of 10: turn the per-repo signals into percentile scores, quadrants and confidence.

Inputs:  data/processed/signals.csv (from signals.py), plus github_repos.csv
         (primary language, owner type, fetch time), stars_daily.csv (memo)
         and commits_after.csv (after-window commit counts, memo only).
Outputs: data/processed/scores.csv, output/sensitivity.csv,
         output/out_of_sample.csv, and a printed summary with the memo shortlist.
         The two charts (quadrant_scatter.png, star_curves.png) are drawn by
         draw_charts() below, which rank.py calls after the overrides, so
         they show final labels.

Run: python src/score.py

Method
- Percentiles: each signal goes through log1p, then is ranked within the
  cohort as a percentile (ties share the average rank, scale 0-1). Blank
  values stay blank and are left out of that signal's ranking.
- Families: attention = mean of hn_points, hn_comments, stars_d0_1.
  persistence = mean of commit_active_days_d2_9, releases_d0_9.
  community = mean of outside_contributors, outside_prs_merged,
  outside_issues, working_forks. adoption = retention. Each family is the mean
  of the percentiles it has.
- follow_through = weighted mean of the families a repo has (equal weights,
  renormalized over the families present). Deleted repos get 0.
  gap = attention - follow_through.
- Quadrants: "high" = at or above the cohort's 60th percentile of the score.
  High attention also needs a floor: at least 10 HN points or 20 launch
  stars, so a tiny launch can't be "high attention" just because most
  launches are even smaller.
- org_owned (owner is a GitHub organization) is information only, not scored.
- Out-of-sample outcomes (after day 10) are only compared with the scores at
  the end; they never feed into them.
"""
from datetime import timedelta
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from signals import WINDOW_DAYS, is_bot

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
OUTPUT = ROOT / "output"

HIGH_CUTOFF = 0.60        # "high" = at or above this percentile of the cohort
ATTENTION_FLOOR_POINTS = 10   # high attention also needs this many HN points ...
ATTENTION_FLOOR_STARS = 20    # ... or this many launch stars (days 0-1)
INFLATION_MIN_FLAGS = 2   # suspected_inflation = at least this many inflation flags
CONFIDENCE_MIN_ACTIVITY = 20   # stars_d0_1 or hn_points needed for "enough data"
BOOTSTRAP_RUNS = 1000
SEED = 42
REFERENCE_REPO = "gary23w/f-ck_data_brokers"

FAMILIES = {
    "attention": ["hn_points", "hn_comments", "stars_d0_1"],
    "persistence": ["commit_active_days_d2_9", "releases_d0_9"],
    "community": ["outside_contributors", "outside_prs_merged", "outside_issues",
                  "working_forks"],
    "adoption": ["retention"],
}
SIGNALS = [s for family in FAMILIES.values() for s in family]
FOLLOW_FAMILIES = ["persistence", "community", "adoption"]
FOLLOW_SIGNALS = [s for f in FOLLOW_FAMILIES for s in FAMILIES[f]]

# Weights for (persistence, community, adoption).
SCHEMES = {
    "base": (1 / 3, 1 / 3, 1 / 3),
    "persistence-heavy": (0.5, 0.25, 0.25),
    "community-heavy": (0.25, 0.5, 0.25),
    "adoption-heavy": (0.25, 0.25, 0.5),
    "no-adoption": (0.5, 0.5, 0.0),
}

QUADRANTS = ["Genuine", "Inflated", "Underrated", "No signal"]
# Validated categorical slots 1-3 (blue, orange, aqua); "No signal" is a
# neutral grey so it recedes.
COLORS = {"Genuine": "#257de0", "Inflated": "#f47230", "Underrated": "#00b894",
          "No signal": "#b4b4b4"}
TEXT = "#333333"
MUTED = "#767676"
EXTRA_COLOR = "#7b52c7"   # a third star curve (purple, distinct from the quadrant colours)

INFLATION_FLAGS = ["flag_prelaunch_burst", "flag_stars_per_point", "flag_hollow_stars",
                   "flag_spike_off_day", "flag_launch_and_leave"]
OTHER_FLAGS = ["flag_relaunch", "flag_solo_maintainer"]


# Ranks one signal as a percentile within the cohort.
# Inputs: values, a Series (blanks allowed).
# Returns: a Series of percentiles in (0, 1]; blanks stay blank.
def percentile(values):
    return np.log1p(values.astype(float)).rank(method="average", pct=True)


# Ranks every signal.
# Inputs: df, the signals table.
# Returns: a DataFrame with one p_<signal> column per signal.
def percentiles(df):
    return pd.DataFrame({f"p_{s}": percentile(df[s]) for s in SIGNALS}, index=df.index)


# Averages the percentiles in each family, using whichever are present.
# Inputs: p, the table from percentiles().
# Returns: a DataFrame with attention, persistence, community and adoption.
def family_scores(p):
    return pd.DataFrame({family: p[[f"p_{s}" for s in signals]].mean(axis=1)
                         for family, signals in FAMILIES.items()}, index=p.index)


# Combines the follow-through families with weights, renormalized over the
# families a repo actually has. Deleted repos get 0.
# Inputs: families, the table from family_scores(); weights, a tuple for
#   (persistence, community, adoption); deleted, a True/False Series.
# Returns: a Series of follow-through scores.
def follow_through(families, weights, deleted):
    scores = families[FOLLOW_FAMILIES]
    w = pd.Series(weights, index=FOLLOW_FAMILIES)
    weighted = (scores.fillna(0) * w).sum(axis=1)
    used = (scores.notna() * w).sum(axis=1)
    result = (weighted / used).where(used > 0)
    return result.mask(deleted, 0.0)


# Gets the score that counts as "high" for a cohort.
# Inputs: scores, a Series.
# Returns: the HIGH_CUTOFF percentile of the scores.
def cutoff(scores):
    return scores.quantile(HIGH_CUTOFF)


# Checks which repos clear the attention floor (enough HN points or launch stars).
# Inputs: df, a table with hn_points and stars_d0_1.
# Returns: a True/False Series.
def attention_floor(df):
    return ((df["hn_points"] >= ATTENTION_FLOOR_POINTS)
            | (df["stars_d0_1"] >= ATTENTION_FLOOR_STARS))


# Labels each repo with its quadrant.
# Inputs: attention and follow, Series of scores; a_cut and f_cut, the cutoffs;
#   floor, a True/False Series from attention_floor() (None = no floor).
# Returns: a Series of quadrant names.
def quadrants(attention, follow, a_cut, f_cut, floor=None):
    high_a, high_f = attention >= a_cut, follow >= f_cut
    if floor is not None:
        high_a &= floor
    return pd.Series(np.select([high_a & high_f, high_a & ~high_f, ~high_a & high_f],
                               QUADRANTS[:3], QUADRANTS[3]), index=attention.index)


# Checks which repos show no follow-through activity of any kind.
# Inputs: df, the signals table.
# Returns: a True/False Series (True when every follow-through signal is 0 or blank).
def no_activity(df):
    return (df[FOLLOW_SIGNALS].fillna(0) == 0).all(axis=1)


# Spearman correlation: the Pearson correlation of the ranks, on rows where
# both values are present.
# Inputs: x and y, Series.
# Returns: the correlation (blank if fewer than 3 pairs).
def spearman(x, y):
    both = x.notna() & y.notna()
    if both.sum() < 3:
        return np.nan
    return x[both].rank().corr(y[both].rank())


# Area under the ROC curve: the chance that a random positive repo scores
# higher than a random negative one (ties count half).
# Inputs: score, a Series; positive, a True/False Series.
# Returns: the AUC (blank if either group is empty).
def auc(score, positive):
    keep = score.notna()
    ranks, positive = score[keep].rank(), positive[keep]
    n_pos, n_neg = positive.sum(), (~positive).sum()
    if n_pos == 0 or n_neg == 0:
        return np.nan
    return (ranks[positive].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


# Reruns follow-through under every weight scheme and compares with the base.
# Inputs: df, the scores table (attention, families, deleted, follow_through, quadrant).
# Returns: (summary table, quadrant_stable Series).
def sensitivity(df):
    deleted = df["status"] != "ok"
    base_top = set(df["follow_through"].nlargest(20).index)
    rows, same = [], pd.Series(True, index=df.index)
    for name, weights in SCHEMES.items():
        follow = follow_through(df, weights, deleted)
        quad = quadrants(df["attention"], follow, cutoff(df["attention"]), cutoff(follow),
                         attention_floor(df))
        same &= quad == df["quadrant"]
        rows.append({
            "scheme": name,
            "weights_persistence_community_adoption": "/".join(f"{w:.2f}" for w in weights),
            "spearman_vs_base": round(spearman(follow, df["follow_through"]), 3),
            "top20_overlap_with_base": len(set(follow.nlargest(20).index) & base_top),
            "pct_quadrant_changed": round(100 * (quad != df["quadrant"]).mean(), 1),
        })
    return pd.DataFrame(rows), same


# Rates how much to trust each repo's label, and says why.
# Inputs: df, the scores table; f_cut, the follow-through cutoff.
# Returns: (confidence Series, reasons Series).
def confidence(df, f_cut):
    levels, reasons = [], []
    quiet = no_activity(df)
    for key, r in df.iterrows():
        if r["quadrant"] == "No signal" and quiet[key]:
            levels.append("High")
            reasons.append("no follow-through activity of any kind")
            continue

        fails = []
        if r["dq_pulls_missing"]:
            fails.append("data incomplete: pulls endpoint missing")
        elif r["dq_commits_capped"] and r["dq_window_capped"]:
            fails.append("data incomplete: more than 1,000 commits in the window")
        elif r["dq_commits_capped"] and not r["dq_insiders_checked"]:
            fails.append("data incomplete: commits capped at 1,000, insiders not checked")

        high = r["follow_through"] >= f_cut
        present = [r[f] for f in FOLLOW_FAMILIES if pd.notna(r[f])]
        agree = sum((score >= f_cut) == high for score in present)
        needed = min(2, len(present))
        if present and agree < needed:
            fails.append(f"families disagree ({agree} of {len(present)} on the label's side)")
        if not present and r["status"] == "ok":
            fails.append("no follow-through family available")

        if not r["quadrant_stable"]:
            fails.append("quadrant changes under some weights")
        stars = r["stars_d0_1"] if pd.notna(r["stars_d0_1"]) else 0
        if stars < CONFIDENCE_MIN_ACTIVITY and r["hn_points"] < CONFIDENCE_MIN_ACTIVITY:
            fails.append("little data (<20 launch stars and <20 HN points)")

        forced = []
        if r["dq_pulls_missing"]:
            forced.append("pulls missing")
        if r["dq_owner_mismatch"]:
            forced.append("owner may not be the poster")

        if forced or len(fails) >= 2:
            level = "Low"
        elif len(fails) == 1:
            level = "Medium"
        else:
            level = "High"
        text = fails + [f"forced Low: {f}" for f in forced if f != "pulls missing"]
        levels.append(level)
        reasons.append("; ".join(text) if text else "all checks pass")
    return pd.Series(levels, index=df.index), pd.Series(reasons, index=df.index)


# Compares the scores with what happened after the window, on live repos.
# Inputs: df, the scores table with the after_ outcome columns.
# Returns: a table of Spearman correlations, AUCs and bootstrap CIs.
def out_of_sample(df):
    live = df[df["status"] == "ok"]
    predictors = ["follow_through", "attention", "hn_points", "stars_d0_1",
                  "persistence", "community", "adoption"]
    outcomes = ["after_commit_days_per_day", "after_outside_issues_per_day",
                "after_stars_per_day", "after_forks_per_day"]
    note = "after-window period is only 2-9 days per repo"
    rows = []
    for outcome in outcomes:
        for predictor in predictors:
            rows.append({"metric": "spearman", "predictor": predictor, "outcome": outcome,
                         "value": spearman(live[predictor], live[outcome]),
                         "n": int((live[predictor].notna() & live[outcome].notna()).sum())})

    alive = live["after_commit_days_per_day"] > 0
    for predictor in predictors:
        rows.append({"metric": "auc", "predictor": predictor,
                     "outcome": "alive after window (any commit after day 10)",
                     "value": auc(live[predictor], alive), "n": int(live[predictor].notna().sum())})

    # Bootstrap the difference in Spearman against attention, for follow_through
    # and for community alone (which has no commit counts in it).
    rng = np.random.default_rng(SEED)
    samples = [rng.integers(0, len(live), len(live)) for _ in range(BOOTSTRAP_RUNS)]
    for predictor in ["follow_through", "community"]:
        for outcome in outcomes:
            diffs = []
            for idx in samples:
                s = live.iloc[idx].reset_index(drop=True)
                diffs.append(spearman(s[predictor], s[outcome])
                             - spearman(s["attention"], s[outcome]))
            point = (spearman(live[predictor], live[outcome])
                     - spearman(live["attention"], live[outcome]))
            low, high = np.nanpercentile(diffs, [2.5, 97.5])
            rows.append({"metric": "spearman_diff", "predictor": f"{predictor} - attention",
                         "outcome": outcome, "value": point, "ci_low": low, "ci_high": high,
                         "n": int(live[outcome].notna().sum())})
    table = pd.DataFrame(rows, columns=["metric", "predictor", "outcome", "value", "ci_low",
                                        "ci_high", "n"])
    table["note"] = note
    return table


# Writes repo names next to their points without overlapping: names on the
# right half go to the left of the point, and a name steps down until it no
# longer overlaps one already placed (a thin line then joins it to its point).
# Inputs: ax, the chart; rows, the repos to label (attention, follow_through).
# Returns: nothing.
def place_labels(ax, rows):
    char_width, line_height = 0.0072, 0.032   # rough text size in data units at 7.5pt
    placed = []
    for key, r in rows.iterrows():
        x, y = r["attention"], r["follow_through"]
        left = x > 0.6
        width = char_width * len(key)
        x0 = x - 0.012 - width if left else x + 0.012
        label_y = y + 0.012
        while any(abs(label_y - py) < line_height and x0 < px1 and px0 < x0 + width
                  for px0, px1, py in placed):
            label_y -= line_height
        placed.append((x0, x0 + width, label_y))
        moved = abs(label_y - (y + 0.012)) > 1e-9
        text_x = x - 0.012 if left else x + 0.012
        if moved:   # leader line, drawn under every label box so it never crosses a name
            ax.plot([x, text_x], [y, label_y], color=MUTED, linewidth=0.6, zorder=3.5)
        ax.text(text_x, label_y, key, ha="right" if left else "left", va="center",
                fontsize=7.5, color=TEXT, zorder=5,
                bbox={"boxstyle": "square,pad=0.1", "facecolor": "white",
                      "edgecolor": "none", "alpha": 0.85})


# Draws attention against follow-through, coloured by quadrant.
# Inputs: df, the scores table (quadrant = the label to colour by); a_cut and
#   f_cut, the cutoffs; path, where to save; overridden, repo keys whose
#   quadrant was changed by hand (labelled "<repo> (override)").
# Returns: nothing.
def quadrant_scatter(df, a_cut, f_cut, path, overridden=()):
    fig, ax = plt.subplots(figsize=(10, 7.5), dpi=150)
    for quad in QUADRANTS:
        part = df[df["quadrant"] == quad]
        ax.scatter(part["attention"], part["follow_through"], s=30, color=COLORS[quad],
                   edgecolor="white", linewidth=0.8, label=f"{quad} ({len(part)})", zorder=3)
    ax.axvline(a_cut, color=MUTED, linestyle="--", linewidth=1, zorder=2)
    ax.axhline(f_cut, color=MUTED, linestyle="--", linewidth=1, zorder=2)

    corners = {"Genuine": (0.99, 0.99, "right", "top"),
               "Inflated": (0.99, 0.01, "right", "bottom"),
               "Underrated": (0.01, 0.99, "left", "top"),
               "No signal": (0.01, 0.01, "left", "bottom")}
    for quad, (x, y, ha, va) in corners.items():
        ax.text(x, y, quad, transform=ax.transAxes, ha=ha, va=va, fontsize=13,
                fontweight="bold", color=TEXT, alpha=0.75)

    labelled = (set(df["attention"].nlargest(8).index) | set(df["gap"].nlargest(5).index)
                | set(overridden))
    rows = df.loc[sorted(labelled, key=lambda k: -df.loc[k, "follow_through"])]
    rows.index = [f"{k} (override)" if k in overridden else k for k in rows.index]
    place_labels(ax, rows)

    ax.set_xlabel("Attention score (percentile of HN points, HN comments and launch stars)",
                  color=TEXT)
    ax.set_ylabel("Follow-through score (percentile of activity, community and retention)",
                  color=TEXT)
    ax.set_title("Attention at launch vs follow-through in the next 10 days\n"
                 f"Dashed lines: {int(HIGH_CUTOFF * 100)}th percentile cutoffs. High attention "
                 f"also needs {ATTENTION_FLOOR_POINTS}+ HN points or "
                 f"{ATTENTION_FLOOR_STARS}+ launch stars,\nso some points right of the line "
                 "count as low attention", color=TEXT, fontsize=11)
    ax.set_xlim(-0.02, 1.04)
    ax.set_ylim(-0.02, 1.04)
    ax.grid(color="#e6e6e6", linewidth=0.6, zorder=0)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False, title="Quadrant")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# Draws daily stars around launch, each line scaled to its own launch days.
# Inputs: df, the scores table (with launch_time_utc and stars_d0_1); stars,
#   the stars_daily table; repos, a list of (repo_key, label) pairs; path.
# Returns: nothing.
def star_curves(df, stars, repos, path):
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    days = list(range(-3, 10))
    colors = [COLORS["Genuine"], COLORS["Inflated"], EXTRA_COLOR]
    ends = []
    for (key, label), color in zip(repos, colors):
        day0 = pd.Timestamp(df.loc[key, "launch_time_utc"]).date()
        by_date = dict(zip(stars.loc[stars["repo_key"] == key, "date"],
                           stars.loc[stars["repo_key"] == key, "stars"]))
        counts = [by_date.get((day0 + timedelta(days=d)).isoformat(), 0) for d in days]
        base = df.loc[key, "stars_d0_1"] / 2
        values = [c / base for c in counts]
        ax.plot(days, values, color=color, linewidth=2, marker="o", markersize=5,
                label=f"{key} ({label})")
        ends.append((values[-1], key, color))
    # Name each line at its last point; names closer than min_gap are pushed apart.
    min_gap = 0.09   # in y units, about one line of 8pt text on this chart
    label_y = []
    for value, key, color in sorted(ends):
        label_y.append(max(value, label_y[-1] + min_gap) if label_y else value)
        ax.annotate(key, (days[-1], value), xytext=(days[-1] + 0.15, label_y[-1]),
                    va="center", fontsize=8, color=color)
    ax.axhline(1, color=MUTED, linestyle=":", linewidth=1)
    ax.axvspan(-0.5, 1.5, color="#f2f2f2", zorder=0)
    ax.text(0.5, ax.get_ylim()[1] * 0.97, "launch days", ha="center", va="top",
            fontsize=8, color=MUTED)
    ax.set_xticks(days)
    ax.set_xlabel("Days since launch (day 0 = launch day, UTC)", color=TEXT)
    ax.set_ylabel("Stars that day ÷ average stars per launch day", color=TEXT)
    ax.set_title("Do stars keep coming after launch?\n"
                 "Each line is scaled so its launch days average 1", color=TEXT, fontsize=12)
    ax.grid(color="#e6e6e6", linewidth=0.6)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    ax.set_xlim(-3.5, 11.5)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# Lists the flags that are True for one repo.
# Inputs: r, one row of the table.
# Returns: the flag names without "flag_", joined by commas.
def flag_list(r):
    return ", ".join(f.removeprefix("flag_") for f in INFLATION_FLAGS + OTHER_FLAGS if r[f])


# Counts each live repo's non-bot commits after its window, up to the fetch time.
# Inputs: df, the scores table (launch_time_utc, status); github, the
#   github_repos table (fetched_at).
# Returns: a Series of counts (blank for deleted repos).
def after_window_commits(df, github):
    commits = pd.read_csv(PROCESSED / "commits_after.csv")
    commits = commits[[not is_bot(l, k) for l, k in
                       zip(commits["author_login"], commits["author_type"])]]
    times = pd.to_datetime(commits["committer_date"], utc=True)
    counts = {}
    for key in df.index[df["status"] == "ok"]:
        end = pd.Timestamp(df.loc[key, "launch_time_utc"]) + pd.Timedelta(days=WINDOW_DAYS)
        fetched = pd.Timestamp(github.loc[key, "fetched_at"])
        mine = commits["repo_key"] == key
        counts[key] = int((mine & (times >= end) & (times < fetched)).sum())
    return pd.Series(counts).reindex(df.index)


# Gets a repo's daily stars for a range of days around launch.
# Inputs: df (launch_time_utc); stars, the stars_daily table; key; first and
#   last, the day offsets.
# Returns: a list of star counts, one per day.
def stars_by_day(df, stars, key, first, last):
    day0 = pd.Timestamp(df.loc[key, "launch_time_utc"]).date()
    mine = stars[stars["repo_key"] == key]
    by_date = dict(zip(mine["date"], mine["stars"]))
    return [by_date.get((day0 + timedelta(days=d)).isoformat(), 0)
            for d in range(first, last + 1)]


# Prints the summary asked for in the brief.
# Inputs: df, the scores table; sens, the sensitivity table; oos, the
#   out-of-sample table; a_cut and f_cut, the cutoffs.
# Returns: nothing.
def print_summary(df, sens, oos, a_cut, f_cut):
    fmt = {"float_format": "%.2f", "index": False}
    print(f"Cutoffs ({int(HIGH_CUTOFF * 100)}th percentile): attention {a_cut:.3f}, "
          f"follow_through {f_cut:.3f}")
    print("\nQuadrants:", df["quadrant"].value_counts().reindex(QUADRANTS).to_dict())
    print("Confidence:", df["confidence"].value_counts().reindex(["High", "Medium", "Low"])
          .to_dict())
    reasons = (df.loc[df["confidence"] != "High", "confidence_reasons"].str.split("; ")
               .explode().str.replace(r" \(\d+ of \d+.*", "", regex=True).value_counts())
    print("Most common reasons for Medium/Low:")
    for reason, n in reasons.head(6).items():
        print(f"  {n:>4}  {reason}")
    print(f"Screened (skip the LLM step): {df['screened'].sum()} "
          f"({(df['status'] != 'ok').sum()} deleted, "
          f"{(df['screened'] & (df['status'] == 'ok')).sum()} No signal with no activity); "
          f"left for review: {(~df['screened']).sum()}")
    print(f"no_language (possible non-code repo): {df['no_language'].sum()}")

    show = df.reset_index()
    print("\nTop 15 by follow_through:")
    print(show.nlargest(15, "follow_through")[
        ["repo_key", "follow_through", "attention", "quadrant", "confidence"]].to_string(**fmt))
    cols = ["repo_key", "attention", "follow_through", "gap", "confidence",
            "n_inflation_flags"]
    inflated_cols = ["repo_key", "attention", "follow_through", "gap", "hn_points",
                     "stars_d0_1", "org_owned", "after_window_commits", "confidence",
                     "n_inflation_flags"]
    print("\nInflated, by gap:")
    print(show[show["quadrant"] == "Inflated"].sort_values("gap", ascending=False)[
        inflated_cols].to_string(**fmt))
    print("\nTop 10 Underrated (by follow_through):")
    print(show[show["quadrant"] == "Underrated"].nlargest(10, "follow_through")[cols]
          .to_string(**fmt))
    print("\nSensitivity:")
    print(sens.to_string(index=False))
    print(f"Quadrant stable under every scheme: {df['quadrant_stable'].sum()} of {len(df)}")

    print("\nOut-of-sample (live repos; " + oos["note"].iloc[0] + "):")
    wide = (oos[oos["metric"] == "spearman"]
            .pivot(index="outcome", columns="predictor", values="value")
            [["follow_through", "attention", "hn_points", "stars_d0_1", "persistence",
              "community", "adoption"]])
    print(wide.round(3).to_string())
    print("Spearman difference vs attention (95% bootstrap CI):")
    for r in oos[oos["metric"] == "spearman_diff"].itertuples():
        print(f"  {r.predictor:<28} {r.outcome:<30} {r.value:+.3f}  "
              f"[{r.ci_low:+.3f}, {r.ci_high:+.3f}]")
    print("AUC for alive after the window (any commit after day 10):")
    for r in oos[oos["metric"] == "auc"].itertuples():
        print(f"  {r.predictor:<16} {r.value:.3f}  (n={r.n})")

    top_attention = df["attention"] >= df["attention"].quantile(0.9)
    memo = show[(top_attention | df["suspected_inflation"]).values].sort_values(
        "gap", ascending=False)
    memo = memo.assign(flags=memo.apply(flag_list, axis=1))
    print("\nMemo shortlist (top 10% attention, plus suspected inflation), by gap:")
    print(memo[["repo_key", "quadrant", "confidence", "attention", "follow_through", "gap",
                "hn_points", "stars_d0_1", "commit_active_days_d2_9", "outside_contributors",
                "retention", "org_owned", "after_window_commits", "after_commit_days_per_day",
                "after_stars_per_day"]].to_string(**fmt))
    print("\nMemo shortlist: flags and stars by day (day -3 to day 9):")
    for r in memo.itertuples():
        print(f"  {r.repo_key:<40} {r.stars_m3_9:<52} {r.flags}")


# Draws both charts from final labels. Called by rank.py after the overrides.
# Inputs: df, one row per repo indexed by repo_key, with attention,
#   follow_through, gap, stars_d0_1, launch_time_utc and quadrant (the final
#   label); stars, the stars_daily table; overridden, repo keys whose quadrant
#   was overridden; memo_repo, the memo's pick, drawn as a third star curve;
#   output, the folder to save in.
# Returns: the Inflated repo with the largest gap (the second star curve).
def draw_charts(df, stars, overridden, memo_repo, output=OUTPUT):
    a_cut, f_cut = cutoff(df["attention"]), cutoff(df["follow_through"])
    quadrant_scatter(df, a_cut, f_cut, output / "quadrant_scatter.png", overridden)
    inflated = df[(df["quadrant"] == "Inflated") & (df["stars_d0_1"] > 0)
                  & (df.index != REFERENCE_REPO)]
    curve_repo = inflated["gap"].idxmax()
    curves = [(REFERENCE_REPO, df.loc[REFERENCE_REPO, "quadrant"]),
              (curve_repo, "Inflated, largest gap")]
    if memo_repo not in (REFERENCE_REPO, curve_repo):
        curves.append((memo_repo, f"{df.loc[memo_repo, 'quadrant']}, memo pick"))
    star_curves(df, stars, curves, output / "star_curves.png")
    return curve_repo


# Runs scoring, checks and the summary (charts: see draw_charts).
# Inputs: none.
# Returns: nothing.
def main():
    df = pd.read_csv(PROCESSED / "signals.csv").set_index("repo_key")
    github = pd.read_csv(PROCESSED / "github_repos.csv").set_index("repo_key")
    stars = pd.read_csv(PROCESSED / "stars_daily.csv")
    deleted = df["status"] != "ok"

    p = percentiles(df)
    df = df.join(p).join(family_scores(p))
    df["follow_through"] = follow_through(df, SCHEMES["base"], deleted)
    df["gap"] = df["attention"] - df["follow_through"]
    a_cut, f_cut = cutoff(df["attention"]), cutoff(df["follow_through"])
    df["quadrant"] = quadrants(df["attention"], df["follow_through"], a_cut, f_cut,
                               attention_floor(df))
    df["suspected_inflation"] = df["n_inflation_flags"] >= INFLATION_MIN_FLAGS

    sens, df["quadrant_stable"] = sensitivity(df)
    df["confidence"], df["confidence_reasons"] = confidence(df, f_cut)
    df["screened"] = deleted | ((df["quadrant"] == "No signal") & no_activity(df))
    df["no_language"] = ~deleted & github["language"].reindex(df.index).isna()
    df["org_owned"] = github["owner_type"].reindex(df.index).eq("Organization")
    df["after_window_commits"] = after_window_commits(df, github)
    df["stars_m3_9"] = [" ".join(str(n) for n in stars_by_day(df, stars, key, -3, 9))
                        for key in df.index]
    oos = out_of_sample(df)

    OUTPUT.mkdir(exist_ok=True)
    columns = (["status", *p.columns, *FAMILIES, "follow_through", "gap", "quadrant",
                "quadrant_stable", "suspected_inflation", "n_inflation_flags", "confidence",
                "confidence_reasons", "screened", "no_language", "dq_owner_mismatch",
                "org_owned", "after_window_commits"])
    out = df[columns].assign(flags=df.apply(flag_list, axis=1))
    out.reset_index().to_csv(PROCESSED / "scores.csv", index=False)
    sens.to_csv(OUTPUT / "sensitivity.csv", index=False)
    oos.to_csv(OUTPUT / "out_of_sample.csv", index=False)

    print_summary(df, sens, oos, a_cut, f_cut)
    print("\nSaved data/processed/scores.csv, output/sensitivity.csv, "
          "output/out_of_sample.csv (charts are drawn by rank.py)")


if __name__ == "__main__":
    main()
