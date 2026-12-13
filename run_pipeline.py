"""Run the pipeline, one step after another, and stop at the first error.

Default (reproduce): runs every step that works offline from the committed
files, in order: 2 verify_counts, 3 extract_repos, 6 signals, 7 score,
8 annotate, 9 agreement, 10 rank. The fetch steps (1 fetch_hn, 4 fetch_github,
5 check_insiders) are skipped and the committed data is used. annotate and
rank run with --cache-only: they never call the API and stop if a result is
missing from the LLM caches. No API key or token is needed.

--refetch: the full pipeline with API calls (GITHUB_TOKEN and
ANTHROPIC_API_KEY in .env): 1 fetch_hn, 2 verify_counts, 3 extract_repos,
4 fetch_github and fetch_github --after-window, 5 check_insiders, 6 signals,
7 score, 8 annotate, 9 agreement, 10 rank. The fetch steps run with
--refresh, so the saved API responses are replaced. GitHub data changes
daily, so the results will differ from the committed ones.

Inputs:  the committed files in data/ and prompts/ (reproduce), or the APIs
         (--refetch).
Outputs: whatever each step writes (see each script's docstring).

Run: python run_pipeline.py            (reproduce from the committed files)
     python run_pipeline.py --refetch  (fetch everything again)
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N_STEPS = 10

# (pipeline step number, script in src/, arguments)
REPRODUCE = [
    (2, "verify_counts", []),
    (3, "extract_repos", []),
    (6, "signals", []),
    (7, "score", []),
    (8, "annotate", ["--cache-only"]),
    (9, "agreement", []),
    (10, "rank", ["--cache-only"]),
]
REFETCH = [
    (1, "fetch_hn", ["--start", "2026-11-23", "--end", "2026-11-29", "--refresh"]),
    (2, "verify_counts", []),
    (3, "extract_repos", []),
    (4, "fetch_github", ["--refresh"]),
    (4, "fetch_github", ["--after-window", "--refresh"]),
    (5, "check_insiders", []),
    (6, "signals", []),
    (7, "score", []),
    (8, "annotate", []),
    (9, "agreement", []),
    (10, "rank", []),
]


# Runs one step as its own process and stops the program if it fails.
# Inputs: number, the pipeline step; script, its name in src/; args, its arguments.
# Returns: nothing.
def run_step(number, script, args):
    name = " ".join([script] + args)
    print(f"\nStep {number}/{N_STEPS}: {name}", flush=True)
    result = subprocess.run([sys.executable, str(ROOT / "src" / f"{script}.py"), *args],
                            cwd=ROOT)
    if result.returncode != 0:
        sys.exit(f"\nERROR Step {number}/{N_STEPS} ({name}) failed with exit code "
                 f"{result.returncode}; stopping.")


# Runs the chosen steps in order.
# Inputs: none (reads the command-line options).
# Returns: nothing.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refetch", action="store_true",
                        help="fetch everything again from the APIs (results will differ)")
    args = parser.parse_args()
    if args.refetch:
        steps = REFETCH
        print("WARNING: --refetch calls the HN, GitHub and Anthropic APIs and replaces the "
              "saved responses. GitHub data changes daily, so the results will differ from "
              "the committed ones.")
    else:
        steps = REPRODUCE
        print("Reproduce mode: the HN and GitHub fetch steps (1 fetch_hn, 4 fetch_github, "
              "5 check_insiders) are skipped and the committed data is used. annotate and "
              "rank read the LLM caches only (no API calls).")
    for number, script, step_args in steps:
        run_step(number, script, step_args)
    print(f"\nDone: {len(steps)} steps ran.")


if __name__ == "__main__":
    main()
