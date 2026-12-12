#!/usr/bin/env python3

"""Measure provenance-defined historical programme enrichment."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from analyze_optimized_diversity import optimize

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"

OPT = BASE / "results/optimized-diversity-v1"

MANIFEST = (
    BASE / "results/antigravity-provenance-v1/"
    "membership-manifest.json"
)

OUT = BASE / "results/historical-enrichment-v1"

NAMES = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]

SCALES = [0.01, 0.1, 10 ** -0.5, 1.0]

TOLERANCE = 1e-6

OUT.mkdir(parents=True, exist_ok=True)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def solve(z, candidates=None):

    n = len(z)

    uniform = np.full(n, 1.0 / n)

    starts = [uniform]

    if candidates:
        starts.extend(candidates)

    spectral_bound = float(z.sum(axis=1).max())

    p, _, iterations, status = optimize(
        z,
        spectral_bound,
        starts
    )

    ordinary = z @ p
    energy = float(p @ ordinary)

    gap = max(
        0.0,
        2.0 * (energy - float(ordinary.min()))
    )

    lower_energy = max(1.0 / n, energy - gap)

    lower = 1.0 / energy
    upper = 1.0 / lower_energy

    relative_width = upper / lower - 1.0

    result = {
        "n": n,
        "diversity": lower,
        "lower": lower,
        "upper": upper,
        "relative_width": relative_width,
        "uniform_diversity": float(
            n * n / z.sum()
        ),
        "support": int(np.sum(p > 1e-10)),
        "ess": float(1.0 / np.dot(p, p)),
        "iterations": int(iterations),
        "status": str(status),
        "certified": bool(
            relative_width <= TOLERANCE * 1.01
        )
    }

    return result, p


def difference(a, b):

    return {
        "estimate": (
            a["diversity"] - b["diversity"]
        ),
        "lower": a["lower"] - b["upper"],
        "upper": a["upper"] - b["lower"]
    }


def enrichment(a, b):

    result = difference(a, b)

    result["monotonicity_violation"] = (
        result["upper"] < -1e-9
    )

    result["lower"] = max(
        0.0, result["lower"]
    )

    result["strict_positive"] = (
        result["lower"] > 0
    )

    return result


def exclusion_threshold(full, reduced):

    return {
        "estimate": max(
            0.0,
            full["diversity"]
            / reduced["diversity"] - 1.0
        ),
        "lower": max(
            0.0,
            full["lower"]
            / reduced["upper"] - 1.0
        ),
        "upper": max(
            0.0,
            full["upper"]
            / reduced["lower"] - 1.0
        )
    }


def main():

    start = time.time()

    manifest = json.loads(MANIFEST.read_text())

    assert manifest["total_members"] == 70

    a0_rows = {
        r["matrix_row"]
        for r in manifest["members"]
        if r["population"] == "A0-original"
    }

    a1_rows = {
        r["matrix_row"]
        for r in manifest["members"]
        if r["population"] == "A1-developed"
    }

    assert len(a0_rows) == 60
    assert len(a1_rows) == 10
    assert not a0_rows & a1_rows

    summary = {
        "experiment": "historical-enrichment-v1",
        "manifest_sha256": sha256(MANIFEST),
        "representations": {}
    }

    for name in NAMES:

        path = SOURCE / name / "geometry.npz"

        assert sha256(path) == (
            manifest["input_sha256"]["geometry"][name]
        )

        with np.load(path) as data:
            rows = data["matrix_rows"].astype(int)
            distance = data["distance"].astype(float)

        n = len(rows)

        assert n == 1414

        row_index = {
            row: i for i, row in enumerate(rows)
        }

        a0 = np.isin(rows, list(a0_rows))
        a1 = np.isin(rows, list(a1_rows))
        a = a0 | a1
        b = ~a

        paired_original_rows = {
            r["original_matrix_row"]
            for r in manifest["version_pairs"]
        }

        paired_originals = np.isin(
            rows, list(paired_original_rows)
        )

        assert paired_originals.sum() == 10

        masks = {
            "X": np.ones(n, dtype=bool),
            "B": b,
            "A0": a0,
            "A1": a1,
            "A": a,
            "B+A0": ~a1,
            "B+A1": ~a0,
            "replacement": ~paired_originals
        }

        pairwise = distance[
            np.triu_indices(n, k=1)
        ]

        median = float(np.median(pairwise))

        with np.load(
            OPT / name /
            "pairwise_median-probabilities.npz"
        ) as data:

            assert np.array_equal(
                rows, data["matrix_rows"]
            )

            baseline_p = data["probabilities"].copy()
            bandwidths = data["bandwidths"].copy()

        records = []

        for scale in SCALES:

            h = scale * median

            j = int(np.argmin(
                np.abs(np.log(bandwidths / h))
            ))

            assert np.isclose(
                bandwidths[j], h,
                rtol=1e-8, atol=1e-12
            )

            z = np.exp(-distance / h)

            np.fill_diagonal(z, 1.0)

            results = {}
            probabilities = {}

            for label, mask in masks.items():

                sub = z[np.ix_(mask, mask)]

                candidate = baseline_p[j, mask]

                starts = []

                if candidate.sum() > 0:
                    starts.append(
                        candidate / candidate.sum()
                    )

                result, p = solve(sub, starts)

                results[label] = result
                probabilities[label] = p

            effects = {
                "original_given_background":
                    enrichment(
                        results["B+A0"],
                        results["B"]
                    ),

                "developed_given_background":
                    enrichment(
                        results["B+A1"],
                        results["B"]
                    ),

                "complete_given_background":
                    enrichment(
                        results["X"],
                        results["B"]
                    ),

                "developed_given_originals":
                    enrichment(
                        results["X"],
                        results["B+A0"]
                    ),

                "originals_given_developed":
                    enrichment(
                        results["X"],
                        results["B+A1"]
                    ),

                "replacement_effect":
                    difference(
                        results["replacement"],
                        results["B+A0"]
                    ),

                "preservation_effect":
                    enrichment(
                        results["X"],
                        results["replacement"]
                    )
            }

            # Verify the revision decomposition.
            addition = effects[
                "developed_given_originals"
            ]["estimate"]

            replacement = effects[
                "replacement_effect"
            ]["estimate"]

            preservation = effects[
                "preservation_effect"
            ]["estimate"]

            residual = (
                addition - replacement - preservation
            )

            assert abs(residual) < 1e-9

            p_full = probabilities["X"]

            masses = {
                "A0": float(p_full[a0].sum()),
                "A1": float(p_full[a1].sum()),
                "A": float(p_full[a].sum()),
                "paired_originals": float(
                    p_full[paired_originals].sum()
                )
            }

            thresholds = {
                "A0": exclusion_threshold(
                    results["X"], results["B+A1"]
                ),
                "A1": exclusion_threshold(
                    results["X"], results["B+A0"]
                ),
                "A": exclusion_threshold(
                    results["X"], results["B"]
                )
            }

            pairs = []

            for pair in manifest["version_pairs"]:

                i = row_index[
                    pair["original_matrix_row"]
                ]

                j = row_index[
                    pair["developed_matrix_row"]
                ]

                delta = float(distance[i, j])

                pairs.append({
                    "subject": pair["subject"],
                    "cosine_distance": delta,
                    "kernel_similarity": float(z[i, j]),
                    "relative_distance": delta / median,
                    "length_ratio": (
                        pair["developed_tokens"]
                        / pair["original_tokens"]
                    ),
                    "original_mass": float(p_full[i]),
                    "developed_mass": float(p_full[j])
                })

            record = {
                "scale": scale,
                "bandwidth": h,
                "populations": results,
                "effects": effects,
                "programme_masses": masses,
                "exclusion_thresholds": thresholds,
                "version_pairs": pairs,
                "revision_identity_residual": residual,
                "all_certified": all(
                    r["certified"]
                    for r in results.values()
                )
            }

            records.append(record)

            print(
                f"\n{name} scale={scale:.6f}",
                flush=True
            )

            for label, result in results.items():
                print(
                    f"  {label:14s}"
                    f" n={result['n']:4d}"
                    f" D+={result['diversity']:.8f}"
                    f" certified={result['certified']}"
                )

            print("  Marginal effects:")

            for label, effect in effects.items():
                print(
                    f"    {label:30s}"
                    f" {effect['estimate']:12.8f}"
                    f" [{effect['lower']:.8f},"
                    f" {effect['upper']:.8f}]"
                )

            print("  Programme masses:", masses)

            print("  Exclusion thresholds:")

            for label, result in thresholds.items():
                print(
                    f"    {label:4s}"
                    f" {result['estimate']:.8f}"
                    f" [{result['lower']:.8f},"
                    f" {result['upper']:.8f}]"
                )

        output = OUT / f"{name}.json"

        output.write_text(
            json.dumps(records, indent=2) + "\n"
        )

        summary["representations"][name] = {
            "input_sha256": sha256(path),
            "output_sha256": sha256(output),
            "pairwise_median": median,
            "records": len(records),
            "uncertified_records": sum(
                not r["all_certified"]
                for r in records
            ),
            "monotonicity_violations": sum(
                effect.get(
                    "monotonicity_violation", False
                )
                for r in records
                for effect in r["effects"].values()
            )
        }

        print("\nPaired revision distances:")

        for pair in records[-1]["version_pairs"]:
            print(
                f"  {pair['subject']:32s}"
                f" delta={pair['cosine_distance']:.8f}"
                f" normalized="
                f"{pair['relative_distance']:.6f}"
                f" length={pair['length_ratio']:.3f}"
            )

    summary["elapsed_seconds"] = time.time() - start

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )

    print("\nSummary:")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
