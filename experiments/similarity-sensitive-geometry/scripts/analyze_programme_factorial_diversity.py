#!/usr/bin/env python3

"""Certified constructive component diversity and interactions."""

import time
import json

from collections import Counter, defaultdict

import numpy as np

from analyze_programme_ablation_diversity import (
    BASE,
    GEOMETRY,
    CHRONOLOGY,
    NAMES,
    SCALES,
    CUTOFFS,
    read,
    write,
    sha256,
    solve,
    difference,
    enrichment,
    normalize,
    kernel,
    classify,
)

SOURCE = BASE / "results/programme-factorial-v1"

FACTORIAL = (
    BASE / "results/programme-factorial-geometry-v1"
)

PREVIOUS = (
    BASE / "results/programme-ablation-diversity-v1"
)

OUT = BASE / "results/programme-factorial-diversity-v1"
OUT.mkdir(parents=True, exist_ok=True)

COMBINATIONS = (
    "I", "T", "O",
    "IT", "IO", "TO",
    "ITO",
)

CONTEXTS = ("standalone", *CUTOFFS)

INTERACTIONS = (
    ("I", "T", "O"),
    ("I", "O", "T"),
    ("T", "O", "I"),
)


def canonical(labels):

    return "".join(
        c for c in "ITO"
        if c in labels
    )


def linear_combination(terms):

    estimate = 0.0
    lower = 0.0
    upper = 0.0

    for coefficient, value in terms:

        estimate += coefficient * value["estimate"]

        if coefficient >= 0:

            lower += coefficient * value["lower"]
            upper += coefficient * value["upper"]

        else:

            lower += coefficient * value["upper"]
            upper += coefficient * value["lower"]

    result = {
        "estimate": float(estimate),
        "lower": float(lower),
        "upper": float(upper),
    }

    assert lower <= estimate + 1e-10
    assert estimate <= upper + 1e-10

    result["classification"] = classify(result)

    return result


def interval_width(value):

    return value["upper"] - value["lower"]


def context_solution(record, context):

    if context == "standalone":

        return record["standalone"]

    return record["contextual"][context]["union"]


def absolute_interval(value):

    lower = value["lower"]
    upper = value["upper"]

    return {
        "estimate": abs(value["estimate"]),
        "lower": (
            0.0 if lower <= 0 <= upper
            else min(abs(lower), abs(upper))
        ),
        "upper": max(abs(lower), abs(upper)),
    }


def main():

    started = time.monotonic()

    manifest_path = SOURCE / "factorial-manifest.json"

    summary_path = FACTORIAL / "summary.json"

    vector_path = (
        FACTORIAL / "transformed-factorial-vectors.npz"
    )

    order_path = FACTORIAL / "population-order.json"

    factorial_summary = read(summary_path)

    assert factorial_summary["population"] == 53

    for path in (vector_path, order_path):

        assert sha256(path) == (
            factorial_summary["outputs"][str(path)]
        )

    assert sha256(manifest_path) == (
        factorial_summary["inputs"][str(manifest_path)]
    )

    order = read(order_path)

    subjects = order["subjects"]

    assert len(subjects) == 53
    assert order["combinations"] == list(COMBINATIONS)

    manifest = read(manifest_path)

    assert len(manifest) == 371

    historical_programme_rows = {
        int(r["historical_matrix_row"])
        for r in manifest
    }

    assert len(historical_programme_rows) == 53

    previous_path = (
        PREVIOUS / "diversity-comparisons.json"
    )

    previous_summary_path = PREVIOUS / "summary.json"

    previous_summary = read(previous_summary_path)

    assert previous_summary["uncertified_solves"] == 0
    assert previous_summary["bound_violations"] == 0

    assert sha256(previous_path) == (
        previous_summary["results_sha256"]
    )

    previous = read(previous_path)

    previous_lookup = {
        (r["representation"], r["scale"]): r
        for r in previous
        if r["condition"] == "T1"
    }

    assert len(previous_lookup) == 6

    chronology = read(CHRONOLOGY)

    assert sha256(CHRONOLOGY) == (
        previous_summary["inputs"][str(CHRONOLOGY)]
    )

    snapshots = {
        r["cutoff"]: r
        for r in chronology["snapshots"]
    }

    background_rows = {
        cutoff: snapshots[cutoff][
            "background_matrix_rows"
        ]
        for cutoff in CUTOFFS
    }

    assert len(background_rows[CUTOFFS[0]]) == 863
    assert len(background_rows[CUTOFFS[1]]) == 1299

    assert set(background_rows[CUTOFFS[0]]) <= set(
        background_rows[CUTOFFS[1]]
    )

    for rows in background_rows.values():

        assert not (
            historical_programme_rows & set(rows)
        )

    geometry_summary_path = GEOMETRY / "summary.json"

    geometry_summary = read(geometry_summary_path)

    assert sha256(geometry_summary_path) == (
        previous_summary["inputs"][
            str(geometry_summary_path)
        ]
    )

    records = []
    conditional = []
    factorial = []
    chronological = []
    allocations = []

    solve_count = 0
    uncertified = 0
    violations = 0

    reused_components = 0
    reused_backgrounds = 0

    inputs = {}

    def certified_solve(z, candidates=None):

        nonlocal solve_count, uncertified

        result, p = solve(z, candidates)

        solve_count += 1

        uncertified += int(
            not result["certified"]
        )

        return result, p

    with np.load(
        vector_path, allow_pickle=False
    ) as transformed:

        for name in NAMES:

            raw = transformed[name]

            assert raw.shape[:2] == (7, 53)

            x = {
                combination: normalize(raw[i])
                for i, combination
                in enumerate(COMBINATIONS)
            }

            historical_path = (
                GEOMETRY / name / "geometry.npz"
            )

            expected_hash = (
                geometry_summary["representations"]
                [name]["geometry_sha256"]
            )

            assert sha256(historical_path) == expected_hash

            assert expected_hash == (
                previous_summary["inputs"][
                    str(historical_path)
                ]
            )

            inputs[str(historical_path)] = expected_hash

            with np.load(
                historical_path,
                allow_pickle=False
            ) as d:

                historical_rows = d["matrix_rows"]

                historical_vectors = normalize(
                    d["vectors"]
                )

            positions = {
                int(row): i
                for i, row in enumerate(historical_rows)
            }

            backgrounds = {
                cutoff: historical_vectors[[
                    positions[int(row)]
                    for row in background_rows[cutoff]
                ]]
                for cutoff in CUTOFFS
            }

            median = (
                geometry_summary["representations"]
                [name]["preceding_median"]
            )

            for scale in SCALES:

                bandwidth = scale * median

                old = previous_lookup[name, scale]

                assert old["subjects"] == subjects
                assert old["population"] == 53

                assert abs(
                    old["absolute_bandwidth"] - bandwidth
                ) < 1e-14

                print(
                    f"\n=== {name}"
                    f" scale={scale:.8f}"
                    f" h={bandwidth:.9f} ===",
                    flush=True
                )

                evaluations = {
                    "IO": old["targeted"],
                    "ITO": old["baseline"],
                }

                reused_components += 6

                background_solutions = {}

                for cutoff in CUTOFFS:

                    first = old["baseline"][
                        "contextual"
                    ][cutoff]["background"]

                    second = old["targeted"][
                        "contextual"
                    ][cutoff]["background"]

                    assert first == second
                    assert first["certified"]

                    assert first["population"] == len(
                        backgrounds[cutoff]
                    )

                    background_solutions[cutoff] = first

                    reused_backgrounds += 1

                background_kernels = {
                    cutoff: kernel(b, bandwidth)
                    for cutoff, b in backgrounds.items()
                }

                for combination in COMBINATIONS:

                    if combination in evaluations:

                        continue

                    a = x[combination]

                    za = kernel(a, bandwidth)

                    standalone, pa = certified_solve(za)

                    result = {
                        "standalone": standalone,
                        "contextual": {},
                    }

                    for cutoff, b in backgrounds.items():

                        zb = background_kernels[cutoff]

                        cross = np.exp(
                            -(1.0 - np.clip(
                                b @ a.T, -1.0, 1.0
                            )) / bandwidth
                        )

                        z = np.block([
                            [zb, cross],
                            [cross.T, za],
                        ])

                        pb = np.full(
                            len(b), 1.0 / len(b)
                        )

                        candidates = [
                            np.concatenate([
                                pb,
                                np.zeros(len(a))
                            ]),
                            np.concatenate([
                                np.zeros(len(b)),
                                pa
                            ]),
                            np.concatenate([
                                0.95 * pb,
                                0.05 * pa
                            ]),
                        ]

                        union, _ = certified_solve(
                            z, candidates
                        )

                        background = (
                            background_solutions[cutoff]
                        )

                        gain = enrichment(
                            union, background
                        )

                        violations += int(
                            gain["monotonicity_violation"]
                        )

                        violations += int(
                            gain["lower"] >
                            standalone["upper"] + 1e-9
                        )

                        result["contextual"][cutoff] = {
                            "background": background,
                            "union": union,
                            "enrichment": gain,
                        }

                    evaluations[combination] = result

                print(
                    "Set   Standalone D*"
                    "    Initial gain      Final gain"
                )

                for combination in COMBINATIONS:

                    r = evaluations[combination]

                    for context in CONTEXTS:

                        solution = context_solution(
                            r, context
                        )

                        assert solution["certified"]

                    print(
                        f"{combination:3s}"
                        f" {r['standalone']['estimate']:15.8f}"
                        f" {r['contextual'][CUTOFFS[0]]['enrichment']['estimate']:15.8f}"
                        f" {r['contextual'][CUTOFFS[1]]['enrichment']['estimate']:15.8f}"
                    )

                    records.append({
                        "representation": name,
                        "scale": scale,
                        "absolute_bandwidth": bandwidth,
                        "combination": combination,
                        "population": 53,
                        "reused": combination in (
                            "IO", "ITO"
                        ),
                        **r,
                    })

                def value(subset, context):

                    return context_solution(
                        evaluations[subset],
                        context
                    )

                print("\nConditional theoretical effects:")

                for component in "ITO":

                    for subset in COMBINATIONS:

                        if component in subset:
                            continue

                        combined = canonical(
                            subset + component
                        )

                        effects = {}

                        for context in CONTEXTS:

                            effects[context] = (
                                linear_combination([
                                    (1, value(
                                        combined, context
                                    )),
                                    (-1, value(
                                        subset, context
                                    )),
                                ])
                            )

                        omega = linear_combination([
                            (1, effects[CUTOFFS[1]]),
                            (-1, effects[CUTOFFS[0]]),
                        ])

                        conditional.append({
                            "representation": name,
                            "scale": scale,
                            "added_component": component,
                            "initial_subset": subset,
                            "combined_subset": combined,
                            "effects": effects,
                            "chronological_interaction":
                                omega,
                        })

                        if component == "T":

                            print(
                                f"T|{subset:2s}"
                                f" standalone={effects['standalone']['estimate']:+.8f}"
                                f" initial={effects[CUTOFFS[0]]['estimate']:+.8f}"
                                f" final={effects[CUTOFFS[1]]['estimate']:+.8f}"
                                f" signs=" +
                                "/".join(
                                    effects[c][
                                        "classification"
                                    ][0]
                                    for c in CONTEXTS
                                )
                            )

                print("\nFactorial interactions:")

                for a, c, background in INTERACTIONS:

                    first = canonical(background + a)
                    second = canonical(background + c)

                    effects = {}

                    for context in CONTEXTS:

                        f0 = value(background, context)
                        fa = value(first, context)
                        fc = value(second, context)
                        f1 = value("ITO", context)

                        j = linear_combination([
                            (1, f1),
                            (-1, fa),
                            (-1, fc),
                            (1, f0),
                        ])

                        effects[context] = j

                        phi_a = linear_combination([
                            (0.5, fa),
                            (-0.5, f0),
                            (0.5, f1),
                            (-0.5, fc),
                        ])

                        phi_c = linear_combination([
                            (0.5, fc),
                            (-0.5, f0),
                            (0.5, f1),
                            (-0.5, fa),
                        ])

                        total = linear_combination([
                            (1, f1),
                            (-1, f0),
                        ])

                        assert abs(
                            phi_a["estimate"]
                            + phi_c["estimate"]
                            - total["estimate"]
                        ) < 1e-9

                        allocations.append({
                            "representation": name,
                            "scale": scale,
                            "context": context,
                            "background": background,
                            "components": a + c,
                            "allocations": {
                                a: phi_a,
                                c: phi_c,
                            },
                            "total_change": total,
                            "attribution_width":
                                absolute_interval(j),
                        })

                        factorial.append({
                            "representation": name,
                            "scale": scale,
                            "context": context,
                            "components": a + c,
                            "background": background,
                            "interaction": j,
                        })

                    xi = linear_combination([
                        (1, effects[CUTOFFS[1]]),
                        (-1, effects[CUTOFFS[0]]),
                    ])

                    chronological.append({
                        "representation": name,
                        "scale": scale,
                        "components": a + c,
                        "background": background,
                        "initial_interaction":
                            effects[CUTOFFS[0]],
                        "final_interaction":
                            effects[CUTOFFS[1]],
                        "chronological_change": xi,
                    })

                    print(
                        f"{a}{c}|{background}"
                        f" standalone={effects['standalone']['estimate']:+.8f}"
                        f" initial={effects[CUTOFFS[0]]['estimate']:+.8f}"
                        f" final={effects[CUTOFFS[1]]['estimate']:+.8f}"
                        f" xi={xi['estimate']:+.8f}"
                        f" signs=" +
                        "/".join(
                            effects[c][
                                "classification"
                            ][0]
                            for c in CONTEXTS
                        ) +
                        f"/{xi['classification'][0]}"
                    )

                write(
                    OUT / "checkpoint.json",
                    {
                        "evaluations": records,
                        "conditional_effects": conditional,
                        "factorial_interactions": factorial,
                        "chronological_interactions":
                            chronological,
                        "conditional_allocations":
                            allocations,
                        "optimization_solves": solve_count,
                        "uncertified_solves": uncertified,
                        "bound_violations": violations,
                    }
                )

    assert len(records) == 42
    assert len(conditional) == 54
    assert len(factorial) == 54
    assert len(chronological) == 18
    assert len(allocations) == 54

    assert solve_count == 90
    assert reused_components == 36
    assert reused_backgrounds == 12

    theoretical_counts = defaultdict(Counter)

    for r in conditional:

        if r["added_component"] != "T":
            continue

        for context, effect in r["effects"].items():

            theoretical_counts[
                r["initial_subset"], context
            ][effect["classification"]] += 1

    factorial_counts = defaultdict(Counter)

    for r in factorial:

        factorial_counts[
            r["components"] + "|" + r["background"],
            r["context"]
        ][r["interaction"]["classification"]] += 1

    chronological_counts = defaultdict(Counter)

    for r in chronological:

        chronological_counts[
            r["components"] + "|" + r["background"]
        ][
            r["chronological_change"]["classification"]
        ] += 1

    print("\n=== Certified theoretical effects ===")

    for (subset, context), counts in sorted(
        theoretical_counts.items()
    ):

        print(
            f"T|{subset:2s}",
            context,
            dict(counts)
        )

    print("\n=== Certified factorial interactions ===")

    for (label, context), counts in sorted(
        factorial_counts.items()
    ):

        print(label, context, dict(counts))

    print("\n=== Chronological factorial changes ===")

    for label, counts in sorted(
        chronological_counts.items()
    ):

        print(label, dict(counts))

    outputs = {
        "component-diversities.json": records,
        "conditional-diversity-effects.json": conditional,
        "factorial-diversity-interactions.json": factorial,
        "chronological-factorial-interactions.json":
            chronological,
        "conditional-diversity-allocations.json":
            allocations,
    }

    for filename, data in outputs.items():

        write(OUT / filename, data)

    summary = {
        "experiment": "programme-factorial-diversity-v1",
        "population": 53,
        "embedding_calls": 0,
        "optimization_solves": solve_count,
        "uncertified_solves": uncertified,
        "bound_violations": violations,
        "reused_component_evaluations": reused_components,
        "reused_background_evaluations": reused_backgrounds,
        "component_records": len(records),
        "conditional_records": len(conditional),
        "conditional_contextual_effects":
            3 * len(conditional),
        "factorial_interactions": len(factorial),
        "chronological_factorial_interactions":
            len(chronological),
        "conditional_allocations": 2 * len(allocations),
        "theoretical_classifications": [
            {
                "initial_subset": subset,
                "context": context,
                "counts": dict(counts),
            }
            for (subset, context), counts
            in sorted(theoretical_counts.items())
        ],
        "factorial_classifications": [
            {
                "interaction": label,
                "context": context,
                "counts": dict(counts),
            }
            for (label, context), counts
            in sorted(factorial_counts.items())
        ],
        "chronological_classifications": {
            label: dict(counts)
            for label, counts
            in chronological_counts.items()
        },
        "inputs": {
            str(p): sha256(p)
            for p in (
                manifest_path,
                summary_path,
                vector_path,
                order_path,
                previous_path,
                previous_summary_path,
                CHRONOLOGY,
                geometry_summary_path,
            )
        } | inputs,
        "outputs": {
            str(OUT / filename):
                sha256(OUT / filename)
            for filename in outputs
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))

    assert uncertified == 0
    assert violations == 0


if __name__ == "__main__":
    main()
