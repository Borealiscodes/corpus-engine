#!/usr/bin/env python3

"""Inner and outer bounds on near-optimal probability attribution."""

import json
import time
from pathlib import Path

import numpy as np

from analyze_optimized_diversity import optimize

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/similarity-geometry-v1"
OPT = BASE / "results/optimized-diversity-v1"
OUT = BASE / "results/weight-identifiability-v1"

NAMES = ["R1-original", "R2-centred", "R3-pca200"]

SCALES = [0.01, 0.1, 10**-0.5, 1.0]
EPSILONS = [1e-5, 1e-4, 1e-3, 1e-2]

PENALTIES = np.logspace(-5, 1, 13)

OUT.mkdir(parents=True, exist_ok=True)


def energy(z, p):
    return float(p @ (z @ p))


def energy_bounds(z, p):
    ordinary = z @ p
    e = float(p @ ordinary)

    gap = max(
        0.0,
        2 * (e - float(ordinary.min()))
    )

    return max(1 / len(p), e - gap), e


def select_targets(distance, p):
    n = len(p)

    d = distance.copy()
    np.fill_diagonal(d, np.inf)

    central = int(np.argmin(distance.mean(axis=1)))
    peripheral = int(np.argmax(distance.mean(axis=1)))
    isolated = int(np.argmax(d.min(axis=1)))

    rng = np.random.default_rng(42)

    return {
        "central": [central],
        "peripheral": [peripheral],
        "isolated": [isolated],
        "highest_weight": [int(np.argmax(p))],
        "lowest_weight": [int(np.argmin(p))],
        "random_single": [int(rng.integers(n))],
        "central_group10": np.argsort(
            distance[central], kind="stable"
        )[:10].tolist(),
        "highest_weight10": np.argsort(
            -p, kind="stable"
        )[:10].tolist(),
        "random_group10": rng.choice(
            n, 10, replace=False
        ).tolist()
    }


def feasible_interpolation(z, p0, p1, budget):
    """Find an attainable point on the segment p0--p1."""

    if energy(z, p0) > budget:
        return None

    if energy(z, p1) <= budget:
        return p1

    v = p1 - p0

    e0 = energy(z, p0)
    linear = float(2 * v @ (z @ p0))
    quadratic = max(0.0, energy(z, v))

    lo, hi = 0.0, 1.0

    for _ in range(50):
        t = (lo + hi) / 2

        e = e0 + linear*t + quadratic*t*t

        if e <= budget:
            lo = t
        else:
            hi = t

    result = p0 + lo*v

    if energy(z, result) > budget + 1e-13:
        return p0

    return result


def penalized_sweep(z, p0, indicator, reference_energy):
    """Maximize indicator mass through penalized energy."""

    complement = 1.0 - indicator
    previous = p0.copy()

    solutions = []

    # The added quadratic representation is linear on
    # the simplex. Its restricted curvature is unchanged.
    spectral_bound = float(z.sum(axis=1).max())

    penalty_matrix = (
        complement[:, None] + complement[None, :]
    ) / 2

    for multiplier in PENALTIES:
        mu = float(multiplier * reference_energy)

        modified = z + mu*penalty_matrix

        p, _, iterations, status = optimize(
            modified,
            spectral_bound,
            [previous, p0]
        )

        ordinary = modified @ p
        objective = float(p @ ordinary)

        gap = max(
            0.0,
            2*(objective-float(ordinary.min()))
        )

        # Frank-Wolfe lower bound, valid for convexity
        # restricted to the probability simplex.
        lower = objective - gap

        solutions.append({
            "mu": mu,
            "p": p,
            "objective_lower": lower,
            "objective_upper": objective,
            "gap": gap,
            "iterations": iterations,
            "status": status
        })

        previous = p

    return solutions


def maximum_mass_bounds(
    z, p0, indicator, solutions,
    inner_budget, outer_budget
):
    inner = float(indicator @ p0)
    outer = 1.0

    for result in solutions:
        candidate = feasible_interpolation(
            z, p0, result["p"], inner_budget
        )

        if candidate is not None:
            inner = max(
                inner,
                float(indicator @ candidate)
            )

        bound = (
            1.0
            + (
                outer_budget
                - result["objective_lower"]
            ) / result["mu"]
        )

        outer = min(outer, bound)

    return inner, min(1.0, outer)


def main():
    start = time.monotonic()

    summary = {
        "experiment": "weight-identifiability-v1",
        "scales": SCALES,
        "relative_energy_tolerances": EPSILONS,
        "penalty_multipliers": PENALTIES.tolist(),
        "representations": {}
    }

    for name in NAMES:
        print(f"\n{name}", flush=True)

        with np.load(
            SOURCE / name / "geometry.npz",
            allow_pickle=False
        ) as data:
            distance = data["distance"].copy()
            rows = data["matrix_rows"].copy()

        n = len(rows)

        median = float(np.median(
            distance[np.triu_indices(n, k=1)]
        ))

        path = (
            OPT / name /
            "pairwise_median-probabilities.npz"
        )

        records = []

        with np.load(path, allow_pickle=False) as data:
            assert np.array_equal(
                rows, data["matrix_rows"]
            )

            bandwidths = data["bandwidths"]
            probabilities = data["probabilities"]

            for scale in SCALES:
                h = scale*median

                index = int(np.argmin(
                    np.abs(np.log(bandwidths/h))
                ))

                assert np.isclose(
                    bandwidths[index], h,
                    rtol=1e-10, atol=0
                )

                z = np.exp(-distance/h)
                np.fill_diagonal(z, 1.0)

                p0 = probabilities[index].copy()

                e_lower, e_upper = energy_bounds(z, p0)

                assert e_upper/e_lower-1 <= 1.01e-6

                targets = select_targets(distance, p0)

                for label, indices in targets.items():
                    indicator = np.zeros(n)
                    indicator[indices] = 1.0

                    forward = penalized_sweep(
                        z, p0, indicator, e_upper
                    )

                    backward = penalized_sweep(
                        z, p0, 1-indicator, e_upper
                    )

                    for epsilon in EPSILONS:
                        inner_budget = (
                            (1+epsilon)*e_lower
                        )

                        outer_budget = (
                            (1+epsilon)*e_upper
                        )

                        assert inner_budget >= e_upper

                        max_inner, max_outer = (
                            maximum_mass_bounds(
                                z, p0, indicator,
                                forward,
                                inner_budget,
                                outer_budget
                            )
                        )

                        complement_inner, complement_outer = (
                            maximum_mass_bounds(
                                z, p0, 1-indicator,
                                backward,
                                inner_budget,
                                outer_budget
                            )
                        )

                        min_outer = max(
                            0.0, 1-complement_outer
                        )

                        min_inner = max(
                            0.0, 1-complement_inner
                        )

                        original = float(indicator @ p0)

                        violation = not (
                            min_outer <= min_inner + 1e-8
                            and min_inner <= original + 1e-8
                            and original <= max_inner + 1e-8
                            and max_inner <= max_outer + 1e-8
                        )

                        records.append({
                            "scale": scale,
                            "bandwidth": h,
                            "target": label,
                            "matrix_rows": [
                                int(rows[i]) for i in indices
                            ],
                            "epsilon": epsilon,
                            "baseline_mass": original,
                            "minimum_mass_interval": [
                                min_outer, min_inner
                            ],
                            "maximum_mass_interval": [
                                max_inner, max_outer
                            ],
                            "attainable_width": max(
                                0.0, max_inner-min_inner
                            ),
                            "outer_width": max(
                                0.0, max_outer-min_outer
                            ),
                            "bound_violation": violation
                        })

                    print(
                        f"  scale={scale:.6g}"
                        f" {label:20s}"
                        f" mass={original:.6f}"
                        f" records={len(records)}",
                        flush=True
                    )

                    # Preserve completed targets.
                    with (OUT / f"{name}.jsonl").open("w") as f:
                        for record in records:
                            f.write(
                                json.dumps(
                                    record,
                                    allow_nan=False
                                ) + "\n"
                            )

        summary["representations"][name] = {
            "records": len(records),
            "bound_violations": sum(
                r["bound_violation"] for r in records
            )
        }

    summary["elapsed_seconds"] = time.monotonic()-start

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
