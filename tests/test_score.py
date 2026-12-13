"""Tests for src/score.py: percentiles, families, weights, quadrants, confidence.

Inputs:  none. All test data is written in this file; no files are read.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from score import (FOLLOW_SIGNALS, SCHEMES, attention_floor, auc, confidence, cutoff,
                   family_scores,
                   follow_through, no_activity, percentile, percentiles, quadrants, spearman)


# --- percentiles ---

# Ties share the average rank, blanks stay blank and are left out of the ranking.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_percentile_ties_and_blanks():
    p = percentile(pd.Series([0, 0, 5, np.nan, 10]))
    assert p.tolist()[:3] == [pytest.approx(0.375), pytest.approx(0.375), pytest.approx(0.75)]
    assert np.isnan(p[3])
    assert p[4] == 1.0   # 4 ranked values, not 5


# log1p never changes the order, so percentiles match a plain rank.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_percentile_matches_plain_rank():
    values = pd.Series([3, 1, 400, 2, 2])
    assert percentile(values).tolist() == values.rank(pct=True).tolist()


# --- families and weights ---

# A family is the mean of the percentiles it has; a family with none is blank.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_family_averaging_with_missing_values():
    df = pd.DataFrame({
        "hn_points": [1, 2], "hn_comments": [0, 0], "stars_d0_1": [5, np.nan],
        "commit_active_days_d2_9": [1, np.nan], "releases_d0_9": [0, np.nan],
        "outside_contributors": [0, np.nan], "outside_prs_merged": [np.nan, np.nan],
        "outside_issues": [0, np.nan], "working_forks": [0, np.nan],
        "retention": [np.nan, np.nan]})
    fam = family_scores(percentiles(df))
    # repo 1: hn_points 0.5, hn_comments 0.75 (tie), stars 1.0 (only value)
    assert fam.loc[0, "attention"] == pytest.approx((0.5 + 0.75 + 1.0) / 3)
    # repo 2 has no stars: mean of the two it has
    assert fam.loc[1, "attention"] == pytest.approx((1.0 + 0.75) / 2)
    assert np.isnan(fam.loc[1, "persistence"])
    assert np.isnan(fam.loc[0, "adoption"])


# Weights are renormalized over the families a repo has; deleted repos get 0.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_follow_through_renormalizes_weights():
    fam = pd.DataFrame({"persistence": [0.9, 0.9, np.nan, 0.5],
                        "community": [0.3, 0.3, np.nan, 0.5],
                        "adoption": [0.6, np.nan, np.nan, 0.5]})
    deleted = pd.Series([False, False, False, True])
    base = follow_through(fam, SCHEMES["base"], deleted)
    assert base[0] == pytest.approx(0.6)                 # (0.9 + 0.3 + 0.6) / 3
    assert base[1] == pytest.approx(0.6)                 # (0.9 + 0.3) / 2, adoption missing
    assert np.isnan(base[2])                              # nothing at all
    assert base[3] == 0.0                                 # deleted
    heavy = follow_through(fam, SCHEMES["persistence-heavy"], deleted)
    assert heavy[1] == pytest.approx((0.5 * 0.9 + 0.25 * 0.3) / 0.75)
    no_adopt = follow_through(fam, SCHEMES["no-adoption"], deleted)
    assert no_adopt[0] == pytest.approx(0.6)              # adoption's 0 weight ignored


# --- quadrants ---

# "High" means at or above the cutoff, so a score equal to the cutoff is high.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_quadrant_cutoffs():
    a = pd.Series([0.6, 0.6, 0.59, 0.59])
    f = pd.Series([0.6, 0.59, 0.6, 0.59])
    assert quadrants(a, f, 0.6, 0.6).tolist() == ["Genuine", "Inflated", "Underrated",
                                                  "No signal"]
    assert cutoff(pd.Series(range(11))) == pytest.approx(6.0)  # 60th percentile


# High attention also needs 10+ HN points or 20+ launch stars. Below the
# floor, low follow-through is No signal and high follow-through is Underrated.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_attention_floor():
    df = pd.DataFrame({"hn_points": [9, 10, 9, 9, 30],
                       "stars_d0_1": [19, 0, 20, np.nan, np.nan]})
    floor = attention_floor(df)
    assert floor.tolist() == [False, True, True, False, True]
    a = pd.Series([0.9] * 5)
    assert quadrants(a, pd.Series([0.1] * 5), 0.6, 0.6, floor).tolist() == [
        "No signal", "Inflated", "Inflated", "No signal", "Inflated"]
    assert quadrants(a, pd.Series([0.9] * 5), 0.6, 0.6, floor).tolist() == [
        "Underrated", "Genuine", "Genuine", "Underrated", "Genuine"]
    # the floor never raises a repo below the percentile cutoff
    assert quadrants(pd.Series([0.5]), pd.Series([0.1]), 0.6, 0.6,
                     pd.Series([True])).tolist() == ["No signal"]


# --- confidence ---

# Builds one repo row that passes every confidence check.
# Inputs: changes to apply to the row.
# Returns: a one-row DataFrame.
def row(**changes):
    r = {"status": "ok", "quadrant": "Genuine", "follow_through": 0.8, "persistence": 0.8,
         "community": 0.7, "adoption": np.nan, "dq_pulls_missing": False,
         "dq_commits_capped": False, "dq_window_capped": False, "dq_insiders_checked": False,
         "dq_owner_mismatch": False, "quadrant_stable": True,
         "stars_d0_1": 50, "hn_points": 30, **{s: 1 for s in FOLLOW_SIGNALS}}
    r.update(changes)
    return pd.DataFrame([r])


# Runs the confidence rule on one row with a cutoff of 0.5.
# Inputs: changes to apply to the passing row.
# Returns: (level, reasons).
def rate(**changes):
    level, reasons = confidence(row(**changes), 0.5)
    return level[0], reasons[0]


# Every check passes: High.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_high():
    assert rate() == ("High", "all checks pass")


# One failed check gives Medium, for each kind of check.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_one_failure_is_medium():
    level, reason = rate(dq_commits_capped=True)
    assert level == "Medium" and "insiders not checked" in reason
    assert rate(quadrant_stable=False)[0] == "Medium"
    assert rate(stars_d0_1=19, hn_points=19)[0] == "Medium"
    level, reason = rate(community=0.3)          # 2 families: both must agree
    assert level == "Medium" and "families disagree" in reason


# Capped commits pass check (a) only when the insider check ran and the
# window itself is not capped.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_capped_commits():
    assert rate(dq_commits_capped=True, dq_insiders_checked=True) == ("High", "all checks pass")
    level, reason = rate(dq_commits_capped=True, dq_insiders_checked=True,
                         dq_window_capped=True)
    assert level == "Medium" and "more than 1,000 commits in the window" in reason


# Enough data needs 20 launch stars OR 20 HN points, not both.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_enough_data_either_way():
    assert rate(stars_d0_1=5, hn_points=20)[0] == "High"
    assert rate(stars_d0_1=20, hn_points=1)[0] == "High"


# With 3 families, 2 on the label's side is enough.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_two_of_three_families_agree():
    assert rate(community=0.3, adoption=0.9)[0] == "High"
    assert rate(community=0.3, adoption=0.2)[0] == "Medium"


# Two failures, missing PR data or an owner mismatch each give Low.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_low():
    assert rate(quadrant_stable=False, stars_d0_1=1, hn_points=1)[0] == "Low"
    assert rate(dq_pulls_missing=True)[0] == "Low"
    level, reason = rate(dq_owner_mismatch=True)
    assert level == "Low" and "owner" in reason


# No signal with no follow-through at all is High, whatever else fails.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_no_signal_exception():
    quiet = {s: 0 for s in FOLLOW_SIGNALS} | {"retention": np.nan}
    level, reason = rate(quadrant="No signal", follow_through=0.3, persistence=0.3,
                         community=0.3, stars_d0_1=1, hn_points=1, dq_owner_mismatch=True,
                         quadrant_stable=False, **quiet)
    assert (level, reason) == ("High", "no follow-through activity of any kind")
    # one commit day is activity, so the exception no longer applies
    level, reason = rate(quadrant="No signal", follow_through=0.3, persistence=0.3,
                         community=0.3, stars_d0_1=1, hn_points=1,
                         **(quiet | {"commit_active_days_d2_9": 1}))
    assert (level, reason) == ("Medium", "little data (<20 launch stars and <20 HN points)")


# A deleted repo has no families; that is not held against it.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_confidence_deleted_repo():
    blanks = {s: np.nan for s in FOLLOW_SIGNALS}
    level, reason = rate(status="not_found", quadrant="Inflated", follow_through=0.0,
                         persistence=np.nan, community=np.nan, stars_d0_1=np.nan,
                         hn_points=30, **blanks)
    assert level == "High" and "famil" not in reason
    assert no_activity(row(**blanks))[0]


# --- out-of-sample helpers ---

# Spearman is the correlation of ranks; AUC is 1 when positives all score higher.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_spearman_and_auc():
    x = pd.Series([1, 2, 3, 4, np.nan])
    assert spearman(x, pd.Series([10, 20, 30, 400, 5])) == pytest.approx(1.0)
    assert spearman(x, pd.Series([4, 3, 2, 1, 0])) == pytest.approx(-1.0)
    positive = pd.Series([False, False, True, True, True])
    assert auc(x, positive) == pytest.approx(1.0)
    assert auc(pd.Series([1, 1, 1, 1]), pd.Series([True, False, True, False])) == 0.5
