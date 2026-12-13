#!/usr/bin/env python3

"""Certified diversity under exact programme length control."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_ablation_diversity import (
    BASE,
    GEOMETRY,
    NAMES,
    SCALES,
    read,
    write,
    sha256,
    solve,
    normalize,
    kernel,
)

from analyze_programme_factorial_diversity import (
    linear_combination,
)

SOURCE = BASE / "results/programme-length-geometry-v1"

FACTORIAL = BASE / "results/programme-factorial-diversity-v1"

FG = BASE / "results/programme-factorial-geometry-v1"

OUT = BASE / "results/programme-length-diversity-v1"
OUT.mkdir(parents=True, exist_ok=True)

CONDITIONS = (
    "matched-I",
    "matched-T",
    "matched-O",
    "augmentation-IO",
)

FAMILIES = (
    "contiguous",
    "distributed",
)

SEEDS = (42, 137, 271, 577, 997)

INPUTS = {}


def checked(path, expected=None):

    observed = sha256(path)

    if expected is not None:
        assert observed == expected, path

    INPUTS[str(path)] = observed

    return path


def recorded_hash(mapping, path):

    matches = [
        value
        for key, value in mapping.items()
        if Path(key).resolve() == path.resolve()
    ]

    assert len(matches) == 1, path

    return matches[0]


def subtract(a, b):

    return linear_combination([
        (1, a),
        (-1, b),
    ])


def describe(values):

    estimates = np.asarray([
        v["estimate"] for v in values
    ])

    average = linear_combination([
        (1.0 / len(values), v)
        for v in values
    ])

    return {
        "mean": average,
        "minimum_estimate": float(estimates.min()),
        "maximum_estimate": float(estimates.max()),
        "minimum_lower_bound": min(
            v["lower"] for v in values
        ),
        "maximum_upper_bound": max(
            v["upper"] for v in values
        ),
        "classifications": dict(Counter(
            v["classification"]
            for v in values
            if "classification" in v
        )),
    }


def main():

    started = time.monotonic()

    source_summary = read(
        checked(SOURCE / "summary.json")
    )

    assert source_summary["population"] == 53
    assert source_summary["chunk_count_matches"] == 2120
    assert source_summary["chunk_count_mismatches"] == 0

    vector_path = (
        SOURCE / "transformed-length-control-vectors.npz"
    )

    order_path = SOURCE / "population-order.json"

    for path in (vector_path, order_path):

        checked(
            path,
            recorded_hash(
                source_summary["outputs"],
                path,
            ),
        )

    order = read(order_path)

    assert order["conditions"] == list(CONDITIONS)
    assert order["families"] == list(FAMILIES)
    assert order["seeds"] == list(SEEDS)

    subjects = order["subjects"]

    assert len(subjects) == 53

    factorial_summary = read(
        checked(FACTORIAL / "summary.json")
    )

    assert factorial_summary["uncertified_solves"] == 0
    assert factorial_summary["bound_violations"] == 0

    previous_path = (
        FACTORIAL / "component-diversities.json"
    )

    previous = read(checked(
        previous_path,
        recorded_hash(
            factorial_summary["outputs"],
            previous_path,
        ),
    ))

    assert len(previous) == 42

    old = {
        (
            r["representation"],
            r["scale"],
            r["combination"],
        ): r
        for r in previous
    }

    assert len(old) == 42

    full_vector_path = (
        FG / "transformed-factorial-vectors.npz"
    )

    checked(
        full_vector_path,
        recorded_hash(
            factorial_summary["inputs"],
            full_vector_path,
        ),
    )

    full_order_path = FG / "population-order.json"

    full_order = read(checked(
        full_order_path,
        recorded_hash(
            factorial_summary["inputs"],
            full_order_path,
        ),
    ))

    assert full_order["subjects"] == subjects

    combinations = full_order["combinations"]

    geometry_summary_path = GEOMETRY / "summary.json"

    gs = read(checked(
        geometry_summary_path,
        recorded_hash(
            factorial_summary["inputs"],
            geometry_summary_path,
        ),
    ))

    records = []
    standalone = []
    augmentation = []
    summaries = []

    solve_count = 0
    reuse_count = 0
    uncertified = 0

    with np.load(
        vector_path, allow_pickle=False
    ) as transformed, np.load(
        full_vector_path, allow_pickle=False
    ) as full_vectors:

        for name in NAMES:

            raw = transformed[name]

            assert raw.shape[:4] == (4, 2, 5, 53)

            median = gs["representations"][
                name
            ]["preceding_median"]

            full = {
                c: normalize(full_vectors[name][i])
                for i, c in enumerate(combinations)
            }

            for scale in SCALES:

                bandwidth = scale * median

                print(
                    f"\n=== {name}"
                    f" scale={scale:.8f}"
                    f" h={bandwidth:.9f} ===",
                    flush=True,
                )

                baseline = {}

                for component in combinations:

                    r = old[name, scale, component]

                    assert abs(
                        r["absolute_bandwidth"]
                        - bandwidth
                    ) < 1e-14

                    assert r["population"] == 53
                    assert r["standalone"]["certified"]

                    baseline[component] = r["standalone"]

                # Reuse exact population identities only.
                cache = []

                for component in combinations:

                    cache.append((
                        full[component],
                        baseline[component],
                        "factorial-" + component,
                    ))

                evaluations = {}

                for ci, condition in enumerate(CONDITIONS):

                    for fi, family in enumerate(FAMILIES):

                        for si, seed in enumerate(SEEDS):

                            x = normalize(raw[ci, fi, si])

                            label = (
                                f"{condition}/{family}/{seed}"
                            )

                            result = None
                            reused_from = None

                            for previous_x, previous_r, previous_id in cache:

                                if np.array_equal(
                                    x, previous_x
                                ):

                                    result = previous_r
                                    reused_from = previous_id
                                    reuse_count += 1
                                    break

                            if result is None:

                                z = kernel(x, bandwidth)

                                result, _ = solve(z)

                                solve_count += 1

                                uncertified += int(
                                    not result["certified"]
                                )

                                cache.append((
                                    x,
                                    result,
                                    label,
                                ))

                            assert result["population"] == 53

                            evaluations[
                                condition, family, seed
                            ] = result

                            records.append({
                                "representation": name,
                                "scale": scale,
                                "absolute_bandwidth": bandwidth,
                                "condition": condition,
                                "family": family,
                                "seed": seed,
                                "population": 53,
                                "reused_from": reused_from,
                                "diversity": result,
                            })

                for family in FAMILIES:

                    matched = []
                    augmented = []

                    for seed in SEEDS:

                        d = {
                            c: evaluations[
                                "matched-" + c,
                                family,
                                seed,
                            ]
                            for c in "ITO"
                        }

                        losses = {
                            c: subtract(
                                baseline[c], d[c]
                            )
                            for c in "ITO"
                        }

                        contrasts = {
                            "I-T": subtract(d["I"], d["T"]),
                            "O-T": subtract(d["O"], d["T"]),
                            "O-I": subtract(d["O"], d["I"]),
                        }

                        standalone_record = {
                            "representation": name,
                            "scale": scale,
                            "family": family,
                            "seed": seed,
                            "matched": d,
                            "full": {
                                c: baseline[c]
                                for c in "ITO"
                            },
                            "subsampling_changes": losses,
                            "component_contrasts": contrasts,
                        }

                        standalone.append(
                            standalone_record
                        )

                        matched.append(
                            standalone_record
                        )

                        control = evaluations[
                            "augmentation-IO",
                            family,
                            seed,
                        ]

                        treatment = baseline["IT"]

                        effects = {
                            "differential_compression":
                                subtract(control, treatment),

                            "theoretical_contraction":
                                subtract(
                                    baseline["I"],
                                    treatment,
                                ),

                            "control_contraction":
                                subtract(
                                    baseline["I"],
                                    control,
                                ),
                        }

                        augmentation_record = {
                            "representation": name,
                            "scale": scale,
                            "family": family,
                            "seed": seed,
                            "investigation": baseline["I"],
                            "treatment": treatment,
                            "control": control,
                            "effects": effects,
                        }

                        augmentation.append(
                            augmentation_record
                        )

                        augmented.append(
                            augmentation_record
                        )

                    component_summary = {
                        c: describe([
                            r["matched"][c]
                            for r in matched
                        ])
                        for c in "ITO"
                    }

                    loss_summary = {
                        c: describe([
                            r["subsampling_changes"][c]
                            for r in matched
                        ])
                        for c in "ITO"
                    }

                    contrast_summary = {
                        key: describe([
                            r["component_contrasts"][key]
                            for r in matched
                        ])
                        for key in ("I-T", "O-T", "O-I")
                    }

                    effect_summary = {
                        key: describe([
                            r["effects"][key]
                            for r in augmented
                        ])
                        for key in augmented[0]["effects"]
                    }

                    summaries.append({
                        "representation": name,
                        "scale": scale,
                        "family": family,
                        "matched_diversities":
                            component_summary,
                        "subsampling_changes":
                            loss_summary,
                        "component_contrasts":
                            contrast_summary,
                        "augmentation_effects":
                            effect_summary,
                    })

                    print(
                        f"\n{family}: matched diversity"
                    )

                    for c in "ITO":

                        s = component_summary[c]

                        print(
                            f"{c}"
                            f" full={baseline[c]['estimate']:.8f}"
                            f" matched={s['mean']['estimate']:.8f}"
                            f" range=[{s['minimum_estimate']:.8f},"
                            f"{s['maximum_estimate']:.8f}]"
                        )

                    print("Standalone contrasts:")

                    for key, s in contrast_summary.items():

                        print(
                            f"{key:4s}"
                            f" mean={s['mean']['estimate']:+.8f}"
                            f" signs={s['classifications']}"
                        )

                    print("Augmentation contrasts:")

                    for key, s in effect_summary.items():

                        print(
                            f"{key:28s}"
                            f" mean={s['mean']['estimate']:+.8f}"
                            f" range=[{s['minimum_estimate']:+.8f},"
                            f"{s['maximum_estimate']:+.8f}]"
                            f" signs={s['classifications']}"
                        )

    assert len(records) == 240
    assert len(standalone) == 60
    assert len(augmentation) == 60
    assert len(summaries) == 12

    assert solve_count + reuse_count == 240

    compression_counts = Counter(
        r["effects"][
            "differential_compression"
        ]["classification"]
        for r in augmentation
    )

    standalone_counts = {
        key: dict(Counter(
            r["component_contrasts"][key][
                "classification"
            ]
            for r in standalone
        ))
        for key in ("I-T", "O-T", "O-I")
    }

    outputs = {
        "diversity-evaluations.json": records,
        "standalone-comparisons.json": standalone,
        "augmentation-comparisons.json": augmentation,
        "controlled-diversity-summary.json": summaries,
    }

    for filename, data in outputs.items():

        write(OUT / filename, data)

    summary = {
        "experiment": "programme-length-diversity-v1",
        "population": 53,
        "embedding_calls": 0,
        "optimization_solves": solve_count,
        "reused_evaluations": reuse_count,
        "uncertified_solves": uncertified,
        "logical_evaluations": len(records),
        "standalone_component_comparisons":
            len(standalone),
        "augmentation_comparisons":
            len(augmentation),
        "differential_compression_classifications":
            dict(compression_counts),
        "standalone_classifications":
            standalone_counts,
        "inputs": {
            **INPUTS,
            str(Path(__file__)): sha256(Path(__file__)),
        },
        "outputs": {
            str(OUT / filename): sha256(OUT / filename)
            for filename in outputs
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))

    assert uncertified == 0


if __name__ == "__main__":
    main()
