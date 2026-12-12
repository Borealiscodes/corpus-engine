#!/usr/bin/env python3

"""Audit length matching feasibility for E7d controls."""

import hashlib
import json
from pathlib import Path

import numpy as np

from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

OUT = RESULTS / "matched-population-controls-v1"
OUT.mkdir(parents=True, exist_ok=True)

chronology = json.loads(CHRONOLOGY.read_text())
membership = json.loads(MEMBERSHIP.read_text())

preceding = set(
    chronology["snapshots"][0]["background_matrix_rows"]
)

originals = sorted(
    membership["originals"],
    key=lambda r: r["matrix_row"]
)

background = sorted(
    [
        r for r in chronology["background"]
        if r["matrix_row"] in preceding
    ],
    key=lambda r: r["matrix_row"]
)

assert len(originals) == 60
assert len(background) == 863

a = np.array(
    [r["source_tokens"] for r in originals],
    dtype=float
)

b = np.array(
    [r["source_tokens"] for r in background],
    dtype=float
)

assert np.all(a > 0)
assert np.all(b > 0)

cost = np.abs(
    np.log(a[:, None]) - np.log(b[None, :])
)

ii, jj = linear_sum_assignment(cost)

assert len(ii) == 60
assert len(set(jj)) == 60

errors = cost[ii, jj]
factors = np.exp(errors)

print("=== Optimal length assignment ===")

print("Programme total tokens:", int(a.sum()))
print("Matched total tokens:", int(b[jj].sum()))
print("Programme median:", np.median(a))
print("Matched median:", np.median(b[jj]))
print("Mean absolute log error:", errors.mean())
print("Median multiplicative error:", np.median(factors))
print("Maximum multiplicative error:", factors.max())

print("\n=== Exact caliper feasibility ===")

tests = []

for factor in (
    1.05, 1.10, 1.15, 1.20,
    1.25, 1.50, 2.00, 3.00
):

    allowed = cost <= np.log(factor)

    matching = maximum_bipartite_matching(
        csr_matrix(allowed),
        perm_type="column"
    )

    matched = int(np.sum(matching >= 0))

    record = {
        "factor": factor,
        "maximum_matching": matched,
        "complete": matched == 60,
        "candidate_union": int(
            allowed.any(axis=0).sum()
        ),
    }

    tests.append(record)

    print(
        f"Factor={factor:.2f} "
        f"matched={matched:2d}/60 "
        f"union={record['candidate_union']:3d} "
        f"complete={record['complete']}"
    )

# Find the smallest multiplicative caliper admitting
# a complete one-to-one assignment.

thresholds = np.unique(cost)

lo = 0
hi = len(thresholds) - 1

while lo < hi:

    mid = (lo + hi) // 2

    matching = maximum_bipartite_matching(
        csr_matrix(cost <= thresholds[mid]),
        perm_type="column"
    )

    if np.sum(matching >= 0) == 60:
        hi = mid
    else:
        lo = mid + 1

minimum_caliper = float(
    np.exp(thresholds[lo])
)

print(
    "\nMinimum feasible multiplicative caliper:",
    minimum_caliper
)

summary = {
    "experiment": "matched-control-feasibility-v1",
    "programme_population": len(originals),
    "candidate_population": len(background),
    "programme_total_tokens": int(a.sum()),
    "matched_total_tokens": int(b[jj].sum()),
    "programme_median_tokens": float(np.median(a)),
    "matched_median_tokens": float(np.median(b[jj])),
    "mean_absolute_log_error": float(errors.mean()),
    "median_multiplicative_error": float(
        np.median(factors)
    ),
    "maximum_multiplicative_error": float(
        factors.max()
    ),
    "minimum_feasible_caliper": minimum_caliper,
    "caliper_tests": tests,
    "optimal_assignment": [
        {
            "programme_row": originals[i]["matrix_row"],
            "control_row": background[j]["matrix_row"],
            "programme_tokens": int(a[i]),
            "control_tokens": int(b[j]),
            "multiplicative_error": float(
                np.exp(cost[i, j])
            ),
        }
        for i, j in zip(ii, jj)
    ],
    "inputs": {
        str(p): hashlib.sha256(
            p.read_bytes()
        ).hexdigest()
        for p in (CHRONOLOGY, MEMBERSHIP)
    },
}

path = OUT / "matching-feasibility.json"

path.write_text(
    json.dumps(summary, indent=2, allow_nan=False)
    + "\n"
)

print("\nSaved:", path)
