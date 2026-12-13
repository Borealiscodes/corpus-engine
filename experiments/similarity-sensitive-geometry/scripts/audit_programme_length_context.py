#!/usr/bin/env python3

"""Audit absolute and relative chronological complementarity."""

import json

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_ablation_diversity import (
    BASE,
    NAMES,
    SCALES,
    FAMILIES,
    SEEDS,
    CUTOFFS,
    read,
    write,
    sha256,
    classify,
)

OUT = BASE / "results/programme-length-context-v1"

summary_path = OUT / "summary.json"
records_path = OUT / "contextual-comparisons.json"

summary = read(summary_path)

assert summary["optimization_solves"] == 120
assert summary["uncertified_solves"] == 0
assert summary["bound_violations"] == 0

expected = [
    value
    for key, value in summary["outputs"].items()
    if Path(key).resolve() == records_path.resolve()
]

assert len(expected) == 1
assert sha256(records_path) == expected[0]

records = read(records_path)

assert len(records) == 60

keys = {
    (
        r["representation"],
        r["scale"],
        r["family"],
        r["seed"],
    )
    for r in records
}

assert keys == {
    (name, scale, family, seed)
    for name in NAMES
    for scale in SCALES
    for family in FAMILIES
    for seed in SEEDS
}

joint = Counter()
audit = []
unresolved = []

maximum_decomposition_error = 0.0

for r in records:

    early = r["contextual"][CUTOFFS[0]]
    late = r["contextual"][CUTOFFS[1]]

    c0 = early["effects"]["differential_compression"]
    c1 = late["effects"]["differential_compression"]

    n0 = early["effects"]["normalized_compression"]
    n1 = late["effects"]["normalized_compression"]

    g0 = early["complete"]["enrichment"]
    g1 = late["complete"]["enrichment"]

    assert c0["lower"] > 0
    assert c1["lower"] > 0
    assert g0["lower"] > 0
    assert g1["lower"] > 0

    absolute = r["chronological"]["absolute_change"]
    relative = r["chronological"]["normalized_change"]

    absolute_sign = classify(absolute)
    relative_sign = classify(relative)

    joint[absolute_sign, relative_sign] += 1

    # Exact decomposition at the point-estimate level.
    #
    # log(C1/C0) =
    # log(G1/G0) + log(N1/N0)

    log_absolute = float(np.log(
        c1["estimate"] / c0["estimate"]
    ))

    log_background = float(np.log(
        g1["estimate"] / g0["estimate"]
    ))

    log_relative = float(np.log(
        n1["estimate"] / n0["estimate"]
    ))

    error = abs(
        log_absolute
        - log_background
        - log_relative
    )

    maximum_decomposition_error = max(
        maximum_decomposition_error,
        error,
    )

    entry = {
        "representation": r["representation"],
        "scale": r["scale"],
        "family": r["family"],
        "seed": r["seed"],
        "absolute_classification": absolute_sign,
        "normalized_classification": relative_sign,
        "initial_compression": c0,
        "final_compression": c1,
        "initial_normalized_compression": n0,
        "final_normalized_compression": n1,
        "absolute_change": absolute,
        "normalized_change": relative,
        "absolute_reduction_percent": (
            100 * (
                1 - c1["estimate"] / c0["estimate"]
            )
        ),
        "normalized_reduction_percent": (
            100 * (
                1 - n1["estimate"] / n0["estimate"]
            )
        ),
        "complete_enrichment_reduction_percent": (
            100 * (
                1 - g1["estimate"] / g0["estimate"]
            )
        ),
        "log_decomposition": {
            "absolute": log_absolute,
            "background": log_background,
            "relative": log_relative,
            "error": error,
        },
    }

    audit.append(entry)

    if "unresolved" in (
        absolute_sign,
        relative_sign,
    ):
        unresolved.append(entry)

assert maximum_decomposition_error < 1e-10

assert sum(joint.values()) == 60

for dimension, field in (
    ("absolute_change", "absolute_classification"),
    ("normalized_change", "normalized_classification"),
):

    observed = dict(Counter(
        r[field] for r in audit
    ))

    assert observed == (
        summary["chronological_classifications"][dimension]
    )

aggregates = []

print("=== Joint chronological classifications ===")

for (absolute, relative), count in sorted(joint.items()):

    print(
        f"absolute={absolute:10s}"
        f" normalized={relative:10s}"
        f" count={count}"
    )

print("\n=== Configuration-level attenuation ===")

for name in NAMES:

    for scale in SCALES:

        for family in FAMILIES:

            members = [
                r for r in audit
                if r["representation"] == name
                and r["scale"] == scale
                and r["family"] == family
            ]

            assert len(members) == 5

            result = {
                "representation": name,
                "scale": scale,
                "family": family,
            }

            for field in (
                "absolute_reduction_percent",
                "normalized_reduction_percent",
                "complete_enrichment_reduction_percent",
            ):

                values = [
                    r[field] for r in members
                ]

                result[field] = {
                    "mean": float(np.mean(values)),
                    "minimum": min(values),
                    "maximum": max(values),
                }

            result["joint_classifications"] = [
                {
                    "absolute": a,
                    "normalized": n,
                    "count": count,
                }
                for (a, n), count in sorted(
                    Counter(
                        (
                            r["absolute_classification"],
                            r["normalized_classification"],
                        )
                        for r in members
                    ).items()
                )
            ]

            aggregates.append(result)

            print(
                f"{name:15s}"
                f" {scale:.6f}"
                f" {family:12s}"
                f" absolute="
                f"{result['absolute_reduction_percent']['mean']:+.4f}%"
                f" relative="
                f"{result['normalized_reduction_percent']['mean']:+.4f}%"
                f" background="
                f"{result['complete_enrichment_reduction_percent']['mean']:+.4f}%"
            )

print("\n=== Unresolved contrasts ===")

for r in unresolved:

    print(json.dumps(r, indent=2))

result = {
    "experiment": "programme-length-context-audit-v1",
    "population": 53,
    "records": len(audit),
    "embedding_calls": 0,
    "optimization_solves": 0,
    "maximum_log_decomposition_error":
        maximum_decomposition_error,
    "joint_classifications": [
        {
            "absolute": a,
            "normalized": n,
            "count": count,
        }
        for (a, n), count in sorted(joint.items())
    ],
    "unresolved_count": len(unresolved),
    "unresolved": unresolved,
    "aggregate_configurations": aggregates,
    "comparisons": audit,
    "inputs": {
        str(p): sha256(p)
        for p in (
            summary_path,
            records_path,
            Path(__file__),
        )
    },
}

write(
    OUT / "chronological-complementarity-audit.json",
    result,
)

print("\nMaximum decomposition error:",
      maximum_decomposition_error)

print("Audit complete.")
