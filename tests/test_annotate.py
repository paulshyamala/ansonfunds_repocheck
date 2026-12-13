"""Tests for src/annotate.py and src/agreement.py: author replies, counts,
id coverage, the quote check, README cleaning, validation, reply context,
description-only answers, the hand-check refresh, README paths and
--cache-only.

Inputs:  none. All test data is written in this file (or in a temporary
         folder); no API is called.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import annotate
from agreement import agreement, cohen_kappa
from annotate import (INSUFFICIENT, NO_DESCRIPTION, ancestor_chain, annotation_row,
                      build_user_message, cache_key, cap_comments, check_ids, clean_readme,
                      count_labels, handcheck_sample, label_changes, load_comments, load_readme,
                      quote_in_readme, refresh_handcheck, run_batch, split_comments, validate,
                      validate_description)


# Builds one comment row like flatten_hn_tree returns.
# Inputs: comment_id; author; created_at; text; parent_id.
# Returns: a row dict.
def comment(comment_id, author, created_at="2026-11-23T01:00:00Z", text="hi", parent_id=1):
    return {"hn_id": 1, "comment_id": comment_id, "parent_id": parent_id, "depth": 1,
            "author": author, "created_at": created_at, "text": text}


# Builds a valid answer for the given comment ids.
# Inputs: ids; description; quote.
# Returns: an answer dict.
def answer(ids, description="A tool that formats code.", quote="It formats code fast."):
    return {"description": description, "evidence_quote": quote, "problem": "Messy code.",
            "category": "dev-tool", "novelty": "incremental", "novelty_reason": "Known idea.",
            "crowded_space": True, "readme_quality": "adequate",
            "comment_labels": [{"comment_id": i, "label": "other"} for i in ids]}


# --- author-reply detection ---

# A comment by the post author is an author reply; others are kept.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_author_replies_are_split_out():
    rows = [comment(10, "alice"), comment(11, "bob"), comment(12, "alice"), comment(13, "carol")]
    others, n_author, author_ids = split_comments(rows, {"alice"})
    assert n_author == 2
    assert author_ids == {10, 12}
    assert [r["comment_id"] for r in others] == [11, 13]


# On a repeat post, a reply by either post author counts as an author reply.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_author_of_any_post_counts():
    rows = [comment(10, "alice"), comment(11, "alice2"), comment(12, "bob")]
    _, n_author, _ = split_comments(rows, {"alice", "alice2"})
    assert n_author == 2


# Matching is exact: a similar name is not the author.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_author_match_is_exact():
    _, n_author, _ = split_comments([comment(10, "Alice"), comment(11, "alice_")], {"alice"})
    assert n_author == 0


# Deleted and dead comments are dropped and never count as author replies.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_deleted_and_dead_dropped():
    rows = [comment(10, None, text=""), comment(11, "alice", text="[dead]"),
            comment(12, "bob", text="[flagged]"), comment(13, "carol")]
    others, n_author, _ = split_comments(rows, {"alice"})
    assert n_author == 0
    assert [r["comment_id"] for r in others] == [13]


# Other comments come back earliest first, and the cap keeps the earliest.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_sorted_and_capped_earliest_first():
    rows = [comment(i, f"u{i}", created_at=f"2026-11-23T0{9 - i}:00:00Z") for i in range(5)]
    others, _, _ = split_comments(rows, set())
    assert [r["comment_id"] for r in others] == [4, 3, 2, 1, 0]
    kept, hit = cap_comments(others, cap=3)
    assert [r["comment_id"] for r in kept] == [4, 3, 2] and hit
    kept, hit = cap_comments(others, cap=5)
    assert len(kept) == 5 and not hit


# --- count logic ---

# Each label is counted, author replies come from code, shares use labelled comments.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_count_labels():
    labels = [{"comment_id": 1, "label": "tried_it"}, {"comment_id": 2, "label": "skeptical"},
              {"comment_id": 3, "label": "skeptical"}, {"comment_id": 4, "label": "question"},
              {"comment_id": 5, "label": "alternative_mentioned"},
              {"comment_id": 6, "label": "wants_to_use"}, {"comment_id": 7, "label": "other"},
              {"comment_id": 8, "label": "other"}]
    c = count_labels(labels, n_author_reply=3)
    assert (c["n_tried_it"], c["n_wants_to_use"], c["n_skeptical"], c["n_question"],
            c["n_alternative"], c["n_other"], c["n_author_reply"]) == (1, 1, 2, 1, 1, 2, 3)
    assert c["skeptical_share"] == pytest.approx(2 / 8)
    assert c["tried_share"] == pytest.approx(1 / 8)


# No labelled comments: all counts zero and shares blank, not zero.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_count_labels_empty():
    c = count_labels([], n_author_reply=2)
    assert c["n_tried_it"] == 0 and c["n_author_reply"] == 2
    assert c["skeptical_share"] is None and c["tried_share"] is None


# --- id coverage ---

# Every id once and nothing else: no problems.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_ids_complete():
    assert check_ids([1, 2, 3], [{"comment_id": i, "label": "other"} for i in [3, 1, 2]]) == []


# Missing, extra and repeated ids are each reported.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_ids_missing_extra_repeated():
    labels = [{"comment_id": i, "label": "other"} for i in [1, 1, 4]]
    problems = check_ids([1, 2, 3], labels)
    assert any("missing" in p and "[2, 3]" in p for p in problems)
    assert any("not sent" in p and "[4]" in p for p in problems)
    assert any("more than once" in p and "[1]" in p for p in problems)


# --- quote check ---

# A quote matches across whitespace differences (line breaks, double spaces).
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_quote_whitespace_normalised():
    readme = "# Tool\n\nIt formats\ncode   fast.\n"
    assert quote_in_readme("It formats code fast.", readme)
    assert quote_in_readme("  It formats code\tfast. ", readme)


# Any changed word, an empty quote or a paraphrase fails.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_quote_must_be_verbatim():
    readme = "It formats code fast."
    assert not quote_in_readme("It formats code quickly.", readme)
    assert not quote_in_readme("it formats code fast.", readme)   # case matters
    assert not quote_in_readme("", readme)


# --- README cleaning ---

# Badges, images, HTML comments and tags go; text and code stay.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_clean_readme():
    raw = ('<p align="center"><img src="logo.png"></p>\n'
           '[![CI](https://x/badge.svg)](https://x)  ![shot](a.png)\n'
           '<!-- hidden -->\n# My Tool\n\nIt formats code &amp; docs.<br>Fast.\n\n\n\n```\nrun\n```')
    cleaned = clean_readme(raw)
    assert "badge" not in cleaned and "logo.png" not in cleaned and "hidden" not in cleaned
    assert "<" not in cleaned
    assert "It formats code & docs.\nFast." in cleaned
    assert "\n\n\n" not in cleaned and "```\nrun\n```" in cleaned


# --- validation ---

# A good answer has no problems and a verified quote.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate_good_answer():
    fatal, soft, quote_ok, words_ok = validate(answer([1, 2]), [1, 2], "It formats code fast.")
    assert (fatal, soft, quote_ok, words_ok) == ([], [], True, True)


# A missing id is fatal; a bad quote and a long description are soft.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate_problems():
    a = answer([1], description=" ".join(["word"] * 26), quote="Not in the README.")
    fatal, soft, quote_ok, words_ok = validate(a, [1, 2], "It formats code fast.")
    assert len(fatal) == 1 and "missing" in fatal[0]
    assert quote_ok is False and words_ok is False and len(soft) == 2


# A bad enum is fatal.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate_bad_enum():
    a = answer([1])
    a["category"] = "web"
    fatal, _, _, _ = validate(a, [1], "It formats code fast.")
    assert fatal and "category" in fatal[0]


# With an empty README the description must be "insufficient README";
# then there is no quote to check.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate_empty_readme():
    fatal, _, _, _ = validate(answer([]), [], "")
    assert fatal and INSUFFICIENT in fatal[0]
    fatal, soft, quote_ok, _ = validate(answer([], description=INSUFFICIENT, quote=""), [], "")
    assert fatal == [] and soft == [] and quote_ok is None


# --- hand-check sample and agreement ---

# 20 comments at most 2 per repo, the same every time with the same seed.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_handcheck_sample():
    records = [{"repo_key": f"o/r{r}",
                "annotation": {"comment_labels": [{"comment_id": r * 100 + i, "label": "other"}
                                                  for i in range(5)]},
                "comment_texts": {str(r * 100 + i): "t" for i in range(5)}}
               for r in range(15)]
    sheet, hidden = handcheck_sample(records)
    assert len(sheet) == 20 and len(hidden) == 20
    assert pd.Series([s["repo"] for s in sheet]).value_counts().max() <= 2
    assert "llm_label" not in sheet[0] and all(s["human_label"] == "" for s in sheet)
    assert handcheck_sample(records)[0] == sheet


# Agreement and kappa on a small known table.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_agreement_and_kappa():
    both = pd.DataFrame({"human_label": ["tried_it", "tried_it", "other", "other"],
                         "llm_label": ["tried_it", "other", "other", "other"]})
    assert agreement(both) == 0.75
    # observed 0.75, expected 0.5*0.25 + 0.5*0.75 = 0.5, kappa = 0.5
    assert cohen_kappa(both) == pytest.approx(0.5)


# --- reply context (prompt v2) ---

# The chain runs from the top of the thread down to the direct parent; the
# post author is marked and deleted ancestors are shown as "[deleted]".
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_ancestor_chain():
    rows = [comment(10, "alice", text="top", parent_id=1),
            comment(11, None, text="", parent_id=10),
            comment(12, "bob", text="<p>mid", parent_id=11),
            comment(13, "carol", text="leaf", parent_id=12)]
    by_id = {r["comment_id"]: r for r in rows}
    chain = ancestor_chain(rows[3], by_id, {"alice"})
    assert [a["comment_id"] for a in chain] == [10, 11, 12]
    assert [a["by"] for a in chain] == ["post author", "commenter", "commenter"]
    assert [a["text"] for a in chain] == ["top", "[deleted]", "mid"]
    assert ancestor_chain(rows[0], by_id, {"alice"}) == []   # direct reply to the post


# Each comment carries its context, marked as context only and cut to 500
# characters per ancestor, before its own text.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_build_user_message_context():
    c = comment(13, "carol", text="leaf text", parent_id=12)
    c.update(reply_to="12", post_title="Show HN: Tool",
             ancestors=[{"comment_id": 12, "by": "commenter", "text": "x" * 600}])
    message = build_user_message("Show HN: Tool", "readme", [c])
    block = message[message.index('<comment id="13"'):]
    assert "<context_only>\n<post_title>Show HN: Tool</post_title>" in block
    assert f'<ancestor id="12" by="commenter">{"x" * 500}</ancestor>' in block
    assert "x" * 501 not in block
    assert block.index("</context_only>") < block.index("<text>\nleaf text\n</text>")


# --- description-only answers ---

# Same rules as the full answer: word limit, verbatim quote, schema.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_validate_description():
    readme = "It formats code fast."
    good = {"description": "A code formatter.", "evidence_quote": "It formats code fast."}
    assert validate_description(good, readme) == ([], [], True, True)
    long = {"description": " ".join(["word"] * 26), "evidence_quote": "Not there."}
    fatal, soft, quote_ok, words_ok = validate_description(long, readme)
    assert fatal == [] and len(soft) == 2 and quote_ok is False and words_ok is False
    assert validate_description({"description": "x"}, readme)[0]
    assert validate_description({"description": INSUFFICIENT, "evidence_quote": ""},
                                "") == ([], [], None, True)


# Screened-out repos: GitHub description (the github_description column),
# else README-LLM, else a fixed text.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_annotation_row_description_sources():
    score_row = {"repo_key": "nobody/none", "quadrant": "No signal", "screened": True}
    row = annotation_row(score_row, None, 0)
    assert (row["description_source"], row["description"]) == ("none", NO_DESCRIPTION)
    described = {"description": "A tool.", "evidence_quote": "A tool.", "quote_verified": True,
                 "word_limits_ok": True, "served_model": "m"}
    row = annotation_row(score_row, None, 0, described)
    assert (row["description_source"], row["description"]) == ("readme-llm", "A tool.")
    row = annotation_row(score_row, None, 0, described, "From GitHub.")
    assert (row["description_source"], row["description"]) == ("github", "From GitHub.")


# --- README paths and --cache-only ---

# The README is read from readme_path; a blank path means no README, and a
# path whose file is missing stops the run (nothing is fetched).
# Inputs: tmp_path and monkeypatch, from pytest.
# Returns: nothing; fails if the result is wrong.
def test_load_readme_from_path(tmp_path, monkeypatch):
    monkeypatch.setattr(annotate, "ROOT", tmp_path)
    (tmp_path / "data" / "raw" / "readmes").mkdir(parents=True)
    (tmp_path / "data" / "raw" / "readmes" / "a__b.md").write_text("# Hello")
    assert load_readme("data/raw/readmes/a__b.md") == ("# Hello", "ok")
    assert load_readme("") == ("", "missing")
    with pytest.raises(SystemExit):
        load_readme("data/raw/readmes/c__d.md")


# With cache_only, cached repos come back without any client, and a repo
# missing from the cache stops the run before any call.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_run_batch_cache_only():
    prompt = ("system", "retry", "hash1")
    record = {"repo_key": "a/b"}
    cache = {cache_key("a/b", "hash1"): record}
    assert run_batch(None, prompt, [{"key": "a/b"}], cache, cache_only=True) == {"a/b": record}
    with pytest.raises(SystemExit):
        run_batch(None, prompt, [{"key": "a/b"}, {"key": "c/d"}], cache, cache_only=True)


# With cache_only, an HN item that is not saved stops the run instead of
# being fetched.
# Inputs: tmp_path and monkeypatch, from pytest.
# Returns: nothing; fails if the result is wrong or a fetch is tried.
def test_load_comments_cache_only_never_fetches(tmp_path, monkeypatch):
    monkeypatch.setattr(annotate, "HN_ITEMS", tmp_path)

    def no_fetch(hn_id, refresh):
        raise AssertionError("fetched an HN item")

    monkeypatch.setattr(annotate, "fetch_hn_item", no_fetch)
    with pytest.raises(SystemExit):
        load_comments(["123"], cache_only=True)


# --- hand-check refresh and label comparison ---

# The same comments keep their human labels; parent text, thread link and
# the current LLM labels are added.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_refresh_handcheck_keeps_human_labels():
    sheet = pd.DataFrame({"comment_id": [5, 6], "repo": ["o/r", "o/r"], "hn_link": ["a", "b"],
                          "comment_text": ["t5", "t6"], "human_label": ["skeptical", ""]})
    records = [{"annotation": {"comment_labels": [{"comment_id": 5, "label": "other"},
                                                  {"comment_id": 6, "label": "question"},
                                                  {"comment_id": 7, "label": "other"}]}}]
    new, hidden = refresh_handcheck(sheet, records, {5: "[post] Show HN: x", 6: "parent"})
    assert new["human_label"].tolist() == ["skeptical", ""]
    assert new["parent_text"].tolist() == ["[post] Show HN: x", "parent"]
    assert new["context_link"][0] == "https://news.ycombinator.com/context?id=5"
    assert hidden.to_dict("list") == {"comment_id": [5, 6], "llm_label": ["other", "question"]}
    with pytest.raises(ValueError):
        refresh_handcheck(sheet, records, {5: "p"})   # no parent for 6


# The comparison counts each comment once, by old and new label.
# Inputs: none.
# Returns: nothing; fails if the result is wrong.
def test_label_changes():
    old = [{"annotation": {"comment_labels": [{"comment_id": 1, "label": "skeptical"},
                                              {"comment_id": 2, "label": "other"}]}}]
    new = [{"annotation": {"comment_labels": [{"comment_id": 1, "label": "other"},
                                              {"comment_id": 2, "label": "other"}]}}]
    table = label_changes(old, new)
    assert table.loc["skeptical", "other"] == 1 and table.loc["total", "total"] == 2
