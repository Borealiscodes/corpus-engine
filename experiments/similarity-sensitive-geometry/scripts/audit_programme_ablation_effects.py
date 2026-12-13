#!/usr/bin/env python3

"""Audit robustness of frozen programme ablation contrasts."""

import hashlib
import json

from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/programme-ablation-geometry-v1"
ABLATIONS = BASE / "results/programme-ablations-v1"


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(values):

    x = np.asarray(values, dtype=float)

    return {
        "minimum": float(x.min()),
        "q05": float(np.quantile(x, .05)),
        "median": float(np.median(x)),
        "mean": float(x.mean()),
        "q95": float(np.quantile(x, .95)),
        "maximum": float(x.max()),
    }


def correlation(x, y):

    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return None

    value = float(spearmanr(x, y).statistic)

    return value if np.isfinite(value) else None


def classify(value):

    if value > 0:
        return "+"

    if value < 0:
        return "-"

    return "0"


geometry_path = SOURCE / "geometric-comparisons.json"
individual_path = SOURCE / "individual-comparisons.json"
manifest_path = ABLATIONS / "variant-manifest.json"

geometry = read(geometry_path)
individual = read(individual_path)
manifest = read(manifest_path)

assert len(geometry) == 15
assert len(individual) == 1734
assert len(manifest) == 3239

groups = defaultdict(list)

for r in individual:

    groups[
        r["representation"],
        r["condition"],
        r["family"]
    ].append(r)

metrics = {
    "salience": "mean_displacement",
    "cohesion": "pairwise_mean_change",
    "coordination": "collective_translation_fraction",
}

records = []

for r in geometry:

    name = r["representation"]
    condition = r["condition"]

    for family, contrasts in r["contrasts"].items():

        members = groups[name, condition, family]

        assert len(members) == r["population"]

        excess = np.array([
            m["excess_displacement"]
            for m in members
        ])

        target = np.array([
            m["target_displacement"]
            for m in members
        ])

        fractions = np.array([
            m["removed_token_fraction"]
            for m in members
        ])

        medium = np.array([
            m["extraction_medium_displacement"]
            for m in members
        ])

        signature = ""
        control_ranges = {}

        for label, key in metrics.items():

            c = contrasts[key]

            signature += classify(c["excess"])

            position = (
                "above"
                if c["target_above_all_controls"]
                else "below"
                if c["target_below_all_controls"]
                else "within"
            )

            control_ranges[label] = {
                "position": position,
                "target": c["target"],
                "control_mean": c["control_mean"],
                "control_minimum": c["control_minimum"],
                "control_maximum": c["control_maximum"],
                "excess": c["excess"],
            }

        # Leave-one-manuscript-out mean salience.
        # This is an influence diagnostic, not a
        # confidence interval.

        loo = (
            excess.sum() - excess
        ) / (len(excess) - 1)

        # Compare each targeted displacement against
        # the five manuscript-specific control values.

        above_all = sum(
            m["target_displacement"]
            > max(m["control_displacements"])
            for m in members
        )

        below_all = sum(
            m["target_displacement"]
            < min(m["control_displacements"])
            for m in members
        )

        records.append({
            "representation": name,
            "condition": condition,
            "family": family,
            "population": len(members),
            "signature": signature,
            "control_ranges": control_ranges,
            "positive_individual_excess": int(
                (excess > 0).sum()
            ),
            "negative_individual_excess": int(
                (excess < 0).sum()
            ),
            "individual_above_all_controls": above_all,
            "individual_below_all_controls": below_all,
            "excess_distribution": stats(excess),
            "leave_one_out_mean_excess": stats(loo),
            "removed_token_fraction": stats(fractions),
            "target_displacement_per_removed_fraction":
                stats(target / fractions),
            "correlations": {
                "target_vs_removed_fraction":
                    correlation(target, fractions),
                "excess_vs_removed_fraction":
                    correlation(excess, fractions),
                "target_vs_extraction_discrepancy":
                    correlation(target, medium),
                "excess_vs_extraction_discrepancy":
                    correlation(excess, medium),
            },
            "largest_positive_excess": sorted(
                members,
                key=lambda m: m["excess_displacement"],
                reverse=True
            )[:3],
            "largest_negative_excess": sorted(
                members,
                key=lambda m: m["excess_displacement"]
            )[:3],
        })

assert len(records) == 30

print("=== Robustness of geometric signatures ===")

for r in records:

    positions = "/".join(
        r["control_ranges"][label]["position"]
        for label in metrics
    )

    loo = r["leave_one_out_mean_excess"]

    print(
        f"{r['representation']:14s}"
        f" {r['condition']:3s}"
        f" {r['family']:12s}"
        f" signature={r['signature']}"
        f" positive={r['positive_individual_excess']:2d}"
        f"/{r['population']:2d}"
        f" range={positions:18s}"
        f" LOO=[{loo['minimum']:+.7f},"
        f"{loo['maximum']:+.7f}]"
    )

print("\n=== Signature consistency ===")

signature_counts = defaultdict(Counter)

for r in records:

    signature_counts[r["condition"]][
        r["signature"]
    ] += 1

for condition, counts in sorted(
    signature_counts.items()
):

    print(condition, dict(counts))

print("\n=== Aggregate control-range positions ===")

range_counts = {}

for condition in sorted(signature_counts):

    subset = [
        r for r in records
        if r["condition"] == condition
    ]

    range_counts[condition] = {
        label: dict(Counter(
            r["control_ranges"][label]["position"]
            for r in subset
        ))
        for label in metrics
    }

    print(condition, range_counts[condition])

print("\n=== Token matching ===")

controls = [
    r for r in manifest
    if r["family"] in ("contiguous", "distributed")
]

assert len(controls) == 2890

matching = {}

for condition in sorted(signature_counts):

    matching[condition] = {}

    for family in ("contiguous", "distributed"):

        subset = [
            r for r in controls
            if r["condition"] == condition
            and r["family"] == family
        ]

        errors = [
            r["token_error"]
            for r in subset
        ]

        signed_errors = [
            r["removed_tokens"]
            - r["target_removed_tokens"]
            for r in subset
        ]

        assert all(
            r["token_error"] <= r["matching_tolerance"]
            for r in subset
        )

        matching[condition][family] = {
            "population": len(subset),
            "exact_matches": sum(e == 0 for e in errors),
            "absolute_error": stats(errors),
            "signed_error": stats(signed_errors),
        }

        print(
            condition,
            family,
            "exact=", sum(e == 0 for e in errors),
            "/", len(errors),
            "mean_abs=", np.mean(errors),
            "mean_signed=", np.mean(signed_errors),
            "max=", max(errors)
        )

summary = {
    "experiment": "programme-ablation-effect-audit-v1",
    "embedding_calls": 0,
    "optimization_solves": 0,
    "records": records,
    "signature_counts": {
        k: dict(v)
        for k, v in signature_counts.items()
    },
    "control_range_counts": range_counts,
    "token_matching": matching,
    "inputs": {
        str(p): sha256(p)
        for p in (
            geometry_path,
            individual_path,
            manifest_path,
            Path(__file__),
        )
    }
}

destination = SOURCE / "effect-audit.json"

destination.write_text(
    json.dumps(
        summary,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    ) + "\n"
)

print("\nSaved:", destination)
