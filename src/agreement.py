"""Step 9 of 10: compare your hand labels with the LLM's labels on the hand-check sample.

Inputs:  data/processed/handcheck_comments.csv (your human_label filled in)
         and data/processed/handcheck_llm_labels.csv (the LLM's labels,
         kept apart so you label blind). Both are written by annotate.py.
Outputs: printed % agreement, Cohen's kappa and a confusion table.

Run: python src/agreement.py
"""
import sys
from pathlib import Path

import pandas as pd

from annotate import HANDCHECK_FILE, HANDCHECK_LLM_FILE, LABELS


# Joins the human and LLM labels and checks the human ones are filled in.
# Inputs: human, the hand-check sheet; llm, the hidden LLM labels.
# Returns: a table with comment_id, human_label and llm_label.
def join_labels(human, llm):
    human = human.assign(human_label=human["human_label"].fillna("").astype(str).str.strip())
    blank = human["human_label"] == ""
    if blank.any():
        sys.exit(f"ERROR {blank.sum()} comments have no human_label yet: "
                 f"{human.loc[blank, 'comment_id'].tolist()}")
    bad = ~human["human_label"].isin(LABELS)
    if bad.any():
        sys.exit(f"ERROR unknown labels {human.loc[bad, 'human_label'].tolist()}; "
                 f"use one of {LABELS}")
    both = human.merge(llm, on="comment_id", how="outer", indicator=True)
    if (both["_merge"] != "both").any():
        sys.exit("ERROR the two files do not hold the same comment ids")
    return both[["comment_id", "human_label", "llm_label"]]


# Share of comments where both labels match.
# Inputs: both, the table from join_labels.
# Returns: a number from 0 to 1.
def agreement(both):
    return (both["human_label"] == both["llm_label"]).mean()


# Cohen's kappa: agreement corrected for the agreement expected by chance.
# Inputs: both, the table from join_labels.
# Returns: kappa (1 = perfect, 0 = chance level).
def cohen_kappa(both):
    observed = agreement(both)
    human = both["human_label"].value_counts(normalize=True)
    llm = both["llm_label"].value_counts(normalize=True)
    expected = sum(human.get(label, 0) * llm.get(label, 0) for label in LABELS)
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


# Prints the comparison.
# Inputs: none.
# Returns: nothing.
def main():
    human = pd.read_csv(HANDCHECK_FILE, dtype={"human_label": str})
    llm = pd.read_csv(HANDCHECK_LLM_FILE)
    both = join_labels(human, llm)
    print(f"Comments: {len(both)}")
    print(f"Agreement: {agreement(both):.0%} "
          f"({(both['human_label'] == both['llm_label']).sum()} of {len(both)})")
    print(f"Cohen's kappa: {cohen_kappa(both):.2f}")
    print("\nConfusion table (rows = human, columns = LLM)")
    table = pd.crosstab(both["human_label"], both["llm_label"], margins=True, margins_name="total")
    print(table.to_string())
    wrong = both[both["human_label"] != both["llm_label"]]
    if len(wrong):
        print("\nDisagreements")
        print(wrong.to_string(index=False))


if __name__ == "__main__":
    main()
