#!/usr/bin/env python3

"""Uniform fixed-budget relational sufficiency and diversity."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_length_controls import (
    BASE,
    GEOMETRY,
    NAMES,
    FAMILIES,
    SEEDS,
    FACTORIAL,
    ABLATION,
    FG,
    INPUTS,
    checked,
    recorded_hash,
    load_run,
    normalize,
    metrics,
    describe,
    read,
    write,
    sha256,
)

from analyze_programme_ablation_diversity import (
    SCALES,
    solve,
    kernel,
    classify,
)

from analyze_programme_factorial_diversity import (
    linear_combination,
)

SOURCE = BASE / "results/programme-fixed-budget-v1"
LG = BASE / "results/programme-length-geometry-v1"
LD = BASE / "results/programme-length-diversity-v1"
FD = BASE / "results/programme-factorial-diversity-v1"

OUT = BASE / "results/programme-fixed-budget-analysis-v1"
OUT.mkdir(parents=True, exist_ok=True)

COMPONENTS = ("I", "T", "O")
CONDITIONS = tuple(
    "matched-" + c for c in COMPONENTS
)

PAIRS = (
    ("I", "T"),
    ("O", "T"),
    ("O", "I"),
)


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


def interval_summary(values):

    return {
        "mean": linear_combination([
            (1.0 / len(values), v)
            for v in values
        ]),
        "minimum_estimate": min(
            v["estimate"] for v in values
        ),
        "maximum_estimate": max(
            v["estimate"] for v in values
        ),
        "classifications": dict(Counter(
            classify(v) for v in values
        )),
    }


def main():

    started = time.monotonic()

    construction = read(checked(
        SOURCE / "construction-summary.json"
    ))

    assert construction["population"] == 53
    assert construction["fixed_token_budget"] == 68
    assert construction["constructed_variants"] == 1590
    assert construction["exact_matches"] == 1590
    assert construction["matching_failures"] == 0
    assert construction["logical_source_tokens"] == 108120

    variants = read(verified(
        SOURCE / "length-control-manifest.json",
        construction["outputs"],
    ))

    assert len(variants) == 1590

    new = load_run(
        SOURCE,
        "programme-fixed-budget-fulltext-v1",
    )

    fac = load_run(
        FACTORIAL,
        "programme-factorial-fulltext-v1",
    )

    abl = load_run(
        ABLATION,
        "programme-ablations-fulltext-v1",
    )

    assert len(new[0]) == construction["new_unique_texts"]
    assert new[1].shape == (1580, 768)

    config_keys = (
        "embedding",
        "tokenizer_sha256",
        "chunk_size",
        "overlap",
        "dimension",
        "chunking_policy",
        "runner_sha256",
        "chunking_module_sha256",
        "embedding_module_sha256",
        "tokenization_module_sha256",
    )

    for key in config_keys:

        assert new[2][key] == fac[2][key] == abl[2][key], key

    fg = read(checked(FG / "summary.json"))
    lg = read(checked(LG / "summary.json"))
    ld = read(checked(LD / "summary.json"))
    fd = read(checked(FD / "summary.json"))

    assert lg["chunk_count_matches"] == 2120
    assert lg["chunk_count_mismatches"] == 0
    assert ld["uncertified_solves"] == 0
    assert fd["uncertified_solves"] == 0

    factorial = read(verified(
        FACTORIAL / "factorial-manifest.json",
        fg["inputs"],
    ))

    assert len(factorial) == 371

    by_hash = {}

    for r in factorial:

        by_hash.setdefault(
            r["text_sha256"], r
        )

    subjects = sorted({
        r["subject"] for r in factorial
    })

    assert len(subjects) == 53

    full_order = read(verified(
        FG / "population-order.json",
        fg["outputs"],
    ))

    matched_order = read(verified(
        LG / "population-order.json",
        lg["outputs"],
    ))

    assert full_order["subjects"] == subjects
    assert matched_order["subjects"] == subjects

    assert matched_order["conditions"][:3] == list(
        CONDITIONS
    )

    assert matched_order["families"] == list(FAMILIES)
    assert matched_order["seeds"] == list(SEEDS)

    full_path = verified(
        FG / "transformed-factorial-vectors.npz",
        fg["outputs"],
    )

    matched_path = verified(
        LG / "transformed-length-control-vectors.npz",
        lg["outputs"],
    )

    old_geometry = read(verified(
        LG / "standalone-sufficiency.json",
        lg["outputs"],
    ))

    old_geometry = {
        (
            r["representation"],
            r["component"],
            r["family"],
            r["seed"],
        ): r
        for r in old_geometry
    }

    assert len(old_geometry) == 90

    old_diversity = read(verified(
        LD / "standalone-comparisons.json",
        ld["outputs"],
    ))

    old_diversity = {
        (
            r["representation"],
            r["scale"],
            r["family"],
            r["seed"],
        ): r
        for r in old_diversity
    }

    assert len(old_diversity) == 60

    full_diversity = read(verified(
        FD / "component-diversities.json",
        fd["outputs"],
    ))

    full_diversity = {
        (
            r["representation"],
            r["scale"],
            r["combination"],
        ): r["standalone"]
        for r in full_diversity
    }

    assert len(full_diversity) == 42

    lookup = {
        (
            r["subject"],
            r["condition"],
            r["family"],
            r["seed"],
        ): r
        for r in variants
    }

    assert len(lookup) == 1590

    raw = np.empty(
        (3, 2, 5, 53, 768),
        dtype=np.float64,
    )

    chunk_records = []

    for ci, condition in enumerate(CONDITIONS):

        for fi, family in enumerate(FAMILIES):

            for si, seed in enumerate(SEEDS):

                for i, subject in enumerate(subjects):

                    r = lookup[
                        subject, condition, family, seed
                    ]

                    assert r["source_tokens"] == 68
                    assert r["target_tokens"] == 68

                    if r["embedding_source"] == "new":

                        run = new
                        identity = r["embedding_id"]

                    elif r["embedding_source"] == "factorial":

                        original = by_hash[
                            r["text_sha256"]
                        ]

                        if original["embedding_source"] == "factorial":
                            run = fac
                        elif original["embedding_source"] == "ablation":
                            run = abl
                        else:
                            raise ValueError(original)

                        identity = original["embedding_id"]

                    else:

                        raise ValueError(r)

                    entry = run[0][identity]

                    assert entry["text_sha256"] == (
                        r["text_sha256"]
                    )

                    assert entry["source_tokens"] == 68
                    assert entry["chunk_count"] == 1

                    raw[ci, fi, si, i] = run[1][
                        entry["matrix_row"]
                    ]

                    chunk_records.append({
                        "subject": subject,
                        "condition": condition,
                        "family": family,
                        "seed": seed,
                        "source_tokens": 68,
                        "chunk_count": 1,
                        "embedding_source":
                            r["embedding_source"],
                        "text_sha256":
                            r["text_sha256"],
                    })

    assert len(chunk_records) == 1590

    gs = read(checked(
        GEOMETRY / "summary.json"
    ))

    preprocessing = checked(
        GEOMETRY / "preprocessing.npz",
        gs["preprocessing_sha256"],
    )

    with np.load(
        preprocessing,
        allow_pickle=False,
    ) as d:

        mean = d["global_mean"]
        components = d["pca_components"]

        assert len(d["training_matrix_rows"]) == 863

    def transform(x, name):

        shape = x.shape[:-1]
        x = x.reshape(-1, 768)

        if name == "R1-original":

            y = x

        elif name == "R2-centred":

            y = normalize(x - mean)

        elif name == "R3-pca200":

            y = normalize(
                (x - mean) @ components.T
            )

        else:

            raise ValueError(name)

        return y.reshape(*shape, y.shape[-1])

    geometry_records = []
    diversity_records = []
    pair_records = []

    geometry_summary = []
    diversity_summary = []

    transformed = {}

    solve_count = 0
    reused_solves = 0
    uncertified = 0

    maximum_matched_geometry_error = 0.0

    with np.load(
        full_path, allow_pickle=False
    ) as full_vectors, np.load(
        matched_path, allow_pickle=False
    ) as matched_vectors:

        for name in NAMES:

            full = full_vectors[name]
            matched = matched_vectors[name]

            fixed = transform(raw, name)

            transformed[name] = fixed

            reference = full[
                full_order["combinations"].index("ITO")
            ]

            print(f"\n=== {name} ===")

            geometry_lookup = {}

            for fi, family in enumerate(FAMILIES):

                family_records = []

                for si, seed in enumerate(SEEDS):

                    for ci, component in enumerate(COMPONENTS):

                        key = (
                            name, component, family, seed
                        )

                        old = old_geometry[key]

                        fm = metrics(
                            reference,
                            full[
                                full_order["combinations"].index(
                                    component
                                )
                            ],
                        )

                        mm = metrics(
                            reference,
                            matched[ci, fi, si],
                        )

                        xm = metrics(
                            reference,
                            fixed[ci, fi, si],
                        )

                        for field in mm:

                            error = abs(
                                mm[field]
                                - old["metrics"][field]
                            )

                            maximum_matched_geometry_error = max(
                                maximum_matched_geometry_error,
                                error,
                            )

                            assert error < 1e-10, (
                                key, field, error
                            )

                        record = {
                            "representation": name,
                            "component": component,
                            "family": family,
                            "seed": seed,
                            "full": fm,
                            "matched": mm,
                            "fixed": xm,
                            "full_to_fixed_rank_loss":
                                fm["relational_rank"]
                                - xm["relational_rank"],
                            "matched_to_fixed_rank_loss":
                                mm["relational_rank"]
                                - xm["relational_rank"],
                            "matched_to_fixed_nearest_loss":
                                mm["nearest_preservation"]
                                - xm["nearest_preservation"],
                        }

                        geometry_records.append(record)
                        family_records.append(record)
                        geometry_lookup[
                            component, family, seed
                        ] = record

                ranks = {}

                for c in COMPONENTS:

                    rows = [
                        r for r in family_records
                        if r["component"] == c
                    ]

                    assert len(rows) == 5

                    ranks[c] = {
                        level: describe([
                            r[level]["relational_rank"]
                            for r in rows
                        ])
                        for level in (
                            "full", "matched", "fixed"
                        )
                    }

                    ranks[c]["matched_to_fixed_loss"] = (
                        describe([
                            r["matched_to_fixed_rank_loss"]
                            for r in rows
                        ])
                    )

                orderings = Counter()

                for seed in SEEDS:

                    ordering = ">".join(sorted(
                        COMPONENTS,
                        key=lambda c: geometry_lookup[
                            c, family, seed
                        ]["fixed"]["relational_rank"],
                        reverse=True,
                    ))

                    orderings[ordering] += 1

                paired = {
                    a + "-" + b: describe([
                        geometry_lookup[
                            a, family, seed
                        ]["fixed"]["relational_rank"]
                        - geometry_lookup[
                            b, family, seed
                        ]["fixed"]["relational_rank"]
                        for seed in SEEDS
                    ])
                    for a, b in PAIRS
                }

                geometry_summary.append({
                    "representation": name,
                    "family": family,
                    "relational_ranks": ranks,
                    "orderings": dict(orderings),
                    "paired_rank_differences": paired,
                })

                print(f"\n{family}: relational sufficiency")

                for c, levels in ranks.items():

                    print(
                        f"{c}"
                        f" full={levels['full']['mean']:.8f}"
                        f" matched={levels['matched']['mean']:.8f}"
                        f" fixed={levels['fixed']['mean']:.8f}"
                        f" loss={levels['matched_to_fixed_loss']['mean']:+.8f}"
                    )

                print("Orderings:", dict(orderings))

            for scale in SCALES:

                bandwidth = scale * gs[
                    "representations"
                ][name]["preceding_median"]

                cache = []

                for fi, family in enumerate(FAMILIES):

                    family_diversity = []
                    family_pairs = []

                    for si, seed in enumerate(SEEDS):

                        current = {}

                        previous = old_diversity[
                            name, scale, family, seed
                        ]

                        for ci, c in enumerate(COMPONENTS):

                            x = normalize(
                                fixed[ci, fi, si]
                            )

                            solution = None
                            reused_from = None

                            for prior_x, prior_solution, prior_key in cache:

                                if np.array_equal(x, prior_x):

                                    solution = prior_solution
                                    reused_from = prior_key

                                    reused_solves += 1

                                    break

                            if solution is None:

                                solution, _ = solve(
                                    kernel(x, bandwidth)
                                )

                                solve_count += 1

                                cache.append((
                                    x.copy(),
                                    solution,
                                    [c, family, seed],
                                ))

                            uncertified += int(
                                not solution["certified"]
                            )

                            assert solution["certified"]

                            f = full_diversity[
                                name, scale, c
                            ]

                            m = previous["matched"][c]

                            assert f["certified"]
                            assert m["certified"]

                            change = subtract(
                                solution, m
                            )

                            rank_loss = geometry_lookup[
                                c, family, seed
                            ]["matched_to_fixed_rank_loss"]

                            record = {
                                "representation": name,
                                "scale": scale,
                                "absolute_bandwidth": bandwidth,
                                "component": c,
                                "family": family,
                                "seed": seed,
                                "population": 53,
                                "full": f,
                                "matched": m,
                                "fixed": solution,
                                "reused_from": reused_from,
                                "full_to_fixed_diversity_change":
                                    subtract(solution, f),
                                "matched_to_fixed_diversity_change":
                                    change,
                                "matched_to_fixed_rank_loss":
                                    rank_loss,
                                "diversification_with_rank_loss":
                                    bool(
                                        change["lower"] > 0
                                        and rank_loss > 1e-12
                                    ),
                            }

                            diversity_records.append(record)
                            family_diversity.append(record)

                            current[c] = solution

                        for a, b in PAIRS:

                            record = {
                                "representation": name,
                                "scale": scale,
                                "family": family,
                                "seed": seed,
                                "contrast": a + "-" + b,
                                "effect": subtract(
                                    current[a],
                                    current[b],
                                ),
                            }

                            pair_records.append(record)
                            family_pairs.append(record)

                    result = {
                        "representation": name,
                        "scale": scale,
                        "family": family,
                        "components": {},
                        "paired_contrasts": {},
                    }

                    print(
                        f"\n{family}"
                        f" scale={scale:.8f}: diversity"
                    )

                    for c in COMPONENTS:

                        rows = [
                            r for r in family_diversity
                            if r["component"] == c
                        ]

                        assert len(rows) == 5

                        levels = {
                            level: interval_summary([
                                r[level] for r in rows
                            ])
                            for level in (
                                "full", "matched", "fixed"
                            )
                        }

                        levels["matched_to_fixed_change"] = (
                            interval_summary([
                                r[
                                    "matched_to_fixed_diversity_change"
                                ]
                                for r in rows
                            ])
                        )

                        levels["diversification_with_rank_loss"] = sum(
                            r["diversification_with_rank_loss"]
                            for r in rows
                        )

                        result["components"][c] = levels

                        print(
                            f"{c}"
                            f" full={levels['full']['mean']['estimate']:.8f}"
                            f" matched={levels['matched']['mean']['estimate']:.8f}"
                            f" fixed={levels['fixed']['mean']['estimate']:.8f}"
                            f" change={levels['matched_to_fixed_change']['mean']['estimate']:+.8f}"
                            f" diversification_with_loss="
                            f"{levels['diversification_with_rank_loss']}/5"
                        )

                    for a, b in PAIRS:

                        key = a + "-" + b

                        rows = [
                            r["effect"]
                            for r in family_pairs
                            if r["contrast"] == key
                        ]

                        assert len(rows) == 5

                        result["paired_contrasts"][key] = (
                            interval_summary(rows)
                        )

                        print(
                            key,
                            result["paired_contrasts"][key][
                                "classifications"
                            ],
                        )

                    diversity_summary.append(result)

    assert len(geometry_records) == 90
    assert len(diversity_records) == 180
    assert len(pair_records) == 180
    assert len(geometry_summary) == 6
    assert len(diversity_summary) == 12

    assert solve_count + reused_solves == 180
    assert uncertified == 0

    outputs = {
        "chunk-equivalence.json": chunk_records,
        "standalone-sufficiency.json": geometry_records,
        "standalone-diversity.json": diversity_records,
        "paired-diversity-contrasts.json": pair_records,
        "geometry-summary.json": geometry_summary,
        "diversity-summary.json": diversity_summary,
        "population-order.json": {
            "subjects": subjects,
            "conditions": list(CONDITIONS),
            "families": list(FAMILIES),
            "seeds": list(SEEDS),
            "array_order": [
                "condition",
                "family",
                "seed",
                "subject",
                "dimension",
            ],
        },
    }

    for filename, data in outputs.items():

        write(OUT / filename, data)

    vector_path = (
        OUT / "transformed-fixed-budget-vectors.npz"
    )

    np.savez_compressed(
        vector_path,
        **transformed,
    )

    rank_orderings = Counter()

    for r in geometry_summary:

        rank_orderings.update(r["orderings"])

    diversity_signs = {
        a + "-" + b: dict(Counter(
            r["effect"]["classification"]
            for r in pair_records
            if r["contrast"] == a + "-" + b
        ))
        for a, b in PAIRS
    }

    component_responses = {}

    for c in COMPONENTS:

        rows = [
            r for r in diversity_records
            if r["component"] == c
        ]

        component_responses[c] = {
            "diversity_change_classifications":
                dict(Counter(
                    r[
                        "matched_to_fixed_diversity_change"
                    ]["classification"]
                    for r in rows
                )),
            "diversification_with_rank_loss": sum(
                r["diversification_with_rank_loss"]
                for r in rows
            ),
            "comparisons": len(rows),
        }

    summary = {
        "experiment": "programme-fixed-budget-analysis-v1",
        "population": 53,
        "fixed_token_budget": 68,
        "embedding_calls": 0,
        "optimization_solves": solve_count,
        "reused_optimization_evaluations": reused_solves,
        "uncertified_solves": uncertified,
        "logical_diversity_evaluations": 180,
        "standalone_geometries": 90,
        "paired_diversity_contrasts": 180,
        "chunk_count_matches": len(chunk_records),
        "preprocessing_refitted": False,
        "training_population": 863,
        "maximum_matched_geometry_error":
            maximum_matched_geometry_error,
        "rank_orderings": dict(rank_orderings),
        "diversity_contrast_classifications":
            diversity_signs,
        "component_responses": component_responses,
        "inputs": {
            **INPUTS,
            str(Path(__file__)): sha256(Path(__file__)),
            str(Path(__file__).with_name(
                "analyze_programme_length_controls.py"
            )): sha256(Path(__file__).with_name(
                "analyze_programme_length_controls.py"
            )),
        },
        "outputs": {
            str(OUT / filename): sha256(OUT / filename)
            for filename in (
                *outputs,
                vector_path.name,
            )
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
