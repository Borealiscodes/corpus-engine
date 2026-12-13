#!/usr/bin/env python3

"""Certified chronological programme exclusion thresholds."""

import json
import hashlib
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/paired-control-enrichment-v1"
OUT = BASE / "results/programme-attribution-v1"

OUT.mkdir(parents=True, exist_ok=True)

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

TOLERANCES = (
    1e-5,
    1e-4,
    1e-3,
    1e-2,
    1e-1,
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exclusion(full, reduced):

    assert full["certified"]
    assert reduced["certified"]
    assert reduced["lower"] > 0

    result = {
        "estimate": max(
            0.0,
            full["estimate"] / reduced["estimate"] - 1
        ),
        "lower": max(
            0.0,
            full["lower"] / reduced["upper"] - 1
        ),
        "upper": (
            full["upper"] / reduced["lower"] - 1
        ),
    }

    assert result["upper"] >= result["lower"]

    return result


def classify(threshold, epsilon):

    if epsilon >= threshold["upper"]:
        return "exclusion_feasible"

    if epsilon < threshold["lower"]:
        return "exclusion_infeasible"

    return "unresolved"


records = []
inputs = {}

for name in NAMES:

    path = SOURCE / f"{name}-ordinary.json"

    inputs[str(path)] = sha256(path)

    trajectories = json.loads(path.read_text())

    for trajectory in trajectories:

        scale = trajectory["scale"]

        print(f"\n{name} scale={scale:.6f}")

        print(
            f"{'Cutoff':12s}"
            f"{'Threshold':>14s}"
            f"{'Lower':>14s}"
            f"{'Upper':>14s}"
            f"  Tolerance classification"
        )

        for r in trajectory["trajectory"]:

            threshold = exclusion(
                r["BA"],
                r["B"]
            )

            classifications = {
                str(epsilon): classify(
                    threshold,
                    epsilon
                )
                for epsilon in TOLERANCES
            }

            record = {
                "representation": name,
                "scale": scale,
                "absolute_bandwidth": trajectory[
                    "absolute_bandwidth"
                ],
                "cutoff": r["cutoff"],
                "background_population": r["B"]["population"],
                "full_population": r["BA"]["population"],
                "background_diversity": r["B"],
                "full_diversity": r["BA"],
                "contextual_enrichment": r["gain"],
                "exclusion_threshold": threshold,
                "tolerance_classification": classifications,
            }

            records.append(record)

            symbols = {
                "exclusion_feasible": "Y",
                "exclusion_infeasible": "N",
                "unresolved": "?",
            }

            flags = " ".join(
                symbols[classifications[str(e)]]
                for e in TOLERANCES
            )

            print(
                f"{r['cutoff']:12s}"
                f"{threshold['estimate']:14.8f}"
                f"{threshold['lower']:14.8f}"
                f"{threshold['upper']:14.8f}"
                f"  {flags}"
            )

assert len(records) == 24

print("\n=== Chronological exclusion threshold reduction ===")

reductions = []

for name in NAMES:

    for scale in (0.1, 10**-0.5):

        group = [
            r for r in records
            if r["representation"] == name
            and r["scale"] == scale
        ]

        assert len(group) == 4

        initial = group[0]["exclusion_threshold"]
        final = group[-1]["exclusion_threshold"]

        reduction = None

        if initial["lower"] > 0:

            reduction = {
                "estimate": 100 * (
                    1 - final["estimate"]
                    / initial["estimate"]
                ),
                "lower": 100 * (
                    1 - final["upper"]
                    / initial["lower"]
                ),
                "upper": 100 * (
                    1 - final["lower"]
                    / initial["upper"]
                ),
            }

        reductions.append({
            "representation": name,
            "scale": scale,
            "initial_threshold": initial,
            "final_threshold": final,
            "reduction_percent": reduction,
        })

        print(
            name,
            f"scale={scale:.6f}",
            f"initial={initial['estimate']:.8f}",
            f"final={final['estimate']:.8f}",
            "reduction="
            + (
                f"{reduction['estimate']:.6f}%"
                if reduction is not None
                else "unresolved"
            )
        )

output = {
    "experiment": "programme-exclusion-v1",
    "geometry_policy": "preceding_calibrated",
    "tolerances": list(TOLERANCES),
    "optimization_solves": 0,
    "records": records,
    "chronological_reductions": reductions,
    "inputs": inputs,
}

path = OUT / "exclusion-thresholds.json"

path.write_text(
    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ) + "\n"
)

print("\nTolerance order:", TOLERANCES)
print("Y = certified exclusion feasible")
print("N = certified exclusion infeasible")
print("? = numerically unresolved")
print("\nSaved:", path)
