"""Tests for run_pipeline.py: which steps each mode runs, in what order, and
that the run stops at the first failing step.

Inputs:  none. No step is actually run (subprocess.run is replaced).
Outputs: pass or fail for each test.

Run: python -m pytest tests
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_pipeline
from run_pipeline import REFETCH, REPRODUCE


# Reproduce mode runs only the offline steps, in pipeline order, and annotate
# and rank never call the API.
# Inputs: none.
# Returns: nothing; fails if a step is wrong.
def test_reproduce_steps():
    assert [(n, s) for n, s, _ in REPRODUCE] == [
        (2, "verify_counts"), (3, "extract_repos"), (6, "signals"), (7, "score"),
        (8, "annotate"), (9, "agreement"), (10, "rank")]
    args = {s: a for _, s, a in REPRODUCE}
    assert args["annotate"] == ["--cache-only"] and args["rank"] == ["--cache-only"]


# Refetch mode runs every step, fetch steps included, in pipeline order.
# Inputs: none.
# Returns: nothing; fails if a step is wrong.
def test_refetch_steps():
    assert [s for _, s, _ in REFETCH] == [
        "fetch_hn", "verify_counts", "extract_repos", "fetch_github", "fetch_github",
        "check_insiders", "signals", "score", "annotate", "agreement", "rank"]
    assert [n for n, _, _ in REFETCH] == [1, 2, 3, 4, 4, 5, 6, 7, 8, 9, 10]
    assert "--after-window" in REFETCH[4][2]
    assert all("--cache-only" not in a for _, _, a in REFETCH)


# A step that fails stops the run, after printing its "Step N/10" line.
# Inputs: monkeypatch and capsys, from pytest.
# Returns: nothing; fails if the run goes on.
def test_failing_step_stops_the_run(monkeypatch, capsys):
    monkeypatch.setattr(run_pipeline.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1))
    with pytest.raises(SystemExit):
        run_pipeline.run_step(6, "signals", [])
    assert "Step 6/10: signals" in capsys.readouterr().out
