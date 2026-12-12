#!/usr/bin/env python3

"""Measure cardinality-matched internal geometry."""

import json
from pathlib import Path

import numpy as np

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"

OUT = RESULTS / "matched-population-controls-v1"
OUT.mkdir(parents=True, exist_ok=True)

chronology = json.loads(
    (
        RESULTS / "chronological-enrichment-v1"
        / "chronological-background.json"
    ).read_text()
)

membership = json.loads(
    (
        RESULTS / "complete-historical-enrichment-v1"
        / "membership-manifest.json"
    ).read_text()
)

a = np.array(
    sorted(
        r["matrix_row"]
        for r in membership["originals"]
    ),
    dtype=int
)

b = np.array(
    sorted(
        chronology["snapshots"][0][
            "background_matrix_rows"
        ]
    ),
    dtype=int
)

assert len(a) == 60
assert len(b) == 863

rng = np.random.default_rng(42)

draws = np.array([
    np.sort(
        rng.choice(b, size=60, replace=False)
    )
    for _ in range(1000)
])

triangle = np.triu_indices(60, k=1)

def profile(distance):

    pairs = distance[triangle]

    nearest = distance.copy()
    np.fill_diagonal(nearest, np.inf)

    mean = float(pairs.mean())

    nn = float(
        np.median(nearest.min(axis=1))
    )

    return {
        "pairwise_mean": mean,
        "pairwise_std": float(pairs.std()),
        "pairwise_q05": float(np.quantile(pairs, .05)),
        "pairwise_q25": float(np.quantile(pairs, .25)),
        "pairwise_median": float(np.median(pairs)),
        "pairwise_q75": float(np.quantile(pairs, .75)),
        "pairwise_q95": float(np.quantile(pairs, .95)),
        "nearest_median": nn,
        "local_global_ratio": nn / mean,
    }

results = []

for name in (
    "R1-original",
    "R2-centred",
    "R3-pca200",
):

    path = (
        RESULTS / "historical-geometry-v1"
        / name / "geometry.npz"
    )

    with np.load(path, allow_pickle=False) as d:

        rows = d["matrix_rows"]
        distance = d["distance"]

    positions = {
        int(row): i
        for i, row in enumerate(rows)
    }

    def get_profile(population):

        ix = [
            positions[int(row)]
            for row in population
        ]

        return profile(
            distance[np.ix_(ix, ix)]
        )

    target = get_profile(a)

    controls = [
        get_profile(draw)
        for draw in draws
    ]

    statistics = {}

    print("\n" + name)

    print(
        f"{'Metric':22s}"
        f"{'Programme':>12s}"
        f"{'Null q05':>12s}"
        f"{'Null q50':>12s}"
        f"{'Null q95':>12s}"
        f"{'Percentile':>12s}"
    )

    for key, value in target.items():

        sample = np.array([
            r[key] for r in controls
        ])

        percentile = 100 * (
            np.sum(sample < value)
            + 0.5 * np.sum(sample == value)
        ) / len(sample)

        record = {
            "programme": value,
            "null_q05": float(
                np.quantile(sample, .05)
            ),
            "null_median": float(
                np.median(sample)
            ),
            "null_q95": float(
                np.quantile(sample, .95)
            ),
            "empirical_percentile": float(percentile),
        }

        statistics[key] = record

        print(
            f"{key:22s}"
            f"{value:12.6f}"
            f"{record['null_q05']:12.6f}"
            f"{record['null_median']:12.6f}"
            f"{record['null_q95']:12.6f}"
            f"{percentile:12.2f}"
        )

    results.append({
        "representation": name,
        "programme_profile": target,
        "statistics": statistics,
        "control_profiles": controls,
    })

output = {
    "experiment": "cardinality-matched-geometry-v1",
    "seed": 42,
    "draws": len(draws),
    "population_per_draw": 60,
    "candidate_population": len(b),
    "programme_rows": a.tolist(),
    "control_rows": draws.tolist(),
    "representations": results,
}

path = OUT / "cardinality-matched-geometry.json"

path.write_text(
    json.dumps(output, indent=2, allow_nan=False)
    + "\n"
)

print("\nSaved:", path)
