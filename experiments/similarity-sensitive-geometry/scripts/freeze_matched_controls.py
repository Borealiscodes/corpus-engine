#!/usr/bin/env python3

"""Freeze cardinality and length-matched control families."""

import hashlib
import json
from pathlib import Path

import numpy as np

from scipy.optimize import linear_sum_assignment

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"
OUT = RESULTS / "matched-population-controls-v1"

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

FEASIBILITY = OUT / "matching-feasibility.json"
CARDINALITY = OUT / "cardinality-matched-geometry.json"

chronology = json.loads(CHRONOLOGY.read_text())
membership = json.loads(MEMBERSHIP.read_text())
feasibility = json.loads(FEASIBILITY.read_text())
reference = json.loads(CARDINALITY.read_text())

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

a_rows = np.array([
    r["matrix_row"] for r in originals
], dtype=int)

b_rows = np.array([
    r["matrix_row"] for r in background
], dtype=int)

a = np.array([
    r["source_tokens"] for r in originals
], dtype=float)

b = np.array([
    r["source_tokens"] for r in background
], dtype=float)

assert len(a) == 60
assert len(b) == 863
assert not set(a_rows) & set(b_rows)

cost = np.abs(
    np.log(a[:, None]) - np.log(b[None, :])
)

positions = {
    int(row): i
    for i, row in enumerate(b_rows)
}

rng = np.random.default_rng(137)

DRAWS = 30

families = []


def record_family(
    condition,
    selected,
    assignment=None,
    caliper=None,
    attempt=None
):

    selected = np.asarray(selected, dtype=int)

    assert len(selected) == 60
    assert len(set(selected)) == 60

    lengths = b[selected]

    sorted_error = np.abs(
        np.sort(np.log(a))
        - np.sort(np.log(lengths))
    )

    record = {
        "condition": condition,
        "matrix_rows": sorted(
            b_rows[selected].tolist()
        ),
        "population": len(selected),
        "source_tokens": int(lengths.sum()),
        "median_tokens": float(
            np.median(lengths)
        ),
        "token_ratio": float(
            lengths.sum() / a.sum()
        ),
        "sorted_mean_log_error": float(
            sorted_error.mean()
        ),
        "sorted_max_factor": float(
            np.exp(sorted_error.max())
        ),
        "caliper": caliper,
        "attempt": attempt,
    }

    if assignment is not None:

        ii, jj = assignment

        errors = cost[ii, jj]

        record["assignment_mean_log_error"] = float(
            errors.mean()
        )

        record["assignment_max_factor"] = float(
            np.exp(errors.max())
        )

        assert (
            record["assignment_max_factor"]
            <= caliper + 1e-12
        )

        record["assignment"] = [
            {
                "programme_row": int(a_rows[i]),
                "control_row": int(b_rows[j]),
                "programme_tokens": int(a[i]),
                "control_tokens": int(b[j]),
                "factor": float(
                    np.exp(cost[i, j])
                ),
            }
            for i, j in zip(ii, jj)
        ]

    families.append(record)


# Reuse the first 30 previously frozen random families.
# Selection does not depend on their measured geometry.

for draw in reference["control_rows"][:DRAWS]:

    selected = [
        positions[int(row)]
        for row in draw
    ]

    record_family(
        "cardinality",
        selected
    )


# Randomized constrained assignment.
# The perturbation affects selection but not feasibility.

for condition, caliper in (
    ("length_tight", 1.50),
    ("length_relaxed", 2.00),
):

    allowed = cost <= np.log(caliper)

    seen = set()
    accepted = 0

    for attempt in range(1, 10001):

        temperature = (
            0.25 * np.log(caliper)
        )

        perturbation = rng.gumbel(
            loc=0,
            scale=temperature,
            size=cost.shape
        )

        randomized = np.where(
            allowed,
            cost + perturbation,
            np.inf
        )

        ii, jj = linear_sum_assignment(
            randomized
        )

        assert len(ii) == 60
        assert allowed[ii, jj].all()

        key = tuple(sorted(jj.tolist()))

        if key in seen:
            continue

        seen.add(key)

        record_family(
            condition,
            jj,
            assignment=(ii, jj),
            caliper=caliper,
            attempt=attempt
        )

        accepted += 1

        if accepted == DRAWS:
            break

    assert accepted == DRAWS, (
        condition,
        accepted
    )


def ensemble_statistics(group):

    sets = [
        set(r["matrix_rows"])
        for r in group
    ]

    intersections = np.array([
        len(sets[i] & sets[j])
        for i in range(len(sets))
        for j in range(i)
    ], dtype=float)

    jaccard = intersections / (
        120 - intersections
    )

    counts = {}

    for s in sets:

        for row in s:
            counts[row] = counts.get(row, 0) + 1

    frequencies = np.array(
        list(counts.values()),
        dtype=float
    )

    effective_pool = (
        frequencies.sum() ** 2
        / np.sum(frequencies ** 2)
    )

    return {
        "families": len(group),
        "unique_manuscripts": len(counts),
        "effective_participating_pool": float(
            effective_pool
        ),
        "mean_pairwise_overlap": float(
            intersections.mean()
        ),
        "minimum_pairwise_overlap": int(
            intersections.min()
        ),
        "maximum_pairwise_overlap": int(
            intersections.max()
        ),
        "mean_jaccard": float(
            jaccard.mean()
        ),
        "mean_token_ratio": float(
            np.mean([
                r["token_ratio"]
                for r in group
            ])
        ),
        "mean_sorted_log_error": float(
            np.mean([
                r["sorted_mean_log_error"]
                for r in group
            ])
        ),
    }


summary = {}

for condition in (
    "cardinality",
    "length_tight",
    "length_relaxed",
):

    group = [
        r for r in families
        if r["condition"] == condition
    ]

    summary[condition] = ensemble_statistics(group)

    for i, r in enumerate(group):

        r["family_id"] = (
            f"{condition}-{i:03d}"
        )

    print("\n" + condition)

    print(json.dumps(
        summary[condition],
        indent=2
    ))

assert len(families) == 90

output = {
    "experiment": "matched-control-populations-v1",
    "seed": 137,
    "programme_rows": a_rows.tolist(),
    "programme_tokens": int(a.sum()),
    "candidate_population": len(b),
    "training_cutoff": "2026-08-29",
    "families": families,
    "ensemble_statistics": summary,
    "inputs": {
        str(p): hashlib.sha256(
            p.read_bytes()
        ).hexdigest()
        for p in (
            CHRONOLOGY,
            MEMBERSHIP,
            FEASIBILITY,
            CARDINALITY,
        )
    },
}

path = OUT / "control-populations.json"

path.write_text(
    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ) + "\n"
)

print("\nSaved:", path)
print("SHA256:", hashlib.sha256(
    path.read_bytes()
).hexdigest())
