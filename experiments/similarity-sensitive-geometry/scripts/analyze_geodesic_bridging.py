#!/usr/bin/env python3

"""Geodesic bridging, marginal diversity, and bottleneck connectivity."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from analyze_similarity_geometry import diversity
from analyze_optimized_diversity import optimize


BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"
OPT = BASE / "results/optimized-diversity-v1"
OUT = BASE / "results/geodesic-bridging-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

COUNTS = [1, 2, 5, 10, 25]
SCALES = [0.01, 0.1, 1.0]

QUANTILES = [
    0.01, 0.10, 0.25, 0.50, 0.75, 0.99
]

SEEDS = [42, 137, 271, 577]

TOLERANCE = 1e-6

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cosine_distance(x, y):
    return np.maximum(
        0.0,
        1.0 - np.clip(x @ y.T, -1.0, 1.0)
    )


def geodesic(x, y, count):
    cosine = float(np.clip(x @ y, -1, 1))
    theta = float(np.arccos(cosine))

    if theta < 1e-7:
        raise ValueError("Coincident endpoints")

    if np.pi - theta < 1e-7:
        raise ValueError("Antipodal endpoints")

    t = np.arange(1, count + 1) / (count + 1)

    a = np.sin((1-t)*theta) / np.sin(theta)
    b = np.sin(t*theta) / np.sin(theta)

    points = a[:, None]*x + b[:, None]*y

    points /= np.linalg.norm(
        points, axis=1, keepdims=True
    )

    return points


def minimax_distance(distance, source, target):
    """Dense minimax Dijkstra, including zero-distance edges."""

    n = len(distance)

    best = np.full(n, np.inf)
    visited = np.zeros(n, dtype=bool)

    best[source] = 0.0

    for _ in range(n):
        current = int(np.argmin(
            np.where(visited, np.inf, best)
        ))

        if current == target:
            return float(best[current])

        visited[current] = True

        candidate = np.maximum(
            best[current],
            distance[current]
        )

        best = np.minimum(best, candidate)

    raise RuntimeError("Target not reached")


def augment(original, cross, internal):
    n = len(original)
    m = len(internal)

    result = np.empty((n+m, n+m))

    result[:n, :n] = original
    result[:n, n:] = cross
    result[n:, :n] = cross.T
    result[n:, n:] = internal

    return result


def kernel(distance, h):
    z = np.exp(-distance/h)
    np.fill_diagonal(z, 1.0)
    return z


def certificate(z, p):
    ordinary = z @ p
    energy = float(p @ ordinary)

    gap = max(
        0.0,
        2.0*(energy-float(ordinary.min()))
    )

    lower_energy = max(
        1.0/len(p),
        energy-gap
    )

    return {
        "lower": 1.0/energy,
        "upper": 1.0/lower_energy,
        "relative_width":
            energy/lower_energy-1.0
    }


def solve(z, candidates):
    bound = float(z.sum(axis=1).max())

    p, _, iterations, status = optimize(
        z, bound, candidates
    )

    cert = certificate(z, p)

    return p, cert, iterations, status


def select_pairs(distance):
    n = len(distance)
    i, j = np.triu_indices(n, k=1)

    values = distance[i, j]

    eligible = (
        (values > 1e-8)
        & (values < 2-1e-8)
    )

    i = i[eligible]
    j = j[eligible]
    values = values[eligible]

    order = np.argsort(values, kind="stable")

    pairs = []

    for q in QUANTILES:
        index = order[
            int(round(q*(len(order)-1)))
        ]

        pairs.append((
            f"quantile_{q:g}",
            int(i[index]),
            int(j[index])
        ))

    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        index = int(rng.integers(len(values)))

        pairs.append((
            f"random_{seed}",
            int(i[index]),
            int(j[index])
        ))

    return pairs


def load_baselines(name, rows, median, distance):
    path = (
        OPT / name /
        "pairwise_median-probabilities.npz"
    )

    result = {}

    with np.load(path, allow_pickle=False) as data:
        assert np.array_equal(
            data["matrix_rows"], rows
        )

        bandwidths = data["bandwidths"]

        for scale in SCALES:
            h = scale*median

            index = int(np.argmin(
                np.abs(np.log(bandwidths/h))
            ))

            assert np.isclose(
                bandwidths[index], h,
                rtol=1e-10, atol=0
            )

            z = kernel(distance, h)
            p = data["probabilities"][index].copy()

            cert = certificate(z, p)

            if cert["relative_width"] > TOLERANCE:
                p, cert, _, _ = solve(z, [p])

            assert cert["relative_width"] <= TOLERANCE

            uniform = diversity(
                z, np.full(len(z), 1/len(z))
            )

            result[scale] = {
                "h": h,
                "p": p,
                "certificate": cert,
                "uniform": uniform
            }

    return result


def main():
    start = time.monotonic()

    summary = {
        "experiment": "geodesic-bridging-v1",
        "counts": COUNTS,
        "scales": SCALES,
        "quantiles": QUANTILES,
        "seeds": SEEDS,
        "relative_gap_target": TOLERANCE,
        "representations": {}
    }

    for name in NAMES:
        path = SOURCE / name / "geometry.npz"

        with np.load(path, allow_pickle=False) as data:
            vectors = data["vectors"].astype(
                np.float64
            )
            distance = data["distance"].copy()
            rows = data["matrix_rows"].copy()

        vectors /= np.linalg.norm(
            vectors, axis=1, keepdims=True
        )

        n = len(rows)

        median = float(np.median(
            distance[np.triu_indices(n, k=1)]
        ))

        baselines = load_baselines(
            name, rows, median, distance
        )

        pairs = select_pairs(distance)

        records = []

        output_path = OUT / f"{name}.jsonl"

        print(f"\n{name}", flush=True)

        with output_path.open("w") as output:
            for label, i, j in pairs:
                x, y = vectors[i], vectors[j]

                original_bottleneck = minimax_distance(
                    distance, i, j
                )

                for count in COUNTS:
                    points = geodesic(x, y, count)

                    cross = cosine_distance(
                        vectors, points
                    )

                    internal = cosine_distance(
                        points, points
                    )

                    internal = (
                        internal+internal.T
                    )/2

                    np.fill_diagonal(internal, 0.0)

                    expanded_distance = augment(
                        distance, cross, internal
                    )

                    new_bottleneck = minimax_distance(
                        expanded_distance, i, j
                    )

                    connectivity_gain = (
                        original_bottleneck
                        - new_bottleneck
                    )

                    family_indices = np.concatenate([
                        [i, j],
                        np.arange(n, n+count)
                    ])

                    family_distance = expanded_distance[
                        np.ix_(
                            family_indices,
                            family_indices
                        )
                    ]

                    for scale in SCALES:
                        baseline = baselines[scale]

                        h = baseline["h"]
                        p0 = baseline["p"]
                        cert0 = baseline["certificate"]

                        z = kernel(
                            expanded_distance, h
                        )

                        p, cert, iterations, status = solve(
                            z,
                            [
                                np.pad(p0, (0, count)),
                                np.full(
                                    n+count,
                                    1/(n+count)
                                )
                            ]
                        )

                        family_z = kernel(
                            family_distance, h
                        )

                        family_p, family_cert, _, _ = solve(
                            family_z,
                            [
                                np.full(
                                    count+2,
                                    1/(count+2)
                                ),
                                np.pad(
                                    [0.5, 0.5],
                                    (0, count)
                                )
                            ]
                        )

                        endpoint_similarity = float(
                            np.exp(-distance[i,j]/h)
                        )

                        endpoint_diversity = (
                            2/(1+endpoint_similarity)
                        )

                        family_gain_interval = [
                            max(
                                0.0,
                                family_cert["lower"]
                                - endpoint_diversity
                            ),
                            max(
                                0.0,
                                family_cert["upper"]
                                - endpoint_diversity
                            )
                        ]

                        uniform = diversity(
                            z,
                            np.full(
                                n+count,
                                1/(n+count)
                            )
                        )

                        gain_lower = (
                            cert["lower"]-cert0["upper"]
                        )

                        gain_upper = (
                            cert["upper"]-cert0["lower"]
                        )

                        record = {
                            "pair": label,
                            "endpoint_matrix_rows": [
                                int(rows[i]),
                                int(rows[j])
                            ],
                            "endpoint_distance":
                                float(distance[i,j]),
                            "count": count,
                            "scale": scale,
                            "bandwidth": h,
                            "baseline": cert0,
                            "optimized": cert,
                            "absolute_gain":
                                cert["lower"]
                                - cert0["lower"],
                            "gain_interval": [
                                max(0.0, gain_lower),
                                gain_upper
                            ],
                            "strict_gain_certified":
                                gain_lower > 0,
                            "bridge_mass":
                                float(p[n:].sum()),
                            "bridge_support":
                                int(np.count_nonzero(
                                    p[n:] > 1e-10
                                )),
                            "endpoint_mass":
                                float(p[i]+p[j]),
                            "family_gain_interval":
                                family_gain_interval,
                            "family_bridge_mass":
                                float(family_p[2:].sum()),
                            "family_certificate":
                                family_cert,
                            "original_bottleneck":
                                original_bottleneck,
                            "new_bottleneck":
                                new_bottleneck,
                            "connectivity_gain":
                                connectivity_gain,
                            "normalized_connectivity_gain":
                                connectivity_gain/median,
                            "relative_connectivity_gain":
                                connectivity_gain
                                / original_bottleneck
                                if original_bottleneck > 0
                                else None,
                            "uniform_diversity_ratios": {
                                q: float(
                                    uniform[q]
                                    / baseline["uniform"][q]
                                )
                                for q in uniform
                            },
                            "iterations": iterations,
                            "status": status,
                            "certified": bool(
                                cert["relative_width"]
                                <= TOLERANCE
                                and family_cert[
                                    "relative_width"
                                ] <= TOLERANCE
                            ),
                            "monotonicity_violation":
                                gain_upper < -1e-9
                                or connectivity_gain < -1e-12
                        }

                        output.write(
                            json.dumps(
                                record,
                                allow_nan=False
                            ) + "\n"
                        )

                        records.append(record)

                output.flush()

                print(
                    f"  {label:16s}"
                    f" distance={distance[i,j]:.6f}"
                    f" bottleneck={original_bottleneck:.6f}"
                    f" records={len(records):4d}",
                    flush=True
                )

        summary["representations"][name] = {
            "population": n,
            "input_sha256": sha256(path),
            "records_sha256": sha256(output_path),
            "records": len(records),
            "uncertified": sum(
                not r["certified"] for r in records
            ),
            "monotonicity_violations": sum(
                r["monotonicity_violation"]
                for r in records
            )
        }

    summary["elapsed_seconds"] = (
        time.monotonic()-start
    )

    (OUT / "summary.json").write_text(
        json.dumps(
            summary, indent=2, allow_nan=False
        ) + "\n"
    )

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
