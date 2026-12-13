#!/usr/bin/env python3

"""Conditional attribution on the nonempty component lattice."""

from collections import Counter, defaultdict
from pathlib import Path

import json
import math

from analyze_programme_ablations import (
    BASE,
    read,
    write,
    sha256,
)

SOURCE = BASE / "results/programme-factorial-geometry-v1"

METRICS = (
    "pairwise_mean",
    "pairwise_std",
    "nearest_mean",
    "nearest_median",
    "centroid_concentration",
    "mean_displacement",
    "relational_rank",
    "nearest_preservation",
)

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

TOLERANCE = 1e-12


def canonical(labels):

    return "".join(
        c for c in "ITO"
        if c in labels
    )


def sign(value):

    if value > TOLERANCE:
        return "positive"

    if value < -TOLERANCE:
        return "negative"

    return "zero"


def classify_range(a, b):

    lower, upper = sorted((a, b))

    if lower > TOLERANCE:
        return "positive"

    if upper < -TOLERANCE:
        return "negative"

    if (
        lower < -TOLERANCE
        and upper > TOLERANCE
    ):
        return "order_dependent_sign"

    if max(abs(lower), abs(upper)) <= TOLERANCE:
        return "zero"

    return "touches_zero"


def main():

    summary_path = SOURCE / "summary.json"
    summary = read(summary_path)

    geometry_path = SOURCE / "component-geometries.json"

    interaction_path = SOURCE / "factorial-interactions.json"

    conditional_path = (
        SOURCE / "conditional-component-effects.json"
    )

    for path in (
        geometry_path,
        interaction_path,
        conditional_path,
    ):

        assert sha256(path) == (
            summary["outputs"][str(path)]
        )

    geometries = read(geometry_path)
    interactions = read(interaction_path)
    conditional = read(conditional_path)

    assert len(geometries) == 21
    assert len(interactions) == 9
    assert len(conditional) == 27

    lookup = {
        (
            r["representation"],
            r["combination"],
        ): r
        for r in geometries
    }

    interaction_lookup = {
        (
            r["representation"],
            r["components"],
            r["background"],
        ): r["interactions"]
        for r in interactions
    }

    records = []
    signatures = defaultdict(Counter)
    attribution_classes = defaultdict(Counter)

    max_efficiency_error = 0.0
    max_interaction_error = 0.0

    for name in NAMES:

        print(f"\n=== {name} ===")

        for a, c, background in (
            ("I", "T", "O"),
            ("I", "O", "T"),
            ("T", "O", "I"),
        ):

            first = canonical(background + a)
            second = canonical(background + c)

            for metric in METRICS:

                f0 = lookup[name, background][metric]
                fa = lookup[name, first][metric]
                fc = lookup[name, second][metric]
                f1 = lookup[name, "ITO"][metric]

                if any(
                    v is None
                    for v in (f0, fa, fc, f1)
                ):
                    continue

                a_first = fa - f0
                a_second = f1 - fc

                c_first = fc - f0
                c_second = f1 - fa

                phi_a = (a_first + a_second) / 2
                phi_c = (c_first + c_second) / 2

                total = f1 - f0

                interaction = (
                    f1 - fa - fc + f0
                )

                expected = interaction_lookup[
                    name, a + c, background
                ][metric]

                width_a = abs(a_second - a_first)
                width_c = abs(c_second - c_first)

                efficiency_error = abs(
                    phi_a + phi_c - total
                )

                interaction_error = max(
                    abs(interaction - expected),
                    abs(interaction - (
                        a_second - a_first
                    )),
                    abs(interaction - (
                        c_second - c_first
                    )),
                    abs(width_a - width_c),
                    abs(width_a - abs(interaction)),
                )

                max_efficiency_error = max(
                    max_efficiency_error,
                    efficiency_error,
                )

                max_interaction_error = max(
                    max_interaction_error,
                    interaction_error,
                )

                assert efficiency_error < TOLERANCE
                assert interaction_error < TOLERANCE

                allocations = {}

                for component, early, late, phi in (
                    (a, a_first, a_second, phi_a),
                    (c, c_first, c_second, phi_c),
                ):

                    classification = classify_range(
                        early, late
                    )

                    allocations[component] = {
                        "first_contribution": early,
                        "second_contribution": late,
                        "minimum_contribution":
                            min(early, late),
                        "maximum_contribution":
                            max(early, late),
                        "order_averaged_contribution":
                            phi,
                        "attribution_width":
                            abs(late - early),
                        "classification":
                            classification,
                    }

                    attribution_classes[
                        metric
                    ][classification] += 1

                record = {
                    "representation": name,
                    "background": background,
                    "components": a + c,
                    "metric": metric,
                    "total_change": total,
                    "interaction": interaction,
                    "interaction_sign": sign(interaction),
                    "attribution_width": abs(interaction),
                    "allocations": allocations,
                    "efficiency_error": efficiency_error,
                    "interaction_error": interaction_error,
                }

                records.append(record)

                signatures[
                    (a + c, background, metric)
                ][sign(interaction)] += 1

                if metric in (
                    "pairwise_mean",
                    "relational_rank",
                    "nearest_preservation",
                ):

                    print(
                        f"{a}{c}|{background}"
                        f" {metric:22s}"
                        f" phi_{a}={phi_a:+.8f}"
                        f" phi_{c}={phi_c:+.8f}"
                        f" width={abs(interaction):.8f}"
                        f" signs="
                        f"{allocations[a]['classification']}/"
                        f"{allocations[c]['classification']}"
                    )

    assert len(records) == 72

    theoretical = [
        r for r in conditional
        if r["added_component"] == "T"
    ]

    assert len(theoretical) == 9

    compression_records = []

    print("\n=== Theoretical compression audit ===")

    for r in theoretical:

        name = r["representation"]
        subset = r["initial_subset"]
        combined = r["combined_subset"]

        effects = r["effects"]

        initial = lookup[
            name, subset
        ]["pairwise_mean"]

        compression = -effects["pairwise_mean"]

        fractional = compression / initial

        recovery = effects["relational_rank"]

        local = effects["nearest_preservation"]

        compression_records.append({
            "representation": name,
            "initial_subset": subset,
            "combined_subset": combined,
            "absolute_compression": compression,
            "fractional_compression": fractional,
            "relational_recovery": recovery,
            "local_relational_recovery": local,
            "compression_with_global_recovery":
                compression > 0 and recovery > 0,
            "compression_with_local_recovery":
                compression > 0 and local > 0,
        })

        print(
            f"{name:14s} T|{subset:2s}"
            f" compression={100*fractional:8.4f}%"
            f" global={recovery:+.8f}"
            f" local={local:+.8f}"
        )

    for name in NAMES:

        by_subset = {
            r["initial_subset"]: r
            for r in compression_records
            if r["representation"] == name
        }

        assert (
            by_subset["I"]["absolute_compression"]
            > by_subset["O"]["absolute_compression"]
            > by_subset["IO"]["absolute_compression"]
            > 0
        )

    # IO -> ITO recovery is partly definitional.
    # Report it separately from the proper-subset tests.

    nonterminal = [
        r for r in compression_records
        if r["combined_subset"] != "ITO"
    ]

    assert len(nonterminal) == 6

    consistent = [
        {
            "components": a,
            "background": b,
            "metric": m,
            "sign_counts": dict(counts),
            "consistent": len(counts) == 1,
        }
        for (a, b, m), counts
        in sorted(signatures.items())
    ]

    print("\n=== Interaction signature consistency ===")

    for r in consistent:

        print(
            f"{r['components']}|{r['background']}"
            f" {r['metric']:22s}"
            f" {r['sign_counts']}"
        )

    print("\n=== Attribution classifications ===")

    for metric, counts in attribution_classes.items():

        print(metric, dict(counts))

    result = {
        "experiment":
            "programme-factorial-attribution-v1",
        "embedding_calls": 0,
        "optimization_solves": 0,
        "records": records,
        "conditional_allocations": 2 * len(records),
        "maximum_efficiency_error":
            max_efficiency_error,
        "maximum_interaction_error":
            max_interaction_error,
        "interaction_signature_consistency":
            consistent,
        "attribution_classifications": {
            k: dict(v)
            for k, v in attribution_classes.items()
        },
        "theoretical_compression":
            compression_records,
        "nonterminal_global_recovery_count": sum(
            r["compression_with_global_recovery"]
            for r in nonterminal
        ),
        "nonterminal_local_recovery_count": sum(
            r["compression_with_local_recovery"]
            for r in nonterminal
        ),
        "inputs": {
            str(p): sha256(p)
            for p in (
                summary_path,
                geometry_path,
                interaction_path,
                conditional_path,
                Path(__file__),
            )
        },
    }

    destination = (
        SOURCE / "conditional-attribution-audit.json"
    )

    write(destination, result)

    print("\n=== Final audit ===")
    print("Factorial records:", len(records))
    print("Conditional allocations:", 2 * len(records))

    print(
        "Consistent interaction signatures:",
        sum(r["consistent"] for r in consistent),
        "/", len(consistent),
    )

    print(
        "Maximum efficiency error:",
        max_efficiency_error,
    )

    print(
        "Maximum interaction error:",
        max_interaction_error,
    )

    print(
        "Nonterminal global recovery:",
        result["nonterminal_global_recovery_count"],
        "/ 6",
    )

    print(
        "Nonterminal local recovery:",
        result["nonterminal_local_recovery_count"],
        "/ 6",
    )

    print("Saved:", destination)


if __name__ == "__main__":
    main()
