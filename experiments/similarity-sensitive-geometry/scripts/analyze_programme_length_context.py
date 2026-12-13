#!/usr/bin/env python3

"""Chronological contextual complementarity under exact length control."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_ablation_diversity import (
    BASE,
    GEOMETRY,
    CHRONOLOGY,
    NAMES,
    SCALES,
    CUTOFFS,
    FAMILIES,
    SEEDS,
    read,
    write,
    sha256,
    solve,
    normalize,
    kernel,
    enrichment,
    classify,
)

from analyze_programme_factorial_diversity import (
    linear_combination,
)

LG = BASE / "results/programme-length-geometry-v1"
LD = BASE / "results/programme-length-diversity-v1"
FD = BASE / "results/programme-factorial-diversity-v1"
FG = BASE / "results/programme-factorial-geometry-v1"

FM = (
    BASE / "results/programme-factorial-v1"
    / "factorial-manifest.json"
)

OUT = BASE / "results/programme-length-context-v1"
OUT.mkdir(parents=True, exist_ok=True)

CHECKPOINT = OUT / "checkpoint.json"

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


def verified(path, mapping):

    return checked(
        path,
        recorded_hash(mapping, path),
    )


def subtract(a, b):

    return linear_combination([
        (1, a),
        (-1, b),
    ])


def divide(a, b):

    # General signed numerator and positive denominator.

    assert b["lower"] > 0

    endpoints = [
        x / y
        for x in (a["lower"], a["upper"])
        for y in (b["lower"], b["upper"])
    ]

    result = {
        "estimate": a["estimate"] / b["estimate"],
        "lower": min(endpoints),
        "upper": max(endpoints),
    }

    assert result["lower"] <= result["estimate"] + 1e-10
    assert result["estimate"] <= result["upper"] + 1e-10

    result["classification"] = classify(result)

    return result


def describe(values):

    average = linear_combination([
        (1.0 / len(values), value)
        for value in values
    ])

    return {
        "mean": average,
        "minimum_estimate": min(
            v["estimate"] for v in values
        ),
        "maximum_estimate": max(
            v["estimate"] for v in values
        ),
        "minimum_lower_bound": min(
            v["lower"] for v in values
        ),
        "maximum_upper_bound": max(
            v["upper"] for v in values
        ),
        "classifications": dict(Counter(
            classify(v) for v in values
        )),
    }


def main():

    started = time.monotonic()

    lg = read(checked(LG / "summary.json"))
    ld = read(checked(LD / "summary.json"))
    fd = read(checked(FD / "summary.json"))
    fg = read(checked(FG / "summary.json"))

    assert lg["population"] == 53
    assert lg["chunk_count_matches"] == 2120
    assert lg["chunk_count_mismatches"] == 0

    assert ld["uncertified_solves"] == 0
    assert ld["logical_evaluations"] == 240

    assert fd["uncertified_solves"] == 0
    assert fd["bound_violations"] == 0

    vector_path = verified(
        LG / "transformed-length-control-vectors.npz",
        lg["outputs"],
    )

    order = read(verified(
        LG / "population-order.json",
        lg["outputs"],
    ))

    subjects = order["subjects"]

    assert len(subjects) == 53

    assert order["conditions"] == [
        "matched-I",
        "matched-T",
        "matched-O",
        "augmentation-IO",
    ]

    assert order["families"] == list(FAMILIES)
    assert order["seeds"] == list(SEEDS)

    full_order = read(verified(
        FG / "population-order.json",
        fg["outputs"],
    ))

    assert full_order["subjects"] == subjects

    manifest = read(verified(
        FM,
        fg["inputs"],
    ))

    assert len(manifest) == 371

    programme_rows = {
        int(r["historical_matrix_row"])
        for r in manifest
    }

    assert len(programme_rows) == 53

    factorial = read(verified(
        FD / "component-diversities.json",
        fd["outputs"],
    ))

    old = {
        (
            r["representation"],
            r["scale"],
            r["combination"],
        ): r
        for r in factorial
    }

    assert len(old) == 42

    length_results = read(verified(
        LD / "augmentation-comparisons.json",
        ld["outputs"],
    ))

    standalone = {
        (
            r["representation"],
            r["scale"],
            r["family"],
            r["seed"],
        ): r
        for r in length_results
    }

    assert len(standalone) == 60

    chronology = read(verified(
        CHRONOLOGY,
        fd["inputs"],
    ))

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

        assert len(rows) == len(set(rows))
        assert not (programme_rows & set(rows))

    gs = read(verified(
        GEOMETRY / "summary.json",
        fd["inputs"],
    ))

    historical_paths = {}

    for name in NAMES:

        path = GEOMETRY / name / "geometry.npz"

        checked(
            path,
            gs["representations"][name]["geometry_sha256"],
        )

        verified(path, fd["inputs"])

        historical_paths[name] = path

    checked(Path(__file__))

    records = []
    completed = set()
    solve_count = 0
    uncertified = 0
    violations = 0

    if CHECKPOINT.exists():

        checkpoint = read(CHECKPOINT)

        assert checkpoint["inputs"] == INPUTS

        records = checkpoint["records"]

        completed = {
            tuple(pair)
            for pair in checkpoint["completed"]
        }

        solve_count = checkpoint["optimization_solves"]
        uncertified = checkpoint["uncertified_solves"]
        violations = checkpoint["bound_violations"]

        assert len(records) == 10 * len(completed)
        assert solve_count == 20 * len(completed)
        assert uncertified == 0
        assert violations == 0

        print(
            "Resuming:",
            len(completed),
            "completed configurations",
            flush=True,
        )

    with np.load(
        vector_path,
        allow_pickle=False,
    ) as transformed:

        for name in NAMES:

            raw = transformed[name]

            assert raw.shape[:4] == (4, 2, 5, 53)

            with np.load(
                historical_paths[name],
                allow_pickle=False,
            ) as d:

                rows = d["matrix_rows"]
                vectors = normalize(d["vectors"])

            positions = {
                int(row): i
                for i, row in enumerate(rows)
            }

            backgrounds = {
                cutoff: vectors[[
                    positions[int(row)]
                    for row in background_rows[cutoff]
                ]]
                for cutoff in CUTOFFS
            }

            median = gs["representations"][
                name
            ]["preceding_median"]

            for scale in SCALES:

                if (name, scale) in completed:
                    continue

                bandwidth = scale * median

                print(
                    f"\n=== {name}"
                    f" scale={scale:.8f}"
                    f" h={bandwidth:.9f} ===",
                    flush=True,
                )

                baseline = {
                    c: old[name, scale, c]
                    for c in ("I", "IT", "ITO")
                }

                for r in baseline.values():

                    assert abs(
                        r["absolute_bandwidth"] - bandwidth
                    ) < 1e-14

                    assert r["population"] == 53
                    assert r["standalone"]["certified"]

                background_kernels = {
                    cutoff: kernel(b, bandwidth)
                    for cutoff, b in backgrounds.items()
                }

                for cutoff in CUTOFFS:

                    contexts = [
                        r["contextual"][cutoff]
                        for r in baseline.values()
                    ]

                    for context in contexts:

                        assert context["background"]["certified"]
                        assert context["union"]["certified"]

                        assert context["background"] == (
                            contexts[0]["background"]
                        )

                        assert context["union"]["population"] == (
                            len(backgrounds[cutoff]) + 53
                        )

                    assert contexts[2]["enrichment"]["lower"] > 0

                previous_weights = {}

                for fi, family in enumerate(FAMILIES):

                    for si, seed in enumerate(SEEDS):

                        a = normalize(raw[3, fi, si])

                        za = kernel(a, bandwidth)

                        previous = standalone[
                            name, scale, family, seed
                        ]

                        assert previous["control"]["certified"]

                        contextual = {}

                        for cutoff, b in backgrounds.items():

                            zb = background_kernels[cutoff]

                            cross = np.exp(
                                -(1.0 - np.clip(
                                    b @ a.T,
                                    -1.0,
                                    1.0,
                                )) / bandwidth
                            )

                            z = np.block([
                                [zb, cross],
                                [cross.T, za],
                            ])

                            nb = len(b)
                            na = len(a)

                            pb = np.full(nb, 1.0 / nb)
                            pa = np.full(na, 1.0 / na)

                            candidates = [
                                np.concatenate([
                                    pb,
                                    np.zeros(na),
                                ]),
                                np.concatenate([
                                    np.zeros(nb),
                                    pa,
                                ]),
                                np.concatenate([
                                    0.95 * pb,
                                    0.05 * pa,
                                ]),
                            ]

                            if cutoff in previous_weights:

                                candidates.append(
                                    previous_weights[cutoff]
                                )

                            union, p = solve(z, candidates)

                            solve_count += 1

                            uncertified += int(
                                not union["certified"]
                            )

                            assert union["certified"], (
                                name, scale, family,
                                seed, cutoff, union,
                            )

                            previous_weights[cutoff] = p

                            i = baseline["I"][
                                "contextual"
                            ][cutoff]

                            t = baseline["IT"][
                                "contextual"
                            ][cutoff]

                            f = baseline["ITO"][
                                "contextual"
                            ][cutoff]

                            background = i["background"]

                            gain = enrichment(
                                union,
                                background,
                            )

                            violations += int(
                                gain["monotonicity_violation"]
                            )

                            violations += int(
                                gain["lower"] >
                                previous["control"]["upper"] + 1e-9
                            )

                            excess = subtract(
                                union,
                                t["union"],
                            )

                            normalized_excess = divide(
                                excess,
                                f["enrichment"],
                            )

                            contextual[cutoff] = {
                                "background": background,
                                "investigation": i,
                                "treatment": t,
                                "complete": f,
                                "control": {
                                    "union": union,
                                    "enrichment": gain,
                                },
                                "effects": {
                                    "differential_compression":
                                        excess,

                                    "normalized_compression":
                                        normalized_excess,

                                    "theoretical_contraction":
                                        subtract(
                                            i["union"],
                                            t["union"],
                                        ),

                                    "control_contraction":
                                        subtract(
                                            i["union"],
                                            union,
                                        ),
                                },
                            }

                        initial = contextual[
                            CUTOFFS[0]
                        ]["effects"]

                        final = contextual[
                            CUTOFFS[1]
                        ]["effects"]

                        chronological = {
                            "absolute_change": subtract(
                                final["differential_compression"],
                                initial["differential_compression"],
                            ),

                            "normalized_change": subtract(
                                final["normalized_compression"],
                                initial["normalized_compression"],
                            ),
                        }

                        record = {
                            "representation": name,
                            "scale": scale,
                            "absolute_bandwidth": bandwidth,
                            "family": family,
                            "seed": seed,
                            "population": 53,
                            "standalone": previous,
                            "contextual": contextual,
                            "chronological": chronological,
                        }

                        records.append(record)

                        print(
                            f"{family:12s} {seed:4d}"
                            f" initial={initial['differential_compression']['estimate']:+.8f}"
                            f" final={final['differential_compression']['estimate']:+.8f}"
                            f" omega={chronological['absolute_change']['estimate']:+.8f}"
                            f" relative={chronological['normalized_change']['estimate']:+.8f}",
                            flush=True,
                        )

                assert uncertified == 0
                assert violations == 0

                completed.add((name, scale))

                write(CHECKPOINT, {
                    "inputs": INPUTS,
                    "records": records,
                    "completed": sorted(completed),
                    "optimization_solves": solve_count,
                    "uncertified_solves": uncertified,
                    "bound_violations": violations,
                })

    assert len(records) == 60
    assert solve_count == 120
    assert len(completed) == 6

    summaries = []

    print("\n=== Aggregate contextual contrasts ===")

    for name in NAMES:

        for scale in SCALES:

            for family in FAMILIES:

                members = [
                    r for r in records
                    if r["representation"] == name
                    and r["scale"] == scale
                    and r["family"] == family
                ]

                assert len(members) == 5

                contexts = {}

                for cutoff in CUTOFFS:

                    contexts[cutoff] = {
                        key: describe([
                            r["contextual"][cutoff]["effects"][key]
                            for r in members
                        ])
                        for key in (
                            "differential_compression",
                            "normalized_compression",
                            "theoretical_contraction",
                            "control_contraction",
                        )
                    }

                chronological = {
                    key: describe([
                        r["chronological"][key]
                        for r in members
                    ])
                    for key in (
                        "absolute_change",
                        "normalized_change",
                    )
                }

                summaries.append({
                    "representation": name,
                    "scale": scale,
                    "family": family,
                    "contextual": contexts,
                    "chronological": chronological,
                })

                print(
                    f"\n{name}"
                    f" scale={scale:.8f}"
                    f" {family}"
                )

                for cutoff, effects in contexts.items():

                    print(cutoff)

                    for key, value in effects.items():

                        print(
                            f" {key:28s}"
                            f" mean={value['mean']['estimate']:+.8f}"
                            f" signs={value['classifications']}"
                        )

                print("Chronological changes")

                for key, value in chronological.items():

                    print(
                        f" {key:28s}"
                        f" mean={value['mean']['estimate']:+.8f}"
                        f" signs={value['classifications']}"
                    )

    assert len(summaries) == 12

    contextual_counts = {
        cutoff: dict(Counter(
            r["contextual"][cutoff]["effects"][
                "differential_compression"
            ]["classification"]
            for r in records
        ))
        for cutoff in CUTOFFS
    }

    chronological_counts = {
        key: dict(Counter(
            r["chronological"][key]["classification"]
            for r in records
        ))
        for key in (
            "absolute_change",
            "normalized_change",
        )
    }

    outputs = {
        "contextual-comparisons.json": records,
        "contextual-summary.json": summaries,
    }

    for filename, data in outputs.items():
        write(OUT / filename, data)

    summary = {
        "experiment": "programme-length-context-v1",
        "population": 53,
        "embedding_calls": 0,
        "optimization_solves": solve_count,
        "uncertified_solves": uncertified,
        "bound_violations": violations,
        "contextual_comparisons": 120,
        "chronological_comparisons": 60,
        "aggregate_configurations": len(summaries),
        "contextual_compression_classifications":
            contextual_counts,
        "chronological_classifications":
            chronological_counts,
        "inputs": INPUTS,
        "outputs": {
            str(OUT / filename): sha256(OUT / filename)
            for filename in outputs
        },
        "elapsed_seconds_current_invocation":
            time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
