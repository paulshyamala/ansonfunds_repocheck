"""Tests on the committed tables: the facts the offline steps need from the raw
GitHub responses are in data/processed/github_repos.csv, and no offline step
reads data/raw/github/ (which is not committed).

Inputs:  data/processed/github_repos.csv, signals.csv, annotations.csv,
         data/raw/readmes/ and the source of the pipeline steps in src/.
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from signals import load_inputs

PROCESSED = ROOT / "data" / "processed"
OFFLINE_STEPS = ["verify_counts", "extract_repos", "signals", "score", "annotate",
                 "agreement", "rank"]


# Reads github_repos.csv as the steps do (blank text stays "").
# Inputs: none.
# Returns: a DataFrame.
def github_repos():
    return pd.read_csv(PROCESSED / "github_repos.csv", keep_default_na=False)


# Every repo has the three columns; every live repo's README path points to
# a committed file in data/raw/readmes/, and deleted repos have none.
# Inputs: none.
# Returns: nothing; fails if a column or file is missing.
def test_github_repos_has_the_columns_and_readmes_exist():
    github = github_repos()
    assert {"github_description", "readme_path", "pulls_missing"} <= set(github.columns)
    live = github[github["status"] == "ok"]
    assert (live["readme_path"] != "").all()
    assert all(p.startswith("data/raw/readmes/") and (ROOT / p).exists()
               for p in live["readme_path"])
    gone = github[github["status"] != "ok"]
    assert (gone["readme_path"] == "").all() and (gone["github_description"] == "").all()


# signals.py takes pulls_missing from the column, and signals.csv agrees.
# Inputs: none.
# Returns: nothing; fails if the sets differ.
def test_pulls_missing_column_feeds_signals():
    github = github_repos()
    from_column = set(github.loc[github["pulls_missing"].astype(str) == "True", "repo_key"])
    assert len(from_column) == 3
    assert load_inputs()["pulls_missing"] == from_column
    signals = pd.read_csv(PROCESSED / "signals.csv")
    assert set(signals.loc[signals["dq_pulls_missing"], "repo_key"]) == from_column


# Screened-out repos described from GitHub use the github_description column.
# Inputs: none.
# Returns: nothing; fails if a description differs.
def test_github_descriptions_match_annotations():
    notes = pd.read_csv(PROCESSED / "annotations.csv", keep_default_na=False)
    notes = notes[notes["description_source"] == "github"]
    descriptions = github_repos().set_index("repo_key")["github_description"]
    assert len(notes) > 0
    assert (notes["description"].values == descriptions[notes["repo_key"]].values).all()


# No offline step refers to the raw GitHub folder.
# Inputs: none.
# Returns: nothing; fails if a step's source mentions it.
def test_offline_steps_never_read_raw_github():
    for step in OFFLINE_STEPS:
        source = (ROOT / "src" / f"{step}.py").read_text()
        assert "RAW_GITHUB" not in source and '"raw" / "github"' not in source, step
