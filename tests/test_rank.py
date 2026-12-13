"""Tests for src/rank.py: overrides, ordering, the fact check, template rationales,
automated maintenance in the packet, and --cache-only.

Inputs:  none. All test data is written in this file; no files are read
         except a temporary overrides file.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from rank import (AUTOMATED_NOTE, MODEL, apply_overrides, build_packet, check_caveats,
                  check_numbers, count_sentences, load_overrides, numbers_in, packet_note,
                  rank_repos, run_rationales, template_rationale, validate, write_markdown)


# Two repos with computed labels.
# Inputs: none.
# Returns: a DataFrame.
def labels():
    return pd.DataFrame({"repo_key": ["a/one", "b/two"],
                         "computed_quadrant": ["No signal", "Underrated"],
                         "computed_confidence": ["Low", "High"]})


# Builds an overrides table.
# Inputs: rows, lists of (repo, field, old_value, new_value, reason).
# Returns: a DataFrame.
def overrides(*rows):
    return pd.DataFrame(rows, columns=["repo", "field", "old_value", "new_value", "reason"])


# A full repo row, as build_packet and template_rationale expect it.
# Inputs: changes, values to replace.
# Returns: a dict.
def repo_row(**changes):
    row = {"repo_key": "a/one", "status": "ok", "final_quadrant": "Underrated",
           "final_confidence": "Medium", "override_reason": "",
           "confidence_reasons": "little data (<20 launch stars and <20 HN points)",
           "flags": np.nan, "attention": 0.4132, "follow_through": 0.7051,
           "hn_points": 4, "hn_comments": 2.0, "stars_d0_1": 6.0, "stars_d2_9": 3.0,
           "commit_active_days_d2_9": 5.0, "releases_d0_9": 2.0, "outside_contributors": 1.0,
           "outside_prs_merged": 0.0, "outside_issues": 3.0, "forks_d0_9": 1.0,
           "working_forks": 0.0, "org_owned": False, "description": "A Python 3 tool.",
           "novelty": "incremental", "novelty_reason": "Known idea.", "crowded_space": True,
           "n_comments_other_total": 1.0, "n_tried_it": 1.0, "n_wants_to_use": 0.0,
           "n_skeptical": 0.0, "n_question": 0.0, "n_alternative": 0.0, "n_other": 0.0,
           "n_author_reply": 1.0}
    row.update(changes)
    return row


# --- overrides ---

# No overrides: final = computed and no reason.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_no_overrides_keeps_computed():
    out = apply_overrides(labels(), overrides())
    assert out["final_quadrant"].tolist() == ["No signal", "Underrated"]
    assert out["final_confidence"].tolist() == ["Low", "High"]
    assert out["override_reason"].tolist() == ["", ""]


# An override changes the final value, keeps the computed one and records why.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_override_applied():
    out = apply_overrides(labels(), overrides(
        ("a/one", "quadrant", "No signal", "Underrated", "real use in comments"),
        ("a/one", "confidence", "Low", "Medium", "checked by hand")))
    assert out.loc[0, "computed_quadrant"] == "No signal"
    assert out.loc[0, "final_quadrant"] == "Underrated"
    assert out.loc[0, "final_confidence"] == "Medium"
    assert out.loc[0, "override_reason"] == ("quadrant No signal -> Underrated: real use in "
                                             "comments; confidence Low -> Medium: checked by hand")
    assert out.loc[1, "final_quadrant"] == "Underrated"   # untouched


# An old_value that no longer matches the computed value stops the run.
# Inputs: none.
# Returns: nothing; fails if no error is raised.
def test_override_mismatch_fails():
    with pytest.raises(ValueError, match="does not match"):
        apply_overrides(labels(), overrides(
            ("b/two", "quadrant", "Genuine", "Inflated", "stale")))


# Unknown repos, unknown fields, bad values, blank reasons and repeats all fail.
# Inputs: none.
# Returns: nothing; fails if any of them passes.
@pytest.mark.parametrize("row, message", [
    (("x/none", "quadrant", "No signal", "Genuine", "r"), "unknown repo"),
    (("a/one", "attention", "No signal", "Genuine", "r"), "field"),
    (("a/one", "quadrant", "No signal", "Great", "r"), "new_value"),
    (("a/one", "quadrant", "No signal", "Genuine", ""), "no reason"),
])
def test_override_bad_rows_fail(row, message):
    with pytest.raises(ValueError, match=message):
        apply_overrides(labels(), overrides(row))


# The same repo and field twice is an error.
# Inputs: none.
# Returns: nothing; fails if no error is raised.
def test_override_repeat_fails():
    row = ("a/one", "quadrant", "No signal", "Genuine", "r")
    with pytest.raises(ValueError, match="more than one"):
        apply_overrides(labels(), overrides(row, row))


# A header-only overrides file loads as an empty table.
# Inputs: tmp_path, a pytest temporary folder.
# Returns: nothing; fails if the result is wrong.
def test_load_empty_overrides(tmp_path):
    path = tmp_path / "overrides.csv"
    path.write_text("repo,field,old_value,new_value,reason\n")
    assert len(load_overrides(path)) == 0


# --- ordering ---

# Quadrant order first, then follow-through, attention and name.
# Inputs: none.
# Returns: nothing; fails if the order is wrong.
def test_rank_order():
    df = pd.DataFrame({
        "repo_key": ["n/1", "i/1", "u/1", "g/1", "u/2", "u/3", "u/4"],
        "final_quadrant": ["No signal", "Inflated", "Underrated", "Genuine", "Underrated",
                           "Underrated", "Underrated"],
        "follow_through": [0.9, 0.3, 0.6, 0.5, 0.8, 0.6, 0.6],
        "attention": [0.9, 0.9, 0.2, 0.9, 0.1, 0.3, 0.2],
    })
    ranked = rank_repos(df)
    # u/3 beats u/1 and u/4 on attention; u/1 beats u/4 on name.
    assert ranked["repo_key"].tolist() == ["g/1", "u/2", "u/3", "u/1", "u/4", "i/1", "n/1"]
    assert ranked["rank"].tolist() == [1, 2, 3, 4, 5, 6, 7]


# A quadrant name that isn't one of the four stops the ranking.
# Inputs: none.
# Returns: nothing; fails if no error is raised.
def test_rank_unknown_quadrant_fails():
    df = pd.DataFrame({"repo_key": ["a/1"], "final_quadrant": ["Great"],
                       "follow_through": [0.5], "attention": [0.5]})
    with pytest.raises(ValueError):
        rank_repos(df)


# --- fact check ---

# The numbers (as written) that fail the number check.
# Inputs: text; packet.
# Returns: a list of text.
def bad_numbers(text, packet):
    return [problem.split()[0] for problem in check_numbers(text, packet)]


# Digits, thousands separators, decimals and number words are all found.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_numbers_in():
    found = [v for _, v in numbers_in("1,234 stars, 0.71 score, three issues, one of them")]
    assert found == [1234.0, 0.71, 3.0]


# Numbers copied from the right fields pass, and so do thresholds taken from
# the packet's text values.
# Inputs: none.
# Returns: nothing; fails if the check rejects them.
def test_number_check_passes():
    packet = build_packet(repo_row())
    text = ("Underrated: 4 HN points but commits on 5 days, 1 outside contributor and "
            "3 outside issues; follow-through 0.71, fewer than 20 launch stars.")
    assert check_numbers(text, packet) == []


# Numbers that are not in the packet (sums, percentages, rounding, words) are caught.
# Inputs: none.
# Returns: nothing; fails if the check misses one.
def test_number_check_catches_new_numbers():
    packet = build_packet(repo_row())
    assert bad_numbers("It got 11 stars in total.", packet) == ["11"]     # 6 + 3 + 2
    assert bad_numbers("50% of comments were positive.", packet) == ["50"]
    assert bad_numbers("Follow-through of 0.7.", packet) == ["0.7"]       # packet has 0.71
    assert bad_numbers("It has seven releases.", packet) == ["seven"]


# A number must equal the field its words name, even if it is in the packet
# under another field.
# Inputs: none.
# Returns: nothing; fails if the check misses one.
def test_number_check_is_field_aware():
    packet = build_packet(repo_row())    # 4 points, 6 launch stars, 3 tail stars, 5 commit days
    assert bad_numbers("6 HN points and 4 launch stars.", packet) == ["6", "4"]
    assert bad_numbers("4 HN points and 6 stars at launch, then 3 more stars later.", packet) == []
    assert bad_numbers("9 stars in the 10-day window.", packet) == []     # window stars
    assert bad_numbers("3 outside contributors.", packet) == ["3"]        # 3 is outside issues
    assert bad_numbers("1 commenter who tried it, 0 skeptical commenters.", packet) == []
    assert bad_numbers("2 commenters who tried it.", packet) == ["2"]     # 2 is releases
    assert bad_numbers("2 comments and 1 author reply.", packet) == []
    assert bad_numbers("Follow-through: 5 commit days.", packet) == []   # words after win
    assert bad_numbers("Attention 0.41 but follow-through 0.71.", packet) == []
    assert bad_numbers("Attention 0.71.", packet) == ["0.71"]
    # thresholds and numbers next to no known field only have to be in the packet
    assert bad_numbers("Under 20 HN points; a Python 3 tool.", packet) == []
    assert bad_numbers("20+ launch stars", packet) == []


# A non-High label must state one of the code's reasons and no other;
# releases must be mentioned at 5 or more.
# Inputs: none.
# Returns: nothing; fails if a problem is missed or a good text is rejected.
def test_check_caveats():
    packet = build_packet(repo_row())      # Medium, little data, 2 releases
    assert check_caveats("Strong follow-through, but little data.", packet) == []
    assert "does not state" in check_caveats("Strong follow-through.", packet)[0]
    problems = check_caveats("Little data, and commit data is capped.", packet)
    assert problems == ["states a confidence caveat the code did not give: data incomplete"]
    high = build_packet(repo_row(final_confidence="High", confidence_reasons="all checks pass"))
    assert check_caveats("Strong follow-through.", high) == []
    assert check_caveats("Strong, but little data.", high) != []
    many = build_packet(repo_row(releases_d0_9=5.0))
    assert check_caveats("Little data; 5 commit days.", many) == ["does not mention the 5 releases"]
    assert check_caveats("Little data; 5 releases.", many) == []


# The packet rounds scores to 2 decimals and turns whole floats into ints.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_packet_values():
    packet = build_packet(repo_row(outside_prs_merged=np.nan))
    assert packet["follow_through"] == 0.71
    assert packet["launch_stars"] == 6 and isinstance(packet["launch_stars"], int)
    assert packet["window_stars"] == 9
    assert packet["outside_prs_merged"] is None
    assert packet["flags"] == "none"
    assert packet["confidence_caveats"] == "little data"
    assert "override_reason" not in packet


# validate reports fact-check problems (numbers, caveat), too many
# sentences and a long reason.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate():
    packet = build_packet(repo_row())
    good = {"rationale": "Commits on 5 days. Only 4 HN points, so little data.",
            "text_vs_numbers": "consistent", "text_vs_numbers_reason": "Little text."}
    assert validate(good, packet) == ([], [])
    bad = {"rationale": "It has 8 stars. One. Two.", "text_vs_numbers": "consistent",
           "text_vs_numbers_reason": " ".join(["word"] * 21)}
    facts, problems = validate(bad, packet)
    assert len(facts) == 2 and facts[0].startswith("8 ")
    assert "does not state the confidence reason" in facts[1]
    assert len(problems) == 4


# Decimals don't count as sentence ends.
# Inputs: none.
# Returns: nothing; fails if the count is wrong.
def test_count_sentences():
    assert count_sentences("Score 0.71 is high. It has 5 commit days.") == 2
    assert count_sentences("No full stop") == 1


# --- template rationales ---

# A screened-out repo with no activity: the short form.
# Inputs: none.
# Returns: nothing; fails if the text is wrong.
def test_template_no_activity():
    row = repo_row(final_quadrant="No signal", hn_points=2, stars_d0_1=1.0, stars_d2_9=0.0,
                   commit_active_days_d2_9=0.0, releases_d0_9=0.0, outside_contributors=0.0,
                   outside_prs_merged=np.nan, outside_issues=0.0, working_forks=np.nan)
    assert template_rationale(row) == ("No signal: 2 HN points, 1 star in 10 days, no commits "
                                       "or outside activity after launch.")


# A deleted repo says so and only uses HN numbers.
# Inputs: none.
# Returns: nothing; fails if the text is wrong.
def test_template_deleted():
    row = repo_row(final_quadrant="No signal", status="not_found", hn_points=1,
                   stars_d0_1=np.nan, stars_d2_9=np.nan)
    assert template_rationale(row) == ("No signal: repo deleted or private, so no GitHub "
                                       "data; 1 HN point at launch.")


# A repo with activity lists only the non-zero activity, and every number in
# the template passes the number check (it is the fallback for LLM rationales).
# Inputs: none.
# Returns: nothing; fails if the text is wrong or a number is not in the packet.
def test_template_with_activity_passes_number_check():
    row = repo_row()
    text = template_rationale(row)
    assert text == ("Underrated: 4 HN points and 6 launch stars, then 3 more stars in the rest "
                    "of the 10 days; commits on 5 days after launch, 2 releases, "
                    "1 outside contributor, 3 outside issues.")
    assert check_numbers(text, build_packet(row)) == []


# --- RANKING.md ---

# The Automated column says "yes" only when automated_maintenance is True;
# a deleted repo's blank value shows as blank.
# Inputs: tmp_path, a pytest temporary folder.
# Returns: nothing; fails if a cell is wrong.
def test_markdown_automated_column(tmp_path):
    rows = [repo_row(repo_key=key, automated_maintenance=value, rank=i + 1, deleted=False,
                     screened=False, rationale="Text.", github_url="u", hn_url="h")
            for i, (key, value) in enumerate([("a/yes", True), ("b/no", False),
                                               ("c/gone", np.nan)])]
    path = tmp_path / "RANKING.md"
    write_markdown(pd.DataFrame(rows), path)
    lines = path.read_text().splitlines()
    header = [c.strip() for c in next(l for l in lines if l.startswith("| Rank")).split("|")]
    column = header.index("Automated")
    cells = {key: [c.strip() for c in next(l for l in lines if f"[{key}]" in l).split("|")][column]
             for key in ["a/yes", "b/no", "c/gone"]}
    assert cells == {"a/yes": "yes", "b/no": "", "c/gone": ""}


# --- automated maintenance ---

# The two fields and the note are added only for an automated-maintenance
# repo, so every other packet (and its cached rationale) is unchanged.
# Inputs: none.
# Returns: nothing; fails if the packet or note is wrong.
def test_packet_automated_maintenance_only_when_true():
    plain = build_packet(repo_row(automated_maintenance=False, bot_commit_days_d2_9=0.0))
    assert plain == build_packet(repo_row())
    assert "automated_maintenance" not in plain and packet_note(plain) == ""
    packet = build_packet(repo_row(automated_maintenance=True, bot_commit_days_d2_9=1.0))
    assert packet["automated_maintenance"] is True and packet["bot_commit_days_d2_9"] == 1
    assert packet_note(packet) == AUTOMATED_NOTE


# "N bot commit days" is checked against bot_commit_days_d2_9, not commit days.
# Inputs: none.
# Returns: nothing; fails if the check is wrong.
def test_bot_commit_days_fact_check():
    packet = build_packet(repo_row(automated_maintenance=True, bot_commit_days_d2_9=1.0,
                                   commit_active_days_d2_9=0.0))
    assert check_numbers("0 commit days from people and 1 bot commit day.", packet) == []
    assert check_numbers("Only 8 days of bot commits.", packet)


# The template says that only bots committed, for a repo with no other activity.
# Inputs: none.
# Returns: nothing; fails if the text is wrong or a number is not in the packet.
def test_template_automated_maintenance():
    row = repo_row(final_quadrant="No signal", commit_active_days_d2_9=0.0, releases_d0_9=0.0,
                   outside_contributors=0.0, outside_issues=0.0, working_forks=0.0,
                   automated_maintenance=True, bot_commit_days_d2_9=8.0)
    text = template_rationale(row)
    assert text.endswith("no commits by people or outside activity after launch, "
                         "only 8 bot commit days.")
    assert check_numbers(text, build_packet(row)) == []


# --- --cache-only ---

# With cache_only, a cached rationale with the same packet and note comes back
# without any client; a changed packet or a missing note stops the run.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_run_rationales_cache_only():
    prompt = ("system", "retry", "hash1")
    row = repo_row()
    record = {"repo_key": "a/one", "packet": build_packet(row)}
    cache = {f"a/one|hash1|{MODEL}": record}
    done, new = run_rationales(None, prompt, [row], cache, cache_only=True)
    assert done == {"a/one": record} and new == []
    with pytest.raises(SystemExit):
        run_rationales(None, prompt, [repo_row(hn_points=5)], cache, cache_only=True)
    automated = repo_row(automated_maintenance=True, bot_commit_days_d2_9=1.0)
    cache[f"a/one|hash1|{MODEL}"] = {"repo_key": "a/one", "packet": build_packet(automated)}
    with pytest.raises(SystemExit):   # cached before the note existed
        run_rationales(None, prompt, [automated], cache, cache_only=True)
