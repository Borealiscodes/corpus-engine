#!/usr/bin/env python3

"""Certified approximate simplex-constrained diversity optimization."""

import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np

from analyze_similarity_geometry import diversity


BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"
MAGNITUDE = BASE / "results/magnitude-v1"
OUT = BASE / "results/optimized-diversity-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

RELATIVE_GAP = 1e-6
MAX_ITERATIONS = 20000
CHECK_INTERVAL = 20
SUPPORT_TOLERANCE = 1e-10


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def project_simplex(v):
    """Euclidean projection onto the probability simplex."""

    u = np.sort(v)[::-1]

    cumulative = np.cumsum(u) - 1

    indices = np.arange(1, len(v) + 1)

    valid = u - cumulative / indices > 0

    rho = np.flatnonzero(valid)[-1]

    theta = cumulative[rho] / (rho + 1)

    p = np.maximum(v - theta, 0)

    return p / p.sum()


def certificate(z, p):
    ordinary = z @ p

    energy = float(p @ ordinary)

    gap = max(
        0.0,
        2 * (energy - float(ordinary.min()))
    )

    # The diagonal is one and all kernel entries
    # are nonnegative, so energy >= 1 / n.
    lower_energy = max(
        1 / len(p),
        energy - gap
    )

    lower_diversity = 1 / energy
    upper_diversity = 1 / lower_energy

    return {
        "energy": energy,
        "frank_wolfe_gap": gap,
        "relative_energy_gap": gap / energy,
        "diversity_lower": lower_diversity,
        "diversity_upper": upper_diversity,
        "relative_diversity_interval": (
            upper_diversity / lower_diversity - 1
        )
    }


def optimize(z, largest_eigenvalue, candidates):
    """Accelerated projected gradient with adaptive restart."""

    # Gradient of p.T @ Z @ p has Lipschitz
    # constant 2 * lambda_max(Z).
    lipschitz = 2 * largest_eigenvalue * (1 + 1e-12)

    feasible = [
        project_simplex(np.asarray(p, dtype=float))
        for p in candidates
    ]

    p = min(feasible, key=lambda v: float(v @ z @ v))

    initial = certificate(z, p)

    if initial["relative_diversity_interval"] <= RELATIVE_GAP:
        return p, initial, 0, "initial_certificate"

    y = p.copy()
    t = 1.0

    best = p.copy()
    best_certificate = initial

    for iteration in range(1, MAX_ITERATIONS + 1):
        gradient = 2 * (z @ y)

        new_p = project_simplex(
            y - gradient / lipschitz
        )

        new_t = (1 + np.sqrt(1 + 4 * t * t)) / 2

        # Gradient-based adaptive restart.
        if np.dot(y - new_p, new_p - p) > 0:
            y = new_p.copy()
            new_t = 1.0
        else:
            y = new_p + (
                (t - 1) / new_t
            ) * (new_p - p)

        p = new_p
        t = new_t

        if (
            iteration % CHECK_INTERVAL == 0
            or iteration == MAX_ITERATIONS
        ):
            current = certificate(z, p)

            if current["energy"] < best_certificate["energy"]:
                best = p.copy()
                best_certificate = current

            if (
                current["relative_diversity_interval"]
                <= RELATIVE_GAP
            ):
                return p, current, iteration, "certified"

    return (
        best,
        best_certificate,
        MAX_ITERATIONS,
        "iteration_limit"
    )


def probability_statistics(p):
    positive = p[p > 0]

    return {
        "support_size": int(
            np.count_nonzero(p > SUPPORT_TOLERANCE)
        ),
        "strictly_positive_count": int(
            np.count_nonzero(p > 0)
        ),
        "effective_sample_size": float(
            1 / np.dot(p, p)
        ),
        "effective_entropy_support": float(
            np.exp(-np.dot(positive, np.log(positive)))
        ),
        "maximum_probability": float(p.max()),
        "top10_probability_mass": float(
            np.sort(p)[-10:].sum()
        ),
        "top50_probability_mass": float(
            np.sort(p)[-50:].sum()
        ),
        "top100_probability_mass": float(
            np.sort(p)[-100:].sum()
        )
    }


def main():
    start = time.monotonic()

    OUT.mkdir(parents=True, exist_ok=True)

    magnitude_path = MAGNITUDE / "summary.json"

    magnitude = json.loads(magnitude_path.read_text())

    summary = {
        "experiment": "optimized-diversity-v1",
        "relative_gap_target": RELATIVE_GAP,
        "maximum_iterations": MAX_ITERATIONS,
        "support_tolerance": SUPPORT_TOLERANCE,
        "magnitude_sha256": sha256(magnitude_path),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "representations": {}
    }

    for name in NAMES:
        geometry_path = SOURCE / name / "geometry.npz"

        with np.load(
            geometry_path, allow_pickle=False
        ) as data:
            distance = data["distance"]
            rows = data["matrix_rows"]

        n = len(rows)
        uniform = np.full(n, 1 / n)

        destination = OUT / name
        destination.mkdir(parents=True, exist_ok=True)

        rep = {
            "population": n,
            "geometry_sha256": sha256(geometry_path),
            "conditions": {}
        }

        for condition, spectrum in magnitude[
            "representations"
        ][name]["conditions"].items():

            weights_path = (
                MAGNITUDE / name /
                f"{condition}-weights.npz"
            )

            previous = uniform.copy()
            results = []
            probabilities = []

            print(f"\n{name}: {condition}", flush=True)

            print(
                f"{'grid':>10}"
                f"{'uniform':>11}"
                f"{'q0':>11}"
                f"{'optimized':>11}"
                f"{'magnitude':>11}"
                f"{'support':>9}"
                f"{'rel gap':>12}"
                f"{'iterations':>12}",
                flush=True
            )

            with np.load(
                weights_path, allow_pickle=False
            ) as weights:

                if not np.array_equal(
                    weights["matrix_rows"], rows
                ):
                    raise ValueError(
                        "Magnitude population mismatch"
                    )

                for i, row in enumerate(spectrum):
                    h = row["bandwidth"]

                    z = np.exp(-distance / h)
                    np.fill_diagonal(z, 1)

                    uniform_values = diversity(z, uniform)

                    if not np.isclose(
                        uniform_values["q2"],
                        row["uniform_q2"],
                        rtol=1e-10
                    ):
                        raise ValueError(
                            "Kernel reconstruction mismatch"
                        )

                    w = weights[f"{i:02d}_pinv_1e-12"]

                    m = float(w.sum())

                    candidates = [uniform, previous]

                    # A projected signed weighting is only
                    # an initialization, not the estimator.
                    if m > 0:
                        candidates.append(w / m)

                        positive = np.maximum(w, 0)

                        if positive.sum() > 0:
                            candidates.append(
                                positive / positive.sum()
                            )

                    p, cert, iterations, status = optimize(
                        z,
                        row["maximum_eigenvalue"],
                        candidates
                    )

                    optimized = diversity(z, p)

                    stats = probability_statistics(p)

                    if np.any(p < 0):
                        raise AssertionError(
                            "Negative probability"
                        )

                    if not np.isclose(p.sum(), 1):
                        raise AssertionError(
                            "Invalid probability mass"
                        )

                    if (
                        optimized["q2"]
                        < uniform_values["q2"] - 1e-7
                    ):
                        raise AssertionError(
                            "Optimization below baseline"
                        )

                    entry = {
                        "grid_value": row["grid_value"],
                        "bandwidth": h,
                        "uniform": uniform_values,
                        "optimized": optimized,
                        "spectral_magnitude": m,
                        "magnitude_residual_rms": row[
                            "pseudoinverse"
                        ]["1e-12"]["residual_rms"],
                        "magnitude_negative_count": row[
                            "pseudoinverse"
                        ]["1e-12"]["negative_weight_count"],
                        "optimization_gain": (
                            optimized["q2"]
                            / uniform_values["q2"]
                        ),
                        "signed_amplification": (
                            m / optimized["q2"]
                        ),
                        "certificate": cert,
                        "iterations": iterations,
                        "status": status,
                        **stats
                    }

                    results.append(entry)
                    probabilities.append(p.copy())

                    previous = p.copy()

                    print(
                        f"{row['grid_value']:10.5g}"
                        f"{uniform_values['q2']:11.3f}"
                        f"{uniform_values['q0']:11.3f}"
                        f"{optimized['q2']:11.3f}"
                        f"{m:11.3f}"
                        f"{stats['support_size']:9d}"
                        f"{cert['relative_diversity_interval']:12.3e}"
                        f"{iterations:12d}",
                        flush=True
                    )

            rep["conditions"][condition] = results

            np.savez_compressed(
                destination / f"{condition}-probabilities.npz",
                matrix_rows=rows,
                probabilities=np.stack(probabilities),
                bandwidths=np.array([
                    r["bandwidth"] for r in results
                ])
            )

            (destination / f"{condition}-summary.json").write_text(
                json.dumps(
                    results,
                    indent=2,
                    allow_nan=False
                ) + "\n"
            )

        summary["representations"][name] = rep

    summary["elapsed_seconds"] = time.monotonic() - start

    (OUT / "summary.json").write_text(
        json.dumps(
            summary,
            indent=2,
            allow_nan=False
        ) + "\n"
    )

    print(f"\nResults: {OUT}")
    print(f"Elapsed: {summary['elapsed_seconds']:.2f}s")


if __name__ == "__main__":
    main()
