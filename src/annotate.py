"""Step 6: LLM annotation of the repos that passed the screen.

Inputs:  data/processed/scores.csv (which repos passed the screen),
         repos_dedup.csv (HN post ids), github_repos.csv (current names), the
         READMEs and HN comment trees cached by fetch_github.py (anything
         missing is fetched), the GitHub repo description in
         data/raw/github/<repo>/repo_p1.json (screened-out repos only),
         prompts/annotate_v2.txt, annotate_v1_retry.txt, describe_v1*.txt,
         and ANTHROPIC_API_KEY from .env.
Outputs: data/raw/readmes/<owner>__<repo>.md (raw READMEs),
         data/processed/llm_annotations.json (cache of every LLM result),
         data/processed/annotations.csv (one row per repo, all 349),
         data/processed/handcheck_comments.csv and handcheck_llm_labels.csv
         (Step 7 blind hand-check: the comments are sampled once and kept;
         parent_text, context_link and the LLM labels are refreshed on every
         run, and human_label is never touched), and a printed summary.

Run: python src/annotate.py            (5-repo trial, then all 231)
     python src/annotate.py --limit 5  (only the first 5, printed in full)

Method
- Only the repos with screened = False get the full LLM call. Screened-out
  repos get the GitHub description (code only), description_source =
  "github". When GitHub has none but a README exists, a description-only
  LLM call with the same checks (word limit, verbatim quote) writes one
  ("readme-llm"); with neither, the description is "No description or
  README" ("none").
- README: HTML, HTML comments and badges/images are stripped, then the text
  is cut to 8,000 characters. A missing README is an empty string.
- Comments: every post of the repo (launch and repeats). Deleted or dead
  comments are dropped. A comment by a post author is an author reply: it
  is counted by code and never sent to the LLM. At most 150 other comments
  are sent, earliest first. Each one is sent with its context, marked as
  context only: the post title and the chain of comments above it up to the
  post, each cut to 500 characters (prompt v2).
- One call per repo, structured output with a strict JSON schema. The model
  returns labels only; code does all the counting.
- Each result is cached under repo + prompt hash + model, so a rerun with
  the same prompt costs nothing.
- Model notes: the latest Sonnet rejects temperature (any value) and forced
  tool_choice with a 400. So the JSON comes from output_config.format (a
  strict schema the API enforces), and no temperature is sent. Server-side
  refusal fallback is on; the model that actually answered is recorded.
"""
import argparse
import hashlib
import html
import json
import random
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from fetch_github import GITHUB, github_get, github_session
from fetch_github import fetch_hn_item, flatten_hn_tree

MODEL = "claude-sonnet-5-5"
EFFORT = "medium"          # thinking depth; Sonnet 5.5 can't take temperature
MAX_TOKENS = 16000
WORKERS = 8
MAX_API_TRIES = 6          # tries per call on 429 / 529 / 5xx / network errors
COMMENT_CAP = 150
README_MAX_CHARS = 8000
CONTEXT_MAX_CHARS = 500    # each ancestor comment in a reply's context
TRIAL_SIZE = 5
HANDCHECK_SIZE = 20
HANDCHECK_PER_REPO = 2
SEED = 42

# US$ per million tokens. Cache writes use the 5-minute TTL (1.25x input).
PRICES = {
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.10},
    "claude-sonnet-5": {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.20},
}

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
RAW_GITHUB = ROOT / "data" / "raw" / "github"
OLD_READMES = RAW_GITHUB / "readmes"         # saved by fetch_github.py
READMES = ROOT / "data" / "raw" / "readmes"
PROMPT_FILE = ROOT / "prompts" / "annotate_v2.txt"
RETRY_FILE = ROOT / "prompts" / "annotate_v1_retry.txt"   # unchanged in v2
V1_PROMPT_FILE = ROOT / "prompts" / "annotate_v1.txt"     # for the v1 -> v2 comparison
DESCRIBE_FILE = ROOT / "prompts" / "describe_v1.txt"
DESCRIBE_RETRY_FILE = ROOT / "prompts" / "describe_v1_retry.txt"
CACHE_FILE = PROCESSED / "llm_annotations.json"
HANDCHECK_FILE = PROCESSED / "handcheck_comments.csv"
HANDCHECK_LLM_FILE = PROCESSED / "handcheck_llm_labels.csv"

INSUFFICIENT = "insufficient README"
NO_DESCRIPTION = "No description or README"
CATEGORIES = ["dev-tool", "ai-llm-tool", "library-framework", "infra-devops", "data-db",
              "security", "productivity-app", "game-fun", "hardware-embedded", "other"]
NOVELTY = ["wrapper", "incremental", "novel"]
README_QUALITY = ["empty", "minimal", "adequate", "thorough"]
LABELS = ["tried_it", "wants_to_use", "skeptical", "question", "alternative_mentioned", "other"]
COUNT_COLUMNS = {"tried_it": "n_tried_it", "wants_to_use": "n_wants_to_use",
                 "skeptical": "n_skeptical", "question": "n_question",
                 "alternative_mentioned": "n_alternative", "other": "n_other"}
WORD_LIMITS = {"description": 25, "problem": 20, "novelty_reason": 20}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "evidence_quote": {"type": "string"},
        "problem": {"type": "string"},
        "category": {"type": "string", "enum": CATEGORIES},
        "novelty": {"type": "string", "enum": NOVELTY},
        "novelty_reason": {"type": "string"},
        "crowded_space": {"type": "boolean"},
        "readme_quality": {"type": "string", "enum": README_QUALITY},
        "comment_labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "comment_id": {"type": "integer"},
                    "label": {"type": "string", "enum": LABELS},
                },
                "required": ["comment_id", "label"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["description", "evidence_quote", "problem", "category", "novelty",
                 "novelty_reason", "crowded_space", "readme_quality", "comment_labels"],
    "additionalProperties": False,
}

DESCRIBE_SCHEMA = {
    "type": "object",
    "properties": {"description": {"type": "string"}, "evidence_quote": {"type": "string"}},
    "required": ["description", "evidence_quote"],
    "additionalProperties": False,
}

cache_lock = threading.Lock()
raw_session = None   # GitHub session with the raw Accept header, made when first needed


class ValidationFailed(Exception):
    """An LLM answer that still breaks the schema or id rules after one retry."""


# --- README ---

# Strips HTML, HTML comments and badges/images from a README.
# Inputs: text, the raw README.
# Returns: the cleaned text (not yet truncated).
def clean_readme(text):
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", " ", text)  # linked badges
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)                # images and badges
    text = re.sub(r"!\[[^\]]*\]\[[^\]]*\]", " ", text)               # reference-style images
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|tr)>", "\n", text)
    text = re.sub(r"</?[a-zA-Z][a-zA-Z0-9-]*(\s[^<>]*)?/?>", "", text)  # other HTML tags
    text = html.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]*(\n[ \t]*)+", "\n\n", text)
    return text.strip()


# Collapses every run of whitespace to one space.
# Inputs: text.
# Returns: the normalised text.
def normalise_ws(text):
    return " ".join(text.split())


# Checks that a quote appears in the README, ignoring whitespace differences.
# Inputs: quote; readme, the cleaned README.
# Returns: True or False (False for an empty quote).
def quote_in_readme(quote, readme):
    quote = normalise_ws(quote)
    return bool(quote) and quote in normalise_ws(readme)


# Gets a repo's raw README, from data/raw/readmes/, else from fetch_github's
# cache, else from GitHub with the raw Accept header.
# Inputs: key, the repo_key; full_name, the repo's current owner/name.
# Returns: (text, status) where status is "ok" or "missing"; text is "" if missing.
def load_readme(key, full_name):
    global raw_session
    name = key.replace("/", "__")
    path = READMES / f"{name}.md"
    if path.exists():
        return path.read_text(), "ok"

    old_page = RAW_GITHUB / name / "readme_p1.json"
    if old_page.exists():
        status = json.loads(old_page.read_text())["status"]
        if status == 404:
            return "", "missing"
        if status == 200 and (OLD_READMES / f"{name}.md").exists():
            READMES.mkdir(parents=True, exist_ok=True)
            shutil.copy(OLD_READMES / f"{name}.md", path)
            return path.read_text(), "ok"

    if raw_session is None:
        raw_session = github_session()
        raw_session.headers["Accept"] = "application/vnd.github.raw+json"
    response = github_get(raw_session, f"{GITHUB}/repos/{full_name}/readme", {})
    if response is not None and response.status_code == 404:
        return "", "missing"
    if response is None or response.status_code != 200:
        sys.exit(f"ERROR README fetch failed for {key}")
    READMES.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text)
    return response.text, "ok"


# --- HN comments ---

# Turns a comment's HTML into plain text.
# Inputs: text, the comment text (HTML entities already unescaped).
# Returns: plain text.
def comment_plain_text(text):
    text = re.sub(r"(?i)<p>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


# Checks whether a comment was deleted or killed.
# Inputs: row, one row from flatten_hn_tree.
# Returns: True or False.
def is_removed(row):
    text = (row["text"] or "").strip()
    return row["author"] is None or not text or text in ("[dead]", "[flagged]", "[deleted]")


# Splits a repo's comments into author replies and the rest, dropping
# deleted/dead ones. A comment by any of the repo's post authors is an
# author reply.
# Inputs: rows, comment rows from flatten_hn_tree (all posts of the repo);
#   post_authors, a set of HN usernames.
# Returns: (other comments sorted earliest first, number of author replies,
#   set of author-reply comment ids).
def split_comments(rows, post_authors):
    live = [r for r in rows if not is_removed(r)]
    author_ids = {r["comment_id"] for r in live if r["author"] in post_authors}
    others = [r for r in live if r["comment_id"] not in author_ids]
    others.sort(key=lambda r: (r["created_at"], r["comment_id"]))
    return others, len(author_ids), author_ids


# Keeps the earliest comments up to the cap.
# Inputs: comments, sorted earliest first; cap.
# Returns: (kept comments, True if the cap was hit).
def cap_comments(comments, cap=COMMENT_CAP):
    return comments[:cap], len(comments) > cap


# Lists the comments above one comment, from the top of the thread down to
# its direct parent. Deleted or dead ancestors are shown as "[deleted]".
# Inputs: row, a comment row; by_id, every comment row of the repo by id;
#   post_authors, a set of HN usernames.
# Returns: a list of dicts with comment_id, by ("post author" or
#   "commenter") and text (full plain text).
def ancestor_chain(row, by_id, post_authors):
    chain = []
    parent = by_id.get(row["parent_id"])
    while parent is not None:
        chain.append({"comment_id": parent["comment_id"],
                      "by": "post author" if parent["author"] in post_authors else "commenter",
                      "text": "[deleted]" if is_removed(parent)
                      else comment_plain_text(parent["text"])})
        parent = by_id.get(parent["parent_id"])
    return chain[::-1]


# Gets the comments to send for one repo, each with its reply context.
# Inputs: hn_ids, the repo's HN post ids (launch first).
# Returns: a dict with title, sent (comment rows with reply_to, post_title
#   and ancestors), n_other_total, n_author_reply and cap_hit.
def load_comments(hn_ids):
    items = [fetch_hn_item(hn_id, refresh=False) for hn_id in hn_ids]
    post_authors = {item["author"] for item in items if item.get("author")}
    titles = {int(item["id"]): item.get("title") or "" for item in items}
    rows = [row for item in items for row in flatten_hn_tree(item)]
    by_id = {row["comment_id"]: row for row in rows}
    others, n_author, author_ids = split_comments(rows, post_authors)
    sent, cap_hit = cap_comments(others)
    post_ids = {int(i) for i in hn_ids}
    for row in sent:
        parent = row["parent_id"]
        row["reply_to"] = ("post" if parent in post_ids else
                           "author" if parent in author_ids else str(parent))
        row["post_title"] = titles.get(int(row["hn_id"]), "")
        row["ancestors"] = ancestor_chain(row, by_id, post_authors)
    return {"title": items[0].get("title") or "", "sent": sent,
            "n_other_total": len(others), "n_author_reply": n_author, "cap_hit": cap_hit}


# --- prompt and call ---

# Reads a prompt and its retry note and hashes them together with the schema.
# Inputs: prompt_file, retry_file and schema (default: the full annotation).
# Returns: (system prompt, retry note template, prompt hash).
def load_prompt(prompt_file=PROMPT_FILE, retry_file=RETRY_FILE, schema=OUTPUT_SCHEMA):
    system, retry = prompt_file.read_text(), retry_file.read_text()
    blob = system + "\n" + retry + "\n" + json.dumps(schema, sort_keys=True)
    return system, retry, hashlib.sha256(blob.encode()).hexdigest()[:12]


# Builds the user message with the README and comments. Each comment carries
# its context (post title and ancestors, each cut to CONTEXT_MAX_CHARS),
# marked as context only, then its own text.
# Inputs: title; readme, cleaned and truncated; comments, rows with
#   reply_to (and post_title, ancestors when known).
# Returns: the message text.
def build_user_message(title, readme, comments):
    parts = [f"<hn_post_title>{title}</hn_post_title>", f"<readme>\n{readme}\n</readme>",
             "<comments>"]
    for c in comments:
        context = [f"<post_title>{c.get('post_title', title)}</post_title>"]
        context += [f'<ancestor id="{a["comment_id"]}" by="{a["by"]}">'
                    f'{a["text"][:CONTEXT_MAX_CHARS]}</ancestor>' for a in c.get("ancestors", [])]
        parts.append(f'<comment id="{c["comment_id"]}" reply_to="{c["reply_to"]}">\n'
                     "<context_only>\n" + "\n".join(context) + "\n</context_only>\n"
                     f'<text>\n{comment_plain_text(c["text"])}\n</text>\n</comment>')
    parts.append("</comments>")
    return "\n".join(parts)


# Calls the API, waiting longer after each 429, 529, 5xx or network error.
# Inputs: client, an anthropic.Anthropic; kwargs for messages.create.
# Returns: the response.
def call_with_backoff(client, **kwargs):
    import anthropic
    for attempt in range(MAX_API_TRIES):
        try:
            return client.beta.messages.create(**kwargs)
        except (anthropic.RateLimitError, anthropic.InternalServerError,
                anthropic.APIConnectionError) as error:
            if attempt == MAX_API_TRIES - 1:
                raise
            wait = min(2 ** (attempt + 1), 120) + random.uniform(0, 1)
            print(f"  [api] {type(error).__name__}; retry in {wait:.0f}s", flush=True)
            time.sleep(wait)


# Sends one request and reads the JSON answer.
# Inputs: client; system; messages; schema (default: the full annotation).
# Returns: (parsed answer or None, response, problem text or None).
def ask(client, system, messages, schema=OUTPUT_SCHEMA):
    response = call_with_backoff(
        client,
        model=MODEL,
        max_tokens=MAX_TOKENS,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        output_config={"effort": EFFORT,
                       "format": {"type": "json_schema", "schema": schema}},
        messages=messages,
    )
    if response.stop_reason == "refusal":
        raise ValidationFailed(f"model refused: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        return None, response, f"answer cut off at max_tokens ({MAX_TOKENS})"
    texts = [b.text for b in response.content if b.type == "text"]
    try:
        return json.loads(texts[-1]), response, None
    except (IndexError, ValueError) as error:
        return None, response, f"answer is not valid JSON ({error})"


# Turns a response's usage into token counts and cost.
# Inputs: response.
# Returns: a dict of token counts, served model and cost_usd.
def usage_of(response):
    u = response.usage
    tokens = {"input": u.input_tokens, "output": u.output_tokens,
              "cache_write": u.cache_creation_input_tokens or 0,
              "cache_read": u.cache_read_input_tokens or 0}
    price = PRICES.get(response.model, PRICES[MODEL])
    cost = sum(tokens[k] * price[k] for k in tokens) / 1e6
    return {**tokens, "model": response.model, "cost_usd": round(cost, 6)}


# --- validation ---

# Checks that every id sent comes back exactly once and no extra ids appear.
# Inputs: sent_ids, a list of ints; labels, the comment_labels list.
# Returns: a list of problem strings (empty if fine).
def check_ids(sent_ids, labels):
    returned = [item["comment_id"] for item in labels]
    sent = set(sent_ids)
    missing = sorted(sent - set(returned))
    extra = sorted(set(returned) - sent)
    repeated = sorted({i for i in returned if returned.count(i) > 1})
    problems = []
    if missing:
        problems.append(f"comment ids missing from comment_labels: {missing}")
    if extra:
        problems.append(f"comment ids that were not sent: {extra}")
    if repeated:
        problems.append(f"comment ids labelled more than once: {repeated}")
    return problems


# Checks types, enums and required keys (a backstop to the API's schema).
# Inputs: answer, the parsed JSON.
# Returns: a list of problem strings.
def check_schema(answer):
    if not isinstance(answer, dict):
        return ["answer is not a JSON object"]
    problems = []
    keys = set(OUTPUT_SCHEMA["required"])
    if set(answer) != keys:
        problems.append(f"keys {sorted(answer)} do not match {sorted(keys)}")
        return problems
    for field in ["description", "evidence_quote", "problem", "novelty_reason"]:
        if not isinstance(answer[field], str):
            problems.append(f"{field} is not text")
    for field, allowed in [("category", CATEGORIES), ("novelty", NOVELTY),
                           ("readme_quality", README_QUALITY)]:
        if answer[field] not in allowed:
            problems.append(f"{field} {answer[field]!r} is not one of {allowed}")
    if not isinstance(answer["crowded_space"], bool):
        problems.append("crowded_space is not true/false")
    labels = answer["comment_labels"]
    if not isinstance(labels, list):
        return problems + ["comment_labels is not a list"]
    for item in labels:
        if (not isinstance(item, dict) or set(item) != {"comment_id", "label"}
                or not isinstance(item["comment_id"], int) or item["label"] not in LABELS):
            problems.append(f"bad comment_labels entry {item!r}")
    return problems


# Checks the description and quote: "insufficient README" when the README
# is empty, otherwise a quote copied verbatim from the README.
# Inputs: answer, with description and evidence_quote; readme, the cleaned README.
# Returns: (fatal problems, soft problems, quote_verified); quote_verified is
#   None when there is nothing to quote.
def check_description(answer, readme):
    fatal, soft = [], []
    insufficient = answer["description"].strip() == INSUFFICIENT
    if not readme.strip() and not insufficient:
        fatal.append(f'the README is empty, so description must be "{INSUFFICIENT}"')
    quote_ok = None
    if not insufficient:
        quote_ok = quote_in_readme(answer["evidence_quote"], readme)
        if not quote_ok:
            soft.append("evidence_quote is not a verbatim sentence from the README")
    return fatal, soft, quote_ok


# Finds the text fields over their word limit.
# Inputs: answer; fields, the names to check.
# Returns: a list of problem strings.
def over_word_limits(answer, fields):
    return [f"{f} has {len(answer[f].split())} words (max {WORD_LIMITS[f]})"
            for f in fields if len(answer[f].split()) > WORD_LIMITS[f]]


# Validates one answer. Fatal problems stop the run (after one retry);
# soft problems trigger the retry but are only recorded if they remain.
# Inputs: answer; sent_ids; readme, the cleaned README sent.
# Returns: (fatal problems, soft problems, quote_verified, word_limits_ok).
#   quote_verified is None when there is nothing to quote.
def validate(answer, sent_ids, readme):
    fatal = check_schema(answer)
    if fatal:
        return fatal, [], False, False
    fatal += check_ids(sent_ids, answer["comment_labels"])
    description_fatal, quote_soft, quote_ok = check_description(answer, readme)
    over = over_word_limits(answer, WORD_LIMITS)
    return fatal + description_fatal, over + quote_soft, quote_ok, not over


# Validates a description-only answer, with the same rules as validate().
# Inputs: answer; readme, the cleaned README sent.
# Returns: (fatal problems, soft problems, quote_verified, word_limits_ok).
def validate_description(answer, readme):
    keys = set(DESCRIBE_SCHEMA["required"])
    if (not isinstance(answer, dict) or set(answer) != keys
            or not all(isinstance(answer[k], str) for k in keys)):
        return [f"answer does not follow the schema: {answer!r}"], [], False, False
    fatal, quote_soft, quote_ok = check_description(answer, readme)
    over = over_word_limits(answer, ["description"])
    return fatal, over + quote_soft, quote_ok, not over


# --- one repo ---

# Asks once, and once more if validation finds problems. The retry answer
# is kept unless it has fatal problems; a fatal problem left after the retry
# stops the run.
# Inputs: client; system; retry_note; messages; schema; check, a function of
#   the answer that returns (fatal, soft, quote_verified, word_limits_ok);
#   name, for the log.
# Returns: (final answer, its check result, first check result, attempts,
#   model that gave the final answer).
def ask_with_retry(client, system, retry_note, messages, schema, check, name):
    attempts = []
    answer, response, problem = ask(client, system, messages, schema)
    attempts.append(usage_of(response))
    first = ([problem], [], False, False) if problem else check(answer)
    final_answer, final, final_model = answer, first, attempts[0]["model"]

    if first[0] or first[1]:
        problems = first[0] + first[1]
        print(f"  [retry] {name}: {'; '.join(problems)}", flush=True)
        retry_messages = messages + [
            {"role": "assistant", "content": response.content},
            {"role": "user", "content": retry_note.format(
                problems="\n".join(f"- {p}" for p in problems))}]
        answer2, response2, problem2 = ask(client, system, retry_messages, schema)
        attempts.append(usage_of(response2))
        second = ([problem2], [], False, False) if problem2 else check(answer2)
        if not second[0]:
            final_answer, final, final_model = answer2, second, attempts[1]["model"]
        elif first[0]:
            raise ValidationFailed(f"{name}: {'; '.join(second[0])}")
    return final_answer, final, first, attempts, final_model


# Annotates one repo: one call, plus one retry if validation finds problems.
# Inputs: client; system; retry_note; repo, a dict from gather_inputs.
# Returns: the cache record for the repo.
def annotate_repo(client, system, retry_note, repo):
    sent_ids = [c["comment_id"] for c in repo["comments"]]
    messages = [{"role": "user", "content": build_user_message(
        repo["title"], repo["readme"], repo["comments"])}]
    final_answer, final, first, attempts, final_model = ask_with_retry(
        client, system, retry_note, messages, OUTPUT_SCHEMA,
        lambda answer: validate(answer, sent_ids, repo["readme"]), repo["key"])

    _, soft, quote_ok, words_ok = final
    return {
        "repo_key": repo["key"],
        "model": MODEL,
        "served_model": final_model,
        "annotated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "annotation": final_answer,
        "quote_verified": quote_ok,
        "word_limits_ok": words_ok,
        "remaining_problems": soft,
        "validation_retried": len(attempts) > 1,
        "first_attempt_problems": first[0] + first[1],
        "attempts": attempts,
        "comment_ids_sent": sent_ids,
        "comment_texts": {str(c["comment_id"]): comment_plain_text(c["text"])
                          for c in repo["comments"]},
        "n_author_reply": repo["n_author_reply"],
        "n_comments_other_total": repo["n_other_total"],
        "comment_cap_hit": repo["cap_hit"],
        "readme_status": repo["readme_status"],
        "readme_chars": len(repo["readme"]),
        "readme_truncated": repo["readme_truncated"],
    }


# Writes a description from the README alone, for a screened-out repo with
# no GitHub description: one call, plus one retry if validation finds problems.
# Inputs: client; system; retry_note; key, the repo_key; readme, cleaned and truncated.
# Returns: the cache record.
def describe_repo(client, system, retry_note, key, readme):
    messages = [{"role": "user", "content": f"<readme>\n{readme}\n</readme>"}]
    answer, final, first, attempts, final_model = ask_with_retry(
        client, system, retry_note, messages, DESCRIBE_SCHEMA,
        lambda a: validate_description(a, readme), key)
    _, soft, quote_ok, words_ok = final
    return {"repo_key": key, "model": MODEL, "served_model": final_model,
            "annotated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "description": answer["description"], "evidence_quote": answer["evidence_quote"],
            "quote_verified": quote_ok, "word_limits_ok": words_ok, "remaining_problems": soft,
            "validation_retried": len(attempts) > 1, "first_attempt_problems": first[0] + first[1],
            "attempts": attempts, "readme_chars": len(readme)}


# --- cache ---

# Reads the cache of LLM results.
# Inputs: none.
# Returns: a dict of cache key -> record.
def load_cache():
    return json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}


# Saves one record into the cache file right away (thread-safe), so a crash
# loses nothing that was already paid for.
# Inputs: cache, the shared dict; key; record.
# Returns: nothing.
def save_record(cache, key, record):
    with cache_lock:
        cache[key] = record
        tmp = CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, indent=1))
        tmp.replace(CACHE_FILE)


# Builds the cache key for a repo.
# Inputs: repo_key; prompt_hash.
# Returns: text.
def cache_key(repo_key, prompt_hash):
    return f"{repo_key}|{prompt_hash}|{MODEL}"


# --- counts and outputs ---

# Counts the labels for one repo and computes the shares.
# Inputs: labels, the comment_labels list; n_author_reply.
# Returns: a dict with n_<label> columns, n_author_reply, skeptical_share
#   and tried_share (blank when no comments were labelled).
def count_labels(labels, n_author_reply):
    counts = {column: 0 for column in COUNT_COLUMNS.values()}
    for item in labels:
        counts[COUNT_COLUMNS[item["label"]]] += 1
    total = len(labels)
    counts["n_author_reply"] = n_author_reply
    counts["skeptical_share"] = counts["n_skeptical"] / total if total else None
    counts["tried_share"] = counts["n_tried_it"] / total if total else None
    return counts


# Gets the GitHub repo description from fetch_github's cache.
# Inputs: key, the repo_key.
# Returns: the description, or "" if there is none.
def github_description(key):
    path = RAW_GITHUB / key.replace("/", "__") / "repo_p1.json"
    if not path.exists():
        return ""
    page = json.loads(path.read_text())
    body = page["body"] if page["status"] == 200 else {}
    return (body.get("description") or "").strip()


# Gathers everything one passed repo needs before its LLM call.
# Inputs: repo, a row of repos_dedup.csv as a dict; full_name, the current
#   GitHub owner/name.
# Returns: a dict with key, title, readme, readme_status, readme_truncated,
#   comments, n_other_total, n_author_reply, cap_hit.
def gather_inputs(repo, full_name):
    raw, status = load_readme(repo["repo_key"], full_name)
    cleaned = clean_readme(raw)
    comments = load_comments(repo["all_hn_ids"].split(";"))
    return {"key": repo["repo_key"], "title": comments["title"],
            "readme": cleaned[:README_MAX_CHARS], "readme_status": status,
            "readme_truncated": len(cleaned) > README_MAX_CHARS,
            "comments": comments["sent"], "n_other_total": comments["n_other_total"],
            "n_author_reply": comments["n_author_reply"], "cap_hit": comments["cap_hit"]}


# Builds one row of annotations.csv.
# Inputs: score_row, the repo's row of scores.csv; record, its cache record
#   (None for screened-out repos); n_author_reply for screened-out repos;
#   described, the describe_repo record for a screened-out repo with no
#   GitHub description and a README (else None).
# Returns: a row dict.
def annotation_row(score_row, record, n_author_reply=None, described=None):
    key = score_row["repo_key"]
    row = {"repo_key": key, "quadrant": score_row["quadrant"],
           "screened": score_row["screened"]}
    if record is None:
        description = github_description(key)
        if description:
            row.update(description_source="github", description=description)
        elif described is not None:
            row.update(description_source="readme-llm", description=described["description"],
                       evidence_quote=described["evidence_quote"],
                       quote_verified=described["quote_verified"],
                       word_limits_ok=described["word_limits_ok"],
                       served_model=described["served_model"])
        else:
            row.update(description_source="none", description=NO_DESCRIPTION)
        row["n_author_reply"] = n_author_reply
        return row
    a = record["annotation"]
    row.update(description_source="llm",
               **{f: a[f] for f in ["description", "evidence_quote", "problem", "category",
                                    "novelty", "novelty_reason", "crowded_space",
                                    "readme_quality"]},
               quote_verified=record["quote_verified"],
               word_limits_ok=record["word_limits_ok"],
               readme_status=record["readme_status"], readme_chars=record["readme_chars"],
               readme_truncated=record["readme_truncated"],
               n_comments_other_total=record["n_comments_other_total"],
               n_comments_sent=len(record["comment_ids_sent"]),
               comment_cap_hit=record["comment_cap_hit"],
               **count_labels(a["comment_labels"], record["n_author_reply"]),
               served_model=record["served_model"])
    return row


# Picks random LLM-labelled comments for the blind hand-check.
# Inputs: records, cache records of the passed repos; n; per_repo, the most
#   comments from one repo; seed.
# Returns: (hand-check rows, LLM label rows).
def handcheck_sample(records, n=HANDCHECK_SIZE, per_repo=HANDCHECK_PER_REPO, seed=SEED):
    pool = []
    for record in sorted(records, key=lambda r: r["repo_key"]):
        for item in record["annotation"]["comment_labels"]:
            pool.append((record["repo_key"], item["comment_id"], item["label"],
                         record["comment_texts"][str(item["comment_id"])]))
    random.Random(seed).shuffle(pool)
    picked, per = [], {}
    for repo, comment_id, label, text in pool:
        if per.get(repo, 0) < per_repo:
            picked.append((repo, comment_id, label, text))
            per[repo] = per.get(repo, 0) + 1
        if len(picked) == n:
            break
    sheet = [{"comment_id": c, "repo": r, "hn_link": f"https://news.ycombinator.com/item?id={c}",
              "comment_text": t, "human_label": ""} for r, c, _, t in picked]
    hidden = [{"comment_id": c, "llm_label": lab} for _, c, lab, _ in picked]
    return sheet, hidden


# Refreshes the hand-check files for the same comments: adds the parent
# comment and a link to the thread, and takes the LLM labels from the
# current records. human_label is left exactly as it is.
# Inputs: sheet, the hand-check table; records, cache records of the passed
#   repos; parents, comment_id -> parent text ("[post] <title>" for a
#   direct reply to the post).
# Returns: (updated sheet, LLM label table). Raises ValueError if a comment
#   has no current label.
def refresh_handcheck(sheet, records, parents):
    labels = {c["comment_id"]: c["label"] for r in records
              for c in r["annotation"]["comment_labels"]}
    ids = [int(i) for i in sheet["comment_id"]]
    missing = [i for i in ids if i not in labels or i not in parents]
    if missing:
        raise ValueError(f"hand-check comments with no current label or parent: {missing}")
    sheet = sheet.copy()
    sheet["context_link"] = [f"https://news.ycombinator.com/context?id={i}" for i in ids]
    sheet["parent_text"] = [parents[i] for i in ids]
    first = ["comment_id", "repo", "hn_link", "context_link", "parent_text", "comment_text"]
    sheet = sheet[first + [c for c in sheet.columns if c not in first]]
    hidden = pd.DataFrame({"comment_id": ids, "llm_label": [labels[i] for i in ids]})
    return sheet, hidden


# Compares the labels two prompt versions gave the same comments.
# Inputs: old_records and new_records, cache records.
# Returns: a crosstab (rows = old label, columns = new label, with totals).
def label_changes(old_records, new_records):
    old = {c["comment_id"]: c["label"] for r in old_records
           for c in r["annotation"]["comment_labels"]}
    new = {c["comment_id"]: c["label"] for r in new_records
           for c in r["annotation"]["comment_labels"]}
    both = [i for i in new if i in old]
    return pd.crosstab(pd.Series([old[i] for i in both], name="v1"),
                       pd.Series([new[i] for i in both], name="v2"),
                       margins=True, margins_name="total")


# --- running ---

# Annotates repos in parallel, skipping cached ones and saving each result.
# Stops at the first repo that fails validation (finished ones stay cached).
# Inputs: client; prompt (system, retry, hash); repos, input dicts; cache.
# Returns: a dict of repo_key -> record.
def run_batch(client, prompt, repos, cache):
    system, retry_note, prompt_hash = prompt
    done = {r["key"]: cache[cache_key(r["key"], prompt_hash)] for r in repos
            if cache_key(r["key"], prompt_hash) in cache}
    todo = [r for r in repos if r["key"] not in done]
    if done:
        print(f"  {len(done)} repos from cache, {len(todo)} to call", flush=True)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(annotate_repo, client, system, retry_note, r): r for r in todo}
        for future in as_completed(futures):
            key = futures[future]["key"]
            try:
                record = future.result()
            except Exception:
                pool.shutdown(wait=True, cancel_futures=True)
                raise
            save_record(cache, cache_key(key, prompt_hash), record)
            done[key] = record
            t = record["attempts"]
            print(f"  {key:<45} in={sum(a['input'] for a in t)} "
                  f"cache_r={sum(a['cache_read'] for a in t)} "
                  f"cache_w={sum(a['cache_write'] for a in t)} "
                  f"out={sum(a['output'] for a in t)} "
                  f"${sum(a['cost_usd'] for a in t):.4f}"
                  f"{'' if record['quote_verified'] is not False else ' QUOTE_UNVERIFIED'}",
                  flush=True)
    return done


# Prints a record in full.
# Inputs: record.
# Returns: nothing.
def print_full(record):
    shown = {k: v for k, v in record.items() if k not in ("comment_texts", "comment_ids_sent")}
    print(json.dumps(shown, indent=2))


# Checks whether a trial record passed every check.
# Inputs: record.
# Returns: True or False.
def trial_ok(record):
    return record["quote_verified"] is not False and record["word_limits_ok"]


# Prints the run summary.
# Inputs: df, the annotations table; records, the passed repos' records;
#   new_calls, records made in this run (annotations and descriptions);
#   described, the describe_repo records; old_records, the same repos'
#   records under prompt v1 (for the label comparison).
# Returns: nothing.
def print_summary(df, records, new_calls, described, old_records):
    llm = df[df["description_source"] == "llm"]
    print("\nSummary")
    print(f"  Repos annotated by the LLM: {len(llm)}; description_source: "
          f"{df['description_source'].value_counts().to_dict()}")
    retried = [r["repo_key"] for r in records if r["validation_retried"]]
    print(f"  Validation retries: {len(retried)} {retried if retried else ''}")
    print("  Validation failures left after retry: 0 fatal (a fatal one stops the run)")
    quote = llm["quote_verified"]
    checked = quote.notna().sum()
    print(f"  quote_verified: {int((quote == True).sum())} of {checked} with a quote "  # noqa: E712
          f"({(quote == True).sum() / checked:.0%}); "                                  # noqa: E712
          f"{int(quote.isna().sum())} 'insufficient README' (no quote)")
    print(f"  Word limits exceeded after retry: {int((~llm['word_limits_ok'].astype(bool)).sum())}")
    print(f"  Comment-cap hits: {int(llm['comment_cap_hit'].sum())} "
          f"{list(llm.loc[llm['comment_cap_hit'].astype(bool), 'repo_key'])}")
    print(f"  Missing READMEs: {int((llm['readme_status'] == 'missing').sum())}, "
          f"truncated: {int(llm['readme_truncated'].sum())}")
    served = pd.Series([r["served_model"] for r in records]).value_counts().to_dict()
    print(f"  Served by: {served}")
    print(f"  Description-only calls (screened, no GitHub description): {len(described)}; "
          f"quote_verified {sum(r['quote_verified'] is True for r in described)}, "
          f"'insufficient README' {sum(r['quote_verified'] is None for r in described)}")
    for label, recs in [("This run", new_calls),
                        ("All cached (this prompt+model, both prompts)", records + described)]:
        attempts = [a for r in recs for a in r["attempts"]]
        totals = {k: sum(a[k] for a in attempts)
                  for k in ["input", "cache_write", "cache_read", "output"]}
        cost = sum(a["cost_usd"] for a in attempts)
        print(f"  {label}: {len(attempts)} calls, tokens {totals}, est. cost ${cost:.2f}")
    print(f"  Category counts: {llm['category'].value_counts().to_dict()}")
    print(f"  Novelty counts: {llm['novelty'].value_counts().to_dict()}")
    print(f"  Crowded space: {llm['crowded_space'].value_counts().to_dict()}")
    print(f"  README quality: {llm['readme_quality'].value_counts().to_dict()}")
    if old_records:
        print("\nComment labels, prompt v1 -> v2 (same comments; rows v1, columns v2):")
        print(label_changes(old_records, records).to_string())

    inflated = df[df["quadrant"] == "Inflated"]
    print(f"\nInflated repos ({len(inflated)})")
    with pd.option_context("display.max_colwidth", 90, "display.width", 250):
        print(inflated[["repo_key", "description", "novelty", "crowded_space",
                        "n_tried_it", "n_skeptical"]].to_string(index=False))


# Runs the whole step.
# Inputs: none (reads the command-line options).
# Returns: nothing.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="only the first N passed repos")
    args = parser.parse_args()

    import anthropic
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic(max_retries=0)   # call_with_backoff does the retrying
    prompt = load_prompt()
    print(f"Model {MODEL}, effort {EFFORT}, prompt hash {prompt[2]}")

    scores = pd.read_csv(PROCESSED / "scores.csv")
    repos = pd.read_csv(PROCESSED / "repos_dedup.csv", dtype=str, keep_default_na=False)
    repos = repos.set_index("repo_key")
    names = pd.read_csv(PROCESSED / "github_repos.csv", keep_default_na=False)
    names = names.set_index("repo_key")["full_name_now"]
    passed = scores.loc[~scores["screened"], "repo_key"].tolist()
    if args.limit:
        passed = passed[:args.limit]

    print(f"Gathering inputs for {len(passed)} repos")
    inputs = [gather_inputs({"repo_key": k, **repos.loc[k].to_dict()}, names.get(k) or k)
              for k in passed]

    cache = load_cache()
    cached_before = set(cache)
    trial = inputs[:TRIAL_SIZE]
    print(f"\nTrial: {len(trial)} repos")
    records = run_batch(client, prompt, trial, cache)
    for r in trial:
        print(f"\n=== {r['key']} ===")
        print_full(records[r["key"]])
    bad = [r["key"] for r in trial if not trial_ok(records[r["key"]])]
    if bad:
        sys.exit(f"\nTrial: {bad} did not pass every check (see above); stopping before "
                 "the full run.")
    print(f"\nTrial: all {len(trial)} validated.")
    if args.limit and args.limit <= TRIAL_SIZE:
        return

    print(f"\nFull run: {len(inputs)} repos")
    records.update(run_batch(client, prompt, inputs, cache))
    if args.limit:
        return

    # Description-only calls: screened-out repos with no GitHub description
    # but a README.
    describe_prompt = load_prompt(DESCRIBE_FILE, DESCRIBE_RETRY_FILE, DESCRIBE_SCHEMA)
    described = {}
    for row in scores.to_dict("records"):
        key = row["repo_key"]
        if key in records or row["status"] != "ok" or github_description(key):
            continue
        raw, _ = load_readme(key, names.get(key) or key)
        readme = clean_readme(raw)[:README_MAX_CHARS]
        if not readme.strip():
            continue
        ckey = cache_key(key, describe_prompt[2])
        if ckey not in cache:
            save_record(cache, ckey, describe_repo(client, describe_prompt[0],
                                                   describe_prompt[1], key, readme))
        described[key] = cache[ckey]
    print(f"\nDescription-only (prompt hash {describe_prompt[2]}): {len(described)} repos")

    # annotations.csv: every repo, LLM, GitHub or README-LLM description.
    rows = []
    for row in scores.to_dict("records"):
        key = row["repo_key"]
        if key in records:
            rows.append(annotation_row(row, records[key]))
        else:
            hn_ids = repos.loc[key, "all_hn_ids"].split(";")
            rows.append(annotation_row(row, None, load_comments(hn_ids)["n_author_reply"],
                                       described.get(key)))
    df = pd.DataFrame(rows)
    for column in list(COUNT_COLUMNS.values()) + ["n_author_reply", "n_comments_sent",
                                                  "n_comments_other_total", "readme_chars"]:
        df[column] = df[column].astype("Int64")
    df.to_csv(PROCESSED / "annotations.csv", index=False)
    print(f"\nSaved {(PROCESSED / 'annotations.csv').relative_to(ROOT)} ({len(df)} rows)")

    # Step 7 hand-check: sample once and keep the same comments; refresh the
    # parent text, thread link and LLM labels; never touch human_label.
    if HANDCHECK_FILE.exists():
        sheet = pd.read_csv(HANDCHECK_FILE, dtype={"human_label": str}, keep_default_na=False)
        print(f"Kept the comments in {HANDCHECK_FILE.relative_to(ROOT)} (delete it to resample)")
    else:
        sheet = pd.DataFrame(handcheck_sample(list(records.values()))[0])
    parents = {c["comment_id"]: c["ancestors"][-1]["text"] if c["ancestors"]
               else f"[post] {c['post_title']}" for r in inputs for c in r["comments"]}
    sheet, hidden = refresh_handcheck(sheet, list(records.values()), parents)
    sheet.to_csv(HANDCHECK_FILE, index=False)
    hidden.to_csv(HANDCHECK_LLM_FILE, index=False)
    print(f"Saved {HANDCHECK_FILE.relative_to(ROOT)} and "
          f"{HANDCHECK_LLM_FILE.relative_to(ROOT)} ({len(sheet)} comments)")

    v1_hash = load_prompt(V1_PROMPT_FILE, RETRY_FILE)[2]
    old_records = [cache[cache_key(k, v1_hash)] for k in records
                   if cache_key(k, v1_hash) in cache]
    new_calls = [cache[k] for k in cache if k not in cached_before]
    print_summary(df, list(records.values()), new_calls, list(described.values()), old_records)


if __name__ == "__main__":
    main()
