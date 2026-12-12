#!/usr/bin/env python3

"""Certified diversity optimization under controlled differentiation."""

import gzip
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from analyze_optimized_diversity import optimize, certificate

from analyze_controlled_differentiation import (
    tangent_basis,
    descendants,
    distance_blocks,
    select_parents
)


BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"
OPT = BASE / "results/optimized-diversity-v1"
OUT = BASE / "results/optimized-differentiation-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

TARGETS = [
    "isolated",
    "dense_distinct",
    "central",
    "random_42"
]

SEEDS = [42, 137]

SCALES = [0.01, 0.1, 1.0]

RELATIVE_DELTAS = [
    0.0, 0.01, 0.1, 0.5, 1.0
]

COUNTS = [1, 2, 10, 100]

MODES = [
    "coherent",
    "antipodal",
    "orthogonal"
]

TOLERANCE = 1e-6

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def energy(z, p):
    return float(p @ z @ p)


def interval(z, p):
    e = energy(z, p)

    ordinary = z @ p

    gap = max(
        0.0,
        2.0 * (e - float(ordinary.min()))
    )

    lower_energy = max(
        1.0 / len(p),
        e - gap
    )

    return {
        "lower": 1.0 / e,
        "upper": 1.0 / lower_energy,
        "relative_width": e / lower_energy - 1,
        "energy": e,
        "energy_gap": gap
    }


def augment_kernel(z, b, c):
    n = len(z)
    m = len(c)

    result = np.empty(
        (n + m, n + m),
        dtype=np.float64
    )

    result[:n, :n] = z
    result[:n, n:] = b
    result[n:, :n] = b.T
    result[n:, n:] = c

    return result


def solve(z, candidates):
    # Upper bound on the largest eigenvalue
    # of a symmetric nonnegative matrix.
    spectral_bound = float(
        np.max(z.sum(axis=1))
    )

    p, _, iterations, status = optimize(
        z,
        spectral_bound,
        candidates
    )

    assert np.min(p) >= -1e-12

    assert np.isclose(
        p.sum(), 1.0,
        atol=1e-10,
        rtol=0
    )

    cert = interval(z, p)

    return p, cert, iterations, status


def load_baseline(name, scale, z, rows):
    path = (
        OPT / name /
        "pairwise_median-probabilities.npz"
    )

    with np.load(
        path, allow_pickle=False
    ) as data:

        assert np.array_equal(
            data["matrix_rows"], rows
        )

        # E4 used logspace(-4, 1, 31).
        grid = np.logspace(-4, 1, 31)

        i = int(
            np.argmin(
                np.abs(np.log(grid / scale))
            )
        )

        assert np.isclose(
            grid[i], scale,
            rtol=1e-10
        )

        p = data["probabilities"][i].copy()

    cert = interval(z, p)

    if cert["relative_width"] > TOLERANCE:
        p, cert, _, _ = solve(z, [p])

    return p, cert


def distinct_count(mode, count, delta):
    if delta == 0:
        return 0

    if mode == "coherent":
        return 1

    if mode == "antipodal":
        return min(count, 2)

    return count


def main():
    start = time.monotonic()

    summary = {
        "experiment": "optimized-differentiation-v1",
        "relative_gap_target": TOLERANCE,
        "normalized_bandwidths": SCALES,
        "relative_parent_distances": RELATIVE_DELTAS,
        "counts": COUNTS,
        "modes": MODES,
        "seeds": SEEDS,
        "targets": TARGETS,
        "representations": {}
    }

    for name in NAMES:
        path = SOURCE / name / "geometry.npz"

        with np.load(
            path, allow_pickle=False
        ) as data:
            vectors = data["vectors"].astype(
                np.float64
            )
            distance = data["distance"]
            rows = data["matrix_rows"]

        vectors /= np.linalg.norm(
            vectors, axis=1, keepdims=True
        )

        n = len(rows)

        median = float(np.median(
            distance[np.triu_indices(n, k=1)]
        ))

        parents = select_parents(distance, rows)

        output_path = OUT / f"{name}.jsonl.gz"

        records = 0
        solved = 0
        uncertified = 0
        violations = 0
        max_width = 0.0

        print(f"\n{name}", flush=True)

        with gzip.open(output_path, "wt") as output:

            for scale in SCALES:
                h = scale * median

                z = np.exp(-distance / h)
                np.fill_diagonal(z, 1.0)

                p0, cert0 = load_baseline(
                    name, scale, z, rows
                )

                assert (
                    cert0["relative_width"]
                    <= TOLERANCE
                )

                print(
                    f"  scale={scale:.3g}"
                    f" baseline={cert0['lower']:.6f}",
                    flush=True
                )

                for target in TARGETS:
                    index = parents[target]
                    x = vectors[index]

                    for seed in SEEDS:
                        basis = tangent_basis(
                            x, max(COUNTS), seed
                        )

                        for eta in RELATIVE_DELTAS:
                            delta = eta * h

                            assert 0 <= delta <= 2

                            # Reuse identical geometric supports.
                            cache = {}

                            for mode in MODES:
                                previous = None
                                previous_count = 0
                                previous_cert = None

                                y = descendants(
                                    x, basis, delta,
                                    mode, max(COUNTS)
                                )

                                b_all, c_all = distance_blocks(
                                    vectors, y
                                )

                                for count in COUNTS:
                                    m = distinct_count(
                                        mode, count, delta
                                    )

                                    # All modes share their first
                                    # descendant. Coherent and
                                    # antipodal supports saturate.
                                    if m == 0:
                                        key = ("baseline", 0)
                                    elif m == 1:
                                        key = ("single", 1)
                                    else:
                                        key = (mode, m)

                                    reused = key in cache

                                    if reused:
                                        p, cert, iterations, status = (
                                            cache[key]
                                        )

                                    elif m == 0:
                                        p = p0.copy()
                                        cert = dict(cert0)
                                        iterations = 0
                                        status = "exact_duplication"

                                    else:
                                        b = np.exp(
                                            -b_all[:, :m] / h
                                        )

                                        c = np.exp(
                                            -c_all[:m, :m] / h
                                        )

                                        np.fill_diagonal(c, 1.0)

                                        augmented = augment_kernel(
                                            z, b, c
                                        )

                                        candidates = [
                                            np.concatenate([
                                                p0,
                                                np.zeros(m)
                                            ]),
                                            np.full(
                                                n + m,
                                                1 / (n + m)
                                            )
                                        ]

                                        if (
                                            previous is not None
                                            and previous_count <= m
                                        ):
                                            candidates.append(
                                                np.pad(
                                                    previous,
                                                    (
                                                        0,
                                                        m - previous_count
                                                    )
                                                )
                                            )

                                        p, cert, iterations, status = (
                                            solve(
                                                augmented,
                                                candidates
                                            )
                                        )

                                        solved += 1

                                    cache[key] = (
                                        p, cert,
                                        iterations, status
                                    )

                                    certified = (
                                        cert["relative_width"]
                                        <= TOLERANCE
                                    )

                                    if not certified:
                                        uncertified += 1

                                    max_width = max(
                                        max_width,
                                        cert["relative_width"]
                                    )

                                    # An interval-based violation
                                    # of support monotonicity.
                                    violation = (
                                        cert["upper"]
                                        < cert0["lower"] - 1e-9
                                    )

                                    if previous_cert is not None:
                                        violation |= (
                                            cert["upper"]
                                            < previous_cert["lower"]
                                            - 1e-9
                                        )

                                    if violation:
                                        violations += 1

                                    descendant_mass = (
                                        float(p[n:].sum())
                                        if m else None
                                    )

                                    descendant_support = (
                                        int(np.count_nonzero(
                                            p[n:] > 1e-10
                                        ))
                                        if m else None
                                    )

                                    record = {
                                        "target": target,
                                        "parent_matrix_row": int(
                                            rows[index]
                                        ),
                                        "seed": seed,
                                        "scale": scale,
                                        "bandwidth": h,
                                        "relative_delta": eta,
                                        "delta": delta,
                                        "mode": mode,
                                        "count": count,
                                        "distinct_additions": m,
                                        "baseline": cert0,
                                        "optimized": cert,
                                        "gain": (
                                            cert["lower"]
                                            / cert0["lower"]
                                        ),
                                        "gain_interval": [
                                            cert["lower"]
                                            / cert0["upper"],
                                            cert["upper"]
                                            / cert0["lower"]
                                        ],
                                        "absolute_gain": (
                                            cert["lower"]
                                            - cert0["lower"]
                                        ),
                                        "descendant_mass":
                                            descendant_mass,
                                        "descendant_support":
                                            descendant_support,
                                        "parent_mass": (
                                            float(p[index])
                                            if m else None
                                        ),
                                        "ess": float(
                                            1 / np.dot(p, p)
                                        ),
                                        "iterations": iterations,
                                        "status": status,
                                        "certified": certified,
                                        "reused": reused,
                                        "monotonicity_violation":
                                            bool(violation)
                                    }

                                    output.write(
                                        json.dumps(
                                            record,
                                            allow_nan=False
                                        ) + "\n"
                                    )

                                    records += 1

                                    previous = p
                                    previous_count = m
                                    previous_cert = cert

                    output.flush()

                    print(
                        f"    {target:16s}"
                        f" records={records:5d}"
                        f" solves={solved:5d}"
                        f" uncertified={uncertified:4d}",
                        flush=True
                    )

        summary["representations"][name] = {
            "population": n,
            "input_sha256": sha256(path),
            "records_sha256": sha256(output_path),
            "records": records,
            "numerical_solves": solved,
            "uncertified_records": uncertified,
            "maximum_relative_interval": max_width,
            "monotonicity_violations": violations
        }

    summary["elapsed_seconds"] = (
        time.monotonic() - start
    )

    (OUT / "summary.json").write_text(
        json.dumps(
            summary, indent=2, allow_nan=False
        ) + "\n"
    )

    print(
        json.dumps(summary, indent=2),
        flush=True
    )


if __name__ == "__main__":
    main()
