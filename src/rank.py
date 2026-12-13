"""Step 10 of 10: ranked assessment of all 349 repos.

Inputs:  data/processed/ scores.csv, signals.csv, annotations.csv,
         llm_annotations.json (comment texts, for the memo packet),
         stars_daily.csv, repos_dedup.csv (HN post ids), github_repos.csv
         (current repo names), data/overrides.csv, prompts/rationale_v2*.txt
         and ANTHROPIC_API_KEY from .env.
Outputs: output/ranking.csv (every column), output/RANKING.md (one table),
         output/quadrant_scatter.png and output/star_curves.png (drawn here,
         after the overrides, by score.draw_charts, so they show final labels),
         data/processed/llm_rationales.json (cache of every LLM result),
         and a printed summary with the review packet.

Run: python src/rank.py               (all 231 reviewed repos, then the outputs)
     python src/rank.py --limit 5     (only the first 5 reviewed repos, printed;
                                       no outputs written)
     python src/rank.py --cache-only  (no API calls: every rationale must be
                                       in the cache with an unchanged packet,
                                       else the run stops)

Method
- Scores and labels come from score.py and are not changed here. The LLM
  fields from annotate.py (novelty, comment labels) are evidence for the
  rationale only; they are not scored.
- Overrides: every row of data/overrides.csv is applied on every run. A row
  whose old_value is not the current computed value stops the run, so an
  override can never silently outlive the number it was written against.
- Order: final quadrant (Genuine, Underrated, Inflated, No signal), then
  follow_through descending, attention descending, repo name.
- Rationale: the 231 reviewed repos get an LLM rationale drafted from an
  evidence packet built by code, then checked by code (fact check):
  each number must equal the packet field named by the words next to it
  ("12 HN points" must be hn_points); a number next to no known field must
  at least appear in the packet; a confidence caveat it states must be one
  of the code's confidence reasons, and a non-High label must state one;
  releases must be mentioned when there are 5 or more. On a failure, one
  retry, then the code template (fact_check_failed). The 118 screened-out
  repos get the code template.
- The LLM also says whether the text evidence (description, comment labels)
  is consistent with the label or contradicts it. This is a review flag
  only; it changes no label.
- Automated maintenance: when only bots committed on days 2-9, the packet
  also holds automated_maintenance and bot_commit_days_d2_9, and a note after
  the packet (AUTOMATED_NOTE) asks the LLM to state the bot refresh. Other
  packets and the system prompt are unchanged, so their cached rationales
  stay valid. The template says the same in code.
- API setup as in annotate.py: structured output, no temperature (Sonnet 5.5
  rejects it, so reproducibility comes from the cache), server-side refusal
  fallback, 8 workers with backoff. Cache key = repo + prompt hash + model;
  a cached record is reused only if its packet is unchanged.
"""
import argparse
import hashlib
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from annotate import (EFFORT, MAX_TOKENS, MODEL, WORKERS, call_with_backoff, usage_of)
from annotate import cache_key as annotate_cache_key
from annotate import load_prompt as annotate_prompt
from score import draw_charts, stars_by_day

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
OUTPUT = ROOT / "output"
OVERRIDES_FILE = ROOT / "data" / "overrides.csv"
PROMPT_FILE = ROOT / "prompts" / "rationale_v2.txt"
RETRY_FILE = ROOT / "prompts" / "rationale_v2_retry.txt"
CACHE_FILE = PROCESSED / "llm_rationales.json"
ANNOTATE_CACHE = PROCESSED / "llm_annotations.json"

QUADRANT_ORDER = ["Genuine", "Underrated", "Inflated", "No signal"]
CONFIDENCES = ["High", "Medium", "Low"]
OVERRIDE_FIELDS = ["quadrant", "confidence"]
OVERRIDE_COLUMNS = ["repo", "field", "old_value", "new_value", "reason"]
WINDOW_DAYS = 10
REASON_MAX_WORDS = 20
RELEASES_MUST_MENTION = 5   # a rationale must mention releases at or above this many
RATIONALE_MAX_SENTENCES = 2
RATIONALE_MAX_WORDS = 45
VERDICTS = ["consistent", "contradicts"]
MEMO_REPOS = ["hatchet-dev/brickie", "ruairidhflint/news-blocklist", "petabyt/clanker-rkqemu"]
MEMO_PICK = "petabyt/clanker-rkqemu"   # the memo's most misleading launch (third star curve)
FLAGGED_REPOS = ["andreabuttarelli/feega", "cerulion-inc/cerulion", "rxliuli/sim-drop",
                 "pierridotite/mobile-agent-testers", "sao-coding/locus", "icons8/hub",
                 "maximhq/bifrost"]
NOVEL_AND_CROWDED = ["clockoli/clockoli"]
ACTIVITY = ["commit_active_days_d2_9", "releases_d0_9", "outside_contributors",
            "outside_prs_merged", "outside_issues", "working_forks"]

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
NUMBER_WORDS = {w: i for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
     "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
     "eighteen", "nineteen", "twenty"]) if w != "one"}   # "one" is too often not a count
ANY_NUMBER = re.compile(NUMBER.pattern + r"|\b(?:" + "|".join(NUMBER_WORDS) + r")\b",
                        re.IGNORECASE)

# The words after a number say which packet field it is. Checked in order;
# the first pattern that matches right after the number decides the fields
# the number may equal. Comment labels come first, so "2 commenters who
# tried it" is read as tried_it, not as a comment count.
COMMENTERS = r"(?:commenters?|comments?|people|users?)?\s*(?:who |that )?"
FIELD_WORDS = [
    (COMMENTERS + r"(?:says? |said )?(?:they )?(?:have )?tried", ["tried_it"]),
    (r"(?:(?:commenters?|comments?) (?:who are |were |are )?)?s[ck]eptic", ["skeptical"]),
    (COMMENTERS + r"(?:wants? to use|would use|want it)", ["wants_to_use"]),
    (COMMENTERS + r"(?:mentioning |pointing to |suggesting )?alternatives?\b",
     ["alternative_mentioned"]),
    (r"(?:(?:commenters?|comments?) )?(?:asking )?questions?\b", ["question"]),
    (r"(?:author |owner )?repl(?:y|ies)\b", ["author_replies"]),
    (r"(?:hn |hacker news )?points?\b", ["hn_points"]),
    (r"(?:non-author |other |outside )comments?\b", ["comments_non_author"]),
    (r"(?:hn |hacker news )?comments?\b", ["hn_comments", "comments_non_author"]),
    (r"(?:launch|launch-day) stars?\b|stars? (?:at|on) launch", ["launch_stars"]),
    (r"(?:more|later|tail) stars?\b|stars? later", ["tail_stars"]),
    (r"(?:window )?stars?\b", ["launch_stars", "tail_stars", "window_stars"]),
    (r"(?:automated |bot )(?:commit )?days?\b|days? (?:with|of) (?:automated |bot )",
     ["bot_commit_days_d2_9"]),
    (r"(?:commit|active) days?\b|days? (?:with|of) (?:a )?commits?",
     ["commit_days_after_launch"]),
    (r"-?days?\b", ["commit_days_after_launch", "window_days"]),
    (r"(?:new )?(?:releases?|versions?)\b", ["releases"]),
    (r"(?:outside |external )?contributors?\b", ["outside_contributors"]),
    (r"(?:outside |external )?issues?\b", ["outside_issues"]),
    (r"(?:merged )?(?:outside |external )?(?:prs?|pull requests?)\b", ["outside_prs_merged"]),
    (r"working forks?\b", ["working_forks"]),
    (r"forks?\b", ["forks"]),
]
# A score is named just before its number ("follow-through of only 0.29").
SCORE_BEFORE = [(r"attention(?:\s+[a-z]+){0,3}:?\s*$", ["attention"]),
                (r"follow[- ]through(?:\s+[a-z]+){0,3}:?\s*$", ["follow_through"])]
# A threshold ("fewer than 20 launch stars", "20+ HN points") is not a field
# value; it only has to appear somewhere in the packet.
THRESHOLD_BEFORE = r"(?:<|under|below|fewer than|less than|at least|over|more than|above)\s*$"

# Confidence caveats: (text in confidence_reasons, plain phrase for the
# packet, pattern that finds the caveat in a rationale).
CAVEATS = [
    ("little data", "little data",
     r"little (?:\w+ )?data|limited data|thin data|not enough data|sparse data|scant data"
     r"|data is (?:very )?(?:thin|small|limited|sparse)"),
    ("families disagree", "follow-through families disagree",
     r"famil(?:y|ies) disagree|signals disagree|families split|mixed signals"),
    ("quadrant changes under some weights", "label changes under other weights",
     r"other weights|weighting|unstable label|label changes"),
    ("data incomplete", "incomplete GitHub data",
     r"incomplete|capped|pull request data missing|missing pull"),
    ("owner may not be the poster", "owner may not be the poster",
     r"may not be the poster|not the poster|owner mismatch"),
    ("no follow-through family available", "no follow-through data",
     r"no follow-through data"),
]

# Sent after the packet only when automated_maintenance is true. It is kept
# out of the system prompt so the prompt hash, and every other cached
# rationale, stays the same.
AUTOMATED_NOTE = (
    "Note: automated_maintenance is true for this repo. No person or AI coding agent "
    "committed later in the window (commit_days_after_launch counts only those), but bots "
    "committed on bot_commit_days_d2_9 days, for example a scheduled refresh. State in the "
    "rationale that only an automated bot refresh kept the repo updated, and write the "
    "number as \"N bot commit days\" (for example \"1 bot commit day\").")

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "rationale": {"type": "string"},
        "text_vs_numbers": {"type": "string", "enum": VERDICTS},
        "text_vs_numbers_reason": {"type": "string"},
    },
    "required": ["rationale", "text_vs_numbers", "text_vs_numbers_reason"],
    "additionalProperties": False,
}

cache_lock = threading.Lock()


# --- overrides ---

# Reads data/overrides.csv (header only means no overrides).
# Inputs: path.
# Returns: a DataFrame with the override columns, all text.
def load_overrides(path=OVERRIDES_FILE):
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(table.columns) != OVERRIDE_COLUMNS:
        raise ValueError(f"{path} must have columns {OVERRIDE_COLUMNS}, has {list(table.columns)}")
    return table.apply(lambda column: column.str.strip())


# Applies overrides to the computed quadrant and confidence.
# Inputs: df, with repo_key, computed_quadrant and computed_confidence;
#   overrides, from load_overrides.
# Returns: a copy of df with final_quadrant, final_confidence and
#   override_reason. Raises ValueError on an unknown repo or field, a repeated
#   repo + field, an invalid new value, a blank reason, or an old_value that
#   doesn't match the current computed value.
def apply_overrides(df, overrides):
    out = df.copy()
    out["final_quadrant"] = out["computed_quadrant"]
    out["final_confidence"] = out["computed_confidence"]
    out["override_reason"] = ""
    allowed = {"quadrant": QUADRANT_ORDER, "confidence": CONFIDENCES}
    index = {key: i for i, key in zip(out.index, out["repo_key"])}
    seen = set()
    for o in overrides.to_dict("records"):
        repo, field = o["repo"], o["field"]
        if repo not in index:
            raise ValueError(f"override for unknown repo {repo!r}")
        if field not in OVERRIDE_FIELDS:
            raise ValueError(f"override field {field!r} for {repo} is not one of {OVERRIDE_FIELDS}")
        if (repo, field) in seen:
            raise ValueError(f"more than one {field} override for {repo}")
        seen.add((repo, field))
        current = out.loc[index[repo], f"computed_{field}"]
        if o["old_value"] != current:
            raise ValueError(f"override for {repo} {field}: old_value {o['old_value']!r} does not "
                             f"match the computed value {current!r}; review the override")
        if o["new_value"] not in allowed[field]:
            raise ValueError(f"override for {repo} {field}: new_value {o['new_value']!r} is not "
                             f"one of {allowed[field]}")
        if not o["reason"]:
            raise ValueError(f"override for {repo} {field} has no reason")
        out.loc[index[repo], f"final_{field}"] = o["new_value"]
        note = f"{field} {o['old_value']} -> {o['new_value']}: {o['reason']}"
        old = out.loc[index[repo], "override_reason"]
        out.loc[index[repo], "override_reason"] = f"{old}; {note}" if old else note
    return out


# --- ranking ---

# Sorts the repos and numbers them.
# Inputs: df, with repo_key, final_quadrant, follow_through and attention.
# Returns: a sorted copy with a rank column (1 = best) first.
def rank_repos(df):
    order = df["final_quadrant"].map({q: i for i, q in enumerate(QUADRANT_ORDER)})
    if order.isna().any():
        raise ValueError(f"unknown quadrants {df.loc[order.isna(), 'final_quadrant'].unique()}")
    out = (df.assign(_order=order)
           .sort_values(["_order", "follow_through", "attention", "repo_key"],
                        ascending=[True, False, False, True])
           .drop(columns="_order").reset_index(drop=True))
    out.insert(0, "rank", range(1, len(out) + 1))
    return out


# --- evidence packet and fact check ---

# Turns a table value into a JSON value: whole numbers become ints, other
# numbers are rounded to 2 decimals, blanks become None.
# Inputs: value.
# Returns: the cleaned value.
def clean(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, bool) or hasattr(value, "item") and isinstance(value.item(), bool):
        return bool(value)
    if isinstance(value, (int, float)) or hasattr(value, "item"):
        number = float(value)
        return int(number) if number.is_integer() else round(number, 2)
    return value


# Builds the evidence packet the LLM sees for one repo.
# Inputs: row, a dict with the scores, signals and annotations columns plus
#   final_quadrant, final_confidence and override_reason.
# Returns: a flat dict.
def build_packet(row):
    packet = {
        "repo": row["repo_key"],
        "final_quadrant": row["final_quadrant"],
        "confidence": row["final_confidence"],
        "confidence_reasons": text_or(row["confidence_reasons"], "none"),
        "confidence_caveats": "; ".join(caveat_phrases(row["confidence_reasons"])) or "none",
        "flags": text_or(row["flags"], "none"),
        "attention": row["attention"],
        "follow_through": row["follow_through"],
        "hn_points": row["hn_points"],
        "hn_comments": row["hn_comments"],
        "launch_stars": row["stars_d0_1"],
        "tail_stars": row["stars_d2_9"],
        "window_stars": window_stars(row),
        "window_days": WINDOW_DAYS,
        "commit_days_after_launch": row["commit_active_days_d2_9"],
        "releases": row["releases_d0_9"],
        "outside_contributors": row["outside_contributors"],
        "outside_prs_merged": row["outside_prs_merged"],
        "outside_issues": row["outside_issues"],
        "forks": row["forks_d0_9"],
        "working_forks": row["working_forks"],
        "org_owned": row["org_owned"],
        "description": text_or(row["description"], ""),
        "novelty": row["novelty"],
        "novelty_reason": row["novelty_reason"],
        "crowded_space": row["crowded_space"],
        "comments_non_author": row["n_comments_other_total"],
        "tried_it": row["n_tried_it"],
        "wants_to_use": row["n_wants_to_use"],
        "skeptical": row["n_skeptical"],
        "question": row["n_question"],
        "alternative_mentioned": row["n_alternative"],
        "other_comments": row["n_other"],
        "author_replies": row["n_author_reply"],
    }
    if row.get("override_reason"):
        packet["override_reason"] = row["override_reason"]
    if automated(row):   # only then, so every other packet stays as it was
        packet["automated_maintenance"] = True
        packet["bot_commit_days_d2_9"] = row["bot_commit_days_d2_9"]
    return {k: clean(v) for k, v in packet.items()}


# Checks whether only bots kept the repo up after launch.
# Inputs: row (automated_maintenance may be missing or blank).
# Returns: True or False.
def automated(row):
    return row.get("automated_maintenance") in (True, "True")


# The note sent after a repo's packet.
# Inputs: packet.
# Returns: AUTOMATED_NOTE for an automated-maintenance repo, else "".
def packet_note(packet):
    return AUTOMATED_NOTE if packet.get("automated_maintenance") else ""


# Returns text, or a default when the value is blank.
# Inputs: value; default.
# Returns: text.
def text_or(value, default):
    return default if value is None or (isinstance(value, float) and pd.isna(value)) \
        or str(value).strip() == "" else str(value)


# Stars over the whole window.
# Inputs: row.
# Returns: stars_d0_1 + stars_d2_9 (blank for deleted repos).
def window_stars(row):
    return row["stars_d0_1"] + row["stars_d2_9"]


# Finds every number in a text: digits (1,234 and 0.62 included) and the
# number words two to twenty.
# Inputs: text.
# Returns: a list of (as written, value).
def numbers_in(text):
    found = [(m, float(m.replace(",", ""))) for m in NUMBER.findall(text)]
    words = re.findall(r"[a-z]+", text.lower())
    return found + [(w, float(NUMBER_WORDS[w])) for w in words if w in NUMBER_WORDS]


# Collects every number a rationale may use: numeric packet values plus the
# numbers that appear inside the packet's text values.
# Inputs: packet.
# Returns: a set of floats.
def packet_numbers(packet):
    allowed = set()
    for value in packet.values():
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float)):
            allowed.add(float(value))
        elif isinstance(value, str):
            allowed.update(v for _, v in numbers_in(value))
    return allowed


# Turns a number as written ("1,234", "0.71", "three") into its value.
# Inputs: written.
# Returns: a float.
def number_value(written):
    word = written.lower()
    return float(NUMBER_WORDS[word]) if word in NUMBER_WORDS else float(written.replace(",", ""))


# Finds the packet fields a number names, from the words around it: the
# words after it first, then a score name just before it.
# Inputs: before and after, the lowercase text before and after the number.
# Returns: a list of field names (empty if no known field is named).
def fields_named(before, after):
    for pattern, fields in FIELD_WORDS:
        if re.match(r"\s*" + pattern, after):
            return fields
    for pattern, fields in SCORE_BEFORE:
        if re.search(pattern, before):
            return fields
    return []


# Checks each number in a rationale against the packet field named next to it.
# A threshold or a number next to no known field only has to appear somewhere
# in the packet (as a value or inside a text value).
# Inputs: rationale; packet.
# Returns: a list of problem strings (empty if every number checks out).
def check_numbers(rationale, packet):
    allowed = packet_numbers(packet)
    problems = []
    for match in ANY_NUMBER.finditer(rationale):
        written, value = match.group(), number_value(match.group())
        before = rationale[:match.start()].lower()
        after = rationale[match.end():].lower()
        if re.search(THRESHOLD_BEFORE, before) or after.startswith("+"):
            fields = []
        else:
            fields = fields_named(before, after)
        if fields:
            if not any(packet.get(f) is not None and float(packet[f]) == value for f in fields):
                actual = ", ".join(f"{f} = {packet.get(f)}" for f in fields)
                problems.append(f"{written} does not match the field its words name ({actual})")
        elif value not in allowed:
            problems.append(f"{written} is not in the packet")
    return problems


# Turns the code's confidence reasons into the plain caveat phrases.
# Inputs: reasons, the confidence_reasons text (may be blank).
# Returns: a list of phrases.
def caveat_phrases(reasons):
    reasons = text_or(reasons, "")
    return [phrase for key, phrase, _ in CAVEATS if key in reasons]


# Checks the confidence caveat and the releases mention.
# Inputs: rationale; packet.
# Returns: a list of problem strings.
def check_caveats(rationale, packet):
    text = rationale.lower()
    reasons = packet["confidence_reasons"]
    stated = {key for key, _, pattern in CAVEATS if re.search(pattern, text)}
    actual = {key for key, _, _ in CAVEATS if key in reasons}
    problems = [f"states a confidence caveat the code did not give: {key}"
                for key in sorted(stated - actual)]
    if packet["confidence"] != "High" and actual and not stated & actual:
        problems.append(f"does not state the confidence reason ({packet['confidence_caveats']})")
    releases = packet.get("releases")
    if releases is not None and releases >= RELEASES_MUST_MENTION and "release" not in text:
        problems.append(f"does not mention the {releases} releases")
    return problems


# --- template rationale ---

# Writes "1 star" / "2 stars".
# Inputs: n, a number; word, the singular noun.
# Returns: text.
def plural(n, word):
    n = int(n)
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


# Checks whether a repo has no follow-through activity of any kind.
# Inputs: row.
# Returns: True or False.
def no_activity(row):
    return all(pd.isna(row[c]) or row[c] == 0 for c in ACTIVITY)


# The code-written rationale: used for screened-out repos and as the
# fallback when an LLM rationale fails the fact check. Every number in it
# is a packet value.
# Inputs: row, as for build_packet.
# Returns: one sentence.
def template_rationale(row):
    quadrant, points = row["final_quadrant"], plural(row["hn_points"], "HN point")
    if row["status"] != "ok":
        return f"{quadrant}: repo deleted or private, so no GitHub data; {points} at launch."
    stars = plural(window_stars(row), "star")
    bots = plural(row["bot_commit_days_d2_9"], "bot commit day") if automated(row) else ""
    if no_activity(row):
        after = (f"no commits by people or outside activity after launch, only {bots}" if bots
                 else "no commits or outside activity after launch")
        return f"{quadrant}: {points}, {stars} in {WINDOW_DAYS} days, {after}."
    activity = [f"commits on {plural(row['commit_active_days_d2_9'], 'day')} after launch"]
    for column, word in [("releases_d0_9", "release"), ("outside_contributors",
                         "outside contributor"), ("outside_issues", "outside issue"),
                         ("outside_prs_merged", "merged outside PR"),
                         ("working_forks", "working fork")]:
        if not pd.isna(row[column]) and row[column] > 0:
            activity.append(plural(row[column], word))
    if bots:
        activity.append(bots)
    return (f"{quadrant}: {points} and {plural(row['stars_d0_1'], 'launch star')}, then "
            f"{plural(row['stars_d2_9'], 'more star')} in the rest of the {WINDOW_DAYS} days; "
            f"{', '.join(activity)}.")


# --- LLM call ---

# Reads the prompt files and hashes them together with the schema.
# Inputs: none.
# Returns: (system prompt, retry note template, prompt hash).
def load_prompt():
    system, retry = PROMPT_FILE.read_text(), RETRY_FILE.read_text()
    blob = system + "\n" + retry + "\n" + json.dumps(OUTPUT_SCHEMA, sort_keys=True)
    return system, retry, hashlib.sha256(blob.encode()).hexdigest()[:12]


# Sends one request and reads the JSON answer.
# Inputs: client; system; messages.
# Returns: (parsed answer or None, response, problem text or None).
def ask(client, system, messages):
    response = call_with_backoff(
        client,
        model=MODEL,
        max_tokens=MAX_TOKENS,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        output_config={"effort": EFFORT,
                       "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        messages=messages,
    )
    if response.stop_reason == "refusal":
        return None, response, f"model refused: {response.stop_details}"
    if response.stop_reason == "max_tokens":
        return None, response, f"answer cut off at max_tokens ({MAX_TOKENS})"
    texts = [b.text for b in response.content if b.type == "text"]
    try:
        return json.loads(texts[-1]), response, None
    except (IndexError, ValueError) as error:
        return None, response, f"answer is not valid JSON ({error})"


# Counts sentences: a ".", "!" or "?" followed by a space or the end.
# Inputs: text.
# Returns: a number.
def count_sentences(text):
    return len(re.findall(r"[.!?](?=\s|$)", text.strip())) or 1


# Validates one answer.
# Inputs: answer, the parsed JSON; packet.
# Returns: (fact-check problems, other problems). A fact-check problem left
#   after the retry means the template is used.
def validate(answer, packet):
    if set(answer) != set(OUTPUT_SCHEMA["required"]) or answer["text_vs_numbers"] not in VERDICTS:
        return [], [f"answer does not follow the schema: {answer}"]
    bad = (check_numbers(answer["rationale"], packet)
           + check_caveats(answer["rationale"], packet))
    problems = list(bad)
    if count_sentences(answer["rationale"]) > RATIONALE_MAX_SENTENCES:
        problems.append(f"rationale has more than {RATIONALE_MAX_SENTENCES} sentences")
    if len(answer["rationale"].split()) > RATIONALE_MAX_WORDS:
        problems.append(f"rationale has {len(answer['rationale'].split())} words "
                        f"(max {RATIONALE_MAX_WORDS})")
    words = len(answer["text_vs_numbers_reason"].split())
    if words > REASON_MAX_WORDS:
        problems.append(f"text_vs_numbers_reason has {words} words (max {REASON_MAX_WORDS})")
    return bad, problems


# Drafts the rationale for one reviewed repo: one call, one retry if the
# answer has problems, then the template if the fact check still fails.
# Inputs: client; system; retry_note; row, as for build_packet; packet.
# Returns: the cache record.
def rationale_for(client, system, retry_note, row, packet):
    note = packet_note(packet)
    messages = [{"role": "user", "content":
                 f"<packet>\n{json.dumps(packet, indent=1)}\n</packet>"
                 + (f"\n\n{note}" if note else "")}]
    attempts, problems_seen, bad_seen = [], [], []
    answer, final_bad, final_problems = None, None, None
    for attempt in range(2):
        got, response, problem = ask(client, system, messages)
        attempts.append(usage_of(response))
        bad, problems = ([], [problem]) if problem else validate(got, packet)
        problems_seen.append(problems)
        bad_seen.append(bad)
        if not problem:
            answer, final_bad, final_problems = got, bad, problems
        if not problems or attempt == 1:
            break
        print(f"  [retry] {row['repo_key']}: {'; '.join(problems)}", flush=True)
        messages = messages + [
            {"role": "assistant", "content": response.content},
            {"role": "user", "content": retry_note.format(
                problems="\n".join(f"- {p}" for p in problems))}]

    usable = answer is not None and not final_bad
    return {
        "repo_key": row["repo_key"],
        "model": MODEL,
        "served_model": attempts[-1]["model"],
        "made_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packet": packet,
        "note": note,
        "answer": answer,
        "rationale": answer["rationale"] if usable else template_rationale(row),
        "rationale_source": "llm" if usable else "template_fallback",
        "fact_check_failed": not usable,
        "fact_check_problems": final_bad if answer is not None else problems_seen[-1],
        "text_vs_numbers": answer["text_vs_numbers"] if answer else None,
        "text_vs_numbers_reason": answer["text_vs_numbers_reason"] if answer else None,
        "remaining_problems": final_problems if answer else problems_seen[-1],
        "first_attempt_problems": problems_seen[0],
        "first_fact_check_problems": bad_seen[0],
        "retried": len(attempts) > 1,
        "attempts": attempts,
    }


# --- cache ---

# Reads the rationale cache.
# Inputs: none.
# Returns: a dict of cache key -> record.
def load_cache():
    return json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}


# Saves one record into the cache file right away (thread-safe).
# Inputs: cache, the shared dict; key; record.
# Returns: nothing.
def save_record(cache, key, record):
    with cache_lock:
        cache[key] = record
        tmp = CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, indent=1))
        tmp.replace(CACHE_FILE)


# Drafts rationales in parallel, reusing cached ones whose packet is unchanged.
# Inputs: client (None with cache_only); prompt (system, retry, hash); rows,
#   dicts for reviewed repos; cache; cache_only, True to stop the program,
#   without any call, if a rationale is not in the cache.
# Returns: (dict of repo_key -> record, list of records made in this run).
def run_rationales(client, prompt, rows, cache, cache_only=False):
    system, retry_note, prompt_hash = prompt
    done, todo = {}, []
    for row in rows:
        packet = build_packet(row)
        record = cache.get(f"{row['repo_key']}|{prompt_hash}|{MODEL}")
        if (record and record["packet"] == packet
                and record.get("note", "") == packet_note(packet)):
            done[row["repo_key"]] = record
        else:
            todo.append((row, packet))
    print(f"  {len(done)} rationales from cache, {len(todo)} to call", flush=True)
    if cache_only and todo:
        sys.exit(f"ERROR --cache-only: {len(todo)} repos have no cached rationale for "
                 f"prompt {prompt_hash} with their current packet: "
                 f"{[row['repo_key'] for row, _ in todo]}")
    new = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(rationale_for, client, system, retry_note, row, packet): row
                   for row, packet in todo}
        for future in as_completed(futures):
            try:
                record = future.result()
            except Exception:
                pool.shutdown(wait=True, cancel_futures=True)
                raise
            key = record["repo_key"]
            save_record(cache, f"{key}|{prompt_hash}|{MODEL}", record)
            done[key] = record
            new.append(record)
            cost = sum(a["cost_usd"] for a in record["attempts"])
            print(f"  {key:<45} {record['rationale_source']:<17} "
                  f"{record['text_vs_numbers'] or '-':<11} ${cost:.4f}", flush=True)
    return done, new


# --- building the table ---

# Joins scores, signals and annotations into one table, one row per repo.
# Inputs: none.
# Returns: a DataFrame.
def load_table():
    scores = pd.read_csv(PROCESSED / "scores.csv")
    signals = pd.read_csv(PROCESSED / "signals.csv")
    notes = pd.read_csv(PROCESSED / "annotations.csv")
    repos = pd.read_csv(PROCESSED / "repos_dedup.csv", dtype={"launch_hn_id": str})
    github = pd.read_csv(PROCESSED / "github_repos.csv", keep_default_na=False)

    raw = [c for c in signals.columns if c not in scores.columns or c == "repo_key"]
    df = (scores.merge(signals[raw], on="repo_key", how="left")
          .merge(notes.drop(columns=["quadrant", "screened"]), on="repo_key", how="left")
          .merge(repos[["repo_key", "launch_hn_id", "launch_title"]], on="repo_key", how="left")
          .merge(github[["repo_key", "full_name_now"]], on="repo_key", how="left"))
    if len(df) != len(scores):
        raise ValueError("joining the tables changed the number of repos")
    df = df.rename(columns={"quadrant": "computed_quadrant", "confidence": "computed_confidence"})
    df["deleted"] = df["status"] != "ok"
    name = df["full_name_now"].where(df["full_name_now"].fillna("") != "", df["repo_key"])
    df["github_url"] = "https://github.com/" + name
    df["hn_url"] = "https://news.ycombinator.com/item?id=" + df["launch_hn_id"]
    return df


# --- RANKING.md ---

# Makes a value safe for a markdown table cell.
# Inputs: value.
# Returns: text.
def cell(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.2f}" if not value.is_integer() else str(int(value))
    return str(value).replace("|", "\\|").replace("\n", " ")


# Formats a count, blank when missing.
# Inputs: value.
# Returns: text.
def count(value):
    return "" if pd.isna(value) else str(int(value))


# Writes output/RANKING.md.
# Inputs: ranked, the ranked table; path.
# Returns: nothing.
def write_markdown(ranked, path):
    lines = [
        "# Show HN repos, Nov 23-29 2026: ranked assessment",
        "",
        "All 349 GitHub repos launched as Show HN posts in the week, ranked by final quadrant "
        "(Genuine, Underrated, Inflated, No signal), then follow-through, then attention.",
        "",
        "**Quadrants.** Attention measures the launch: HN points, HN comments and stars on the "
        "launch day and the day after. Follow-through measures the next 10 days: commit days, "
        "releases, outside contributors, merged outside PRs, outside issues, working forks and "
        "star retention. Both are 0-1 percentile scores; \"high\" is the top 40%, and high "
        "attention also needs 10+ HN points or 20+ launch stars.",
        "**Genuine** = high attention and high follow-through. **Underrated** = low attention, "
        "high follow-through. **Inflated** = high attention, low follow-through. "
        "**No signal** = both low.",
        "",
        "**Columns.** Confidence: High, Medium or Low, from data completeness, agreement between "
        "follow-through families, stability under other weights, and amount of data. "
        "Points: HN points. Launch stars: stars on the launch day and the day after. "
        "Tail stars: stars over the rest of the 10-day window. Commit days: days after launch, "
        "within the window, with a commit (AI coding-agent commits count; bot commits don't). "
        "Automated: \"yes\" when bots committed on days 2-9 but no person or agent did, so "
        "the repo was kept up only by automation (context, not scored). Outside contribs: "
        "people other than the owner and earlier committers (AI coding-agent accounts never "
        "count). Tried / skeptical: HN comments labelled \"tried it\" and "
        "\"skeptical\" (blank for screened-out repos, which were not read). Rationale: drafted by "
        "an LLM from the numbers for the 231 reviewed repos (each number checked by code against "
        "the field it names, and the confidence caveat against the code's reasons), "
        "code-written for the 118 screened-out ones. Override: a hand change to the "
        "computed label, with its reason.",
        "",
        "| Rank | Repo | HN | Description | Quadrant | Confidence | Attention | Follow-through "
        "| Points | Launch stars | Tail stars | Commit days | Automated | Outside contribs "
        "| Tried / skeptical | Rationale | Override |",
        "|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|",
    ]
    for r in ranked.to_dict("records"):
        repo = f"[{cell(r['repo_key'])}]({r['github_url']})" + (" (deleted)" if r["deleted"] else "")
        tried = "" if r["screened"] else f"{count(r['n_tried_it'])} / {count(r['n_skeptical'])}"
        lines.append("| " + " | ".join([
            str(r["rank"]), repo, f"[HN]({r['hn_url']})", cell(r["description"]),
            r["final_quadrant"], r["final_confidence"], f"{r['attention']:.2f}",
            f"{r['follow_through']:.2f}", count(r["hn_points"]), count(r["stars_d0_1"]),
            count(r["stars_d2_9"]), count(r["commit_active_days_d2_9"]),
            "yes" if r["automated_maintenance"] == True else "",   # blank for deleted repos
            count(r["outside_contributors"]), tried, cell(r["rationale"]),
            cell(r["override_reason"])]) + " |")
    path.write_text("\n".join(lines) + "\n")


# --- review packet ---

# One line on what to check when opening a repo (a draft, from rules).
# Inputs: r, a ranked row.
# Returns: text.
def check_hint(r):
    flags = str(r["flags"]) if isinstance(r["flags"], str) else ""
    reasons = str(r["confidence_reasons"])
    if r["deleted"]:
        return "Confirm the repo is really gone and not renamed or made private."
    if r["text_vs_numbers"] == "contradicts":
        return f"Read the HN comments against the label: {r['text_vs_numbers_reason']}"
    if r["org_owned"] and (r["outside_contributors"] or 0) > 0:
        return "Check whether the outside contributors are the organisation's own staff."
    if "hollow_stars" in flags:
        return "Look at who starred it: many stars with little forking or issue activity."
    if "stars_per_point" in flags:
        return "Find where the launch stars came from: far more than the HN post explains."
    if "prelaunch_burst" in flags or "spike_off_day" in flags:
        return "Check the star history: the biggest star day is not the HN launch."
    if "relaunch" in flags:
        return "Old repo relaunched: check that the window activity is new work."
    if "launch_and_leave" in flags:
        return "Brand-new repo with no commits after launch: check whether it was abandoned."
    if "families disagree" in reasons:
        return "Families disagree: see which single signal is carrying follow-through."
    if "little data" in reasons:
        return "Little data: check that the commits after launch are real work, not doc edits."
    return "Skim the commits and issues after launch to confirm real use."


# Prints one repo's review entry.
# Inputs: r, a ranked row.
# Returns: nothing.
def print_entry(r):
    deleted = " (deleted)" if r["deleted"] else ""
    print(f"\n**#{r['rank']} [{r['repo_key']}]({r['github_url']})**{deleted} · [HN]({r['hn_url']})")
    override = f" (override: {r['override_reason']})" if r["override_reason"] else ""
    print(f"- {r['final_quadrant']}{override}, {r['final_confidence']} confidence: "
          f"{r['confidence_reasons']}")
    flags = r["flags"] if isinstance(r["flags"], str) and r["flags"] else "none"
    print(f"- Flags: {flags}; org_owned: {r['org_owned']}")
    print(f"- Attention {r['attention']:.2f}, follow-through {r['follow_through']:.2f}; "
          f"{count(r['hn_points'])} points, {count(r['hn_comments'])} comments, "
          f"{count(r['stars_d0_1'])} launch stars, {count(r['stars_d2_9'])} tail stars, "
          f"{count(r['commit_active_days_d2_9'])} commit days, "
          f"{count(r['releases_d0_9'])} releases, "
          f"{count(r['outside_contributors'])} outside contributors, "
          f"{count(r['outside_issues'])} outside issues, "
          f"{count(r['outside_prs_merged'])} merged outside PRs, "
          f"{count(r['forks_d0_9'])} forks; tried/skeptical "
          f"{count(r['n_tried_it'])}/{count(r['n_skeptical'])}")
    print(f"- Rationale ({r['rationale_source']}): {r['rationale']}")
    if r["text_vs_numbers"] == "contradicts":
        print(f"- Text vs numbers: contradicts. {r['text_vs_numbers_reason']}")
    print(f"- Check: {check_hint(r)}")


# Prints the memo packet for one repo.
# Inputs: r, a ranked row; stars, the stars_daily table; scores, the scores
#   table indexed by repo_key (launch_time_utc); records, annotate.py's
#   cache records by repo_key.
# Returns: nothing.
def print_memo(r, stars, launch, records):
    key = r["repo_key"]
    print(f"\n### [{key}]({r['github_url']}) · [HN]({r['hn_url']})")
    print(f"{r['final_quadrant']}, {r['final_confidence']} confidence; follow-through "
          f"{r['follow_through']:.2f}, attention {r['attention']:.2f}")
    by_day = stars_by_day(launch, stars, key, -3, 10)
    print("- Stars by day: " + ", ".join(f"d{d}: {n}" for d, n in zip(range(-3, 11), by_day)))
    print(f"- Commits after day 10 (to Dec 12): {count(r['after_window_commits'])}")
    print(f"- Comment labels: tried_it {count(r['n_tried_it'])}, wants_to_use "
          f"{count(r['n_wants_to_use'])}, skeptical {count(r['n_skeptical'])}, question "
          f"{count(r['n_question'])}, alternative {count(r['n_alternative'])}, other "
          f"{count(r['n_other'])}; author replies {count(r['n_author_reply'])}")
    record = records.get(key)
    if record is None:
        print("- No LLM comment labels (screened out)")
        return
    for label in ["tried_it", "skeptical"]:
        ids = [c["comment_id"] for c in record["annotation"]["comment_labels"]
               if c["label"] == label]
        print(f"- {label} comments ({len(ids)}):" + ("" if ids else " none"))
        for comment_id in ids:
            text = record["comment_texts"][str(comment_id)].replace("\n", " ")
            print(f"  - [{comment_id}](https://news.ycombinator.com/item?id={comment_id}): {text}")


# Prints the whole review packet.
# Inputs: ranked, the ranked table; stars, the stars_daily table.
# Returns: nothing.
def print_review_packet(ranked, stars):
    reviewed = ranked[~ranked["screened"]]
    rows = {r["repo_key"]: r for r in ranked.to_dict("records")}

    print("\n## (a) Top 10 of the 231 reviewed repos")
    for r in reviewed.head(10).to_dict("records"):
        print_entry(r)
    print("\n## (a) Bottom 10 of the 231 reviewed repos")
    for r in reviewed.tail(10).to_dict("records"):
        print_entry(r)

    print("\n## (b) All Inflated")
    for r in ranked[ranked["final_quadrant"] == "Inflated"].to_dict("records"):
        print_entry(r)

    org_genuine = ranked.loc[(ranked["final_quadrant"] == "Genuine") & ranked["org_owned"],
                             "repo_key"].tolist()
    contradicts = ranked.loc[ranked["text_vs_numbers"] == "contradicts", "repo_key"].tolist()
    flagged = list(dict.fromkeys(FLAGGED_REPOS + org_genuine + contradicts + NOVEL_AND_CROWDED))
    print(f"\n## (c) Flagged for review ({len(flagged)})")
    for key in flagged:
        print_entry(rows[key])

    hash_ = annotate_prompt()[2]
    cache = json.loads(ANNOTATE_CACHE.read_text())
    records = {k: cache[annotate_cache_key(k, hash_)] for k in rows
               if annotate_cache_key(k, hash_) in cache}
    # Strongest Underrated: highest follow-through at the best confidence level
    # any Underrated repo has (High if there is one).
    underrated = ranked[ranked["final_quadrant"] == "Underrated"]
    level = next(c for c in CONFIDENCES if (underrated["final_confidence"] == c).any())
    strong = underrated[underrated["final_confidence"] == level]
    strongest = strong.sort_values("follow_through", ascending=False)["repo_key"].iloc[0]
    launch = ranked.set_index("repo_key")[["launch_time_utc"]]
    print("\n## (d) Memo packet")
    note = "" if level == "High" else " (no Underrated repo has High confidence)"
    print(f"(Strongest Underrated repo: highest follow-through at {level} confidence{note}: "
          f"{strongest})")
    for key in MEMO_REPOS + [strongest]:
        print_memo(rows[key], stars, launch, records)


# --- running ---

# Prints the run summary.
# Inputs: ranked; records, all rationale records; new, records made this run.
# Returns: nothing.
def print_summary(ranked, records, new):
    print("\nSummary")
    for label, recs in [("This run", new), ("All cached (this prompt+model)", records)]:
        attempts = [a for r in recs for a in r["attempts"]]
        totals = {k: sum(a[k] for a in attempts)
                  for k in ["input", "cache_write", "cache_read", "output"]}
        print(f"  {label}: {len(attempts)} calls, tokens {totals}, "
              f"est. cost ${sum(a['cost_usd'] for a in attempts):.2f}")
    retried = [r["repo_key"] for r in records if r["retried"]]
    print(f"  Retries: {len(retried)} {retried if retried else ''}")
    first = [r for r in records if r["first_fact_check_problems"]]
    print(f"  Fact-check problems on the first try: {len(first)} repos")
    fallback = {r["repo_key"]: r["fact_check_problems"] for r in records
                if r["fact_check_failed"]}
    print(f"  Fact-check fallbacks to the template: {len(fallback)} {fallback if fallback else ''}")
    left = {r["repo_key"]: r["remaining_problems"] for r in records
            if r["remaining_problems"] and not r["fact_check_failed"]}
    print(f"  Other problems left after retry (rationale kept): {len(left)} {left if left else ''}")
    served = pd.Series([r["served_model"] for r in records]).value_counts().to_dict()
    print(f"  Served by: {served}")
    contradicts = ranked[ranked["text_vs_numbers"] == "contradicts"]
    print(f"  text_vs_numbers = contradicts: {len(contradicts)}")
    for r in contradicts.to_dict("records"):
        print(f"    {r['repo_key']} ({r['final_quadrant']}): {r['text_vs_numbers_reason']}")
    counts = ranked["final_quadrant"].value_counts().reindex(QUADRANT_ORDER, fill_value=0)
    print(f"  Final quadrant counts: {counts.to_dict()}")
    changed = (ranked["final_quadrant"] != ranked["computed_quadrant"]).sum()
    print(f"  Overrides applied: {(ranked['override_reason'] != '').sum()} repos "
          f"({changed} quadrant changes)")


# Runs the whole step.
# Inputs: none (reads the command-line options).
# Returns: nothing.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="only the first N reviewed repos; no outputs")
    parser.add_argument("--cache-only", action="store_true",
                        help="never call the API; stop if a rationale is not in the cache")
    args = parser.parse_args()

    df = apply_overrides(load_table(), load_overrides())
    ranked = rank_repos(df)

    if args.cache_only:
        client = None
        print("Cache only: no API calls")
    else:
        import anthropic
        load_dotenv(ROOT / ".env")
        client = anthropic.Anthropic(max_retries=0)   # call_with_backoff does the retrying
    prompt = load_prompt()
    print(f"Model {MODEL}, effort {EFFORT}, prompt hash {prompt[2]}")

    reviewed = [r for r in ranked.to_dict("records") if not r["screened"]]
    if args.limit:
        reviewed = reviewed[:args.limit]
    cache = load_cache()
    records, new = run_rationales(client, prompt, reviewed, cache, args.cache_only)
    if args.limit:
        for r in reviewed:
            record = records[r["repo_key"]]
            print(f"\n=== {r['repo_key']} ({r['final_quadrant']}) ===")
            print(json.dumps({k: record[k] for k in ["rationale", "rationale_source",
                              "text_vs_numbers", "text_vs_numbers_reason",
                              "first_attempt_problems", "remaining_problems"]}, indent=2))
        return

    ranked["rationale"] = [records[k]["rationale"] if k in records else template_rationale(r)
                           for k, r in zip(ranked["repo_key"], ranked.to_dict("records"))]
    for column in ["rationale_source", "fact_check_failed", "text_vs_numbers",
                   "text_vs_numbers_reason"]:
        ranked[column] = [records[k][column] if k in records else None
                          for k in ranked["repo_key"]]
    ranked.loc[ranked["screened"], "rationale_source"] = "template"
    ranked.loc[ranked["screened"], "fact_check_failed"] = False

    OUTPUT.mkdir(exist_ok=True)
    first = ["rank", "repo_key", "github_url", "hn_url", "deleted", "final_quadrant",
             "computed_quadrant", "final_confidence", "computed_confidence", "override_reason",
             "rationale", "rationale_source", "fact_check_failed", "text_vs_numbers",
             "text_vs_numbers_reason"]
    ranked = ranked[first + [c for c in ranked.columns if c not in first]]
    ranked.to_csv(OUTPUT / "ranking.csv", index=False)
    write_markdown(ranked, OUTPUT / "RANKING.md")
    print(f"Saved output/ranking.csv ({len(ranked)} rows, {len(ranked.columns)} columns) "
          "and output/RANKING.md")

    stars = pd.read_csv(PROCESSED / "stars_daily.csv")
    charts = ranked.set_index("repo_key").assign(quadrant=lambda d: d["final_quadrant"])
    overridden = sorted(ranked.loc[ranked["final_quadrant"] != ranked["computed_quadrant"],
                                   "repo_key"])
    curve_repo = draw_charts(charts, stars, overridden, MEMO_PICK)
    print(f"Saved output/quadrant_scatter.png (final quadrants: "
          f"{charts['quadrant'].value_counts().to_dict()}) and output/star_curves.png "
          f"(f-ck_data_brokers, {curve_repo}, {MEMO_PICK})")

    print_summary(ranked, list(records.values()), new)
    print_review_packet(ranked, stars)


if __name__ == "__main__":
    main()
