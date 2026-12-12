#!/usr/bin/env python3

"""Scale-matched and density-matched threshold graph comparisons."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components


BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"
DUPLICATION = BASE / "results/controlled-duplication-v1"
OUT = BASE / "results/matched-thresholds-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

SCALES = [
    0.005, 0.01, 0.025, 0.05,
    0.10, 0.15, 0.20, 0.30,
    0.50, 0.75, 1.00
]

DENSITIES = [
    0.0001, 0.0005, 0.001,
    0.005, 0.01, 0.025,
    0.05, 0.10, 0.25, 0.50
]

MULTIPLICITIES = [1, 2, 5, 10, 20, 50, 100]

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def graph_statistics(adjacency):
    a = adjacency.copy()
    np.fill_diagonal(a, False)

    n = len(a)

    degree = a.sum(axis=1).astype(np.int64)

    graph = csr_matrix(a.astype(np.int64))

    count, labels = connected_components(
        graph, directed=False
    )

    sizes = np.bincount(labels)

    component_edges = np.bincount(
        labels, weights=degree
    ) / 2

    nonclique = (
        component_edges < sizes * (sizes - 1) / 2
    )

    wedges = int(
        np.sum(degree * (degree - 1) // 2)
    )

    closed = int(
        (graph @ graph).multiply(graph).sum() // 2
    )

    edges = int(degree.sum() // 2)

    return {
        "edges": edges,
        "density": edges / (n * (n - 1) / 2),
        "isolated": int(np.count_nonzero(degree == 0)),
        "isolated_fraction": float(np.mean(degree == 0)),
        "components": int(count),
        "largest_component": int(sizes.max()),
        "nonclique_components": int(nonclique.sum()),
        "open_wedges": wedges - closed,
        "open_wedge_fraction": (
            (wedges - closed) / wedges
            if wedges else 0.0
        ),
        "weight_sum": float(np.sum(1 / (degree + 1)))
    }


def duplication_statistics(adjacency, targets):
    a = adjacency.astype(np.float64)

    n = len(a)

    baseline = np.sum(1 / a.sum(axis=1))

    cases = []
    vectors = []

    for name, indices in targets.items():
        for copies in MULTIPLICITIES:
            m = np.ones(n)

            m[indices["indices"]] = copies

            cases.append((name, copies))
            vectors.append(m)

    m = np.stack(vectors, axis=1)

    totals = np.sum(m / (a @ m), axis=0)

    ratios = totals / baseline

    records = []

    for (target, copies), ratio in zip(cases, ratios):
        records.append({
            "target": target,
            "copies": copies,
            "ratio": float(ratio)
        })

    return records


def main():
    start = time.monotonic()

    duplication_path = DUPLICATION / "summary.json"

    duplication = json.loads(
        duplication_path.read_text()
    )

    summary = {
        "experiment": "matched-thresholds-v1",
        "normalized_scales": SCALES,
        "target_edge_densities": DENSITIES,
        "multiplicities": MULTIPLICITIES,
        "duplication_sha256": sha256(duplication_path),
        "representations": {},
        "cross_representation": []
    }

    edge_masks = {}
    reference_rows = None

    for name in NAMES:
        path = SOURCE / name / "geometry.npz"

        with np.load(path, allow_pickle=False) as data:
            distance = data["distance"]
            rows = data["matrix_rows"]

        if reference_rows is None:
            reference_rows = rows.copy()
        else:
            assert np.array_equal(reference_rows, rows)

        n = len(rows)

        upper = np.triu_indices(n, k=1)

        pairwise = distance[upper]

        median = float(np.median(pairwise))

        targets = duplication[
            "representations"
        ][name]["targets"]

        conditions = {
            "scale_matched": [
                (scale, scale * median)
                for scale in SCALES
            ],
            "density_matched": [
                (
                    density,
                    float(np.quantile(
                        pairwise,
                        density,
                        method="higher"
                    ))
                )
                for density in DENSITIES
            ]
        }

        rep = {
            "input_sha256": sha256(path),
            "median_distance": median,
            "conditions": {}
        }

        for condition, settings in conditions.items():
            print(f"\n{name}: {condition}")

            print(
                f"{'setting':>10}"
                f"{'threshold':>12}"
                f"{'density':>12}"
                f"{'isolated':>10}"
                f"{'largest':>10}"
                f"{'open frac':>12}"
                f"{'weight sum':>12}"
                f"{'min ratio':>12}"
                f"{'max ratio':>12}",
                flush=True
            )

            results = []

            for setting, cutoff in settings:
                adjacency = distance <= cutoff

                np.fill_diagonal(adjacency, True)

                stats = graph_statistics(adjacency)

                interventions = duplication_statistics(
                    adjacency, targets
                )

                ratios = [
                    r["ratio"]
                    for r in interventions
                    if r["copies"] == 100
                ]

                record = {
                    "setting": setting,
                    "distance_cutoff": cutoff,
                    "cosine_threshold": 1 - cutoff,
                    **stats,
                    "minimum_100_copy_ratio": min(ratios),
                    "maximum_100_copy_ratio": max(ratios),
                    "duplication_interventions": interventions
                }

                results.append(record)

                edge_masks[
                    name, condition, setting
                ] = np.packbits(adjacency[upper])

                print(
                    f"{setting:10.4g}"
                    f"{1-cutoff:12.6f}"
                    f"{stats['density']:12.6f}"
                    f"{stats['isolated']:10d}"
                    f"{stats['largest_component']:10d}"
                    f"{stats['open_wedge_fraction']:12.6f}"
                    f"{stats['weight_sum']:12.3f}"
                    f"{min(ratios):12.6f}"
                    f"{max(ratios):12.6f}",
                    flush=True
                )

            rep["conditions"][condition] = results

        summary["representations"][name] = rep

    for i, a in enumerate(NAMES):
        for b in NAMES[i + 1:]:
            for condition, settings in (
                ("scale_matched", SCALES),
                ("density_matched", DENSITIES)
            ):
                print(f"\n{a} versus {b}: {condition}")

                for setting in settings:
                    x = edge_masks[a, condition, setting]
                    y = edge_masks[b, condition, setting]

                    intersection = int(
                        np.unpackbits(x & y).sum()
                    )

                    union = int(
                        np.unpackbits(x | y).sum()
                    )

                    jaccard = (
                        intersection / union
                        if union else 1.0
                    )

                    summary["cross_representation"].append({
                        "a": a,
                        "b": b,
                        "condition": condition,
                        "setting": setting,
                        "intersection": intersection,
                        "union": union,
                        "edge_jaccard": jaccard
                    })

                    print(
                        f"  {setting:.5g}: "
                        f"edge Jaccard={jaccard:.6f}"
                    )

    summary["elapsed_seconds"] = time.monotonic() - start

    (OUT / "summary.json").write_text(
        json.dumps(
            summary, indent=2, allow_nan=False
        ) + "\n"
    )

    print(f"\nResults: {OUT}")

    print(
        f"Elapsed: {summary['elapsed_seconds']:.2f}s"
    )


if __name__ == "__main__":
    main()
