#!/usr/bin/env python3

"""Decompose inverse-neighbourhood weight into density and heterogeneity."""

import hashlib
import json
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/matched-thresholds-v1/summary.json"
OUT = BASE / "results/neighbourhood-heterogeneity-v1"

OUT.mkdir(parents=True, exist_ok=True)

data = json.loads(SOURCE.read_text())

N = 1414

summary = {
    "experiment": "neighbourhood-heterogeneity-v1",
    "population": N,
    "source_sha256": hashlib.sha256(
        SOURCE.read_bytes()
    ).hexdigest(),
    "representations": {}
}

for name, rep in data["representations"].items():
    summary["representations"][name] = {}

    for condition, records in rep["conditions"].items():
        print(f"\n{name}: {condition}")

        print(
            f"{'setting':>10}"
            f"{'density':>12}"
            f"{'mean degree+1':>16}"
            f"{'lower bound':>14}"
            f"{'weight sum':>14}"
            f"{'heterogeneity':>16}"
        )

        results = []

        for record in records:
            rho = record["density"]
            weight = record["weight_sum"]

            arithmetic = 1 + rho * (N - 1)
            harmonic = N / weight
            lower_bound = N / arithmetic
            heterogeneity = arithmetic / harmonic

            assert heterogeneity >= 1 - 1e-10

            result = {
                "setting": record["setting"],
                "density": rho,
                "arithmetic_neighbourhood_size": arithmetic,
                "harmonic_neighbourhood_size": harmonic,
                "density_lower_bound": lower_bound,
                "weight_sum": weight,
                "neighbourhood_heterogeneity": heterogeneity,
                "isolated_fraction": record["isolated_fraction"],
                "open_wedge_fraction": record["open_wedge_fraction"]
            }

            results.append(result)

            print(
                f"{record['setting']:10.4g}"
                f"{rho:12.6f}"
                f"{arithmetic:16.4f}"
                f"{lower_bound:14.4f}"
                f"{weight:14.4f}"
                f"{heterogeneity:16.6f}"
            )

        summary["representations"][name][condition] = results

summary["cross_representation"] = data["cross_representation"]

(OUT / "summary.json").write_text(
    json.dumps(summary, indent=2, allow_nan=False) + "\n"
)

print("\nCross-representation edge agreement:")

for record in data["cross_representation"]:
    if record["condition"] != "density_matched":
        continue

    print(
        f"{record['a']:15s} "
        f"{record['b']:15s} "
        f"density={record['setting']:.5f} "
        f"Jaccard={record['edge_jaccard']:.6f}"
    )

print(f"\nResults: {OUT}")
