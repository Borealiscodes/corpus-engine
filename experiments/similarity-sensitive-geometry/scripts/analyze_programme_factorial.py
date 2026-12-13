#!/usr/bin/env python3

"""Constructive component sufficiency and factorial interactions."""

import time

from collections import defaultdict
from itertools import combinations

import numpy as np

from analyze_programme_ablations import (
    BASE,
    GEOMETRY,
    NAMES,
    read,
    write,
    sha256,
    normalize,
    geometry,
    compare,
    rank_correlation,
)

SOURCE = BASE / "results/programme-factorial-v1"
ABLATIONS = BASE / "results/programme-ablations-v1"

OUT = BASE / "results/programme-factorial-geometry-v1"
OUT.mkdir(parents=True, exist_ok=True)

COMBINATIONS = (
    "I", "T", "O",
    "IT", "IO", "TO",
    "ITO",
)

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


def canonical(labels):

    return "".join(
        c for c in "ITO"
        if c in labels
    )


def load_run(source, version):

    runs = sorted(
        (source / "embeddings" / version)
        .glob("*/full/audit.json")
    )

    assert len(runs) == 1, runs

    audit_path = runs[0]
    run = audit_path.parent

    audit = read(audit_path)

    index_path = run / "manuscript-index.json"
    matrix_path = run / "manuscript-embeddings.npz"
    manifest_path = run.parent / "run-manifest.json"

    assert sha256(index_path) == audit["index_sha256"]
    assert sha256(matrix_path) == audit["matrix_sha256"]

    index = read(index_path)

    by_id = {
        r["manuscript_id"]: r
        for r in index
    }

    assert len(by_id) == len(index)

    with np.load(
        matrix_path, allow_pickle=False
    ) as d:

        raw = normalize(
            d["normalized_mean"]
        )

    assert raw.shape == (len(index), 768)

    assert sorted(
        r["matrix_row"] for r in index
    ) == list(range(len(index)))

    return {
        "raw": raw,
        "index": by_id,
        "manifest": read(manifest_path),
        "inputs": {
            str(p): sha256(p)
            for p in (
                audit_path,
                index_path,
                matrix_path,
                manifest_path,
            )
        },
    }


def nearest_sets(x, tolerance=1e-12):

    d = 1.0 - np.clip(
        x @ x.T, -1.0, 1.0
    )

    np.fill_diagonal(d, np.inf)

    minimum = d.min(axis=1)

    return [
        set(np.flatnonzero(
            row <= m + tolerance
        ).tolist())
        for row, m in zip(d, minimum)
    ]


def nearest_agreement(a, b):

    aa = nearest_sets(a)
    bb = nearest_sets(b)

    # Jaccard agreement avoids arbitrary tie breaking.

    jaccard = [
        len(x & y) / len(x | y)
        for x, y in zip(aa, bb)
    ]

    return {
        "mean_jaccard": float(np.mean(jaccard)),
        "any_shared_neighbour": float(np.mean([
            bool(x & y)
            for x, y in zip(aa, bb)
        ])),
        "baseline_tied_neighbourhoods": sum(
            len(x) > 1 for x in aa
        ),
        "variant_tied_neighbourhoods": sum(
            len(x) > 1 for x in bb
        ),
    }


def difference(a, b):

    if a is None or b is None:
        return None

    return float(a - b)


def interaction(a, b, c, d):

    if any(v is None for v in (a, b, c, d)):
        return None

    return float(a - b - c + d)


def main():

    started = time.monotonic()

    construction_path = (
        SOURCE / "construction-summary.json"
    )

    manifest_path = (
        SOURCE / "factorial-manifest.json"
    )

    construction = read(construction_path)
    variants = read(manifest_path)

    assert len(variants) == 371
    assert construction["population"] == 53
    assert construction["baseline_identity_checks"] == 53
    assert construction["theoretical_ablation_identity_checks"] == 53

    assert sha256(
        SOURCE / "factorial-registry.jsonl"
    ) == construction["registry_sha256"]

    old = load_run(
        ABLATIONS,
        "programme-ablations-fulltext-v1"
    )

    new = load_run(
        SOURCE,
        "programme-factorial-fulltext-v1"
    )

    assert new["manifest"]["registry_sha256"] == (
        construction["registry_sha256"]
    )

    old_construction = read(
        ABLATIONS / "construction-summary.json"
    )

    assert old["manifest"]["registry_sha256"] == (
        old_construction["registry_sha256"]
    )

    configuration_keys = (
        "embedding",
        "tokenizer_sha256",
        "chunk_size",
        "overlap",
        "dimension",
        "runner_sha256",
        "chunking_module_sha256",
        "embedding_module_sha256",
        "tokenization_module_sha256",
    )

    for key in configuration_keys:

        assert old["manifest"][key] == (
            new["manifest"][key]
        ), key

    lookup = {
        (v["subject"], v["combination"]): v
        for v in variants
    }

    assert len(lookup) == 371

    subjects = sorted({
        v["subject"] for v in variants
    })

    assert len(subjects) == 53

    raw = []

    for combination in COMBINATIONS:

        vectors = []

        for subject in subjects:

            v = lookup[subject, combination]

            source = {
                "ablation": old,
                "factorial": new,
            }[v["embedding_source"]]

            entry = source["index"][v["embedding_id"]]

            assert entry["text_sha256"] == (
                v["text_sha256"]
            )

            assert entry["source_tokens"] == (
                v["source_tokens"]
            )

            row = entry["matrix_row"]

            if v["embedding_source"] == "ablation":

                assert row == v["existing_matrix_row"]

            vectors.append(
                source["raw"][row]
            )

        raw.append(np.stack(vectors))

    raw = np.stack(raw)

    assert raw.shape == (7, 53, 768)

    preprocessing_path = (
        GEOMETRY / "preprocessing.npz"
    )

    geometry_summary_path = GEOMETRY / "summary.json"

    geometry_summary = read(geometry_summary_path)

    assert sha256(preprocessing_path) == (
        geometry_summary["preprocessing_sha256"]
    )

    with np.load(
        preprocessing_path,
        allow_pickle=False
    ) as d:

        mean = d["global_mean"]
        components = d["pca_components"]
        training_rows = d["training_matrix_rows"]

    assert mean.shape == (768,)
    assert components.shape == (200, 768)
    assert len(training_rows) == 863

    centred = raw.reshape(-1, 768) - mean

    representations = {
        "R1-original": raw,
        "R2-centred": normalize(
            centred
        ).reshape(7, 53, 768),
        "R3-pca200": normalize(
            centred @ components.T
        ).reshape(7, 53, 200),
    }

    # Verify that reused baseline and T1 vectors reproduce
    # the preceding transformed ablation geometry.

    previous_path = (
        BASE / "results/programme-ablation-geometry-v1"
        / "transformed-ablation-vectors.npz"
    )

    previous_summary = read(
        previous_path.parent / "summary.json"
    )

    assert sha256(previous_path) == (
        previous_summary["outputs"][str(previous_path)]
    )

    maximum_reuse_discrepancy = 0.0

    with np.load(
        previous_path, allow_pickle=False
    ) as previous:

        for name, x in representations.items():

            for combination in ("IO", "ITO"):

                rows = [
                    lookup[s, combination][
                        "existing_matrix_row"
                    ]
                    for s in subjects
                ]

                observed = x[
                    COMBINATIONS.index(combination)
                ]

                expected = previous[name][rows]

                error = float(
                    np.max(np.abs(observed - expected))
                )

                maximum_reuse_discrepancy = max(
                    maximum_reuse_discrepancy,
                    error
                )

                assert error < 1e-10, (
                    name, combination, error
                )

    results = []
    correspondence = []
    conditional = []
    factorial = []
    individual = []

    for name in NAMES:

        print(f"\n=== {name} ===")

        x = dict(zip(
            COMBINATIONS,
            representations[name]
        ))

        baseline = x["ITO"]

        metrics = {}
        geometries = {}

        print(
            "Set  Mean pair   Pair std"
            "    NN median   Concentration"
            "  Displacement  Rank rho   NN agreement"
        )

        for combination in COMBINATIONS:

            vectors = x[combination]

            g = geometry(vectors)

            comparison, distances = compare(
                baseline, vectors
            )

            nn = nearest_agreement(
                baseline, vectors
            )

            geometries[combination] = g

            subset = [
                lookup[s, combination]
                for s in subjects
            ]

            record = {
                "representation": name,
                "combination": combination,
                "population": 53,
                "unique_texts": len({
                    v["text_sha256"]
                    for v in subset
                }),
                "mean_source_tokens": float(np.mean([
                    v["source_tokens"]
                    for v in subset
                ])),
                "mean_token_fraction": float(np.mean([
                    v["token_fraction"]
                    for v in subset
                ])),
                "pairwise_mean": g["pairwise_mean"],
                "pairwise_std": g["pairwise_std"],
                "nearest_mean": g["nearest_mean"],
                "nearest_median": g["nearest_median"],
                "centroid_concentration":
                    g["centroid_concentration"],
                "mean_displacement":
                    comparison["mean_displacement"],
                "relational_rank":
                    comparison["pairwise_rank_correlation"],
                "nearest_preservation":
                    nn["mean_jaccard"],
                "nearest_agreement": nn,
                "comparison_to_complete": comparison,
            }

            metrics[combination] = record

            results.append(record)

            for subject, distance in zip(
                subjects, distances
            ):

                individual.append({
                    "representation": name,
                    "combination": combination,
                    "subject": subject,
                    "source_tokens":
                        lookup[subject, combination][
                            "source_tokens"
                        ],
                    "displacement_from_complete":
                        float(distance),
                })

            rho = record["relational_rank"]

            rho_text = (
                f"{rho:.6f}"
                if rho is not None else "undefined"
            )

            print(
                f"{combination:3s}"
                f" {g['pairwise_mean']:.8f}"
                f" {g['pairwise_std']:.8f}"
                f" {g['nearest_median']:.8f}"
                f" {g['centroid_concentration']:.8f}"
                f" {record['mean_displacement']:.8f}"
                f" {rho_text:>10s}"
                f" {nn['mean_jaccard']:.6f}"
            )

        # Cross-component relational correspondence.

        for a, b in combinations(COMBINATIONS, 2):

            ga = geometries[a]
            gb = geometries[b]

            rho = rank_correlation(
                ga["pairwise"],
                gb["pairwise"]
            )

            ca = ga["centroid"]
            cb = gb["centroid"]

            denominator = (
                np.linalg.norm(ca)
                * np.linalg.norm(cb)
            )

            centroid_cosine = (
                float(np.clip(
                    (ca @ cb) / denominator,
                    -1.0, 1.0
                ))
                if denominator > 1e-12
                else None
            )

            correspondence.append({
                "representation": name,
                "first": a,
                "second": b,
                "relational_rank": rho,
                "centroid_cosine": centroid_cosine,
                "nearest_agreement":
                    nearest_agreement(x[a], x[b]),
                "mean_paired_cosine_distance": float(
                    np.mean(
                        1.0 - np.clip(
                            np.sum(x[a] * x[b], axis=1),
                            -1.0, 1.0
                        )
                    )
                ),
            })

        print("\n=== Conditional component effects ===")

        for component in "ITO":

            for subset in COMBINATIONS:

                if component in subset:
                    continue

                combined = canonical(
                    subset + component
                )

                effects = {
                    metric: difference(
                        metrics[combined][metric],
                        metrics[subset][metric]
                    )
                    for metric in METRICS
                }

                conditional.append({
                    "representation": name,
                    "added_component": component,
                    "initial_subset": subset,
                    "combined_subset": combined,
                    "effects": effects,
                })

                rho = effects["relational_rank"]

                rho_text = (
                    f"{rho:+.8f}"
                    if rho is not None
                    else "undefined"
                )

                print(
                    f"{component}|{subset:2s}"
                    f"  delta_pair="
                    f"{effects['pairwise_mean']:+.8f}"
                    f"  delta_rank={rho_text}"
                    f"  delta_NN="
                    f"{effects['nearest_preservation']:+.8f}"
                )

        print("\n=== Conditional factorial interactions ===")

        for a, b, background in (
            ("I", "T", "O"),
            ("I", "O", "T"),
            ("T", "O", "I"),
        ):

            ab = canonical(a + background)
            bb = canonical(b + background)

            effects = {
                metric: interaction(
                    metrics["ITO"][metric],
                    metrics[ab][metric],
                    metrics[bb][metric],
                    metrics[background][metric],
                )
                for metric in METRICS
            }

            factorial.append({
                "representation": name,
                "components": a + b,
                "background": background,
                "interactions": effects,
            })

            rho = effects["relational_rank"]

            rho_text = (
                f"{rho:+.8f}"
                if rho is not None
                else "undefined"
            )

            print(
                f"{a}{b}|{background}"
                f"  J_pair="
                f"{effects['pairwise_mean']:+.8f}"
                f"  J_rank={rho_text}"
                f"  J_NN="
                f"{effects['nearest_preservation']:+.8f}"
            )

    assert len(results) == 21
    assert len(correspondence) == 63
    assert len(conditional) == 27
    assert len(factorial) == 9
    assert len(individual) == 1113

    write(
        OUT / "component-geometries.json",
        results
    )

    write(
        OUT / "cross-component-correspondence.json",
        correspondence
    )

    write(
        OUT / "conditional-component-effects.json",
        conditional
    )

    write(
        OUT / "factorial-interactions.json",
        factorial
    )

    write(
        OUT / "individual-sufficiency.json",
        individual
    )

    write(
        OUT / "population-order.json",
        {
            "subjects": subjects,
            "combinations": list(COMBINATIONS),
            "array_order": [
                "combination",
                "subject",
                "dimension",
            ],
        }
    )

    np.savez_compressed(
        OUT / "transformed-factorial-vectors.npz",
        **representations
    )

    print("\n=== Theoretical compression and recovery ===")

    for r in conditional:

        if r["added_component"] != "T":
            continue

        effects = r["effects"]

        print(
            r["representation"],
            "T|" + r["initial_subset"],
            "compression=",
            -effects["pairwise_mean"],
            "relational_recovery=",
            effects["relational_rank"],
        )

    summary = {
        "experiment": "programme-factorial-geometry-v1",
        "population": 53,
        "logical_representations": 371,
        "embedding_calls": 0,
        "optimization_solves": 0,
        "preprocessing_refitted": False,
        "training_population": 863,
        "component_geometries": len(results),
        "cross_component_comparisons":
            len(correspondence),
        "conditional_effects": len(conditional),
        "factorial_interactions": len(factorial),
        "individual_comparisons": len(individual),
        "maximum_reuse_discrepancy":
            maximum_reuse_discrepancy,
        "inputs": {
            str(p): sha256(p)
            for p in (
                manifest_path,
                construction_path,
                preprocessing_path,
                geometry_summary_path,
                previous_path,
                previous_path.parent / "summary.json",
            )
        } | old["inputs"] | new["inputs"],
        "outputs": {
            str(p): sha256(p)
            for p in sorted(OUT.iterdir())
            if p.is_file()
            and p.name != "summary.json"
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    import json

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
