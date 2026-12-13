#!/usr/bin/env python3

"""Audit numerical resolution of programme attribution intervals."""

import json
import hashlib
from pathlib import Path

import numpy as np

BASE = Path("experiments/similarity-sensitive-geometry")
OUT = BASE / "results/programme-attribution-v1"

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

SCALES = (0.1, 10**-0.5)
EPSILONS = (1e-5, 1e-4, 1e-3, 1e-2, 1e-1)


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quantiles(values):

    q = np.quantile(
        values,
        [0, 0.25, 0.5, 0.75, 0.95, 1]
    )

    return {
        k: float(v)
        for k, v in zip(
            ("min", "q25", "median", "q75", "q95", "max"),
            q
        )
    }


summary = read(OUT / "attribution-summary.json")

assert summary["optimization_solves"] == 672
assert summary["uncertified_baseline_solves"] == 0
assert summary["bound_violations"] == 0

records = []
inputs = {}

for name in NAMES:

    path = OUT / f"{name}-attribution.json"

    inputs[str(path)] = sha256(path)

    group = read(path)

    assert len(group) == 40

    for r in group:

        lo, li = r["minimum_mass_interval"]
        ui, uo = r["maximum_mass_interval"]

        assert lo <= li + 1e-8
        assert li <= ui + 1e-8
        assert ui <= uo + 1e-8

        lower_gap = max(0.0, li - lo)
        upper_gap = max(0.0, uo - ui)

        inner_width = max(0.0, ui - li)
        outer_width = max(0.0, uo - lo)

        total_gap = lower_gap + upper_gap

        assert abs(
            outer_width - inner_width - total_gap
        ) <= 1e-7

        unresolved_fraction = (
            total_gap / outer_width
            if outer_width > 1e-12
            else 0.0
        )

        classification = r["exclusion_classification"]

        if classification == "exclusion_feasible":

            assert lo == 0.0
            assert li == 0.0

        if classification == "exclusion_infeasible":

            assert li > 0.0

        # Provisional refinement criteria.
        #
        # Avoid refining negligible absolute discrepancies
        # merely because the attainable interval is narrow.

        lower_refine = (
            lower_gap > 1e-3
            or (
                lower_gap > 1e-4
                and outer_width > 0
                and lower_gap / outer_width > 0.10
            )
        )

        upper_refine = (
            upper_gap > 1e-3
            or (
                upper_gap > 1e-4
                and outer_width > 0
                and upper_gap / outer_width > 0.10
            )
        )

        records.append({
            "representation": name,
            "scale": r["scale"],
            "cutoff": r["cutoff"],
            "epsilon": r["epsilon"],
            "baseline_mass": r["baseline_mass"],
            "minimum_mass_interval": [lo, li],
            "maximum_mass_interval": [ui, uo],
            "lower_endpoint_uncertainty": lower_gap,
            "upper_endpoint_uncertainty": upper_gap,
            "total_endpoint_uncertainty": total_gap,
            "inner_width": inner_width,
            "outer_width": outer_width,
            "unresolved_fraction": unresolved_fraction,
            "exclusion_classification": classification,
            "refine_lower": lower_refine,
            "refine_upper": upper_refine,
        })

assert len(records) == 120

print("=== Execution certification ===")

print(
    "Solves:", summary["optimization_solves"],
    "Uncertified:", summary["uncertified_baseline_solves"],
    "Violations:", summary["bound_violations"],
    "Seconds:", summary["elapsed_seconds"]
)

print("\n=== Global numerical resolution ===")

metrics = (
    "lower_endpoint_uncertainty",
    "upper_endpoint_uncertainty",
    "total_endpoint_uncertainty",
    "inner_width",
    "outer_width",
    "unresolved_fraction",
)

global_statistics = {}

for metric in metrics:

    values = [r[metric] for r in records]

    q = quantiles(values)
    global_statistics[metric] = q

    print(
        f"{metric:30s}"
        f" median={q['median']:.8f}"
        f" q95={q['q95']:.8f}"
        f" max={q['max']:.8f}"
    )

print("\n=== Resolution by tolerance ===")

tolerance_statistics = []

print(
    f"{'Epsilon':>10s}"
    f"{'Med gap':>12s}"
    f"{'Max gap':>12s}"
    f"{'Med U%':>10s}"
    f"{'Max U%':>10s}"
    f"{'Refine L':>10s}"
    f"{'Refine U':>10s}"
)

for epsilon in EPSILONS:

    g = [
        r for r in records
        if r["epsilon"] == epsilon
    ]

    assert len(g) == 24

    gaps = [
        r["total_endpoint_uncertainty"]
        for r in g
    ]

    fractions = [
        r["unresolved_fraction"]
        for r in g
    ]

    nl = sum(r["refine_lower"] for r in g)
    nu = sum(r["refine_upper"] for r in g)

    print(
        f"{epsilon:10g}"
        f"{np.median(gaps):12.8f}"
        f"{max(gaps):12.8f}"
        f"{100*np.median(fractions):10.3f}"
        f"{100*max(fractions):10.3f}"
        f"{nl:10d}"
        f"{nu:10d}"
    )

    tolerance_statistics.append({
        "epsilon": epsilon,
        "endpoint_uncertainty": quantiles(gaps),
        "unresolved_fraction": quantiles(fractions),
        "refine_lower": nl,
        "refine_upper": nu,
    })

print("\n=== Worst resolved endpoints ===")

ranked = sorted(
    records,
    key=lambda r: r["total_endpoint_uncertainty"],
    reverse=True
)

for r in ranked[:12]:

    print(
        f"{r['representation']:12s}"
        f" h={r['scale']:.3f}"
        f" {r['cutoff']}"
        f" eps={r['epsilon']:g}"
        f" lower_gap={r['lower_endpoint_uncertainty']:.6f}"
        f" upper_gap={r['upper_endpoint_uncertainty']:.6f}"
        f" U={100*r['unresolved_fraction']:.2f}%"
    )

print("\n=== Chronological width changes ===")

changes = []

print(
    f"{'Rep':4s}"
    f"{'Scale':>7s}"
    f"{'Epsilon':>10s}"
    f"{'Initial width':>24s}"
    f"{'Final width':>24s}"
    f"{'Change':>24s}"
    f"  Classification"
)

for name in NAMES:

    for scale in SCALES:

        for epsilon in EPSILONS:

            g = [
                r for r in records
                if r["representation"] == name
                and r["scale"] == scale
                and r["epsilon"] == epsilon
            ]

            g.sort(key=lambda r: r["cutoff"])

            assert len(g) == 4

            initial, final = g[0], g[-1]

            lower = (
                final["inner_width"]
                - initial["outer_width"]
            )

            upper = (
                final["outer_width"]
                - initial["inner_width"]
            )

            classification = (
                "widening" if lower > 0
                else "narrowing" if upper < 0
                else "unresolved"
            )

            changes.append({
                "representation": name,
                "scale": scale,
                "epsilon": epsilon,
                "initial_width_interval": [
                    initial["inner_width"],
                    initial["outer_width"]
                ],
                "final_width_interval": [
                    final["inner_width"],
                    final["outer_width"]
                ],
                "width_change_interval": [lower, upper],
                "classification": classification,
            })

            print(
                f"{name[:2]:4s}"
                f"{scale:7.3f}"
                f"{epsilon:10g}"
                f" [{initial['inner_width']:.6f},"
                f" {initial['outer_width']:.6f}]"
                f" [{final['inner_width']:.6f},"
                f" {final['outer_width']:.6f}]"
                f" [{lower:+.6f}, {upper:+.6f}]"
                f"  {classification}"
            )

print("\n=== Refinement accounting ===")

lower_count = sum(
    r["refine_lower"] for r in records
)

upper_count = sum(
    r["refine_upper"] for r in records
)

affected_records = sum(
    r["refine_lower"] or r["refine_upper"]
    for r in records
)

# A penalty sweep serves all five tolerances.
# Count unique optimization configurations, not records.

lower_configs = {
    (r["representation"], r["scale"], r["cutoff"])
    for r in records
    if r["refine_lower"]
}

upper_configs = {
    (r["representation"], r["scale"], r["cutoff"])
    for r in records
    if r["refine_upper"]
}

refinement = {
    "lower_endpoints": lower_count,
    "upper_endpoints": upper_count,
    "affected_records": affected_records,
    "lower_direction_configurations": len(lower_configs),
    "upper_direction_configurations": len(upper_configs),
    "total_direction_configurations": (
        len(lower_configs) + len(upper_configs)
    ),
}

print(json.dumps(refinement, indent=2))

change_counts = {
    label: sum(
        r["classification"] == label
        for r in changes
    )
    for label in (
        "widening",
        "narrowing",
        "unresolved",
    )
}

print("\nWidth change classifications:")
print(json.dumps(change_counts, indent=2))

output = {
    "experiment": "programme-attribution-resolution-v1",
    "optimization_solves": 0,
    "records": records,
    "global_statistics": global_statistics,
    "tolerance_statistics": tolerance_statistics,
    "chronological_width_changes": changes,
    "width_change_classifications": change_counts,
    "refinement_candidates": refinement,
    "refinement_policy": {
        "absolute_endpoint_threshold": 1e-3,
        "relative_endpoint_threshold": 0.10,
        "minimum_absolute_relative_trigger": 1e-4,
    },
    "inputs": inputs,
    "execution_summary_sha256": sha256(
        OUT / "attribution-summary.json"
    ),
}

path = OUT / "attribution-resolution-audit.json"

path.write_text(
    json.dumps(output, indent=2, allow_nan=False) + "\n"
)

print("\nSaved:", path)
