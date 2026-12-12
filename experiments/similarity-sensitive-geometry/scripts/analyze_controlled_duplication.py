#!/usr/bin/env python3

"""Exact duplication interventions using aggregate multiplicities."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from analyze_similarity_geometry import diversity


BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/similarity-geometry-v1"
OPT = BASE / "results/optimized-diversity-v1"
OUT = BASE / "results/controlled-duplication-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

MULTIPLICITIES = [1, 2, 5, 10, 20, 50, 100]

THRESHOLDS = [
    0.85, 0.90, 0.925, 0.95, 0.975, 0.99
]

SEEDS = [42, 137, 271, 577, 997]

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def multiplicity_vector(n, targets, copies):
    m = np.ones(n, dtype=np.float64)
    m[np.asarray(targets, dtype=int)] = copies
    return m


def threshold_statistics(adjacency, m):
    """Equivalent to explicitly expanding the adjacency matrix."""

    counts = adjacency @ m

    if np.any(counts <= 0):
        raise ValueError("Empty neighbourhood")

    instance_weights = 1 / counts

    aggregate_weights = m * instance_weights

    total = aggregate_weights.sum()

    # ESS across individual replicated instances.
    instance_ess = (
        total ** 2
        / np.dot(m, instance_weights ** 2)
    )

    # ESS after aggregating copies back to source objects.
    object_ess = (
        total ** 2
        / np.dot(aggregate_weights, aggregate_weights)
    )

    return {
        "sum_inverse_neighbourhood_weights": float(total),
        "instance_ess": float(instance_ess),
        "source_object_ess": float(object_ess)
    }


def lifted_statistics(p, m):
    """Split source-object probability equally among its copies."""

    positive = p > 0

    return {
        "instance_ess": float(
            1 / np.sum(p ** 2 / m)
        ),
        "source_object_ess": float(
            1 / np.dot(p, p)
        ),
        "instance_support": int(
            m[p > 1e-10].sum()
        ),
        "source_object_support": int(
            np.count_nonzero(p > 1e-10)
        ),
        "instance_entropy_support": float(
            np.exp(
                -np.sum(
                    p[positive]
                    * np.log(
                        p[positive] / m[positive]
                    )
                )
            )
        )
    }


def select_targets(distance, reference_p):
    n = len(distance)

    local = distance.copy()
    np.fill_diagonal(local, np.inf)

    nearest = local.min(axis=1)
    mean_distance = distance.sum(axis=1) / (n - 1)

    # Exclude the numerically duplicate pair when selecting
    # the dense but distinguishable single-object control.
    eligible = np.flatnonzero(nearest > 1e-6)

    dense = eligible[
        np.argmin(nearest[eligible])
    ]

    targets = {
        "isolated": [int(np.argmax(nearest))],
        "dense_distinct": [int(dense)],
        "central": [int(np.argmin(mean_distance))],
        "peripheral": [int(np.argmax(mean_distance))],
        "high_optimized_weight": [
            int(np.argmax(reference_p))
        ],
        "low_optimized_weight": [
            int(np.argmin(reference_p))
        ],
        "central_neighbourhood_10": np.argsort(
            distance[np.argmin(mean_distance)],
            kind="stable"
        )[:10].tolist()
    }

    for seed in SEEDS:
        rng = np.random.default_rng(seed)

        targets[f"random_single_{seed}"] = [
            int(rng.integers(n))
        ]

        targets[f"random_group10_{seed}"] = sorted(
            rng.choice(
                n, size=10, replace=False
            ).tolist()
        )

    return targets


def batch_diversity(z, probabilities):
    """Evaluate many distributions with one matrix product."""

    ordinary = z @ probabilities

    if np.any(ordinary <= 0):
        raise ValueError("Nonpositive ordinariness")

    return {
        "q0": np.sum(
            probabilities / ordinary, axis=0
        ),
        "q1": np.exp(
            -np.sum(
                probabilities * np.log(ordinary),
                axis=0
            )
        ),
        "q2": 1 / np.sum(
            probabilities * ordinary,
            axis=0
        ),
        "qinf": 1 / ordinary.max(axis=0)
    }


def main():
    start = time.monotonic()

    opt_path = OPT / "summary.json"
    optimized = json.loads(opt_path.read_text())

    summary = {
        "experiment": "controlled-duplication-v1",
        "multiplicities": MULTIPLICITIES,
        "thresholds": THRESHOLDS,
        "seeds": SEEDS,
        "kernel_policy": "fixed_original_geometry_and_scale",
        "optimized_summary_sha256": sha256(opt_path),
        "representations": {}
    }

    for name in NAMES:
        geometry_path = SOURCE / name / "geometry.npz"

        with np.load(
            geometry_path, allow_pickle=False
        ) as data:
            distance = data["distance"]
            cosine = data["cosine"]
            rows = data["matrix_rows"]

        n = len(rows)

        reference_path = (
            OPT / name /
            "pairwise_median-probabilities.npz"
        )

        with np.load(
            reference_path, allow_pickle=False
        ) as data:
            assert np.array_equal(
                data["matrix_rows"], rows
            )

            reference = data["probabilities"][21]

        # Grid index 21 corresponds to lambda ~= 0.316228.
        targets = select_targets(distance, reference)

        rep = {
            "population": n,
            "geometry_sha256": sha256(geometry_path),
            "target_reference_sha256": sha256(reference_path),
            "target_reference_grid_index": 21,
            "targets": {
                label: {
                    "indices": indices,
                    "matrix_rows": rows[indices].tolist()
                }
                for label, indices in targets.items()
            },
            "threshold_interventions": [],
            "conditions": {}
        }

        cases = []
        multiplicities = []

        for label, indices in targets.items():
            for copies in MULTIPLICITIES:
                m = multiplicity_vector(
                    n, indices, copies
                )

                cases.append({
                    "target": label,
                    "copies_per_target": copies,
                    "target_count": len(indices),
                    "expanded_population": int(m.sum())
                })

                multiplicities.append(m)

        multiplicities = np.stack(
            multiplicities, axis=1
        )

        probabilities = (
            multiplicities
            / multiplicities.sum(axis=0)
        )

        for threshold in THRESHOLDS:
            adjacency = (
                cosine >= threshold
            ).astype(np.float64)

            baseline = threshold_statistics(
                adjacency, np.ones(n)
            )

            counts = adjacency @ multiplicities

            weights = 1 / counts

            aggregate = multiplicities * weights

            totals = aggregate.sum(axis=0)

            instance_ess = totals ** 2 / np.sum(
                multiplicities * weights ** 2,
                axis=0
            )

            object_ess = totals ** 2 / np.sum(
                aggregate ** 2,
                axis=0
            )

            for j, case in enumerate(cases):
                rep["threshold_interventions"].append({
                    **case,
                    "threshold": threshold,
                    "weight_sum": float(totals[j]),
                    "weight_sum_ratio": float(
                        totals[j] / baseline[
                            "sum_inverse_neighbourhood_weights"
                        ]
                    ),
                    "instance_ess": float(instance_ess[j]),
                    "source_object_ess": float(object_ess[j])
                })

        for condition, spectrum in optimized[
            "representations"
        ][name]["conditions"].items():

            p_path = (
                OPT / name /
                f"{condition}-probabilities.npz"
            )

            with np.load(
                p_path, allow_pickle=False
            ) as data:
                assert np.array_equal(
                    data["matrix_rows"], rows
                )

                optimal_p = data["probabilities"]

                bandwidths = data["bandwidths"]

            records = []

            print(
                f"\n{name}: {condition}",
                flush=True
            )

            for i, row in enumerate(spectrum):
                h = row["bandwidth"]

                assert np.isclose(
                    bandwidths[i], h, rtol=1e-12
                )

                z = np.exp(-distance / h)
                np.fill_diagonal(z, 1)

                values = batch_diversity(
                    z, probabilities
                )

                baseline = diversity(
                    z, np.full(n, 1 / n)
                )

                p = optimal_p[i]

                for j, case in enumerate(cases):
                    m = multiplicities[:, j]

                    entry = {
                        **case,
                        "grid_value": row["grid_value"],
                        "bandwidth": h,
                        "uniform_expanded": {
                            q: float(v[j])
                            for q, v in values.items()
                        },
                        "diversity_ratios": {
                            q: float(v[j] / baseline[q])
                            for q, v in values.items()
                        },
                        "optimized_diversity": row[
                            "optimized"
                        ]["q2"],
                        "spectral_magnitude": row[
                            "spectral_magnitude"
                        ],
                        "optimized_diversity_interval": [
                            row["certificate"][
                                "diversity_lower"
                            ],
                            row["certificate"][
                                "diversity_upper"
                            ]
                        ],
                        "lifted_optimized_statistics":
                            lifted_statistics(p, m)
                    }

                    records.append(entry)

                if i % 5 == 0 or i == len(spectrum) - 1:
                    print(
                        f"  grid={row['grid_value']:.6g}"
                        f" interventions={len(cases)}",
                        flush=True
                    )

            rep["conditions"][condition] = records

        summary["representations"][name] = rep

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
