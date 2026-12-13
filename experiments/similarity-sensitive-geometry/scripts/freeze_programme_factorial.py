#!/usr/bin/env python3

"""Freeze the constructive programme component lattice."""

import time

from collections import Counter, defaultdict

from freeze_programme_ablations import (
    ROOT,
    BASE,
    SOURCE,
    ORIGINAL,
    runner,
    read,
    write,
    digest,
    construct_units,
    render,
    GGUFTokenizer,
    resolve_ollama_model,
    file_sha256,
)

import json
import numpy as np

ABLATIONS = BASE / "results/programme-ablations-v1"

OUT = BASE / "results/programme-factorial-v1"
TEXTS = OUT / "texts"

OUT.mkdir(parents=True, exist_ok=True)
TEXTS.mkdir(exist_ok=True)

COMBINATIONS = (
    "I", "T", "O",
    "IT", "IO", "TO",
    "ITO",
)


def category(component):

    section = component.get("section_category")

    if section == "individual_investigation":
        return "I"

    if section == "theoretical_framing":
        return "T"

    return "O"


def stats(values):

    x = np.asarray(values, dtype=float)

    return {
        "minimum": float(x.min()),
        "median": float(np.median(x)),
        "mean": float(x.mean()),
        "maximum": float(x.max()),
        "total": float(x.sum()),
    }


def main():

    started = time.monotonic()

    original = read(ORIGINAL)

    tokenizer = GGUFTokenizer(
        resolve_ollama_model(runner.MODEL)
    )

    fingerprint = tokenizer.fingerprint()

    assert fingerprint == original["tokenizer_sha256"]

    source_records = read(SOURCE)

    assert len(source_records) == 60

    ablation_manifest_path = (
        ABLATIONS / "variant-manifest.json"
    )

    ablations = read(ablation_manifest_path)

    assert len(ablations) == 3239

    ablation_lookup = {
        (
            r["subject"],
            r["condition"],
            r["family"],
            r["seed"],
        ): r
        for r in ablations
    }

    existing_by_hash = {
        r["text_sha256"]: r
        for r in ablations
    }

    assert len(existing_by_hash) == 3239

    runs = sorted(
        (ABLATIONS / "embeddings"
         / "programme-ablations-fulltext-v1")
        .glob("*/full/audit.json")
    )

    assert len(runs) == 1

    audit_path = runs[0]
    run = audit_path.parent

    audit = read(audit_path)

    index_path = run / "manuscript-index.json"
    matrix_path = run / "manuscript-embeddings.npz"

    assert file_sha256(index_path) == audit["index_sha256"]
    assert file_sha256(matrix_path) == audit["matrix_sha256"]

    index = read(index_path)

    existing_index = {
        r["manuscript_id"]: r
        for r in index
    }

    assert len(existing_index) == 3239

    eligible = [
        r for r in source_records
        if any(
            category(c) == "T"
            and c["text"]
            for c in r["components"]
        )
    ]

    eligible.sort(key=lambda r: r["subject"])

    assert len(eligible) == 53

    registry = []
    variants = []
    partitions = []

    new_by_hash = {}

    for number, record in enumerate(eligible, 1):

        subject = record["subject"]

        units, ranges = construct_units(record)

        assignments = [
            category(c)
            for c in record["components"]
        ]

        assert len(assignments) == len(ranges)

        component_groups = {
            label: [
                i for i, a in enumerate(assignments)
                if a == label
            ]
            for label in ("I", "T", "O")
        }

        all_components = [
            i
            for group in component_groups.values()
            for i in group
        ]

        assert sorted(all_components) == list(
            range(len(record["components"]))
        )

        unit_groups = {
            label: {
                j
                for i in component_groups[label]
                for j in range(*ranges[i])
            }
            for label in ("I", "T", "O")
        }

        assert all(unit_groups.values())

        assert (
            unit_groups["I"]
            | unit_groups["T"]
            | unit_groups["O"]
        ) == set(range(len(units)))

        assert not (
            unit_groups["I"] & unit_groups["T"]
        )

        assert not (
            unit_groups["I"] & unit_groups["O"]
        )

        assert not (
            unit_groups["T"] & unit_groups["O"]
        )

        baseline = render(units, [])

        assert baseline == record["fulltext"]
        assert digest(baseline) == record["fulltext_sha256"]

        baseline_tokens = tokenizer.count(baseline)

        partitions.append({
            "subject": subject,
            "historical_matrix_row": record["matrix_row"],
            "historical_source_sha256":
                record["historical_source_sha256"],
            "baseline_sha256": digest(baseline),
            "component_groups": component_groups,
            "unit_counts": {
                k: len(v)
                for k, v in unit_groups.items()
            },
            "component_assignments": assignments,
        })

        for combination in COMBINATIONS:

            retained = {
                j
                for label in combination
                for j in unit_groups[label]
            }

            deleted = (
                set(range(len(units))) - retained
            )

            text = render(units, deleted)

            assert text

            text_hash = digest(text)
            tokens = tokenizer.count(text)

            variant_id = f"{subject}-{combination}"

            if combination == "ITO":

                expected = ablation_lookup[
                    subject, "S0", "baseline", 0
                ]

                assert text == baseline

                assert text_hash == expected["text_sha256"]
                assert tokens == expected["source_tokens"]

            elif combination == "IO":

                expected = ablation_lookup[
                    subject, "T1", "targeted", 0
                ]

                assert text_hash == expected["text_sha256"]
                assert tokens == expected["source_tokens"]

            if text_hash in existing_by_hash:

                existing = existing_by_hash[text_hash]

                embedding_id = existing["embedding_id"]

                entry = existing_index[embedding_id]

                assert entry["text_sha256"] == text_hash
                assert entry["source_tokens"] == tokens

                provenance = {
                    "embedding_source": "ablation",
                    "embedding_id": embedding_id,
                    "existing_matrix_row": entry["matrix_row"],
                    "existing_variant_id":
                        existing["variant_id"],
                }

            else:

                embedding_id = f"factorial-{text_hash}"

                if text_hash not in new_by_hash:

                    path = TEXTS / f"{text_hash}.txt"

                    path.write_bytes(
                        text.encode("utf-8")
                    )

                    new_by_hash[text_hash] = embedding_id

                    registry.append({
                        "manuscript_id": embedding_id,
                        "title": variant_id,
                        "date": "2026-08-29",
                        "date_basis":
                            "historical_source_component",
                        "date_precision": "day",
                        "status": "fulltext_candidate",
                        "artifact_ids": [
                            f"derived-text-{text_hash}"
                        ],
                        "selected": {
                            "artifact_id":
                                f"derived-text-{text_hash}",
                            "text_path": str(
                                path.relative_to(ROOT)
                            ),
                            "text_sha256": text_hash,
                            "words": len(text.split()),
                            "representation":
                                "historical_latex_factorial",
                            "quality_flags": [],
                        },
                    })

                provenance = {
                    "embedding_source": "factorial",
                    "embedding_id": embedding_id,
                }

            variants.append({
                "variant_id": variant_id,
                "subject": subject,
                "combination": combination,
                "historical_matrix_row": record["matrix_row"],
                "historical_source_sha256":
                    record["historical_source_sha256"],
                "text_sha256": text_hash,
                "source_tokens": tokens,
                "baseline_tokens": baseline_tokens,
                "token_fraction": tokens / baseline_tokens,
                "retained_components": [
                    i for i, label in enumerate(assignments)
                    if label in combination
                ],
                "retained_unit_count": len(retained),
                **provenance,
            })

        print(
            f"[{number:2d}/53] {subject:30s}"
            f" variants={len(variants):3d}"
            f" new_unique={len(registry):3d}",
            flush=True
        )

    assert len(variants) == 371

    assert len(partitions) == 53

    for combination in COMBINATIONS:

        assert sum(
            v["combination"] == combination
            for v in variants
        ) == 53

    reused = [
        v for v in variants
        if v["embedding_source"] == "ablation"
    ]

    assert len(reused) >= 106

    registry_path = OUT / "factorial-registry.jsonl"

    with registry_path.open(
        "w", encoding="utf-8"
    ) as f:

        for r in registry:

            f.write(
                json.dumps(
                    r, ensure_ascii=False
                ) + "\n"
            )

    write(
        OUT / "factorial-manifest.json",
        variants
    )

    write(
        OUT / "component-partitions.json",
        partitions
    )

    combination_summary = {}

    for combination in COMBINATIONS:

        subset = [
            v for v in variants
            if v["combination"] == combination
        ]

        combination_summary[combination] = {
            "population": len(subset),
            "unique_texts": len({
                v["text_sha256"] for v in subset
            }),
            "reused_representations": sum(
                v["embedding_source"] == "ablation"
                for v in subset
            ),
            "source_tokens": stats([
                v["source_tokens"] for v in subset
            ]),
            "token_fraction": stats([
                v["token_fraction"] for v in subset
            ]),
        }

    summary = {
        "experiment": "programme-factorial-v1",
        "population": len(eligible),
        "combinations": list(COMBINATIONS),
        "constructed_variants": len(variants),
        "reused_representations": len(reused),
        "new_representations": len(variants) - len(reused),
        "new_unique_texts": len(registry),
        "total_unique_texts": len({
            v["text_sha256"] for v in variants
        }),
        "baseline_identity_checks": 53,
        "theoretical_ablation_identity_checks": 53,
        "embedding_calls": 0,
        "tokenizer_sha256": fingerprint,
        "registry_sha256": file_sha256(registry_path),
        "combination_summary": combination_summary,
        "inputs": {
            str(p.relative_to(ROOT)): file_sha256(p)
            for p in (
                SOURCE,
                ORIGINAL,
                ablation_manifest_path,
                index_path,
                matrix_path,
                audit_path,
                ROOT / PathForScript(),
            )
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(
        OUT / "construction-summary.json",
        summary
    )

    print("\n=== Component combinations ===")

    for combination, r in combination_summary.items():

        print(
            f"{combination:3s}"
            f" n={r['population']:2d}"
            f" unique={r['unique_texts']:2d}"
            f" reused={r['reused_representations']:2d}"
            f" mean_tokens={r['source_tokens']['mean']:8.2f}"
            f" fraction={r['token_fraction']['mean']:.6f}"
        )

    print("\n=== Construction summary ===")
    print(json.dumps(summary, indent=2))


def PathForScript():

    from pathlib import Path

    return Path(__file__).resolve().relative_to(ROOT)


if __name__ == "__main__":
    main()
