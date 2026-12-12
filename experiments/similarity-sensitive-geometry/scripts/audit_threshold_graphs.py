#!/usr/bin/env python3

"""Audit the structural basis of threshold replication robustness."""

import json
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/similarity-geometry-v1"
OUT = BASE / "results/threshold-graph-audit-v1"

OUT.mkdir(parents=True, exist_ok=True)

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

THRESHOLDS = [
    0.85, 0.90, 0.925, 0.95, 0.975, 0.99
]

summary = {}

for name in NAMES:
    with np.load(
        SOURCE / name / "geometry.npz",
        allow_pickle=False
    ) as data:
        cosine = data["cosine"]

    n = len(cosine)
    results = []

    print(f"\n{name}")

    print(
        f"{'threshold':>10}"
        f"{'edges':>10}"
        f"{'isolated':>10}"
        f"{'components':>12}"
        f"{'largest':>10}"
        f"{'noncliques':>12}"
        f"{'open wedges':>14}"
        f"{'weight sum':>12}"
    )

    for threshold in THRESHOLDS:
        a = cosine >= threshold

        np.fill_diagonal(a, False)

        degree = a.sum(axis=1).astype(np.int64)

        graph = csr_matrix(a.astype(np.int64))

        component_count, labels = connected_components(
            graph,
            directed=False
        )

        sizes = np.bincount(labels)

        component_edges = np.bincount(
            labels,
            weights=degree
        ) / 2

        clique_edges = sizes * (sizes - 1) / 2

        nonclique = component_edges < clique_edges

        wedges = int(
            np.sum(degree * (degree - 1) // 2)
        )

        # Each triangle contributes three closed wedges.
        closed_wedges = int(
            (graph @ graph).multiply(graph).sum() // 2
        )

        open_wedges = wedges - closed_wedges

        result = {
            "threshold": threshold,
            "population": n,
            "edges": int(degree.sum() // 2),
            "isolated": int(np.count_nonzero(degree == 0)),
            "component_count": int(component_count),
            "largest_component": int(sizes.max()),
            "nonclique_components": int(nonclique.sum()),
            "objects_in_nonclique_components": int(
                sizes[nonclique].sum()
            ),
            "wedges": wedges,
            "closed_wedges": closed_wedges,
            "open_wedges": open_wedges,
            "transitivity": (
                closed_wedges / wedges if wedges else None
            ),
            "inverse_neighbourhood_weight_sum": float(
                np.sum(1 / (degree + 1))
            ),
            "component_sizes": sorted(
                sizes.tolist(), reverse=True
            )
        }

        results.append(result)

        print(
            f"{threshold:10.3f}"
            f"{result['edges']:10d}"
            f"{result['isolated']:10d}"
            f"{component_count:12d}"
            f"{sizes.max():10d}"
            f"{nonclique.sum():12d}"
            f"{open_wedges:14d}"
            f"{result['inverse_neighbourhood_weight_sum']:12.3f}"
        )

    summary[name] = results

(OUT / "summary.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False) + "\n"
)

print(f"\nResults: {OUT}")
