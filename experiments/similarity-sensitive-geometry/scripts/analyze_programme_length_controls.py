#!/usr/bin/env python3

"""Evaluate exact length-controlled programme geometry."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_ablations import (
    BASE,
    GEOMETRY,
    NAMES,
    FAMILIES,
    SEEDS,
    read,
    write,
    sha256,
    normalize,
    geometry,
    compare,
)

SOURCE = BASE / "results/programme-length-controls-v1"
FACTORIAL = BASE / "results/programme-factorial-v1"
ABLATION = BASE / "results/programme-ablations-v1"
FG = BASE / "results/programme-factorial-geometry-v1"

OUT = BASE / "results/programme-length-geometry-v1"
OUT.mkdir(parents=True, exist_ok=True)

COMBINATIONS = ("I", "T", "O", "IT", "IO", "TO", "ITO")

CONDITIONS = (
    "matched-I",
    "matched-T",
    "matched-O",
    "augmentation-IO",
)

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


def load_run(source, version):

    construction = read(
        checked(source / "construction-summary.json")
    )

    paths = sorted(
        (source / "embeddings" / version)
        .glob("*/full/audit.json")
    )

    assert len(paths) == 1, paths

    audit_path = checked(paths[0])
    audit = read(audit_path)

    assert audit["numerical_validation"] == "passed"

    run = audit_path.parent

    index_path = checked(
        run / "manuscript-index.json",
        audit["index_sha256"],
    )

    matrix_path = checked(
        run / "manuscript-embeddings.npz",
        audit["matrix_sha256"],
    )

    manifest = read(
        checked(run.parent / "run-manifest.json")
    )

    assert manifest["registry_sha256"] == (
        construction["registry_sha256"]
    )

    index = read(index_path)

    lookup = {
        r["manuscript_id"]: r
        for r in index
    }

    assert len(lookup) == len(index)

    with np.load(matrix_path, allow_pickle=False) as d:
        vectors = normalize(d["normalized_mean"])

    assert vectors.shape == (len(index), 768)

    return lookup, vectors, manifest


def nearest_preservation(a, b):

    def neighbours(x):

        d = 1.0 - np.clip(x @ x.T, -1, 1)
        np.fill_diagonal(d, np.inf)

        minimum = d.min(axis=1)

        return [
            set(np.flatnonzero(
                row <= value + 1e-12
            ))
            for row, value in zip(d, minimum)
        ]

    first = neighbours(a)
    second = neighbours(b)

    return float(np.mean([
        len(x & y) / len(x | y)
        for x, y in zip(first, second)
    ]))


def metrics(reference, x):

    g = geometry(x)
    c, _ = compare(reference, x)

    return {
        "pairwise_mean": g["pairwise_mean"],
        "pairwise_std": g["pairwise_std"],
        "nearest_mean": g["nearest_mean"],
        "nearest_median": g["nearest_median"],
        "centroid_concentration":
            g["centroid_concentration"],
        "mean_displacement":
            c["mean_displacement"],
        "relational_rank":
            c["pairwise_rank_correlation"],
        "nearest_preservation":
            nearest_preservation(reference, x),
    }


def describe(values):

    x = np.asarray(values, dtype=float)

    assert np.isfinite(x).all()

    return {
        "mean": float(x.mean()),
        "std": float(x.std()),
        "minimum": float(x.min()),
        "maximum": float(x.max()),
        "positive": int((x > 1e-12).sum()),
        "negative": int((x < -1e-12).sum()),
        "zero": int((np.abs(x) <= 1e-12).sum()),
    }


def main():

    started = time.monotonic()

    construction = read(
        checked(SOURCE / "construction-summary.json")
    )

    assert construction["constructed_variants"] == 2120
    assert construction["exact_matches"] == 2120
    assert construction["matching_failures"] == 0

    manifest_path = SOURCE / "length-control-manifest.json"

    variants = read(checked(
        manifest_path,
        recorded_hash(
            construction["outputs"],
            manifest_path,
        ),
    ))

    assert len(variants) == 2120

    factorial_path = checked(
        FACTORIAL / "factorial-manifest.json"
    )

    factorial = read(factorial_path)

    assert len(factorial) == 371

    new = load_run(
        SOURCE,
        "programme-length-controls-fulltext-v1",
    )

    fac = load_run(
        FACTORIAL,
        "programme-factorial-fulltext-v1",
    )

    abl = load_run(
        ABLATION,
        "programme-ablations-fulltext-v1",
    )

    # Verify shared embedding configuration.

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

    subjects = sorted({
        r["subject"] for r in factorial
    })

    assert len(subjects) == 53

    f_lookup = {
        (r["subject"], r["combination"]): r
        for r in factorial
    }

    by_hash = {}

    for r in factorial:
        by_hash.setdefault(r["text_sha256"], r)

    def resolve_factorial(record):

        source = record["embedding_source"]

        if source == "factorial":
            run = fac
        elif source == "ablation":
            run = abl
        else:
            raise ValueError(source)

        entry = run[0][record["embedding_id"]]

        assert entry["text_sha256"] == record["text_sha256"]
        assert entry["source_tokens"] == record["source_tokens"]

        return entry, run[1][entry["matrix_row"]]

    def resolve_variant(record):

        if record["embedding_source"] == "new":

            entry = new[0][record["embedding_id"]]

            vector = new[1][entry["matrix_row"]]

        elif record["embedding_source"] == "factorial":

            original = by_hash[record["text_sha256"]]

            entry, vector = resolve_factorial(original)

        else:
            raise ValueError(record["embedding_source"])

        assert entry["text_sha256"] == record["text_sha256"]
        assert entry["source_tokens"] == record["target_tokens"]

        return entry, vector

    lookup = {
        (
            r["subject"],
            r["condition"],
            r["family"],
            r["seed"],
        ): r
        for r in variants
    }

    assert len(lookup) == 2120

    raw_full = np.stack([
        np.stack([
            resolve_factorial(
                f_lookup[subject, combination]
            )[1]
            for subject in subjects
        ])
        for combination in COMBINATIONS
    ])

    raw_controls = np.empty(
        (4, 2, 5, 53, 768),
        dtype=np.float64,
    )

    chunk_records = []

    for ci, condition in enumerate(CONDITIONS):
        for fi, family in enumerate(FAMILIES):
            for si, seed in enumerate(SEEDS):
                for i, subject in enumerate(subjects):

                    record = lookup[
                        subject, condition, family, seed
                    ]

                    entry, vector = resolve_variant(record)

                    raw_controls[ci, fi, si, i] = vector

                    chunks = int(entry["chunk_count"])

                    if condition == "augmentation-IO":

                        target, _ = resolve_factorial(
                            f_lookup[subject, "IT"]
                        )

                        target_chunks = int(
                            target["chunk_count"]
                        )

                        assert entry["source_tokens"] == (
                            target["source_tokens"]
                        )

                    else:
                        target_chunks = 1

                    chunk_records.append({
                        "subject": subject,
                        "condition": condition,
                        "family": family,
                        "seed": seed,
                        "source_tokens":
                            entry["source_tokens"],
                        "chunk_count": chunks,
                        "target_chunk_count":
                            target_chunks,
                        "chunk_count_match":
                            chunks == target_chunks,
                    })

    assert len(chunk_records) == 2120

    chunk_counts = Counter(
        (
            r["condition"],
            r["chunk_count_match"],
        )
        for r in chunk_records
    )

    print("=== Chunk-count equivalence ===")

    for key, count in sorted(chunk_counts.items()):
        print(*key, count)

    preprocessing = GEOMETRY / "preprocessing.npz"

    gs = read(checked(GEOMETRY / "summary.json"))

    checked(
        preprocessing,
        gs["preprocessing_sha256"],
    )

    with np.load(preprocessing, allow_pickle=False) as d:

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

    frozen_path = FG / "transformed-factorial-vectors.npz"

    fg_summary = read(checked(FG / "summary.json"))

    checked(
        frozen_path,
        recorded_hash(
            fg_summary["outputs"],
            frozen_path,
        ),
    )

    frozen_order = read(
        checked(FG / "population-order.json")
    )

    assert frozen_order["subjects"] == subjects
    assert frozen_order["combinations"] == list(COMBINATIONS)

    standalone = []
    augmentation = []
    standalone_summary = []
    augmentation_summary = []

    transformed = {}

    maximum_reuse_error = 0.0

    with np.load(frozen_path, allow_pickle=False) as frozen:

        for name in NAMES:

            full = transform(raw_full, name)
            controls = transform(raw_controls, name)

            error = float(np.max(
                np.abs(full - frozen[name])
            ))

            assert error < 1e-10, (name, error)

            maximum_reuse_error = max(
                maximum_reuse_error, error
            )

            transformed[name] = controls

            reference = full[6]
            investigation = full[0]
            treatment = full[3]

            full_metrics = {
                c: metrics(reference, full[j])
                for j, c in enumerate(COMBINATIONS)
            }

            treatment_metrics = full_metrics["IT"]

            treatment_shift, _ = compare(
                investigation, treatment
            )

            print(f"\n=== {name} ===")

            for fi, family in enumerate(FAMILIES):

                matched = []

                for si, seed in enumerate(SEEDS):

                    current = {}

                    for ci, component in enumerate("ITO"):

                        x = controls[ci, fi, si]

                        m = metrics(reference, x)

                        current[component] = m

                        standalone.append({
                            "representation": name,
                            "component": component,
                            "family": family,
                            "seed": seed,
                            "metrics": m,
                            "full_component_metrics":
                                full_metrics[component],
                            "relational_rank_loss":
                                full_metrics[component]["relational_rank"]
                                - m["relational_rank"],
                        })

                    matched.append(current)

                    x = controls[3, fi, si]

                    m = metrics(reference, x)

                    shift, _ = compare(
                        investigation, x
                    )

                    effects = {
                        "differential_compression":
                            m["pairwise_mean"]
                            - treatment_metrics["pairwise_mean"],

                        "differential_rank_recovery":
                            treatment_metrics["relational_rank"]
                            - m["relational_rank"],

                        "differential_nearest_recovery":
                            treatment_metrics["nearest_preservation"]
                            - m["nearest_preservation"],

                        "differential_coordination":
                            treatment_shift["collective_translation_fraction"]
                            - shift["collective_translation_fraction"],
                    }

                    augmentation.append({
                        "representation": name,
                        "family": family,
                        "seed": seed,
                        "treatment": treatment_metrics,
                        "control": m,
                        "treatment_displacement":
                            treatment_shift,
                        "control_displacement": shift,
                        "effects": effects,
                    })

                ranks = {
                    c: describe([
                        r[c]["relational_rank"]
                        for r in matched
                    ])
                    for c in "ITO"
                }

                ordering = Counter(
                    ">".join(sorted(
                        "ITO",
                        key=lambda c: r[c]["relational_rank"],
                        reverse=True,
                    ))
                    for r in matched
                )

                paired = {}

                for a, b in (
                    ("I", "T"),
                    ("O", "T"),
                    ("O", "I"),
                ):

                    paired[a + "-" + b] = describe([
                        r[a]["relational_rank"]
                        - r[b]["relational_rank"]
                        for r in matched
                    ])

                standalone_summary.append({
                    "representation": name,
                    "family": family,
                    "relational_ranks": ranks,
                    "orderings": dict(ordering),
                    "paired_rank_differences": paired,
                })

                print(f"\n{family}: matched sufficiency")

                for c in "ITO":

                    print(
                        c,
                        f"full={full_metrics[c]['relational_rank']:.8f}",
                        f"matched={ranks[c]['mean']:.8f}",
                        f"range=[{ranks[c]['minimum']:.8f},"
                        f"{ranks[c]['maximum']:.8f}]",
                    )

                print("Orderings:", dict(ordering))

                rows = [
                    r for r in augmentation
                    if r["representation"] == name
                    and r["family"] == family
                ]

                assert len(rows) == 5

                contrasts = {
                    key: describe([
                        r["effects"][key]
                        for r in rows
                    ])
                    for key in rows[0]["effects"]
                }

                augmentation_summary.append({
                    "representation": name,
                    "family": family,
                    "contrasts": contrasts,
                })

                print(f"\n{family}: theoretical augmentation")

                for key, result in contrasts.items():

                    print(
                        f"{key:32s}"
                        f" mean={result['mean']:+.8f}"
                        f" range=[{result['minimum']:+.8f},"
                        f"{result['maximum']:+.8f}]"
                        f" positive={result['positive']}/5"
                    )

    assert len(standalone) == 90
    assert len(augmentation) == 30

    outputs = {
        "chunk-equivalence.json": chunk_records,
        "standalone-sufficiency.json": standalone,
        "augmentation-comparisons.json": augmentation,
        "standalone-summary.json": standalone_summary,
        "augmentation-summary.json": augmentation_summary,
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

    vector_path = OUT / "transformed-length-control-vectors.npz"

    np.savez_compressed(vector_path, **transformed)

    summary = {
        "experiment": "programme-length-geometry-v1",
        "population": 53,
        "embedding_calls": 0,
        "optimization_solves": 0,
        "preprocessing_refitted": False,
        "training_population": 863,
        "standalone_geometries": len(standalone),
        "augmentation_geometries": len(augmentation),
        "chunk_count_matches": sum(
            r["chunk_count_match"] for r in chunk_records
        ),
        "chunk_count_mismatches": sum(
            not r["chunk_count_match"] for r in chunk_records
        ),
        "maximum_factorial_reuse_error":
            maximum_reuse_error,
        "inputs": {
            **INPUTS,
            str(Path(__file__)): sha256(Path(__file__)),
        },
        "outputs": {
            str(OUT / filename): sha256(OUT / filename)
            for filename in (*outputs, vector_path.name)
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
