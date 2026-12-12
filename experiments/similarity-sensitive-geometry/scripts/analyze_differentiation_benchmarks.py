#!/usr/bin/env python3

"""Compare empirical marginal enrichment with isolated-family theory."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/optimized-differentiation-v1"
OUT = BASE / "results/differentiation-benchmarks-v1"

OUT.mkdir(parents=True, exist_ok=True)


def family_solution(delta, h, mode, count):
    if delta == 0:
        return {
            "internal_diversity": 1.0,
            "family_diversity": 1.0,
            "isolated_enrichment": 0.0,
            "parent_mass": None,
            "parent_displaced": None
        }

    b = np.exp(-delta / h)

    if mode == "coherent" or count == 1:
        c = 1.0

    elif mode == "antipodal":
        a = np.exp(
            -(4 * delta - 2 * delta**2) / h
        )
        c = (1 + a) / 2

    elif mode == "orthogonal":
        a = np.exp(
            -(2 * delta - delta**2) / h
        )
        c = (1 + (count - 1) * a) / count

    else:
        raise ValueError(mode)

    if c <= b:
        t = 0.0
    else:
        t = (c - b) / (1 - 2*b + c)

    t = float(np.clip(t, 0, 1))

    energy = (
        t*t
        + 2*b*t*(1-t)
        + c*(1-t)**2
    )

    diversity = 1 / energy

    return {
        "internal_diversity": float(1 / c),
        "family_diversity": float(diversity),
        "isolated_enrichment": float(diversity - 1),
        "parent_mass": t,
        "parent_displaced": bool(t <= 1e-12)
    }


def main():
    source_summary = json.loads(
        (SOURCE / "summary.json").read_text()
    )

    summary = {
        "experiment": "differentiation-benchmarks-v1",
        "representations": {}
    }

    for name in source_summary["representations"]:
        path = SOURCE / f"{name}.jsonl.gz"

        with gzip.open(path, "rt") as f:
            records = [json.loads(line) for line in f]

        results = []

        bound_violations = 0
        unresolved_positive_gains = 0

        for r in records:
            theory = family_solution(
                r["delta"],
                r["bandwidth"],
                r["mode"],
                r["count"]
            )

            # Certified interval for marginal enrichment.
            gain_lower = (
                r["optimized"]["lower"]
                - r["baseline"]["upper"]
            )

            gain_upper = (
                r["optimized"]["upper"]
                - r["baseline"]["lower"]
            )

            if (
                gain_lower
                > theory["internal_diversity"] + 1e-8
            ):
                bound_violations += 1

            if (
                r["absolute_gain"] > 0
                and gain_lower <= 0
            ):
                unresolved_positive_gains += 1

            expected = theory["isolated_enrichment"]

            realization = (
                r["absolute_gain"] / expected
                if expected > 1e-10
                else None
            )

            results.append({
                "target": r["target"],
                "parent_matrix_row": r["parent_matrix_row"],
                "seed": r["seed"],
                "scale": r["scale"],
                "relative_delta": r["relative_delta"],
                "delta": r["delta"],
                "mode": r["mode"],
                "count": r["count"],
                "empirical_enrichment": r["absolute_gain"],
                "enrichment_interval": [
                    gain_lower,
                    gain_upper
                ],
                "strict_gain_certified": gain_lower > 0,
                "empirical_parent_mass": r["parent_mass"],
                "empirical_descendant_mass":
                    r["descendant_mass"],
                "isolated_family": theory,
                "isolated_benchmark_ratio": realization
            })

        output_path = OUT / f"{name}.jsonl"

        with output_path.open("w") as f:
            for r in results:
                f.write(
                    json.dumps(r, allow_nan=False) + "\n"
                )

        print(f"\n{name}")
        print("Records:", len(results))
        print("Subadditivity bound violations:",
              bound_violations)
        print("Positive point estimates unresolved by intervals:",
              unresolved_positive_gains)

        print(
            f"\n{'scale':>8}"
            f"{'eta':>8}"
            f"{'mode':>14}"
            f"{'isolated':>12}"
            f"{'empirical':>12}"
            f"{'ratio':>12}"
            f"{'positive':>12}"
            f"{'displaced':>12}"
        )

        aggregates = []

        for scale in [0.01, 0.1, 1.0]:
            for eta in [0.01, 0.1, 0.5, 1.0]:
                for mode in [
                    "coherent",
                    "antipodal",
                    "orthogonal"
                ]:
                    selected = [
                        r for r in results
                        if r["scale"] == scale
                        and r["relative_delta"] == eta
                        and r["mode"] == mode
                        and r["count"] == 100
                    ]

                    if not selected:
                        continue

                    isolated = np.median([
                        r["isolated_family"][
                            "isolated_enrichment"
                        ]
                        for r in selected
                    ])

                    empirical = np.median([
                        r["empirical_enrichment"]
                        for r in selected
                    ])

                    ratio = np.median([
                        r["isolated_benchmark_ratio"]
                        for r in selected
                    ])

                    positive = sum(
                        r["strict_gain_certified"]
                        for r in selected
                    )

                    displaced = sum(
                        r["empirical_parent_mass"] is not None
                        and r["empirical_parent_mass"] <= 1e-10
                        for r in selected
                    )

                    total = len(selected)

                    print(
                        f"{scale:8.3g}"
                        f"{eta:8.3g}"
                        f"{mode:>14}"
                        f"{isolated:12.6f}"
                        f"{empirical:12.6f}"
                        f"{ratio:12.6f}"
                        f"{positive:6d}/{total:<5d}"
                        f"{displaced:6d}/{total:<5d}"
                    )

                    aggregates.append({
                        "scale": scale,
                        "relative_delta": eta,
                        "mode": mode,
                        "count": 100,
                        "isolated_enrichment": float(isolated),
                        "median_empirical_enrichment":
                            float(empirical),
                        "median_benchmark_ratio": float(ratio),
                        "certified_positive_gains": positive,
                        "numerically_displaced_parents":
                            displaced,
                        "observations": total
                    })

        summary["representations"][name] = {
            "source_sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),
            "records": len(results),
            "subadditivity_bound_violations":
                bound_violations,
            "unresolved_positive_gains":
                unresolved_positive_gains,
            "aggregates": aggregates
        }

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False)
        + "\n"
    )

    print(f"\nResults: {OUT}")


if __name__ == "__main__":
    main()
