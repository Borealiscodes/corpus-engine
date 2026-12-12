#!/usr/bin/env python3

"""Controlled geometric differentiation of manuscript embeddings."""

import gzip
import hashlib
import itertools
import json
import time
from pathlib import Path

import numpy as np


BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/similarity-geometry-v1"
OUT = BASE / "results/controlled-differentiation-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

COUNTS = [1, 2, 5, 10, 20, 50, 100]

DELTAS = [
    0.0, 1e-6, 1e-4, 1e-3,
    0.01, 0.05, 0.10, 0.25
]

BANDWIDTHS = np.logspace(-2, 0, 5)

THRESHOLD_SCALES = [
    0.05, 0.1, 0.2, 0.3, 0.5
]

MODES = ["coherent", "orthogonal", "antipodal"]

SEEDS = [42, 137, 271, 577, 997]

ORDERS = ["q0", "q1", "q2", "qinf"]

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def diversity_from_rowsums(rowsums):
    n = len(rowsums)

    assert np.all(rowsums > 0)

    return np.array([
        np.sum(1.0 / rowsums),
        n * np.exp(-np.mean(np.log(rowsums))),
        n * n / np.sum(rowsums),
        n / np.max(rowsums)
    ])


def tangent_basis(x, count, seed):
    rng = np.random.default_rng(seed)

    a = rng.normal(size=(len(x), count))

    # Project into the tangent space of the unit sphere.
    a -= np.outer(x, x @ a)

    q, _ = np.linalg.qr(a, mode="reduced")

    assert np.max(np.abs(x @ q)) < 1e-10

    assert np.max(
        np.abs(q.T @ q - np.eye(count))
    ) < 1e-10

    return q.T


def descendants(x, basis, delta, mode, count):
    cosine = 1.0 - delta
    sine = np.sqrt(max(0.0, 1.0 - cosine**2))

    if mode == "coherent":
        directions = np.repeat(
            basis[:1], count, axis=0
        )

    elif mode == "orthogonal":
        directions = basis[:count]

    elif mode == "antipodal":
        signs = np.where(
            np.arange(count) % 2 == 0,
            1.0,
            -1.0
        )

        directions = signs[:, None] * basis[0]

    else:
        raise ValueError(mode)

    y = cosine * x + sine * directions

    assert np.allclose(
        np.linalg.norm(y, axis=1),
        1.0,
        atol=1e-10,
        rtol=0
    )

    assert np.allclose(
        y @ x,
        cosine,
        atol=1e-10,
        rtol=0
    )

    return y


def distance_blocks(vectors, y):
    b = np.maximum(
        0.0,
        1.0 - np.clip(vectors @ y.T, -1, 1)
    )

    c = np.maximum(
        0.0,
        1.0 - np.clip(y @ y.T, -1, 1)
    )

    c = (c + c.T) / 2

    np.fill_diagonal(c, 0.0)

    return b, c


def augmented_rowsums(original, b, c):
    return np.concatenate([
        original + b.sum(axis=1),
        b.sum(axis=0) + c.sum(axis=1)
    ])


def select_parents(distance, rows):
    n = len(rows)

    d = distance.copy()
    np.fill_diagonal(d, np.inf)

    nearest = d.min(axis=1)

    mean_distance = distance.sum(axis=1) / (n - 1)

    # Avoid using the known near-identical pair
    # as the dense-parent intervention.
    eligible = np.flatnonzero(nearest > 1e-6)

    assert len(eligible) > 0

    targets = {
        "isolated": int(np.argmax(nearest)),
        "dense_distinct": int(
            eligible[np.argmin(nearest[eligible])]
        ),
        "central": int(np.argmin(mean_distance))
    }

    for seed in SEEDS:
        rng = np.random.default_rng(seed)

        targets[f"random_{seed}"] = int(
            rng.choice(eligible)
        )

    return targets


def main():
    start = time.monotonic()

    summary = {
        "experiment": "controlled-differentiation-v1",
        "counts": COUNTS,
        "parent_distances": DELTAS,
        "normalized_bandwidths": BANDWIDTHS.tolist(),
        "normalized_threshold_scales": THRESHOLD_SCALES,
        "modes": MODES,
        "seeds": SEEDS,
        "representations": {}
    }

    reference_rows = None

    for name in NAMES:
        path = SOURCE / name / "geometry.npz"

        with np.load(path, allow_pickle=False) as data:
            vectors = data["vectors"].astype(np.float64)
            distance = data["distance"].astype(np.float64)
            rows = data["matrix_rows"]

        n, dim = vectors.shape

        assert dim > max(COUNTS)

        assert np.allclose(
            np.linalg.norm(vectors, axis=1),
            1.0,
            atol=1e-7,
            rtol=0
        )

        if reference_rows is None:
            reference_rows = rows.copy()
        else:
            assert np.array_equal(reference_rows, rows)

        # Ensure unit vectors for tangent constructions.
        vectors /= np.linalg.norm(
            vectors, axis=1, keepdims=True
        )

        median = float(np.median(
            distance[np.triu_indices(n, k=1)]
        ))

        targets = select_parents(distance, rows)

        kernel_baselines = []

        for scale in BANDWIDTHS:
            h = float(scale * median)

            original = np.exp(-distance / h).sum(axis=1)

            kernel_baselines.append((
                float(scale),
                h,
                original,
                diversity_from_rowsums(original)
            ))

        threshold_baselines = []

        for scale in THRESHOLD_SCALES:
            cutoff = scale * median

            original = (
                distance <= cutoff
            ).sum(axis=1).astype(np.float64)

            threshold_baselines.append((
                scale,
                cutoff,
                original,
                float(np.sum(1.0 / original))
            ))

        # Aggregated results by delta, mode, count, scale.
        aggregates = {}

        output_path = OUT / f"{name}.jsonl.gz"

        record_count = 0

        print(f"\n{name}: {n} manuscripts, {dim} dimensions")

        with gzip.open(output_path, "wt") as output:

            for target, index in targets.items():
                x = vectors[index]

                print(
                    f"  {target}: matrix row {rows[index]}",
                    flush=True
                )

                for seed in SEEDS:
                    basis = tangent_basis(
                        x, max(COUNTS), seed
                    )

                    for delta, mode in itertools.product(
                        DELTAS, MODES
                    ):
                        y = descendants(
                            x, basis, delta,
                            mode, max(COUNTS)
                        )

                        b_all, c_all = distance_blocks(
                            vectors, y
                        )

                        # Enforce exact theoretical duplication
                        # rather than floating-point near-duplication.
                        if delta == 0:
                            b_all = np.repeat(
                                distance[:, index:index+1],
                                max(COUNTS),
                                axis=1
                            )

                            c_all.fill(0.0)

                        # Identical coherent descendants.
                        if mode == "coherent":
                            c_all.fill(0.0)

                        for scale, h, original, baseline in (
                            kernel_baselines
                        ):
                            b_kernel = np.exp(-b_all / h)
                            c_kernel = np.exp(-c_all / h)

                            for count in COUNTS:
                                b = b_kernel[:, :count]
                                c = c_kernel[:count, :count]

                                values = diversity_from_rowsums(
                                    augmented_rowsums(
                                        original, b, c
                                    )
                                )

                                ratios = values / baseline

                                record = {
                                    "estimator": "soft",
                                    "target": target,
                                    "parent_matrix_row": int(
                                        rows[index]
                                    ),
                                    "seed": seed,
                                    "delta": delta,
                                    "mode": mode,
                                    "count": count,
                                    "scale": scale,
                                    "bandwidth": h,
                                    "baseline": dict(zip(
                                        ORDERS,
                                        baseline.tolist()
                                    )),
                                    "values": dict(zip(
                                        ORDERS,
                                        values.tolist()
                                    )),
                                    "ratios": dict(zip(
                                        ORDERS,
                                        ratios.tolist()
                                    ))
                                }

                                output.write(
                                    json.dumps(record) + "\n"
                                )

                                record_count += 1

                                key = (
                                    delta, mode, count, scale
                                )

                                aggregates.setdefault(
                                    key, []
                                ).append(ratios)

                        for scale, cutoff, original, baseline in (
                            threshold_baselines
                        ):
                            b_graph = b_all <= cutoff
                            c_graph = c_all <= cutoff

                            for count in COUNTS:
                                rs = augmented_rowsums(
                                    original,
                                    b_graph[:, :count],
                                    c_graph[:count, :count]
                                )

                                value = float(
                                    np.sum(1.0 / rs)
                                )

                                record = {
                                    "estimator": "threshold",
                                    "target": target,
                                    "parent_matrix_row": int(
                                        rows[index]
                                    ),
                                    "seed": seed,
                                    "delta": delta,
                                    "mode": mode,
                                    "count": count,
                                    "scale": scale,
                                    "distance_cutoff": cutoff,
                                    "baseline": baseline,
                                    "value": value,
                                    "ratio": value / baseline
                                }

                                output.write(
                                    json.dumps(record) + "\n"
                                )

                                record_count += 1

        results = []

        for key, values in sorted(aggregates.items()):
            delta, mode, count, scale = key

            values = np.asarray(values)

            results.append({
                "delta": delta,
                "mode": mode,
                "count": count,
                "scale": scale,
                "observations": len(values),
                "mean_ratios": dict(zip(
                    ORDERS,
                    values.mean(axis=0).tolist()
                )),
                "median_ratios": dict(zip(
                    ORDERS,
                    np.median(values, axis=0).tolist()
                )),
                "minimum_ratios": dict(zip(
                    ORDERS,
                    values.min(axis=0).tolist()
                )),
                "maximum_ratios": dict(zip(
                    ORDERS,
                    values.max(axis=0).tolist()
                ))
            })

        summary["representations"][name] = {
            "population": n,
            "dimensions": dim,
            "median_distance": median,
            "input_sha256": sha256(path),
            "records_sha256": sha256(output_path),
            "record_count": record_count,
            "targets": {
                target: {
                    "index": index,
                    "matrix_row": int(rows[index])
                }
                for target, index in targets.items()
            },
            "soft_aggregates": results
        }

        print(f"  Records: {record_count:,}", flush=True)

    summary["elapsed_seconds"] = time.monotonic() - start

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False)
        + "\n"
    )

    print(
        f"\nElapsed seconds: {summary['elapsed_seconds']:.3f}"
    )

    print(f"Results: {OUT}")


if __name__ == "__main__":
    main()
